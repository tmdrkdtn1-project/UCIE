"""Fixed UCIE-authored AST cohorts; no fixture execution or external data.
The first 51 cases reuse the prior source generators; the last 6 of the
previous 57 are reconstructed controls (prior receipt did not pin text).
The revision cohort is separately labeled and must not overwrite old history.
"""
import itertools

def previous_matrix_cases():
 targets=(('create_datagram_endpoint','_make_datagram_transport','sock'),('connect_read_pipe','_make_read_pipe_transport','pipe'),('connect_write_pipe','_make_write_pipe_transport','pipe'))
 for method,ctor,r in targets:
  pre=f'async def {method}(self, protocol_factory, {r}):\n'; post=f'    return self.{ctor}({r}, protocol)\n'; call='    protocol = protocol_factory()\n'
  close=f'{r}.close()'
  cases={
   'NONE':(call,True),
   'EXCEPTION_ONLY':('    try:\n    '+call+'    except Exception:\n        '+close+'\n        raise\n',True),
   'BASE_EXCEPTION_CLOSE':('    try:\n    '+call+'    except BaseException:\n        '+close+'\n        raise\n',False),
   'CONDITIONAL_CLOSE':('    try:\n    '+call+'    except BaseException:\n        if False:\n            '+close+'\n        raise\n',True),
   'EARLIER_VALUEERROR_NO_CLOSE':('    try:\n    '+call+'    except ValueError:\n        raise\n    except BaseException:\n        '+close+'\n        raise\n',True),
   'EARLIER_WRONG_RESOURCE':('    try:\n    '+call+'    except ValueError:\n        other.close()\n        raise\n    except BaseException:\n        '+close+'\n        raise\n',True),
   'EARLIER_CONDITIONAL_CLOSE':('    try:\n    '+call+'    except ValueError:\n        if flag:\n            '+close+'\n        raise\n    except BaseException:\n        '+close+'\n        raise\n',True),
   'ALL_HANDLER_PATHS_CLOSE':('    try:\n    '+call+'    except ValueError:\n        '+close+'\n        raise\n    except BaseException:\n        '+close+'\n        raise\n',False),
   'FIRST_CATCHALL_CLOSE':('    try:\n    '+call+'    except BaseException:\n        '+close+'\n        raise\n    except ValueError:\n        raise\n',False),
   'NO_CATCHALL':('    try:\n    '+call+'    except ValueError:\n        '+close+'\n        raise\n    except Exception:\n        '+close+'\n        raise\n',True),
   'OUTER_FINALLY_CLEANUP':('    try:\n        try:\n            protocol = protocol_factory()\n        except ValueError:\n            raise\n    finally:\n        '+close+'\n',False),
  }
  for n,(body,want) in cases.items():yield ('asyncio_original_matrix' if n in ('NONE','EXCEPTION_ONLY','BASE_EXCEPTION_CLOSE','CONDITIONAL_CLOSE') else 'asyncio_ordered_handler_heldout',method+':'+n,pre+body+post,want)

def previous_challenge_cases():
 for method,ctor,r in (('create_datagram_endpoint','_make_datagram_transport','sock'),('connect_read_pipe','_make_read_pipe_transport','pipe'),('connect_write_pipe','_make_write_pipe_transport','pipe')):
  p=f'async def {method}(self, protocol_factory, {r}):\n'; end=f'    return self.{ctor}({r}, protocol)\n'; close=f'{r}.close()'
  for name,body,want in (
   ('BARE_PRIOR_GAP','    try:\n        protocol = protocol_factory()\n    except ValueError:\n        raise\n    except:\n        '+close+'\n        raise\n',True),
   ('BARE_PRIOR_CLOSE','    try:\n        protocol = protocol_factory()\n    except ValueError:\n        '+close+'\n        raise\n    except:\n        '+close+'\n        raise\n',False),
   ('INNER_SUPPRESSES_OUTER_CATCHALL','    try:\n        try:\n            protocol = protocol_factory()\n        except ValueError:\n            return None\n    except BaseException:\n        '+close+'\n        raise\n',True),
   ('INNER_RERAISES_OUTER_CATCHALL','    try:\n        try:\n            protocol = protocol_factory()\n        except ValueError:\n            raise\n    except BaseException:\n        '+close+'\n        raise\n',False),
   ('INNER_FINALLY_RETURN','    try:\n        try:\n            protocol = protocol_factory()\n        finally:\n            if flag:\n                return None\n    except BaseException:\n        '+close+'\n        raise\n',True),
   ('INNER_FINALLY_PASS','    try:\n        try:\n            protocol = protocol_factory()\n        finally:\n            pass\n    except BaseException:\n        '+close+'\n        raise\n',False),
  ):
   yield ('post_patch_challenge',method+':'+name,p+body+end,want)

def revision_cases():
    targets=(('create_datagram_endpoint','_make_datagram_transport','sock'),
             ('connect_read_pipe','_make_read_pipe_transport','pipe'),
             ('connect_write_pipe','_make_write_pipe_transport','pipe'))
    for method,ctor,r in targets:
        pre=f'async def {method}(self, protocol_factory, {r}):\n'
        post=f'    return self.{ctor}({r}, protocol)\n'
        close=f'{r}.close()'
        call='protocol = protocol_factory()'
        for name,body,want in (
            ('OUTER_FINALLY_AFTER_SUPPRESSION', f'    try:\n        try:\n            {call}\n        except ValueError:\n            return None\n    finally:\n        {close}\n',False),
            ('NESTED_DEF_RETURN_NOT_SUPPRESSION', f'    try:\n        try:\n            {call}\n        finally:\n            def helper():\n                return None\n    except BaseException:\n        {close}\n        raise\n',False),
        ):
            yield ('reconstructed_prior_control',method+':'+name,pre+body+post,want)
        for name,body,want in (
            ('EXCEPTION_TARGET_SHADOW',f'    try:\n        {call}\n    except BaseException as {r}:\n        {close}\n        raise\n',True),
            ('OTHER_EXCEPTION_TARGET',f'    try:\n        {call}\n    except BaseException as exc:\n        {close}\n        raise\n',False),
            ('UNKNOWN_CONTEXT_INNER',f'    try:\n        with manager:\n            {call}\n    except BaseException:\n        {close}\n        raise\n',True),
            ('UNKNOWN_ASYNC_CONTEXT_INNER',f'    try:\n        async with manager:\n            {call}\n    except BaseException:\n        {close}\n        raise\n',True),
            ('FINALLY_AROUND_CONTEXT',f'    try:\n        with manager:\n            {call}\n    finally:\n        {close}\n',False),
            ('HANDLER_INSIDE_CONTEXT',f'    with manager:\n        try:\n            {call}\n        except BaseException:\n            {close}\n            raise\n',False),
            ('SAME_TRY_SHADOW_FINALLY',f'    try:\n        {call}\n    except ValueError as {r}:\n        raise\n    finally:\n        {close}\n',True),
            ('OUTER_FINALLY_AFTER_SHADOW',f'    try:\n        try:\n            {call}\n        except ValueError as {r}:\n            raise\n    finally:\n        {close}\n',True),
            ('PRIOR_HANDLER_SHADOW',f'    try:\n        {call}\n    except ValueError as {r}:\n        {close}\n        raise\n    except BaseException:\n        {close}\n        raise\n',True),
            ('UNREACHABLE_SHADOW_HANDLER',f'    try:\n        {call}\n    except BaseException:\n        {close}\n        raise\n    except ValueError as {r}:\n        raise\n',False),
        ):
            yield ('ownership_and_context_revision',method+':'+name,pre+body+post,want)


def fixed_cases():
    return tuple(previous_matrix_cases())+tuple(previous_challenge_cases())+tuple(revision_cases())
