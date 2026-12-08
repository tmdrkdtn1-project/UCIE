# UCIE B4 — exact-PR scoped transport revision impact

Date: 2026-12-08 KST. Review-only additive change.
Parent: 2fe3bb2f4185713b2ebd954aa13455046c85c1b2; main: a6c58b8e6032cdb0ea13cd7a89d3afde6c3bf152.

## Implemented connection

Reuse the existing W04 handoff validator, source registry, exact scope-bound transport hypothesis and B3 affected dependency closure. The previously adopted receipt decoder and editorial input are not changed. Historical revision functions are an exact unchanged byte prefix. The new opt-in path covers one scoped hypothesis and three dependent review assets (editorial, machine contract, trial recipe), not all UCIE assets. Trial recipe digest is not an executed trial receipt.

Two distinct PR anchors: Python 133712 at c89a66feb12110e68e63a6293e3ed9c9fd180412 and PowerShell 17857 at 2424ad83aa4d44fe9e8f507485744e00c66cde58. Source ID alone is insufficient: the historical version recipe uses different PRs in these same repositories. The new graph does not replace their repo-wide historical pin map. The existing W04 search selects two exact parent cohorts, verifies returned source ID and canonical PR URL, preserves metadata observations and separates unknown, unchanged-pin observations and candidate changed hints. Competing hints or a cohort beyond the existing 20-item bound HOLD all four dependent assets, with no guessed test proposal. One distinct changed hint on a complete cohort proposes only the scoped dependent tests. No source change is authenticated; no re-test is scheduled or executed by the review path, and no previous receipt is rebound.

## Actual focused trial evidence

CPython 3.13.5, PYTHONPATH=src python -B -m unittest discover -s tests -p test_ucie_b4_scoped_transport_impact_v01.py -v: 13/13 PASS, 0.050s. Log SHA256 7ccb1dbdd5768003c618d07327e5f8dc4d7df29f5ddd11e0b83d92bffba15107. Exact tested appended suffix SHA256 f43a420a1fa947fed469245ad2e48a936317d5e494bc56abbc8180058729cad2 / Git blob 94d3f8e431da29f1b57abf3858cd01254129a4c4; new test SHA256 f671dce93e41e1ffd6e82f0ba37a3653a01b97965f1aaf89246aaf1168d02b84 / blob 4ad9602e1e50e1de3ff21a15bcae01f4f6186974. Actual prior scoped hypothesis modules, library entry, W01/W02 relevant prefixes, exact existing closure (3442 chars FNV ffd3490b), W04 search prefix (8806 chars FNV 0ebaee42), checked handoff function (3965 chars FNV 56efc5ea), and source registry constants used. Local priority, unrelated module bodies, policy exception and actual DB reader substituted; one opt-in reader test uses a mocked return. No real operating database access. This is focused fragment-based first-party integration, not full-repository native acceptance. Initial transcription of W04 fragment had grouping variable name mismatch; corrected to matching source fingerprint before tests. Initial Git transfer rejected one-byte suffix length difference before any branch mutation; corrected and verified exact tested suffix blob.

Graph content digest 17c1d31209a3439b49224dd91531df8e8d29b1a996ea5ed8c089310c7dd29406. Executed synthetic cohort observations:
- Exact candidate change: 4 affected review assets, 5 deduplicated proposed test files, receipt 6a4530257b35badd841098c5df60d486a7b8c7967b3655ad4f97caa06a1fc198.
- Unrelated historical recipe PRs: 0 affected, 0 proposed, receipt ad063c0b7bc55b245920af46df1235bacce63549c9d2f519f8368cab68255c23.
- Competing exact hints: 4 HOLD assets, 0 proposed, receipt 62fb4c44f6c5e1a17d9139bb69c2be29fb7250c806c0b3cdc8ecc3c57f2e571e.
- Same hint: 0 proposed; no freshness proof, receipt c071aba39a5c4e1fd2e8448d39913da447a2416f47714643096150f8775da2a2.

No new production source, DB, service, scheduler, collector, model, rights, customer delivery or UI change. No explicit CI dispatch. Full module/native exact-head verification pending; previous scoped review tests and new impact tests should be tested together in one isolated checkout, not duplicate old owner-native adoption tests.
