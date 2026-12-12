"""Pure contract for the bounded, synthetic M1 Live Dev demonstration."""
import re
from pathlib import Path

RAW = b"Region,Sales,Cost,Outcome\nGauteng,100,10,Yes\nGauteng,200,20,No\nMpumalanga,300,30,Yes\nMpumalanga,400,40,Yes\nLimpopo,10000,1000,\nLimpopo,,60,No\n"
ORIGIN = "http://127.0.0.1:5173"
IDENT = r"[a-f0-9]{32}"
PROJECT = rf"/api/projects/{IDENT}"
INVESTIGATION = rf"/api/investigations/{IDENT}"
REPORT = rf"/api/reports/{IDENT}"
READS = frozenset(("/api/health", "/api/projects", "/api/projects/manage", "/api/ai/settings",
                   "/api/projects/deletion-capability", "/api/resource/status"))
READ_PATTERNS = (PROJECT + r"(?:/(?:live-profile|explore/overview|explore/recommended|investigations|quality|quality/history|reports|report-evidence))?",
                 PROJECT + rf"/report-evidence/{IDENT}/preview", INVESTIGATION + r"(?:/autonomy)?",
                 REPORT + r"(?:/export/(?:html|pdf))?")
POSTS = {"import": r"/api/projects", "investigation": PROJECT + r"/investigations",
         "start": INVESTIGATION + r"/autonomy/start", "report": PROJECT + r"/reports"}
ORDER = tuple(POSTS)
SUCCESS = (201, 201, 202, 201)


def stage_name(run_id):
    if not isinstance(run_id, str) or re.fullmatch(IDENT, run_id) is None:
        raise ValueError("M1_RUN_ID")
    return "PilotODIN-M1-" + run_id


def layout(base, run_id):
    base = Path(base)
    if not base.is_absolute() or ".." in base.parts:
        raise ValueError("M1_STAGE_BASE")
    stage = base / stage_name(run_id)
    return {key: stage / name for key, name in (("home", "workspace"), ("profile", "browser-profile"),
            ("exports", "exports"), ("scratch", "scratch"), ("cache", "vite-cache"),
            ("env", "frontend-env"), ("fixture", "synthetic-retail.csv"), ("attempt", "attempt.txt"),
            ("settlement", "backend-settlement.txt"))} | {"stage": stage}


class JourneyGuard:
    """One ordered attempt per intended write; no model calls or other writes."""
    def __init__(self):
        self.writes = []
        self.successful = []
        self.denied = 0

    def decide(self, method, path, query=b""):
        if method == "GET" and path == "/api/ai/local/status" and not query:
            return "model-excluded"
        if method == "GET" and (not query or (re.fullmatch(REPORT + r"(?:/export/(?:html|pdf))?", path)
                                                and query == b"revision=1")):
            if path in READS or any(re.fullmatch(pattern, path) for pattern in READ_PATTERNS):
                return "allow"
        if (method == "POST" and not query and len(self.writes) < len(ORDER)
                and self.writes == self.successful and not self.denied):
            kind = ORDER[len(self.writes)]
            if re.fullmatch(POSTS[kind], path):
                self.writes.append(kind)
                return "allow"
        self.denied += 1
        return "deny"

    def confirm_write(self, status):
        index = len(self.successful)
        if (index >= len(ORDER) or self.writes != list(ORDER[:index + 1])
                or status != SUCCESS[index]):
            self.denied += 1
            return False
        self.successful.append(ORDER[index])
        return True

    def complete(self):
        return self.writes == self.successful == list(ORDER) and self.denied == 0


def report_receipt(report_id, report_reads, exports):
    if (not isinstance(report_id, str) or re.fullmatch(IDENT, report_id) is None
            or report_reads != {report_id} or set(exports) != {(report_id, "html"), (report_id, "pdf")}):
        raise ValueError("M1_REPORT_IDENTITY")
    result = {}
    for fmt in ("html", "pdf"):
        value = exports[report_id, fmt]
        if (set(value) != {"bytes", "sha256"} or type(value["bytes"]) is not int
                or not 0 < value["bytes"] <= 2 * 1024**2
                or not isinstance(value["sha256"], str) or re.fullmatch(r"[a-f0-9]{64}", value["sha256"]) is None):
            raise ValueError("M1_REPORT_EXPORT_RECEIPT")
        result[fmt] = {**value, "filename": f"pilotodin_report_{report_id[:12]}_rev1.{fmt}"}
    return result
