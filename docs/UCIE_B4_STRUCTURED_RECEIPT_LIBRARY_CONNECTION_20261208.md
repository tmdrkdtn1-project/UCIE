# B4 machine-receipt editorial connection — 2026-12-08

UCIE-only isolated candidate. Parent 43dcd375a6a907c0dba02d4ba5cda70b5b86b423.
Existing approved scope and V04 remain unchanged.

## Exact public evidence and limits

- python/cpython PR #133712, merged 2025-07-15, merge c89a66feb12110e68e63a6293e3ed9c9fd180412, UTF-8 mode default (PEP 686).
- PowerShell/PowerShell PR #17857, merged 2023-04-28, merge 2424ad83aa4d44fe9e8f507485744e00c66cde58, native stdout byte preservation. PowerShell 7.4 documentation supports its bounded applicability.
- Official references: https://docs.python.org/3/library/subprocess.html ; https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-5.1 ; https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection?view=powershell-7.4
- Related public CPython issue #158006 reports a Windows reader-thread decoding failure; it is an issue report, not independently reproduced upstream proof or a merged fix. Do not infer that a newer runtime fixes it.
- Existing W01 document endpoints are os.scandir and Resolve-Path; deliberately do not reuse their URLs/digests for subprocess or encoding evidence. Use existing registered repo IDs and exact merged PR references. W02 evidence_sha256 in this asset covers selected PR metadata PLUS the UCIE applicability/version-scope claim serialized as sorted compact ASCII JSON; not original source or patch bytes. No raw-source authentication, per-file license or rights clearance inferred. Existing collector routes are unchanged.

## Implemented library connection

New module skillbook_structured_receipt_review_v01.py produces a five-chapter
authoring record and calls the existing editorial compiler's build_review_handoff.
The existing federated catalog accepts the same record through its bounded
editorial_records tuple. No default catalog mutation, new database, collector,
endpoint or live V04 change. The editorial compiler's existing DESIGN_ONLY and
unapproved output remains intact; it is not proof of runtime engine integration.

## Verification

Actual isolated CPython 3.13.5 pure authoring-input tests 6/6 PASS, no skips.
Module blob e3fa860ce9c798fb4e267f459124615919983796, test blob
dbafbe56f06d7c58ced0396006f979c041444775.
Log SHA256 1081eb8b058ca508acacf3f373d698af7389117911fdac6aab22c4764c8c9e4f.
Command: PYTHONPATH=src python -B -m unittest discover -s tests -p test_ucie_structured_receipt_editorial_input_v01.py -v
The full existing compiler/catalog test file is added, NOT_RUN until a clean
exact-head checkout is available. Native PowerShell/Python 3.15 tests from the
previous candidate also remain NOT_RUN. Prior 24 isolated tests retained.
Customer release, independent QA and export remain false.
