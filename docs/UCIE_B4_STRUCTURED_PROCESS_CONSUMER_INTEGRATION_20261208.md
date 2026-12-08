# UCIE B4 machine receipt: consumer integration and transfer boundaries

Date: 2026-12-08. UCIE-only, isolated review branch, no operating adoption.
Parent: cbb5d28d724362a35f18a9129ee84505e0aa737c. Main retained at a6c58b8e6032cdb0ea13cd7a89d3afde6c3bf152.

## New evidence

Test file tests/test_ucie_structured_receipt_consumer_v01.py:
Git blob d0f78362ed798dce587d676a89529c3057c82b28,
SHA256 8f6e6daa2d13e70d95d9775e78e63cc06e8ec29ee991a5b83d17cd94b2bcd199.
Executed in isolated CPython 3.13.5:
PYTHONPATH=src python -B -m unittest discover -s tests -p test_ucie_structured_receipt_consumer_v01.py -v
13 test methods PASS, 0 failures or skips, 4 real Python child processes.
Test log SHA256 289919ed0a28ae1e7ceed9878f998a477652719367af99dc6050820209ddd5c1.
Existing 11 helper tests at the previous checkpoint were not rerun.

Scope: full helper blob c5b17ed5ee174c2d7d9ae22a4508a2c60fa5b23f,
plus isolated exact source fragments from existing GitHub code:
- caller _scan_powershell, _ucie_root, CodeReviewError from
  code_review_v1.py blob 18943c884d33b01ec65ad8817117a5c31ac8e650,
  extracted 2627 ASCII bytes, FNV1a32 71988408, local SHA256
  660cc04722f6a45d037048d1b2616e96fac524b15055b39c4c014b2efa0a3128.
- _check_receipt and its constants from static_rule_bridge.py blob
  379918759d7abb8cb54bb4ea19fbc99ef63e7f5d, 4884 bytes, FNV1a32
  58e4dc5a, local SHA256
  475339971958408392f3c7c9cda3c3515d3392e41743daa13f37215e04de9d6a.
- PatternError from patterns.py blob 9a8ca9a9c600453c8f7b9365d9c7758fb34d46fd,
  43 bytes, FNV1a32 51162886.
Fragment length and FNV checks verify the transfer, not cryptographic full
module attestation. Real existing caller and schema logic were not mocked.
Discovery of the PowerShell path and subprocess boundary were substituted
with inert test fixtures. Four calls executed a fixed Python child; it
verified exact UTF-8 stdin (Korean, non-BMP character, CRLF), and emitted
authored machine receipts. No PowerShell runtime was available; no full module
import, real AST scan, operating database or external code was executed.

Results: valid finding and empty control accepted; CP949 diagnostics despite
exit zero and valid JSON rejected; nonzero exit, wrong source SHA, wrong
language, false approval/effect flags, forged evidence/guidance, duplicate
findings, bad JSON, absent wrapper/runtime and timeout rejected.

The existing native Unicode/CRLF test now also requires zero stderr and
explicit strict UTF-8 decoding of actual wrapper and CLI output.
This native-test edit is NOT_RUN, not a Windows acceptance receipt.

## Transfer applicability (static review, no target modifications)

All observations are on the parent commit.
- code_review_v1: machine-only JSON object and zero diagnostics. Exact
  transport contract is applicable; caller still validates independent schema
  and digest, not merely JSON. Integrated in parent candidate.
- scripts/ucie_owner_four_rule_one_shot.py, blob
  2e607d58fa652fe3b4f085a27dbdbef1722d42b4: existing binary JSON-object
  receipt and empty-stderr check, but stricter 131072-byte cap and signing
  workflow. Possible future review only; do not weaken cap or alter owner
  signing/release path without distinct approval.
- portable_consumer_qa.py, blob 42bdc860365c3d6669b2fe7583c88649fef3a668:
  initial consumer returns JSON array with 65536-byte cap and currently
  tolerates bounded stderr; standalone ZIP path separately rejects stderr.
  Object-only helper is not a drop-in. Need per-producer contract and explicit
  counterexamples; no claim that tolerated diagnostics are necessarily bugs.
- stage18_first_rule.py, blob 4a56e506375feadceec827e75ad76cfc8b890498:
  boolean text response True/False, not JSON object. Do not apply helper.
- scripts/ucie_owner_newroot_venv_once_v01.py and
  scripts/ucie_owner_sqlite_rehearsal_v01.py: selected ACL probes use exit
  status as contract; neither requires a JSON object. Do not apply helper.

The original generalization is refined: separate transport framing from
semantic evidence checks; bind output shape, permitted diagnostics and
budgets to each producer. No universal empty-stderr/JSON-object policy.
Unreviewed consumers are not new approved rules. Scope, rights, independent
QA and customer release remain false. No live source, V04, task, DB,
automatic promotion, training or signing change.

Next gate: in a clean isolated UCIE checkout on the exact new branch head,
run the new consumer regression and the existing code-review/native
Unicode-CRLF suite on Python 3.15.0 with supported PowerShell executables.
Check only affected consumers first; no production cutover or service restart.
