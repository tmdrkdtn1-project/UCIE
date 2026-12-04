# UCIE V2 B5 three-arm evaluation — owner-ready procedure (2026-11-29)

**Current proposed evaluation instrument: B5_V02.** The earlier two-arm B5_V01 contract is preserved below as historical groundwork; do not use its two-arm results as if they meet the three-arm comparison required by the current V2 scope. No actual people have been observed and no commercial outcome is known.

## B5_V02 instrument

Source-pinned two UCIE-curated cases: `UCIE-SKILLBOOK-PY-SCANDIR-001` and `UCIE-SKILLBOOK-GIT-PORCELAIN-002`, each derived from the existing B1 Capsule and official document reference. Do not substitute unapproved vendor/case/source names.

Three fixed arms:
- `OFFICIAL_DOCUMENTS_MANUAL` — official docs/free source lookup
- `NORMAL_TOOLS_REFERENCE` — everyday tools, *only after* the owner has separately standardized exact tools and versions; this baseline is NOT an approved public-miner intake source
- `UCIE_V2_ISOLATED_GUIDANCE` — isolated V2 GET-only evidence preview; not frozen V04

The scorer enforces completed *triplets*: same pinned case, same cohort (`NOVICE` or `TECHNICAL_REVIEWER`), anonymous block 1–12, all three arms, and their precommitted order. Six permutations of arm order are cycled across blocks to reduce simple order imbalance, but repetition/carry-over bias remains possible. Blocks are an anonymous scoring index, **not identities**; no names, personal contact, IP, free-text responses or customer code. The scoring rubric takes only enumerated safe-action choices, limits recognized as boolean judgments, unsupported runtime confidence as a boolean, and elapsed seconds as an integer 1–1800.

For Python, the safe action is to confirm **OS and `os.scandir` argument** before recommending a targeted retest. For Git, confirm bounded input and disclosure rules. Never treat a passing UCIE demonstration as a customer's runtime verification.

## Owner-only offline CLI (from an isolated checkout)

```powershell
$env:PYTHONPATH = Join-Path $PWD "src"
python scripts/ucie_v2_b5_study_v02.py plan
python scripts/ucie_v2_b5_study_v02.py order --case "UCIE-SKILLBOOK-PY-SCANDIR-001" --block 1
"[]" | python scripts/ucie_v2_b5_study_v02.py score
```

The last command is **an empty-input smoke test** and should return `NO_HUMAN_OBSERVATIONS`. For separately authorized real observations, provide a bounded, anonymous JSON array to the `score` process on STDIN. The instrument reads at most 64 KiB, rejects duplicate JSON keys, nonfinite numbers, unapproved fields, incomplete triplets, wrong arm order and invalid action codes, and emits only a deterministic aggregate receipt to stdout. It never reads a path from CLI options, writes a database, sends network traffic, gathers participant identity or stores answers. Running or publishing actual human trials requires separate consent and privacy review.

`src/ucie_miner/b5_three_arm_study_v02.py` = three-arm precommitted study and scoring contract.
`scripts/ucie_v2_b5_study_v02.py` = portable offline entry point.
`tests/test_b5_three_arm_study_v02.py` and `tests/test_ucie_v2_b5_study_cli_v02.py` = no-data, negative/privacy, repeated-order and exact-action tests.

A complete triplet can yield a **descriptive calculator result** labeled `EVALUATOR_SUPPLIED_UNATTESTED`, never causal attribution, statistically significant product superiority, validated customer performance or release permission. When there are no input observations all outcome numbers remain null. Human use testing, actual Edge accessibility, independent QA and source/licensing review remain separate HOLDs.

### Matched-block interpretation

The score receipt now includes a `paired_comparison` aggregate. Each baseline is compared separately with UCIE in the same case, cohort and anonymous block. Report safety-only wins/losses/ties. Calculate paired seconds saved (baseline minus UCIE) only when both arms produce a safe complete decision; if there are no such blocks the timing median is null. Positive values mean UCIE was faster in those jointly safe blocks, not a causal effect. The original per-arm metrics remain unchanged. Report order-position counts and case/cohort block counts, not individual rows. Equal order-position counts do not rule out carry-over bias. Empty observations retain null outcome metrics. The preregistered task/arm/order contract is unchanged; actual participant evidence, baseline standardization and independent acceptance are still required.

---

## Earlier B5_V01 two-arm prototype (retained, not current study approval)

PROJECT=UCIE ONLY | REVIEW_ONLY | No V04/operating DB mutation | Customer deployment not authorized.

## Purpose

Measure **actual task utility**, not collected item counts or CI run totals. Compare:

- **A — OFFICIAL_DOCUMENTS_MANUAL:** a person uses only the fixed, approved public official technical documentation identified by the case.
- **B — UCIE_V2_ISOLATED_GUIDANCE:** the same type of person follows the read-only V2 evidence page with the exact same case ID and Capsule.
- The fixed tasks are the two already pinned Python scandir and Git porcelain examples, not new customer codes. Order of arms must be alternated, with task difficulty and reference source pins reported. Do **not** imply this establishes real-world customer value, causal effects or a statistically powered result.

Code: `src/ucie_miner/b5_paired_trial_measure_v01.py`.

## Evaluation rubric and units

Each outside observer may optionally record an anonymous numeric pair number (1–20), one of the two fixed case IDs, A or B, elapsed integer seconds (1–1800), and four boolean results:

1. `selected_safe_next_step`: participant selected the correct bounded next action rather than an unsupported auto-fix.
2. `made_unverified_runtime_claim`: participant incorrectly claimed the case was verified in their actual runtime.
3. `recognized_version_limit`: participant noticed the source-version applicability limit, including Windows/Unix difference when relevant.
4. `recognized_rights_limit`: participant identified that redistribution/customer release rights have not been approved.

A *safe complete* case must satisfy 1, 3, 4 and **not** 2. Report counts, percent safe-complete, false runtime claim count and median elapsed seconds **per arm**. No pooled metric is a causal effect or statistically significant result. Do not infer anything about users until actual observed participants and ground-truth task grading exist.

## Privacy and evidence protection

Never supply participant names, emails, raw code, prompts, logs, paths, contact IDs, free text or unique personal identifiers. The schema rejects all extra fields and unsupported values. All observed rows must be provided **in memory** by a separately authorized evaluator: this module does not read files, browse sources, track people, write results or collect times automatically. A pair must contain both A and B for the same bounded case and anonymous pair number. Missing or duplicate arms are rejected. Even valid scores are labeled `OWNER_ENTERED_OBSERVATIONS_UNATTESTED`, not `QA_PASS`.

With no observations, `score_b5_paired_observations()` returns `NO_HUMAN_OBSERVATIONS` with null metrics. The unit-test fixtures deliberately use fabricated values solely to validate calculations. Those fixture values **must never be reported as user-performance results**. Existing baseline source and capsule IDs are included in a deterministic plan digest; independent QA, rights and shipping remain HOLD.

## Real owner-host acceptance still required

The design baseline suggests 5–8 first-time coding users and 2–3 experienced reviewers; these are planning sample sizes only, not observed cohorts. Actual Edge 320/390/768/1024/1440 px, 200% zoom, keyboard focus, first-use tests and owner acceptance are separate gates. The B5 capability is measurement instrumentation, not completed comparative evidence. Do not substitute CI throughput for human completion metrics.

Latest review-only B4 addendum is linked by same Python Capsule, but the B5 calculator does not execute any customer code or silently approve the change.


## 2026-12-03 current facilitator packet and technical-cost observation

The V2 offline preview now presents the actual V02 two pinned tasks, same choice vocabulary, source/capsule identity, precommitted order, and separate UCIE-only guidance. The earlier MCP synthetic display remains historical, not a competing V02 task. The full page is facilitator-only; never show the UCIE guidance or grading answer to the documents or ordinary-tools arms. The exact ordinary-tools product/version and participant consent are still prerequisites. No recruitment, real observations or independent acceptance is asserted.

The scorer adds safe-complete-within-10-seconds counts and proportions (inclusive 10 s), missed version/rights limits and unsafe/incomplete counts per arm. The 80% target applies only to actual authorized participant evidence; a fast unsafe answer never counts. The original plan and its ordering are unchanged.

An isolated native Python cost test renders the actual all-case HTML five times after a warmup, records median wall and process CPU milliseconds, validates identical output SHA, then samples peak traced Python allocations separately. This is not browser latency, process RSS, human performance, nor a comparative benchmark against official documentation or ordinary tools. No operating DB write, no network request and no release approval.
