# UCIE V3 B3/C1 — Functional A/B Product Slots, Rollback and Uninstall

**Date:** 2026-11-12 KST  
**Roadmap:** https://github.com/tmdrkdtn1-project/UCIE/issues/199  
**Status:** First-party source-backed **same-owner-host** A/B development and QA. **NOT a signed pair of customer releases and NOT C4 second-host acceptance.**

## Why this is not merely changing a string

PR #247 plus the owner's 2026-11-12 13:04 KST successful real
same-host full-product receipt established: source-matched UCIE wheel,
three offline external dependency wheels, cryptography AES-GCM smoke,
four first-party installed synthetic workflows, and Local V04 loopback
HTTP (all customer GO flags false).

This increment defines two **different executable first-party product
packages**, tested on entirely new isolated Windows venv slots:

| | Product A | Product B |
| --- | --- | --- |
| QA-only distribution version | `ucie-public-only-demo==0.1.0` | `ucie-public-only-demo==0.1.1` |
| Existing 4 UCIE pillar modules & Local V04 UI | Included | Included |
| Real new callable installed health function | **Absent** | **Present**: `ucie_miner.customer_installed_health_v01 --self-check` |
| New capability behavior | Four-pillar CLI only | Self-check **executes actual four-pillar first-party synthetic workflows** and issues bounded machine-read health proof |
| Wheel metadata, internal RECORD and SHA | Individually verified | Individually verified |
| Customer status | NO-GO | NO-GO |

The B-only `customer_installed_health_v01` source file is actually
added to the UCIE project in this PR. The A source variant is the bounded
UCIE owner-local package source inventory with this new module excluded.
The B source variant includes it. **A/B are temporary source-derived QA
variants**, not two independently tagged Git commit releases, not signed
software updates, and not customer-deliverable binaries. Their source
SHA256 values are retained in the owner-only receipt, not marketed as
reproducible official release tree identifiers.

## Strict lifecycle, when separately authorized

1. Recheck previously stored wheel capture/dependency installation and
   **actual full-product rehearsal** receipts. The prior receipts remain
   immutable; a missing/changed/falsely approved receipt fails closed.
2. Copy only the current bounded UCIE source inventory into **two
   separate UCIE-named disposable roots** under existing Git-ignored
   `D:\UCIE\downloaded\ucie_c1_ab_slots_*`.
3. Build two first-party PEP 427 wheels using Python standard library
   only; metadata is A=0.1.0 and B=0.1.1. Verify byte-for-byte all
   first-party members, SHA256 `RECORD` and the exact B-only added module.
4. Make a **separate corrupted copy** of the B candidate; its digest
   MUST fail verification before any slot activation. The actual B
   wheel remains intact. A candidate is never executed on failure.
5. In each newly disposable isolated Windows virtual environment,
   install exactly 3 previously captured official-PyPI SHA256-locked
   dependency wheels **plus its first-party A or B wheel**, using
   `pip --isolated install --no-index --require-hashes
   --only-binary=:all:`. Run `pip check`, confirm installed
   distribution version and the B-only module's absence/presence.
6. Run actual installed UCIE 4-pillar synthetic CLI and 127.0.0.1
   ephemeral Local V04 HTTP in each slot. Run **B's new installed
   self-check** and check its version, pillar evidence and all NO-GO flags.
7. Select A initially. Only when B tests PASS, atomically switch
   the **temporary selector** A→B. Then switch back B→A and re-run
   A's four-pillar and Local V04 smoke to verify safe rollback.
8. Actually run `pip uninstall -y ucie-public-only-demo` in **both
   disposable recipient environments**. Verify distribution METADATA
   and `ucie_miner` product module are no longer importable, then
   delete the entire temporary roots, wheels, requirements and venvs.
   A bounded **owner-local unsigned developer QA receipt** is written
   only after total success, without altering any prior receipt.

No owner Local V1 resident web server, scheduled task, public miner,
operating SQLite, unrelated project, external customer source, Cloudflare,
Git worktree/commits or customer license is touched.

**Security boundary:** The default preview is read-only and executes no
pip or external code. `--apply` would actually install/import approved
vendor wheels **inside disposable venvs on the same owner Windows
host**, and needs independent human opt-in. Disabling pip indexes is
not a substitute for a network-restricted guest OS or trusted vendor
signature/license approval.

## Safe owner PowerShell instructions

Read-only preview (no network/install):

```powershell
& 'D:\UCIE\.venv\Scripts\python.exe' -B -m ucie_miner.customer_functional_ab_lifecycle_v01
```

Expected readiness on the currently reported successful full-product
receipt: `READY_FOR_OWNER_FUNCTIONAL_AB_CONSENT`.

Only if the owner separately authorizes this full source-distinct A/B
product execution:

```powershell
& 'D:\UCIE\.venv\Scripts\python.exe' -B -m ucie_miner.customer_functional_ab_lifecycle_v01 --apply
```

The new independent typed phrase is:

`RUN_UCIE_C1_FUNCTIONAL_AB_SLOTS_ONCE`

Do **not** repeat successful earlier download, PR246 dependency Apply
or PR247 full-product Apply. A/B cannot overwrite a prior successful
A/B receipt.

Successful user-only receipt path:
`D:\UCIE\downloaded\ucie_c1_functional_ab_lifecycle_receipt_v01.json`

## Source parity observation — important release blocker

The owner UCIE source tree deliberately contains additional owner-local
workroom files. With the exact source index and bounded build recipe used
here, **owner Windows** constructed test wheels **A=197 / B=198** first-party
Python modules; **clean GitHub Ubuntu CI** initially observed **A=183 /
B=184** modules. These are not contradictory product functional results:
the first-party source inventory is deliberately dynamic and the owner
worktree includes additional modules. The original CI failure was an
incorrect hardcoded module-count minimum; the repaired test requires
**A count + 1 = B count = current environment's exact bounded source index**
and independently checks the full wheel member hash/RECORD manifest.
No local UCIE files were reset or deleted to make these numbers match.

**Do not use the extra owner-local modules to represent a clean, reviewed
customer version.** C1 technical rehearsal is not a substitute for two
pinned Git commit trees, source rights/lineage reconciliation and clean
recipient acceptance. Any 17 tracked owner modifications remain intact
and are not silently assigned production provenance.

## Verification levels / remaining blockers

Tests use **real UCIE first-party source** and build BOTH complete
temporary A/B wheels, verifying per-file source parity, distinct hashes,
B functionality and negative tamper. Test subprocesses are MOCKED:
GitHub/UCIE bridge tests do **NOT** execute pip, third-party vendor code
or actual Windows A/B venv switching. The new first-party installed
self-check function has synthetic behavior unit tests; real
A/B process tests require separate owner `--apply` as above.

Even if Apply succeeds, the result is **disposable same-owner-host
blue/green slot selection**, NOT an in-place customer upgrade, no
portable customer launcher/OS service install, and no complete
customer source/resource rights audit. The main `pyproject.toml`
is still version `0.1.0`; B `0.1.1` is a QA-only generated variant.

**Next V3 gates:** C1/C4 independent clean second Windows recipient,
reproducible **two reviewed source/commit release versions**, complete
install→upgrade→rollback→uninstall with recipient OS handling,
C2 security/SBOM/third-party license/NOTICE and publisher provenance,
C3 private signing/entitlement, C5 designated customer acceptance.

**Commercial verdict: `UCIE_FULL_PRODUCT_DESIGNATED_CUSTOMER_NO_GO`.**


## 2026-12-03 — V2 review data and Windows background recovery evidence

The prior A/B package and consent workflow is unchanged. An additional first-party disposable format recovery exercise now uses the real V2 review-store reader/writer, feedback registry and execution-asset snapshot. It restores two history events, two registry heads and three execution assets to a fresh directory, checks exact file hashes and semantic readback, rejects a corrupt duplicate-key JSON archive, preserves both the original and pre-upgrade backup, and removes the disposable tree. The legacy reader sees only the older prefix; attempting to overwrite the newer paired archive with that prefix is rejected by the existing append-only writer. This establishes a specific data-loss hazard, not a complete installer rollback gate. Do not activate a legacy reader against newer data without separately reviewed compatibility and rollback handling.

Native Windows test: sibling pythonw.exe launches two fixed python.exe children with CREATE_NO_WINDOW. Parent and both children report GetConsoleWindow == 0; child exit codes 0 and 7 are preserved. This tests an isolated process chain, not an installed scheduled task or visual QA on a clean recipient.

Observed isolated development tests: test_ucie_v2_library_revision_ledger_v01.py 24/24; test_p10_windowless_contract_v01.py 4/4; test_ucie_c1_functional_ab_lifecycle_v01.py 17 discovered, 15 passed, 2 skipped. No operating DB, task, existing service, Git commit or customer installer was changed. The data-format exercise is not a SQLite migration, power-loss test, real in-place upgrade, distinct signed release install, or independent second-host acceptance. Customer release remains NO-GO.

Source pins: customer_component_lifecycle_v01.py a40aba658d42811cfce8dded472d1cfeb357ef5b2a50282b2572e1cf6f0a95c0; test_ucie_v2_library_revision_ledger_v01.py 31bbaf0b7f51f317d95c86bf1a50a44b1ec427614bad01937fed075cc627dd34; test_p10_windowless_contract_v01.py f87a8845480a2a0876b4dbeee918e94f1081a322641e4525f923534155e98459.


## V2 wheel consumer and pre-selection check (2026-12-03)

The B-side health entrypoint now accepts --v2-preview-check separately from its historical --self-check. For a B source snapshot containing the V2 preview module, the existing disposable A/B workflow validates the new report before selecting B. A missing V2 module does not attest V2 readiness. The old receipt/consent workflow remains preserved.

Native isolated development observation: 287 first-party Python modules packaged into the existing QA-only 0.1.1 wheel; RECORD and exact source bytes verified. Wheel SHA256 6199d3a3be841a77b2fee9aeb94710cb30f8b562e54fccae2124b8c37b2593d7. A newly created venv without pip/system site packages imported the verified wheel directly, checked imported UCIE module origins, rendered both V2 pages, checked 11 graph assets and 6 review shelf assets, and recovered 2 history entries and 3 execution assets. Beginner HTML SHA256 8825189cb91ab7a3107e9ec69fbd1e5434b9d27dd45dcce5159120efa39f0a3d; review HTML SHA256 00074f0e2518c468cca89f12864d61ae4129dcec03ac002a6686aafab60841f8. Two separate executions returned identical wheel/HTML digests.

Final test_ucie_c1_functional_ab_lifecycle_v01.py: 18 discovered, 16 passed, 2 skipped (historical exact standalone UCIE checkout requirement). Mocked A/B sequencing verified the V2 check before B selection; four altered report controls rejected. The native check is wheel import, NOT pip installation, dependency parity, two clean release commits, second-host acceptance, or actual browser QA. Temporary wheel/venv removed; no live runtime or customer data changed. Customer NO-GO persists.

Source SHA256: customer_installed_health_v01.py 77fff616220c202076285fdf362f954eafc67891da60f453aee5f699faf1bdce; customer_functional_ab_lifecycle_v01.py 4933cb3961753412a33a666b6bc83c38577cf8f5bfd4666e4caacfc5be14071b; test_ucie_c1_functional_ab_lifecycle_v01.py 8f3b7b47f133e0334f945a2d181b486ca4e5bfce28bde0bb3dd5833792360e65.


## Actual first-party pip lifecycle and CLI regression (2026-12-03)

The native isolated development test uses the prior exact UCIE source inventory, builds source-distinct QA A=0.1.0 (286 modules, B-only health absent) and B=0.1.1 (287 modules, B-only health present), verifies wheel RECORD/source parity, then creates a fresh disposable venv with CPython-bundled ensurepip. All product pip commands use the exact recipient interpreter, local wheel URL/hash lock, --isolated, --no-index, --no-deps, --require-hashes for install, and no package index or vendor installation. Actual in-place A install, B upgrade, A downgrade, product uninstall, B reinstall completed. All installed first-party Python bytes match the relevant wheel source inventory. Distribution metadata and both product packages absent after uninstall; the separate synthetic paired review store retained identical bytes and semantic contents at every stage. Both versions render the beginner screen; B runs the actual installed --v2-preview-check, matching the direct wheel report. The scratch tree and venv are test-owned and disposable.

Initial native installation discovered a real CLI NameError (parser.parse_args result was not assigned to args), which direct-call and mocked receipt tests missed. Fixed parser assignment and missing-distribution error handling; added explicit tests for both CLI modes and missing metadata. Final focused test: test_ucie_c1_functional_ab_lifecycle_v01.py, 19 discovered, 17 passed, 2 skipped (historical exact standalone UCIE checkout guard), exit 0, 35.854 s. Actual five lifecycle stages all completed.

Final evidence:
- A wheel SHA256 ad45e6b09626b6e5e68883f47f9283d142f947feac42a73f8e81044c649b7183
- B wheel SHA256 c2eb6c74bf5b3a0feabeca1b12c101825f6a8c12898f72a7cfce030145be898c
- Preserved synthetic review archive content SHA256 88069a278461fcb9e491bb3c44f4f8dfaf7e33c083b250aecbae0aa2eb5e281f
- customer_installed_health_v01.py SHA256 794c0bc7052ae3a0db4837fdcca0f77efb24b43cafb2a9446dbe6f8158b77281
- test_ucie_c1_functional_ab_lifecycle_v01.py SHA256 b375a3f9def8e5d81bb8f240bd8ffaf400d44c73647e19acc33cbfa81e569ba8

These are two current-source derived QA variants, NOT two separately reviewed Git release commits. Dependency resolution/pip check, third-party wheel installation, native OS installer, live-service update, independent clean recipient acceptance, full data migration and rights/signature clearance remain unverified. No customer distribution authorization, operating data mutation, scheduled task change or Git push. Prior owner-consented vendor A/B workflow is preserved; do not bypass its separate consent.


## Offline dependency archive hardening (2026-12-03)

The existing C1 dependency gate now rejects Windows reserved device names, alternate data stream/drive colon paths, trailing dot/space aliases, case-fold path aliases (including intermediate directories), file/directory prefix collisions, truncated ZIP names and special archive entries. A valid internal RECORD is necessary but does not excuse these unsafe names. Duplicate identity headers are rejected in the actual metadata header section; descriptive body text is not mistaken for identity. License-expression claims and license-file fingerprints are metadata inventory only, not rights or publisher approval.

The existing local capture verification additionally rejects duplicate JSON keys, repeated distributions (even with different wheel filenames), mismatched sizes, missing true RECORD evidence and forged rights flags. It reports the three pinned distributions' exact wheel SHA, filename tags and license evidence counts; it does not claim runtime ABI compatibility, full SPDX/SBOM, current advisory clearance or license approval. No fresh official index response, actual quarantined vendor wheel or recipient vendor execution was observed in this increment. Prior capture receipts remain unmodified. The existing separate owner consent for vendor acquisition and execution is preserved. A historical clean vendor runtime test already exists at tests/runtime_ucie_b3_b4_clean_full_vendor_release_v01.py; do not create a competing acquisition pipeline or reuse its old PASS for new source.

Final focused Windows dev tests:
- test_ucie_c1_offline_dependency_gate_v01.py: 17 discovered, 16 pass, 1 skip.
- test_ucie_c1_owner_wheelhouse_acquisition_v01.py: 18 discovered, 16 pass, 2 skip.
- test_ucie_c1_full_product_offline_rehearsal_v01.py: 16 discovered, 15 pass, 1 skip.
- test_ucie_c1_functional_ab_lifecycle_v01.py: 19 discovered, 17 pass, 2 skip; real first-party-only pip lifecycle all 5 stages verified and review store preserved.
Total 70 discovered, 64 pass, 6 skip, 0 failures/errors. One transient MCP connection failure before final dependency-gate test was resolved by a successful repeat of that test; no repeated write.

Final source pins:
- customer_offline_dependency_gate_v01.py b6ad1c2a611ed2c0206f2293906e8011cae9437c58d892e48559bb832ea6a188
- customer_owner_wheelhouse_acquire_v01.py b33b703676d281654994710284590b2b7e33744d5f4ce805331babe3a91467b9
- test_ucie_c1_offline_dependency_gate_v01.py f66b93c6340856f4ec42dea6b71a09a7ed5ae4993b442291c20aa88e250f02d2
- test_ucie_c1_owner_wheelhouse_acquisition_v01.py e40bac9e29ea87df579c533905162a456941b543b4a4a79086f950990c1e49cd
- Current QA A wheel SHA256 7d48d3d0f6f11056c75649782a52595b6bc9d7ddb72f784888a04b659e942516, B wheel SHA256 684cd9f9897ccc8edb104b436cf53b10a63e651ffbc249b52191553586af7f41; unchanged beginner/review HTML and review archive fingerprints from previous increment.
No Git push, operating DB or service/task change, vendor install, customer delivery or signature. Customer NO-GO persists. Next: use authorized existing vendor rehearsal against exact new candidate and captured wheelhouse, obtain dependency parity/actual rights/security review and independent recipient acceptance, not repeated synthetic tests.


## Signed private recipient V2 integration (2026-12-03)

Reuse the existing private signed offline installer, entitlement and recipient lifecycle, not a new installer. After the existing four-wheel offline installation, pip check and historical four-pillar/V04 smoke, the current signed B (0.1.1) candidate with V2 preview member now rechecks its product wheel SHA, compares installed first-party Python member bytes to the exact signed wheel, executes the existing native dependency probe and installed V2 health CLI before writing its activation pointer. A mismatch prevents selection of the new slot. The returned technical report is tied to the wheel SHA, and a digest is retained in the slot receipt. This digest alone is not authenticated independent acceptance. Historical A/B bundles lacking the V2 module retain historical behavior and do not attest V2 readiness; the current clean vendor CI explicitly requires V2 evidence from B.

The existing runtime_ucie_b3_b4_clean_full_vendor_release_v01.py now requires signed B preselection evidence (exact wheel, native 3 dependencies, 4 beginner cases, 11 graph assets, disposable recovery), matches its receipt digest, and checks identical V2 health after the existing B->A->B pointer transitions. Current source-level tests compile the child and cover installed-byte tampering and wrong wheel SHA before execution. Actual external dependency / signed slot CI run NOT performed this increment; no workflow or external install consent was bypassed. Current standalone bootstrap historical A behavior unchanged. No owner signing key, actual customer, membership or release issued.

Final local Windows test observations:
- test_ucie_b3_b4_clean_full_vendor_release_v01.py: 9/9.
- test_ucie_customer_private_offline_lifecycle_v01.py: 12 discovered, 11 passed, 1 skipped (native vendor-dependent class unavailable in development test environment); not the CI's complete 16-case proof.
- test_ucie_c1_functional_ab_lifecycle_v01.py: 19 discovered, 17 passed, 2 skipped (standalone checkout guards), 34.022 seconds; actual first-party-only install/upgrade/downgrade/uninstall/reinstall 5/5, 286/287 source files matched and review archive preserved.
Total 40 discovered, 37 passed, 3 skipped, 0 failures/errors. Current QA A wheel 05068433289d26a44ba3574b447e1b83fd906cdcbd3800dd487307dca1092a37; B wheel 9b575938e3a6fefdcd5341cf09d20fe13d2b816de20678070e6defaf944c367d. Beginner and review HTML SHA and review archive SHA unchanged.

Source pins: customer_private_offline_lifecycle_v01.py 8dbd19e85c022b72809ff400aacfef30d60450cff72b49e37e8c840cfbb2a042; runtime_ucie_b3_b4_clean_full_vendor_release_v01.py 9ac3a771f6724474ce20d84d899ccc0dde560eb3df87390d659257ac9e719e3c; test_ucie_b3_b4_clean_full_vendor_release_v01.py b20662efe2fdeef19cc2d9339e73dfff86b5837b573202affdc6139c960b8d7b. All isolated development writes only. No operating service, DB, task, Git push or customer distribution. Next: consolidate latest changes to a fixed local checkpoint, then obtain separately authorized exact-head existing full vendor CI/recipient run; rights/security and independent actual customer acceptance remain HOLD.
