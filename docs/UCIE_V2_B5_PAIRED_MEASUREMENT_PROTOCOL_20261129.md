# UCIE V2 B5 paired comparison — executable metric contract (2026-11-29)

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
