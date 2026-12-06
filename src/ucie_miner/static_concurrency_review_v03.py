"""Stage 5/6: narrow, offline Python AST detector for raw scandir thread sharing.

Only parses a supplied string. Never reads files, imports/analyzes imported
modules, evaluates AST, executes snippets, downloads code, or writes a DB.
Findings are deliberately conservative human-review *candidates*, not proofs.
"""
from __future__ import annotations

import ast
import hashlib

MAX_SOURCE_BYTES = 131072
MAX_AST_NODES = 10000
MAX_FINDINGS = 100
PATTERN_CODE = "PY_SCANDIR_SHARED_ITERATOR_RACE"
PUBLIC_EVIDENCE = "https://github.com/python/cpython/pull/153462"


class CandidateScanError(ValueError):
    """Invalid or oversized inert input; never interpret as a PASS."""


def _scope_nodes(scope):
    """Walk statements in a single lexical scope, excluding nested scopes."""
    pending = list(reversed(scope.body))
    while pending:
        node = pending.pop()
        yield node
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef, ast.Lambda)):
            continue
        # Only literal constants are simplified. Never eval() conditions,
        # resolve symbols, import modules or execute the supplied source.
        if (isinstance(node, ast.If) and isinstance(node.test, ast.Constant)
                and type(node.test.value) in (bool, int)
                and node.test.value in (0, 1)):
            chosen = node.body if node.test.value else node.orelse
            pending.extend(reversed(chosen))
            continue
        pending.extend(reversed(list(ast.iter_child_nodes(node))))


def _scandir_function(expr, aliases, modules):
    return (
        (isinstance(expr, ast.Attribute)
         and isinstance(expr.value, ast.Name)
         and expr.value.id in modules and expr.attr == "scandir")
        or (isinstance(expr, ast.Name) and expr.id in aliases)
    )


def _raw_scandir(expr, aliases, modules):
    return isinstance(expr, ast.Call) and _scandir_function(expr.func, aliases, modules)


def _assigned_names(node):
    if isinstance(node, ast.Name):
        return {node.id}
    if isinstance(node, (ast.Tuple, ast.List)):
        found = set()
        for child in node.elts:
            found.update(_assigned_names(child))
        return found
    return set()


def _name_used(expr, name):
    return any(isinstance(n, ast.Name) and n.id == name
               and isinstance(n.ctx, ast.Load)
               for n in ast.walk(expr))


def _closures(scope_nodes, name):
    result = set()
    for node in scope_nodes:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            # A nested function accessing the iterator can be submitted with
            # no explicit iterator argument. This remains a *candidate* only.
            if any(_name_used(statement, name)
                   for statement in _scope_nodes(node)):
                result.add((node.name, node.lineno))
    return result


def _bound_iterator_operation(expr, name):
    """A directly bound next/close callable still owns the raw iterator."""
    return (isinstance(expr, ast.Attribute)
            and isinstance(expr.value, ast.Name)
            and expr.value.id == name
            and expr.attr in ("__next__", "close"))


def _iterator_transferred(expr, name):
    """Distinguish eager method results from deferred raw iterator access.

    A direct zero-argument call to the known raw iterator's __next__ or
    close is evaluated on the submitting thread; its result is a DirEntry
    or None, not that iterator. Recurse only through eager literal
    containers. Unknown calls, deferred generators/lambdas and __iter__
    retain the original conservative name-reference test. This is not
    general dataflow, alias resolution, lifetime or thread-safety proof.
    """
    pending = [expr]
    while pending:
        node = pending.pop()
        if node is None:
            continue
        if (isinstance(node, ast.Call)
                and not node.args and not node.keywords
                and _bound_iterator_operation(node.func, name)):
            continue
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            pending.extend(node.elts)
        elif isinstance(node, ast.Dict):
            pending.extend(node.keys)
            pending.extend(node.values)
        elif _name_used(node, name):
            return True
    return False


def _thread_boundary(call, name, closures):
    func = call.func
    if (isinstance(func, ast.Attribute)
            and func.attr in ("submit", "map")):
        if (func.attr == "submit" and call.args
                and _bound_iterator_operation(call.args[0], name)):
            return "EXECUTOR_BOUND_ITERATOR_OPERATION"
        if any(_iterator_transferred(arg, name) for arg in call.args[1:]):
            return "EXECUTOR_ARGUMENT"
        if any(_iterator_transferred(kw.value, name) for kw in call.keywords):
            return "EXECUTOR_KEYWORD"
        if call.args and isinstance(call.args[0], ast.Name):
            if any(call.args[0].id == fn and defined_at <= call.lineno
                   for fn, defined_at in closures):
                return "EXECUTOR_CAPTURED_CLOSURE"
    if (isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "threading"
            and func.attr == "Thread"):
        for kw in call.keywords:
            if kw.arg in ("args", "kwargs") and _iterator_transferred(kw.value, name):
                return "THREAD_ARGUMENT"
        target = next((kw.value for kw in call.keywords if kw.arg == "target"),
                      None)
        if _bound_iterator_operation(target, name):
            return "THREAD_BOUND_ITERATOR_OPERATION"
        if isinstance(target, ast.Name):
            if any(target.id == fn and defined_at <= call.lineno
                   for fn, defined_at in closures):
                return "THREAD_CAPTURED_CLOSURE"
    return None


def _temporary_bound_operation(expr, aliases, modules):
    return (isinstance(expr, ast.Attribute)
            and expr.attr in ("__next__", "close")
            and _raw_scandir(expr.value, aliases, modules))


def _temporary_transferred(expr, aliases, modules):
    """Recognize direct temporary raw values in eager literal containers.

    Never descend into unknown transformations, comprehensions, deferred
    bodies, starred expansion or eager next/close results. This recognizes
    an ownership boundary, not shared ownership or a proven race.
    """
    pending = [expr]
    while pending:
        node = pending.pop()
        if _raw_scandir(node, aliases, modules) or _temporary_bound_operation(node, aliases, modules):
            return True
        if (isinstance(node, ast.Call) and not node.args and not node.keywords
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "__iter__"
                and _raw_scandir(node.func.value, aliases, modules)):
            return True
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            pending.extend(node.elts)
        elif isinstance(node, ast.Dict):
            pending.extend(node.keys)
            pending.extend(node.values)
    return False


def _temporary_boundary(call, aliases, modules):
    func = call.func
    if isinstance(func, ast.Attribute) and func.attr == "submit":
        if call.args and _temporary_bound_operation(call.args[0], aliases, modules):
            return "EXECUTOR_TEMPORARY_BOUND_OPERATION"
        if any(_temporary_transferred(arg, aliases, modules) for arg in call.args[1:]):
            return "EXECUTOR_TEMPORARY_ARGUMENT"
        if any(kw.arg is not None and _temporary_transferred(kw.value, aliases, modules)
               for kw in call.keywords):
            return "EXECUTOR_TEMPORARY_KEYWORD"
    if (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name)
            and func.value.id == "threading" and func.attr == "Thread"):
        target = next((kw.value for kw in call.keywords if kw.arg == "target"), None)
        if _temporary_bound_operation(target, aliases, modules):
            return "THREAD_TEMPORARY_BOUND_OPERATION"
        if any(kw.arg in ("args", "kwargs") and _temporary_transferred(kw.value, aliases, modules)
               for kw in call.keywords):
            return "THREAD_TEMPORARY_ARGUMENT"
    return None


def _alias_transferred(expr, name):
    """Only a literal stored callable or eager literal container thereof."""
    pending=[expr]
    while pending:
        node=pending.pop()
        if isinstance(node,ast.Name) and node.id==name and isinstance(node.ctx,ast.Load):
            return True
        if isinstance(node,(ast.Tuple,ast.List,ast.Set)):
            pending.extend(node.elts)
        elif isinstance(node,ast.Dict):
            pending.extend(node.keys)
            pending.extend(node.values)
    return False


def _alias_boundary(call,name):
    fn=call.func
    if isinstance(fn,ast.Attribute) and fn.attr=="submit":
        if any(_alias_transferred(x,name) for x in call.args):
            return "EXECUTOR_STORED_ITERATOR_OPERATION"
        if any(k.arg is not None and _alias_transferred(k.value,name) for k in call.keywords):
            return "EXECUTOR_STORED_ITERATOR_OPERATION"
    if (isinstance(fn,ast.Attribute) and isinstance(fn.value,ast.Name)
            and fn.value.id=="threading" and fn.attr=="Thread"):
        if any(k.arg in ("target","args","kwargs") and _alias_transferred(k.value,name)
               for k in call.keywords):
            return "THREAD_STORED_ITERATOR_OPERATION"
    return None


def inspect_python_scandir_source(source: str) -> dict:
    """Return bounded evidence-linked findings, never automatic approvals."""
    if not isinstance(source, str):
        raise CandidateScanError("source must be inert Python text")
    if not source or len(source.encode("utf-8", errors="surrogatepass")) > MAX_SOURCE_BYTES:
        raise CandidateScanError("empty or oversized source")
    try:
        parsed = ast.parse(source, filename="<ucie-candidate>", mode="exec")
        all_nodes = list(ast.walk(parsed))
    except (SyntaxError, RecursionError, ValueError, MemoryError) as exc:
        raise CandidateScanError("invalid or excessively nested Python source") from exc
    if len(all_nodes) > MAX_AST_NODES:
        raise CandidateScanError("AST complexity limit exceeded")
    # Collect only scopes reachable under strictly literal if-branches.
    # A function declared solely inside `if False` must not be scanned.
    scopes = [parsed]
    inherited = {}
    findings = []
    seen = set()
    for scope in scopes:
        statements = list(_scope_nodes(scope))
        if len(statements) > MAX_AST_NODES:
            raise CandidateScanError("scope complexity exceeded")
        scopes.extend(n for n in statements
                      if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
        # Read lexical events in order rather than pre-scanning aliases across
        # the entire scope. An alias created later must NOT retroactively
        # turn an earlier call into a candidate.
        ordered = sorted(
            statements,
            key=lambda n: (getattr(n, "lineno", 0),
                           getattr(n, "col_offset", 0),
                           int(isinstance(n, ast.Call))),
        )
        state = dict(inherited.pop(id(scope), {}))
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            params = scope.args.posonlyargs + scope.args.args + scope.args.kwonlyargs
            params += ([scope.args.vararg] if scope.args.vararg else [])
            params += ([scope.args.kwarg] if scope.args.kwarg else [])
            for param in params:
                state[param.arg] = "other"
        closure_cache = {}
        # Additional alias propagation is deliberately limited to straight
        # line scopes. Do not infer ownership across a branch or a loop.
        simple_scope=all(isinstance(stmt,(ast.Import,ast.ImportFrom,ast.Assign,
                          ast.AnnAssign,ast.Expr,ast.Delete,ast.Pass,ast.Return))
                         for stmt in scope.body)
        simple_scope=simple_scope and not any(isinstance(node,(ast.NamedExpr,ast.AugAssign,
                    ast.Lambda,ast.ListComp,ast.SetComp,ast.DictComp,ast.GeneratorExp))
                    for node in statements)
        for node in ordered:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                inherited[id(node)] = {name: kind for name, kind in
                                       state.items()
                                       if kind in ("scandir_fn", "os_module")}
                continue
            if isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module == "os":
                    for imported in node.names:
                        name = imported.asname or imported.name
                        state[name] = ("scandir_fn" if imported.name == "scandir"
                                       else "other")
                else:
                    for imported in node.names:
                        state[imported.asname or imported.name] = "other"
                continue
            if isinstance(node, ast.Import):
                for imported in node.names:
                    state[imported.asname or imported.name.split(".")[0]] = (
                        "os_module" if imported.name == "os" else "other")
                continue
            assigned = {}
            modules = {name for name, kind in state.items()
                       if kind == "os_module"}
            if "os" not in state:
                modules.add("os")
            aliases = {name for name, kind in state.items()
                       if kind == "scandir_fn"}
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
                if isinstance(node, ast.Assign):
                    names = set().union(*(_assigned_names(x) for x in node.targets))
                else:
                    names = _assigned_names(node.target)
                value = node.value
                if _scandir_function(value, aliases, modules):
                    kind = "scandir_fn"
                elif _raw_scandir(value, aliases, modules):
                    kind = "raw"
                elif isinstance(value, ast.Name) and state.get(value.id) == "raw":
                    kind = "raw"  # single-scope iterator variable alias
                elif isinstance(value, ast.Name) and state.get(value.id) == "os_module":
                    kind = "os_module"
                else:
                    kind = "other"
                if (simple_scope and isinstance(node,ast.Assign)
                        and all(isinstance(t,ast.Name) for t in node.targets)):
                    if (isinstance(value,ast.Attribute) and isinstance(value.value,ast.Name)
                            and state.get(value.value.id)=="raw" and value.attr in ("close","__next__")):
                        kind="bound_scandir_method"
                    elif isinstance(value,ast.Name) and state.get(value.id)=="bound_scandir_method":
                        kind="bound_scandir_method"
                assigned = {name: kind for name in names}
            elif isinstance(node, (ast.For, ast.AsyncFor)):
                assigned = {name: "other" for name in _assigned_names(node.target)}
            elif isinstance(node, (ast.With, ast.AsyncWith)):
                for context in node.items:
                    raw = _raw_scandir(context.context_expr, aliases, modules)
                    for name in _assigned_names(context.optional_vars):
                        assigned[name] = "raw" if raw else "other"
            elif isinstance(node, ast.Delete):
                for target in node.targets:
                    assigned.update({name: "other"
                                     for name in _assigned_names(target)})
            state.update(assigned)
            if not isinstance(node, ast.Call):
                continue
            boundaries = []
            for name, kind in list(state.items()):
                if kind=="bound_scandir_method":
                    boundary=_alias_boundary(node,name)
                    if boundary is not None:
                        boundaries.append((name,boundary))
                    continue
                if kind != "raw":
                    continue
                closures = closure_cache.setdefault(
                    name, _closures(statements, name))
                boundary = _thread_boundary(node, name, closures)
                if boundary is not None:
                    boundaries.append((name, boundary))
            temporary = _temporary_boundary(node, aliases, modules)
            if temporary is not None:
                boundaries.append(("<temporary-scandir>", temporary))
            for name, boundary in boundaries:
                key = (getattr(scope, "lineno", 0), node.lineno, name,
                       boundary)
                if key in seen:
                    continue
                seen.add(key)
                if len(findings) >= MAX_FINDINGS:
                    raise CandidateScanError("too many candidate findings")
                findings.append({
                    "pattern_code": PATTERN_CODE,
                    "line": node.lineno,
                    "column": node.col_offset,
                    "iterator_binding": name,
                    "thread_boundary": boundary,
                    "confidence": "STATIC_HEURISTIC_REVIEW_REQUIRED",
                    "safe_fix_guidance": (
                        "Review temporary raw os.scandir ownership transfer and cleanup; "
                        "materialize safely or arrange explicit single-owner lifetime. "
                        "If shared, serialize next() and close() with one lock."
                        if name == "<temporary-scandir>" else
                        "Avoid sharing raw os.scandir between threads; use a "
                        "single owned lock across next() and close()."
                    ),
                    "public_evidence": PUBLIC_EVIDENCE,
                    "runtime_bug_reproduced": False,
                })
    findings.sort(key=lambda f: (f["line"], f["column"],
                                 f["iterator_binding"], f["thread_boundary"]))
    return {
        "schema": "UCIE_PYTHON_SCANDIR_STATIC_CANDIDATES_V1",
        "source_sha256": hashlib.sha256(source.encode(
            "utf-8", errors="surrogatepass")).hexdigest(),
        "findings": findings,
        "finding_count": len(findings),
        "parser_executed_supplied_code": False,
        "confidence": "HUMAN_REVIEW_REQUIRED",
        "approved_rules": 0,
        "source_files_read": 0,
        "persistent_writes": 0,
        "production_approved": False,
    }
