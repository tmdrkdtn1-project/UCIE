# UCIE B4 — scope-bound hypothesis identity and receipt transfer review

Date: 2026-12-08 KST. Isolated review branch, not an operating change.
Parent: 3e0ec7f1e0b1c39d0a9585e7a463a2a8997f1d2c. Main: a6c58b8e6032cdb0ea13cd7a89d3afde6c3bf152.

## Observed defect and bounded correction

The existing typed annotation V01 hypothesis ID binds the mechanism, supporter item IDs, combined counterexamples and test flags, but not each supporter's claimed version, dependency list or preconditions. W02 item identity deliberately omits version and dependencies. Actual authored tests reproduce identical legacy IDs for distinct scope claims; this is an identity limitation, NOT evidence that an actual historical receipt was misapplied. Existing downstream falsification history also binds the full review digest. Preserve its V01 output and prior receipts.

Append-only opt-in compare_scoped_draft_annotations calls the existing W01/W02/annotation path and binds each supporting source reference, revision hint, metadata digest, version, normalized dependencies and per-source preconditions/exclusions into a full SHA256 identity. Combined and shared conditions are distinct. No target applicability is asserted. Conflicting duplicate dependency claims are held; unrelated unannotated records do not change a proposal scope. The legacy ID is provenance only, not authority to rebind a trial. Existing V01 function bytes and existing editorial input bytes remain exact prefixes.

First use: existing STRUCTURED_PROCESS_RECEIPT_REVIEW editorial draft, with Python and PowerShell merged-PR metadata anchors already present. New build_scoped_transport_hypothesis links the existing chapter and machine contract to the scoped proposal and explicit target contract. Source metadata fingerprints are not raw upstream source authentication. run_scoped_transport_trials actually executes the existing strict decoder on five fixed UCIE-authored byte fixtures. It does not implement alternate production decoders or claim universal transfer.

## Executed evidence

CPython 3.13.5, isolated local harness:
PYTHONPATH=src python -B -m unittest discover -s tests -p test_ucie_b4_scoped_transport_review_v01.py -v
13/13 tests PASS, 0 failures/errors/skips, 0.013s; log SHA256 cbb589f5a958fe9c5cd904d4e94ddb75f34717ce60e4b2dea9bfd8866e329971.
Actual candidate full modules (Git blobs listed below), unchanged decoder blob c5b17ed5ee174c2d7d9ae22a4508a2c60fa5b23f, exact full library_entry blob 4764293f142a7c7d212f7a48dbc1e91964580aa3. Executed exact source prefix of triage_w02_evidence module (5380 ASCII bytes FNV1a 18c09e32; original blob fe13a5fec44c685f90d7dbb0ae2ed4b315245946) and W01 registry prefix through get_source (4144 ASCII bytes FNV1a 0c521511; original blob 1fdddb05caa9d91253ea7a362c58d3d1f24d28dc). Constant-only dependencies supplied from existing registry/profile/mechanism definitions; local priority function substituted by a narrow fixture. This is a focused fragment-based integration test, NOT a complete repository test or actual Windows/PowerShell upstream execution. The actual pure decoder was not mocked in the positive/negative transfer test; intentionally accept-all and reject-all substitutions test HOLD behavior separately.

Original byte-prefix checks, original versus new V01 outcomes for four cohorts, and unchanged editorial record parity: PASS. The first auxiliary parity invocation failed because tests directory was omitted from PYTHONPATH; fixed command (PYTHONPATH=src:tests), no product code change required. Final parity log SHA256 5b5c28386014baa498a23624b922ab926fe40dd52f35146e81ccf25d18b99f3a.

Fixed transfer fixtures: accepted known JSON-object/empty-stderr control; rejected duplicate-key strict object; rejected 3 legitimate alternative declared shapes (array, boolean text, object with legitimate diagnostics). Five of five expected outcomes. Alternative legitimacy is defined only by the authored fixtures. Scope ID UCIE-SCOPED-HYP-62437dcdc2244c2c30c6f166e221e62198dc9ac5972913e1f000dce2b6e00c7d; review digest f01fd305e54417248040540ce8e5f1949062b92ae7fa0a964cb194a92dbed7fc; trial content digest 4c6ddc68117c99770d04deb4c1a8e8533936a2b72b750d9abaa5878f7eea45c9. These are focused harness observations, not externally authenticated facts or deployment approval.

Changed blobs:
- typed annotation 9330b34845864fdcfdab3620bd984bf42ae4f659
- editorial source e0f99581a2a39bf1e4407665af00877125206e08
- new test 226dd3baa4ec60b7b4fd6c6d31f3daa95cf25d95

No existing consumer switched from historical V01, no operating source/DB/task/service/collector changes, no source intake expansion, promotion, signing, training or customer distribution. No explicit CI dispatch. Exact-head full-module/native verification and independent QA remain pending before any operating adoption. Previous accepted manual CLI and library cutovers are not rerun. Next gate: focused real-module test against pinned branch, then connect new scope-bound review to affected-only revision proposals without rewriting historical receipts.
