# UCIE B4 default review shelf — selective integration candidate

Parent 1c7ced123e66c4828a9faaebee6ca94a51c24e3e (44/44 native isolated
Windows Python 3.15.0 / PowerShell 5.1 receipt in issue #199 comment 7507887368).
That receipt does not certify this newly modified catalog.

## Scope

Existing owner Local V04 source SHA256
1f496d5401e61b239e92fcfbea33b8f68af4e81baef8f40654b43d92fdf6d48f
already calls search_federated and renders all bounded editorial candidate
links by exact ID. No owner V04 code or route changes proposed.
Owner catalog readback SHA256 60043557f37be4c69d38ae5cf167258e34f527a4c83a8a01d1cee090f3aa0ae0
matched parent GitHub catalog text exactly. Owner editorial compiler readback
SHA256 024786e29072fc31375d7e306b244a438e1762005d52b90a3680c453e74503e5
differed by one newline; preserve owner original. Four other operating
candidate-path reads failed, not proof of absence or exact preimage.

Proposed change: default catalog compiles two existing authored records;
explicit supplied records keep prior replacement behavior. Preserve original
no-ID review selection by exact legacy topic and fail closed on ambiguity;
never select first SHA-sorted draft implicitly. Search aliases target the
new topic only. No new database, source registry, collector, routes, promotion,
automatic approval, live source writes or release. Source status remains
unverified; visible in review shelf, not approved guide or runnable asset.

## Evidence

Actual local isolated CPython 3.13.5 routing-fragment test run 10/10 PASS.
Executed `PYTHONPATH=src python -B -m unittest discover -s tests -p test_ucie_catalog_receipt_routing_v01.py -v`.
Synthetic compiler/authoring outputs, exact new routing function fragment;
no full repository imports, actual compiler or native HTTP/Windows execution
in this run. Fragment SHA256 b54f3aa0d6e2294aeea3334db5272aed9c99fa4004c25d83a383356de3b2cf77;
test blob 52d7fccf13e4e921c7801cf795f9eab37d44535d,
test source SHA256 0c24b9dd1583e86d980dd546c6b22fab77880ce2c6d4de28fba5467c77b789ed,
log SHA256 b67891bf750f46035ffbf6b2330e77b0b98fab7c644772b0f43455e53eea2e73.
New full catalog/HTTP tests added, not executed. Check affected existing
catalog tests and the new full integration tests on exact final source before
any operating adoption. Prior 44-test receipt remains evidence for unchanged
parent files; do not claim new-head acceptance or repeat unrelated checks.
