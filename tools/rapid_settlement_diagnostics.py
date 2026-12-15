"""Bounded, redacted settlement diagnostics; never an admission decision."""
import hashlib
import json


_BUCKETS = {
    'vctip.exe': 'compiler_telemetry',
    'node.exe': 'frontend_tool', 'esbuild.exe': 'frontend_tool', 'npm.exe': 'frontend_tool',
    'curl.exe': 'acquisition_tool', 'git.exe': 'acquisition_tool',
    'cl.exe': 'compiler_tool', 'link.exe': 'compiler_tool',
    'msbuild.exe': 'compiler_tool', 'ninja.exe': 'compiler_tool',
    'cmake.exe': 'compiler_tool', 'rc.exe': 'compiler_tool',
    'conhost.exe': 'console_host', 'openconsole.exe': 'console_host',
    'wmiprvse.exe': 'observer_host', 'pwsh.exe': 'observer_host',
    'powershell.exe': 'observer_host',
    'python.exe': 'build_runtime', 'pythonw.exe': 'build_runtime',
    'vcpkg.exe': 'build_runtime', 'cmd.exe': 'build_runtime',
    'pilotodin-desktop.exe': 'product', 'pilotodin-engine.exe': 'product',
    'pilotodin-inference.exe': 'product',
}


def _bucket(identity):
    return _BUCKETS.get(identity[1][1], 'other')


def _counts(identities):
    result = {}
    for identity in identities:
        key = _bucket(identity)
        result[key] = result.get(key, 0) + 1
    return result


class SettlementDiagnostics:
    """Observe existing samples only; emit categories/counts, not identities.

    Buckets describe observed names, not process ownership or permission.
    No extra process query, baseline change, delay or termination is performed.
    """
    def __init__(self, before):
        self._baseline_pids = frozenset(before)
        self._seen = set()
        self._streak = {}
        self._longest = {}
        self._samples = 0

    def observe(self, new):
        self._samples += 1
        self._seen.update(new)
        self._streak = {identity: self._streak.get(identity, 0) + 1 for identity in new}
        for identity, count in self._streak.items():
            key = _bucket(identity)
            self._longest[key] = max(self._longest.get(key, 0), count)

    def summary(self):
        return {
            'scope': 'SAMPLED_NAME_BUCKETS_NOT_OWNERSHIP',
            'completedSamples': self._samples,
            'observedByBucket': _counts(self._seen),
            'lastByBucket': _counts(self._streak),
            'longestConsecutiveSamplesByBucket': dict(self._longest),
            'recycledPidIdentities': sum(pid in self._baseline_pids for pid, _ in self._seen),
        }


def engine_marker(scope, event, payload):
    """Preserve legacy marker and forward the exact actual-engine marker.

    The existing outer binding already admits PILLOW_ENGINE lines and caps
    them at 3000 characters. Never emit a silently truncated JSON receipt.
    """
    body = json.dumps(payload, sort_keys=True)
    print('RAPID_ENGINE_' + event + ' ' + body, flush=True)
    if scope != 'PINNED_PILLOW_NATIVE_BUILD':
        return
    prefix = 'PILLOW_ENGINE_' + event
    line = prefix + ' ' + body
    if len(line) <= 3000:
        print(line, flush=True)
    else:
        raw = body.encode('utf-8')
        print(prefix + '_OVERSIZE ' + json.dumps({
            'payloadBytes': len(raw), 'payloadSha256': hashlib.sha256(raw).hexdigest(),
            'exactPayloadForwarded': False,
        }, sort_keys=True), flush=True)
