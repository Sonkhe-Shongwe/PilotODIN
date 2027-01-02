"""Offline-testable bounded diagnostic extraction; no acquisition or subprocesses."""
import re

MAX_INPUT = 8 * 1024 * 1024
MAX_LINES = 64
MAX_CHARS = 320
ERROR = re.compile(r'\b(?:error(?:\s+[A-Z]+\d+)?\s*:|fatal error|CMake Error|FAILED:|failed to|BUILD_FAILED|DOWNLOAD_FAILED|Could not|cannot find|hash mismatch)\b|\b(?:error|fatal error)\s*[A-Z]+\d+\s*:', re.I)
# Explicit standalone vcpkg status lines; never interpret a status as native completion.
STAGE = re.compile(r'^\s*(?:Installing|Building)\s+(?:\d+/\d+\s+)?[a-z0-9][a-z0-9+_.-]*(?:\[[a-z0-9,_.+-]+\])?(?::[a-z0-9_.-]+)?\b|^\s*(?:Elapsed time to handle|Successfully built|PILLOW_OVERLAY_PREPARED|PILOTODIN_OPENJPEG_PATCH_VERIFIED)\b', re.I)
FAILED_PORT = re.compile(r'\berror:\s*building\s+([a-z0-9][a-z0-9+_.-]*(?:\[[a-z0-9,_.+-]+\])?(?::[a-z0-9_.-]+)?)\s+failed\b', re.I)
WRAPPER = re.compile(r'Traceback \(most recent call last\)|CalledProcessError|subprocess\.py|raise RuntimeError\(', re.I)
URL = re.compile(r'(?i)\b(?:https?|ftp|ssh|git)://[^\s<>"\']+')
TOKEN = re.compile(r'(?i)\b(?:gh[pousr]_[a-z0-9_]+|github_pat_[a-z0-9_]+|(?:token|password|secret|authorization|api[_-]?key)\s*[:=]\s*[^\s,;]+|bearer\s+[^\s,;]+)')
PATH = re.compile(r'(?i)(?:[A-Z]:[\\/]|\\\\)[^\s<>"\']+|/(?:home|Users|tmp|mnt|var|run)/[^\s<>"\']+')
ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')

def sanitize(line):
    line = ANSI.sub('', line)
    line = ''.join(c if c.isprintable() else ' ' for c in line)
    line = URL.sub('[URL]', line)
    line = TOKEN.sub('[REDACTED]', line)
    line = PATH.sub('[PATH]', line)
    return line[:MAX_CHARS]

def extract(raw):
    """Return bounded candidates and context, not a claim of root cause."""
    if not isinstance(raw, bytes) or len(raw) > MAX_INPUT:
        raise ValueError('DIAGNOSTIC_INPUT_CAP')
    lines = raw.decode('utf-8', 'replace').splitlines()
    stages = [i for i,l in enumerate(lines) if STAGE.search(l)]
    errors = [i for i,l in enumerate(lines) if not WRAPPER.search(l) and (ERROR.search(l) or re.search(r'\b(?:error:|CMake Error|FAILED:|BUILD_FAILED|DOWNLOAD_FAILED)\b|\berror:',l,re.I))]
    ports = [(i,m.group(1)) for i,l in enumerate(lines) if (m:=FAILED_PORT.search(l))]
    # First candidates plus last explicit error and nearby context; preserve order.
    chosen = set(stages[:4] + stages[-10:] + [i for i,_ in ports[:6]])
    for i in errors[:5] + errors[-2:]:
        chosen.update(range(max(0,i-2), min(len(lines),i+3)))
    chosen.update(range(max(0,len(lines)-5),len(lines)))
    selected = sorted(chosen)
    # cap without dropping earliest error or latest evidence
    if len(selected)>MAX_LINES:
        selected=selected[:MAX_LINES-10]+selected[-10:]
    return {'line_count':len(lines),'candidate_error_count':len(errors),'first_candidate_line':errors[0]+1 if errors else None,'failed_ports':list(dict.fromkeys(p for _,p in ports))[:6], 'lines':[{'line':i+1,'text':sanitize(lines[i])} for i in selected], 'truncated':len(selected)<len(lines),'root_cause':'UNDETERMINED'}
