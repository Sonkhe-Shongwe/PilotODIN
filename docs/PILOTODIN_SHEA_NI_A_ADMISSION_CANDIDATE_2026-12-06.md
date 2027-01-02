# SHEA NI-A | Staged-input admission candidate

6 December 2026. Starting development HEAD dda65fd62d5c6a1b562d9c471a0af7a3ac887069. Control branch remains 42b390abaaea580bdbfecb5e4ed41bfaf61dc107. Standing NI-A authority only; no historical grant replay. Previous inventory operation reconciled; no recorded pending runs or operations. No product or control-branch activation.

## Actual evidence

Compared the official Ubuntu 24.04 provider manifests, historical ubuntu24/20261122.23 (blob 695c232c4d7884d69b6d0c48fc56fffbba7d499a) and current commit 869a8c5bac4db14fb1aa56a3a3aa28db5b23e253 (blob d8d8a04be2bed68f5856f7dcf4fe59bdb8a174bb). Kernel, Python 3.11.18, Node 22.23.5, npm 10.9.9, Git 2.56.1, curl and OpenSSL declarations remain unchanged. Chrome changes .36 to .88; SQLite 3.45.1-1ubuntu2.9 to 3.45.1-1ubuntu2.11, tzdata 2026e to 2026f, binutils 2.42-4ubuntu2.10 to .11. Current browser entrypoint hash was already matched to the separately reviewed .88 binary in the managed inventory. Whole runtime/shared-library closure and Chrome credits are not established by these facts; retain normal trusted launch and current-image checks.

Exact catalogue a273be4fe8e9e042c69e9258e472265c6f48dd0d, candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, Python lock 736a27560eccd492d817ccf26c56d3f0836c6ee4, npm lock 5ee5736f9672e117c981b97446376cfb907d27c6. Connector-side independent comparison found 49/49 Python and 30/30 npm lock rows, zero conflicts. Total 80 inputs including pip, 136069606 bytes. Playwright and Playwright Core catalogue records omit the top-level SHA-512 hex field; decode their canonical integrity strings and compare to reviewed SHA-512 rather than fail on an absent redundant field or alter the reviewed catalogue. Both identities match. No bytes acquired.

## Implemented candidate and verification

Detached candidate 91222c008b26113284ccbe3e709756e04e887d50, tree 79588e151ef81867499d80c3b1ee88a48ce737bf, parent dda65fd62d5c6a1b562d9c471a0af7a3ac887069. Exact two QA paths only:
- qa/hosted_engineering/shea_admission.py, blob 3eed1362a6d25dea8cb3675a942a1dbab6912383.
- qa/hosted_engineering/test_shea_admission.py, blob ebc228fd533aa0495280d1ff1d9413532d7fc335.

Four unittest methods passed in disposable assistant Linux container (0.004 s), no dependencies or owner device. Controls cover malformed catalogue pin, canonical npm integrity restoration and mismatches, image/managed identity drift, staged set and archive/native member hash, and propagation of retained-verifier refusal. Local Git blob hashes matched independently read remote tree. Positive real catalogue comparison used connector-side code, not execution of the Python helper against all real archives. Unit staging uses generated data and a callback stub, not real metadata/notice guard execution. No acquisition, offline installation, integrated job, actual paired application/browser, report preview, live export equality, WS101 or settlement verified. Source is not promoted or activated. Existing retained profile_operations.verify_staged_archive, python_stage, validation_witnesses and chrome_credits patterns must be bound at exact reviewed revisions; no replay of the C5 driver or its expired grant. Current product candidate and all owner-local/detached custody preserved.

## Next actionable step

Finish the one bounded hosted coordinator around the preserved candidate: verify exact source/QA inputs, current-image applicable closure and notices; admit exact staged bytes with retained archive guards, preserve Pillow one-redirect and ReportLab pre-import restrictions, install offline with existing pip/npm helpers, then run the Saved Explore report fixture and real paired browser journey per the existing contract. Do not activate until remaining material input and invocation conditions are established. No new inventory-only job. No change to NI 28/100, NI-03 7/10, P4 14/20 official, 15/17 source, installer freeze, phase or release. No paid resources requested; account-wide billing uninspected. Prior development HEAD had zero observed push runs and previous documentation checkpoint did not change workflow definitions.
