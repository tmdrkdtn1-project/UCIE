# UCIE V2 — source-material witness and unsigned revision review history V01

PROJECT=UCIE ONLY | REVIEW_ONLY | B3~B5 | NO_OWNER_HOST_MUTATION
Source baseline: PR #404 final source HEAD `79f72ade3966d900c57d019214a21f766f7d4732`.
Owner rule: V04 and approved novice UI remain frozen. Plain-language rewrite is deferred to the commercial preparation batch. No runtime SQLite, existing hourly task, C40/Tunnel, automated promotion or new document source is modified.

## Verified published tag metadata observed 2026-11-29 via GitHub public API

The existing curated **source-file Git blob IDs** were cross-checked with the same **approved publisher repository/tag/path**. These are source-file/Git tag observations, NOT future revision-proof or independent code review.

| Approved repository | Tag / tag-object SHA-1 | Target commit SHA-1 | Document path | Observed Git blob SHA-1 | GitHub tag verification |
| --- | --- | --- | --- | --- | --- |
| python/cpython | v3.15.0 / 7212e49729737c864e3f17b69ed83c8443c75acf | d220409a13b77de7a6c30abe16ea90db01528edc | Doc/library/os.rst | 74419ee7f3588f1baec83c85b05716e6388719e3 | unsigned (NOT VERIFIED SIGNATURE) |
| git/git | v2.51.0 / 6d075e4a2aa4cfa87c49a5a3b9584eae49f49b05 | c44beea485f0f2feaf460e2ac87fdd5608d63cf0 | Documentation/git-status.adoc | 9a376886a5867a63d173d85162c57027f336f915 | valid per GitHub API ONLY |

Approved public API references:
- https://api.github.com/repos/python/cpython/git/ref/tags/v3.15.0
- https://api.github.com/repos/python/cpython/git/tags/7212e49729737c864e3f17b69ed83c8443c75acf
- https://api.github.com/repos/git/git/git/ref/tags/v2.51.0
- https://api.github.com/repos/git/git/git/tags/6d075e4a2aa4cfa87c49a5a3b9584eae49f49b05

Both observed file Git blob values match the UCIE curated book fields at that pinned baseline. This does **not** independently authenticate a claimed future tag, establish SHA-256 of a new candidate, confirm technical correctness, grant redistribution rights, or replace original source provenance review. The exact declared material matters: do not compare HTML response digests with Git-versioned RST/AsciiDoc document file digests.

## Actual new code

- `src/ucie_miner/b3_b5_source_transition_ledger_v01.py`: same-material candidate FILE-byte SHA-256 + Git-blob SHA-1 computed from bounded caller-provided bytes for either of the already curated Python/Git source IDs. No network fetch, no code execution of the supplied material. Candidate commit SHA is a syntactic claim, never authentication.
- Four decision categories: original tag/source bytes match (origin still unverified); new tag/same bytes; new tag/different bytes (unverified); **same tag with different bytes = PIN CONFLICT HOLD, never execute retests automatically**.
- For a declared new tag, reuse PR #404 B3/B5 opt-in synthetic run on the **old pinned UCIE-authored recipes**, not the untrusted candidate source. Revalidate old source/capsule/SkillBook/B5 links. The new material is never executed.
- `inspect_unsigned_ledger` and `append_transition_review`: immutable-in-memory JSONL hash-chain proposal with 32-event and 96 KiB limits, event hashes, dedupe, torn-line rejection, full prior-chain validation, failure IDs and release HOLD. **No persisted journal / signed identity / independent publisher evidence**.
- `scripts/ucie_v2_revision_witness_review_v01.py`: a deliberately fictional, fixed two-case preview. No filename, upload, external URL, repository or raw-data arguments; no files written.
- `tests/test_b3_b5_source_transition_ledger_v01.py` and `tests/test_ucie_v2_revision_witness_cli_v01.py`: exact material types, tag SHA syntax, baseline invariants, conflicting old tag, correct dedupe, two-source ordering, forged release approval even with recalculated hash, truncated/tampered ledger, malicious inputs and failed synthetic probe retention.
- C1 exact source inventory cap: 252 -> 253 for only one new first-party review module; preserve existing byte limits, AST, symlink and cap+1 rejection.

## First-party offline demonstration

From the isolated UCIE review checkout only, with no modifications to D:\UCIE:

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
py -3.15 scripts/ucie_v2_revision_witness_review_v01.py
py -3.15 scripts/ucie_v2_revision_witness_review_v01.py --sample git --run-synthetic-probes
```

The version in these two demos is intentionally fictional `v99.0.1`; the raw bytes are authored by UCIE and explicitly say they are fictional. Never present as official publication or as execution of new external code.

## Remaining release gates

1. Authoritative candidate revision verification against exact approved official repository, immutable commit/tree, document Git blob, tag identity and signature/ownership evidence (if available), with independent verification status maintained.
2. Controlled reproduction against **lawfully acquired, exact new-version materials**, independent security and native environment checks. Synthetic first-party PASS does not prove new-upstream correctness.
3. Expert B4 SkillBook revision review, original negative-result revision history, plagiarism/rights and source attribution.
4. A separately authorized **persistent isolated review journal** with owner-approved retention/privacy policy. The present chain is purely in memory; even a copied chain is unsigned and can be forged.
5. Real novice/technical B5 evaluation and exact designated-customer B6 acceptance, signed installer and legal rights. None of these stages are auto-approved.

All remote-only source/CI work is project-isolated and does not touch the owner Windows original dirty working tree, operating SQLite, C40/Tunnel, scheduled miner or unrelated project sources.
