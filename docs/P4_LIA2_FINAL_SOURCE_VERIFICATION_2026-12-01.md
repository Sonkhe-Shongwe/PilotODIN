# LIA-2 | Final source verification and finite synthetic execution proposal

1 December 2026. Operation P4-LIA2-STAGE-COMPILE-AND-SOURCE-VERIFY-PROPOSAL-20261201. Live parent aaf4a0134f9808a04d08ff088f5e186cfe374dec. Existing [owner source-only authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-finite-lia-2-source-only-preparation). Candidate 8c4f9b5ed8b62c6869db6f28cc3514c92b3fafef, tree ba40fbf1c7259090ca2867f42b5d46f23a26e5df. Previous [host binding record](./P4_LIA2_HOST_BINDING_2026-12-01.md) retained. No native or artifact acquisition, CI activation, integration, paid resource or acceptance change.

## 1. Recovered exact staging source and local compilation

Transferred the exact candidate staging file through the GitHub connector into isolated local /tmp/lia2. First manual transfer had a missing line break in the host allowlist and did not match the pinned blob; corrected from exact remote lines before granting credit. Final git hash-object returned 7667f4abf7e6c0fea7de5f3f6e98f56f3a8b0220, exactly the pinned candidate. python -m py_compile qa/p4_research/liquid_profile_stage.py exited 0. This completes the previously outstanding staging compile (one new exact-source check). The four earlier locally stored profile/core and host/test files also matched their prior Git blob pins. Direct api.github.com, raw.githubusercontent.com and github.com DNS access from isolated container remained unavailable; neither owner-supplied source archive contains the later exact evaluator files. OriginalScorerTests.test_original_matrix has not run: no synthetic semantic or native credit inferred. Previously executed 19/19 core/host tests remain valid in their scoped synthetic context.

## 2. One finite source-only verification proposal (NOT authorised for activation)

Resolve the remaining full-original-module integration test with one standard GitHub-hosted ubuntu-24.04 job, attempt 1 only, 5-minute job limit. Source checkout only, exact detached candidate 8c4f9b5ed8b62c6869db6f28cc3514c92b3fafef, tree ba40fbf1c7259090ca2867f42b5d46f23a26e5df, actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 with persist-credentials false, fetch-depth 1, submodules false, lfs false; permissions contents:read. Use already available CPython 3.11 or later, Linux x86_64, no setup action, dependency installation, caches, artifact upload/download, model/runtime acquisition, native launch, owner data, external application/network traffic or release work. GitHub source checkout is the sole intended remote access. No native flags or notices changed, no product changes, no retry. If included hosted minutes are unavailable, do not run or incur additional charges; R0 target, billing not independently inspected. Preserve other holds and existing one-use approvals. Before activation bind exact workflow and one-use marker path/hash, expected live HEAD, source/tree and approval in write-ahead state; use non-force expected HEAD and independently reconcile terminal result/disarm. No existing marker or workflow reuse.

Proposed exact job verification script (documentation only; not a workflow or activation):
```bash
set -euo pipefail
test "$GITHUB_RUN_ATTEMPT" = 1
test "$GITHUB_REPOSITORY" = "Sonkhe-Shongwe/PilotODIN"
test "$(git rev-parse HEAD)" = "8c4f9b5ed8b62c6869db6f28cc3514c92b3fafef"
test "$(git rev-parse 'HEAD^{tree}')" = "ba40fbf1c7259090ca2867f42b5d46f23a26e5df"
test -z "$(git status --porcelain)"
export PYTHONDONTWRITEBYTECODE=1
python3 -B - <<'PY'
import hashlib, pathlib, platform, struct, sys
assert sys.implementation.name == 'cpython' and sys.version_info >= (3,11)
assert platform.system() == 'Linux' and platform.machine() == 'x86_64' and struct.calcsize('P') == 8
pins = {
    'qa/p4_research/liquid_harness.py': '821cd3e0ca5655ea90e423a2b4681420b72871b4',
    'qa/p4_research/liquid_cleanup.py': '348ab73b54901ac05d4569ce84779050765c8e4a',
    'tests/test_liquid_harness.py': 'd9749dd8a282bf255cc727ff4d028a400d3b45b1',
    'qa/p4_research/liquid_host.py': 'ba3cb7219744c30ecbadeed934b90a8136407137',
    'qa/p4_research/liquid_driver.py': '4cc72f160866a36f015d54cffbb4d06282bd42ee',
    'qa/p4_research/liquid_stage.py': 'ac78e75a50b265726f30f8a3d56f5b3c9cca5c70',
    'qa/p4_research/dla_stage1_contract.py': '3ddd48e82355975c7344119c4cd3e0692e1b2805',
    'qa/p4_research/dev_ai_01_diagnostics.py': '9d664f29f3e9fb0158c63db42e41cf43a0a64ba0',
    'desktop/verify_live_bundled_inference.py': '3fbad000075d338a91a41829642a658a385b2979',
    'desktop/offline_analytics_cases.py': '4b2e3e7a2733b60506df5f2d252506e9eafd400f',
    'qa/p4_research/dla_v2_contract.py': '696dc59e4a03b300edbbfbd9814dec4e12223409',
    'desktop/verify_inference_assets.py': 'ca74928616b07bd3e603713983b8f6a666536333',
    'tools/c5_archive_preflight.py': '0f5b2d16b2b406f30dc87100594e1b400714e974',
    'tools/build_input_preflight.py': '7d210fdbafe8a5ccbd5c5c643e3d74489b87e88b',
    'qa/p4_research/liquid_profile.py': '91b8c74e65eb7e984d50c3a1a8ff0f9240d29f24',
    'tests/test_liquid_profile.py': 'd3d5b3f1821b1707de3c000eb17b030a26e14817',
    'qa/p4_research/liquid_profile_driver.py': '336f2ba80c5ea5a0ba498f26e390de28a46c3126',
    'qa/p4_research/liquid_profile_stage.py': '7667f4abf7e6c0fea7de5f3f6e98f56f3a8b0220',
    'tests/test_liquid_profile_driver.py': 'c47e8c6d2f7a4fa9dd9bb23eace1085a8b51aa9d',
}
for name, expected in pins.items():
    path = pathlib.Path(name)
    assert path.is_file() and not path.is_symlink(), name
    raw = path.read_bytes()
    actual = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    assert actual == expected, name
    compile(raw, name, 'exec')
print('LIA2_SOURCE_IDENTITY_AND_COMPILE=19/19')
from qa.p4_research import liquid_profile_driver as d
assert d.EXECUTION_BOUND is False and d.APPROVED_NOTICES == {} and d.ALLOW_B_AFTER_INACTIVITY is False
print('LIA2_NATIVE_DISARM=CONFIRMED')
print('CPYTHON_VERSION='+platform.python_version())
PY
PYTHONPATH=desktop:.:tests python3 -B -m unittest -v test_liquid_profile_driver.OriginalScorerTests.test_original_matrix
test -z "$(git status --porcelain)"
echo 'LIA2_ORIGINAL_MODULE_SYNTHETIC=PASS'
```

Pass evidence requires exact checkout/tree, all 19 pins and compile, disarm confirmed, the one actual original-module test returning OK with six fixture responses and expected grade distinction, clean checkout and terminal provider success. Native model scores and real worker behavior remain unverified. If the run fails, record actual failure once; do not rerun blindly. No acceptance credit.

## 3. Disposition

Current authorised local source-only work is complete to the extent supported by the accessible test environment. The source preparation is not fully verified because the original-module integration test remains outstanding. Next decision: separately authorise the above one source-only hosted synthetic check (no native permission), or run the same test locally from exact candidate with verified pins. Native profiling remains held pending the integration result and a separate exact finite native approval. Official P4 14/20, source 15/17, C5 8/8, D0/2. No new acceptance/package credit and no paid resource initiated. Existing strict criteria, historical evidence and unpublished work preserved.
