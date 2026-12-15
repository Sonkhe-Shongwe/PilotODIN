"""Owner-local C5 font equivalence; pinned synthetic inputs only."""
from __future__ import annotations
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import traceback

spec = importlib.util.spec_from_file_location("local_stage_b", Path(__file__).with_name("c5_local_stage_b.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
a = b.a
ROOT, SOURCE, MANIFEST, DECISION, PROFILE = a.ROOT, a.SOURCE, a.MANIFEST, a.DECISION, a.PROFILE
need, run, plain = a.need, a.run, a.plain
EXPECTED_B = {"status":"LOCAL_STAGE_B_PYTHON_PASS_NOT_HOSTED_ACCEPTANCE","source":"107918b873b54c5221fcd952faf93ae3a0b137c2","manifest":"ea4de3f3123bba0f952b76327a3ab8f3d6d8e206","disposition":"a7bf119643b765332410ff7a0474ac051babbf63","profile":"windows-x64-cp311-source-test","verified_wheels":50,"additional_wheels":41,"selectors_passed":19,"mixed_cases_passed":12,"reused_selectors":11,"passed":104,"failed":0,"skipped":0,"pending":["font","frontend","final_regression","Linux","hosted"]}

DIAGNOSTIC = None

def record(label, value):
    if DIAGNOSTIC is not None:
        text = str(value)
        limit = 65536
        if len(text) > limit:
            text = text[:limit // 2] + "\n[diagnostic output truncated]\n" + text[-limit // 2:]
        with DIAGNOSTIC.open("a", encoding="utf-8") as stream:
            stream.write("\n" + label + "\n" + text + "\n")

def probe_c5_context(root: Path, entries: list[dict]) -> dict:
    """C5 candidate-only equivalent of the historical in-memory context probe."""
    from io import BytesIO
    from p2_pdf_unicode_context_devqa import (
        PDFUnicodePlanError, selected_review_sources, register_scoped_faces,
        verified_font_coverage, plan_font_runs, paragraph_markup, FONT_NAMES,
        TEXT, CHART_LABEL, make_chart_drawing, inspect_synthetic_pdf_bytes,
    )
    from reportlab import Version as reportlab_version
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    if reportlab_version != "5.1.2":
        raise PDFUnicodePlanError("C5 pinned ReportLab 5.1.2 required")
    sources = selected_review_sources(root, entries)
    faces = register_scoped_faces(sources)
    coverage = verified_font_coverage(faces)
    runs = plan_font_runs(TEXT, coverage)
    markup = paragraph_markup(runs, FONT_NAMES)
    style = ParagraphStyle("ODIN_P2_U2F_IN_MEMORY", fontName=FONT_NAMES["regular"],
                           fontSize=12, leading=18, wordWrap="CJK")
    paragraph = Paragraph(markup, style)
    drawing = make_chart_drawing(CHART_LABEL, coverage, pdfmetrics.stringWidth)
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, pageCompression=1,
                            leftMargin=43, rightMargin=43,
                            topMargin=40, bottomMargin=46)
    doc.build([paragraph, Spacer(1, 20), drawing])
    result = inspect_synthetic_pdf_bytes(output.getvalue())
    return {"state": "SCOPED_FONT_CONTEXT_IN_MEMORY_PASS", "stage": "completed",
            "reportlab_version": reportlab_version, "verified_source_files": 6,
            "font_roles_registered": 3, **result,
            "product_unicode_pdf": "NOT_TESTED", "release_font_approval": "NOT_GRANTED",
            "installer": "NOT_TESTED", "visual_acceptance": "NOT_TESTED"}


def worker(root, mode):
    stage = root / "stage-b-font-r4"
    source = stage / "source"
    local = stage / "process-home" / "localappdata"
    fonts = local / "PilotODIN" / "DevQA" / "font-candidates"
    need(os.name == "nt" and not os.environ.get("GITHUB_ACTIONS"), "Local Windows only")
    need(Path(sys.prefix).resolve() == (root / "venv").resolve() and root.resolve() == root,
         "Worker interpreter scope")
    need(Path(os.environ["LOCALAPPDATA"]) == local and
         Path(os.environ["PILOTODIN_HOME"]) == stage / ("font-home-" + mode), "Worker home scope")
    for path in (root, stage, source, local, fonts, Path(os.environ["PILOTODIN_HOME"])):
        need(stat.S_ISDIR(plain(path).st_mode), "Worker directory identity")
    sys.path.insert(0, str(source))
    from qa.c5_managed_dev import validation_witnesses as w
    need(mode in w.MODES, "FONT_MODE")
    raw = (source / "tools/p2_pdf_font_candidates.json").read_bytes().replace(b"\r\n", b"\n")
    need(w.blob(raw) == w.FONT_PIN, "FONT_MANIFEST_PIN")
    sys.path.insert(0, str(source / "tools"))
    from qa_foundation import safe_root
    from p2_pdf_font_build_preflight import audited_sources
    entries = audited_sources(safe_root(fonts, source), w.strict_json(raw))
    from tools.pdf_test_inspection import require_pdfium
    require_pdfium()
    from p2_pdf_cmap_scoped_devqa import render_child, run_unit_worker
    from p2_pdf_unicode_context_devqa import (selected_review_sources,
        register_scoped_faces, verified_font_coverage, FONT_NAMES)
    from p2_pdf_font_coverage_probe import audit
    from p2_pdf_tounicode_research import local_experiment
    if mode == "unit":
        return run_unit_worker()
    if mode in ("baseline", "corrected"):
        return render_child(mode)
    if mode == "context":
        historical = (source / "tools/p2_pdf_unicode_context_devqa.py").read_bytes().replace(b"\r\n", b"\n")
        need(w.blob(historical) == "50c1196bb9c258f3bbee94ef040c79f3497812f5", "CONTEXT_SOURCE_PIN")
        return probe_c5_context(fonts, entries)
    if mode == "coverage":
        paths = selected_review_sources(fonts, entries)
        return audit({"regular": paths["regular"], "cjk": paths["cjk"], "emoji": paths["symbol"]})
    if mode == "research":
        return local_experiment(fonts, w.strict_json(raw))
    from p2_actual_unicode_report_devqa import proof_bytes, synthetic_revision
    from backend.pdf_unicode_seam import UnicodePDFContext
    faces = register_scoped_faces(selected_review_sources(fonts, entries))
    _, evidence = proof_bytes(synthetic_revision(), UnicodePDFContext(FONT_NAMES, faces, verified_font_coverage(faces)))
    return evidence

def main():
    need(os.name == "nt" and not os.environ.get("GITHUB_ACTIONS"), "Local Windows only")
    root = Path(os.environ["LOCALAPPDATA"]) / "PilotODIN-C5"
    need(len(sys.argv) == 2 and Path(sys.argv[1]) == root and root.resolve() == root
         and stat.S_ISDIR(plain(root).st_mode), "C5 local profile mismatch")
    global DIAGNOSTIC
    stage = root / "stage-b-font-r4"
    need(not stage.exists() and not stage.is_symlink(), "Font diagnostic stage exists; preserve and report")
    stage.mkdir()
    DIAGNOSTIC = stage / "diagnostic.txt"
    with DIAGNOSTIC.open("x", encoding="utf-8") as stream:
        stream.write("PilotODIN C5 local font diagnostic; synthetic development only\n")
    record("Pinned source, manifest, disposition, profile", (SOURCE, MANIFEST, DECISION, PROFILE))
    print("Diagnostic file:", DIAGNOSTIC, flush=True)
    python = root / "venv" / "Scripts" / "python.exe"
    prior = root / "stage-b-python-r2"
    for folder in (root / "venv", python.parent, prior, prior / "source"):
        need(stat.S_ISDIR(plain(folder).st_mode), "Prior C5 directory")
    plain(python)
    git = shutil.which("git")
    need(git is not None, "Git unavailable")
    need(run((git, "branch", "--show-current"), ROOT, capture=True).decode().strip()
         == "feature/live-dev-workspace-20261023", "Wrong Live Dev branch")
    need(run((git, "rev-parse", "HEAD"), prior / "source", capture=True).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), prior / "source", capture=True).strip(), "Prior source changed")
    failed = root / "stage-b-font-r3"
    old_fonts = failed / "process-home" / "localappdata" / "PilotODIN" / "DevQA" / "font-candidates"
    for folder in (failed, failed / "source", failed / "process-home",
                   failed / "process-home" / "localappdata", old_fonts.parent.parent,
                   old_fonts.parent, old_fonts):
        need(stat.S_ISDIR(plain(folder).st_mode), "Prior font directory identity")
    need(run((git, "rev-parse", "HEAD"), failed / "source", capture=True).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), failed / "source", capture=True).strip(),
         "Prior font source changed")
    need(not any((failed / (mode + ".json")).exists() for mode in ("context", "coverage", "research", "summary"))
         and (failed / "font-home-context").is_dir()
         and not (failed / "font-home-coverage").exists()
         and not (failed / "font-home-research").exists(), "Prior font execution scope mismatch")
    diagnostic = failed / "diagnostic.txt"
    st = plain(diagnostic)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 < st.st_size <= 1024**2,
         "Prior diagnostic identity")
    previous = diagnostic.read_text(encoding="utf-8")
    need("PDFUnicodePlanError: Owner-verified ReportLab version changed" in previous
         and "FONT_WORKER_FAILED: context exit 1" in previous, "Prior context refusal differs")
    record("Recovery scope", "Prior diagnostic confirms historical 4.5.1 guard; retain historical helper, run explicit 5.1.2 candidate context probe; preserve four completed receipts and six font inputs.")
    source = stage / "source"
    run((git, "worktree", "add", "--detach", source, SOURCE), ROOT, seconds=180)
    need(run((git, "rev-parse", "HEAD"), source, capture=True).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), source, capture=True).strip(), "Source mismatch")
    raw = run((git, "show", SOURCE + ":qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json"),
              source, capture=True)
    dr = run((git, "show", a.DECISION_SOURCE + ":qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json"),
             source, capture=True)
    need(a.digest(raw) == MANIFEST and a.digest(dr) == DECISION, "Review identity mismatch")
    plan, decision = json.loads(raw), json.loads(dr)
    profile, = [r for r in plan["profiles"] if r["id"] == PROFILE]
    reviewed = decision["profiles"][PROFILE]
    sys.path.insert(0, str(source))
    from qa.c5_managed_dev import profile_operations as ops, python_stage as p, validation_witnesses as w
    need(b.read_json(prior / "summary.json", w) == EXPECTED_B, "Stage B summary mismatch")
    outcomes = b.read_json(prior / "outcomes.json", w)
    stage_plan = plan["stage_b"]
    selectors = stage_plan["regular_modules"] + stage_plan["contract_modules"] + stage_plan["selected_nodes"]
    need(set(outcomes) == set(selectors) | {"mixed:contract", "mixed:mixed"}, "Stage B selector set")
    for selector, result in outcomes.items():
        nodes = result["collected"]
        need(result["state"] == "PASS" and nodes == result["passed"] and nodes
             and len(nodes) == len(set(nodes)), "Prior test receipt")
        if selector in selectors:
            need(all(n == selector or n.startswith(selector + "::") or
                     ("::" in selector and n.startswith(selector + "[")) for n in nodes), "Prior node scope")
        else:
            need(len(nodes) == (3 if selector == "mixed:contract" else 9), "Prior mixed count")
    need(sum(len(r["passed"]) for r in outcomes.values()) == 104, "Prior test total")
    system = Path(os.environ["SystemRoot"])
    env = b.clean_environment(stage, python, system)
    version = run((python, "-I", "-B", "-c",
        "import sys,platform; print(sys.version_info[:3],platform.machine(),sys.prefix)"),
        stage, env, capture=True).decode().strip()
    need(version == "(3, 11, 9) AMD64 " + str(root / "venv"), "C5 venv identity")
    pip = profile["pip"]
    pip_meta = reviewed["archives"][pip["filename"]]["wheel_expectation"]["metadata_sha256"]
    b.inventory(python, profile["wheels"], stage, env, pip_meta, p)
    need(b.native_check(python, profile, source, stage, env) == b.EXPECTED_A["native_sha256"], "Native identity")
    need(run((python, "-I", "-B", "-c", b.REPORTLAB_PROBE, source, root,
              "d60e6262cb1e3d19cbea70e250ade9c5ee1bc0ab"), stage, env, 30, True
             ).decode("ascii").strip() == "REPORTLAB_512_STATIC_CONTEXT_OK", "ReportLab context")
    print("Prior Stage B 104/104 summary, full graph and native identity verified", flush=True)
    rows = profile["fonts"]
    need(reviewed["font_equivalence"] == "REVIEWED_PINNED_SIX_FILES"
         and reviewed["font_coverage_expected"] == w.COVERAGE, "FONT_AUTHORITY")
    need(len(rows) == len({r["filename"] for r in rows}) == 6
         and {(r["kind"], r["role"]) for r in rows} == {(k, role) for k in ("font", "font_notice") for role in ("regular", "cjk", "symbol")}
         and sum(r["bytes"] for r in rows) == 21067691, "FONT_SET")
    ops.require_stage_use(reviewed, rows)
    fonts = Path(env["LOCALAPPDATA"]) / "PilotODIN" / "DevQA" / "font-candidates"
    fonts.mkdir(parents=True)
    need({x.name for x in old_fonts.iterdir()} == {r["filename"] for r in rows},
         "Prior font inventory mismatch")
    for row in rows:
        name = row["filename"]
        approved = reviewed["archives"][name]
        need(Path(name).name == name and "/" not in name and chr(92) not in name
             and approved["git_blob_sha1"] == row["git_blob_sha1"]
             and approved["paired_notice"] is True, "FONT_INPUT")
        old = old_fonts / name
        plain(old)
        ops.verify_staged_archive(old, row, approved)
        raw = w.checked_bytes(old, row["bytes"], approved["measured_sha256"], row["git_blob_sha1"])
        dest = fonts / name
        with dest.open("xb") as stream:
            stream.write(raw)
        ops.verify_staged_archive(dest, row, approved)
        record("Verified cached font", name)
        print("REUSED VERIFIED", name, flush=True)
    evidence = {}
    for mode in w.MODES[:4]:
        evidence[mode] = b.read_json(failed / (mode + ".json"), w)
        b.write_json(stage / (mode + ".json"), evidence[mode])
        record("Prior worker " + mode, json.dumps(evidence[mode], ensure_ascii=True))
    record("Interpreter and ReportLab probe",
           "CPython 3.11.9 AMD64; exact installed graph; REPORTLAB_512_STATIC_CONTEXT_OK")
    for mode in w.MODES[4:]:
        print("C5 FONT CHECK", mode, flush=True)
        home = stage / ("font-home-" + mode)
        home.mkdir()
        child = dict(env, PILOTODIN_HOME=str(home))
        record("Worker starting", mode)
        try:
            reply = subprocess.run([str(x) for x in (python, "-I", "-B", Path(__file__).resolve(), "--worker", root, mode)],
                                   cwd=source, env=child, timeout=180, capture_output=True, check=False)
        except subprocess.TimeoutExpired as exc:
            record("Worker timeout stdout", (exc.stdout or b"").decode("utf-8", "replace"))
            record("Worker timeout stderr", (exc.stderr or b"").decode("utf-8", "replace"))
            raise
        record("Worker " + mode + " exit code", reply.returncode)
        record("Worker stdout", reply.stdout.decode("utf-8", "replace"))
        record("Worker stderr", reply.stderr.decode("utf-8", "replace"))
        if reply.returncode:
            if reply.stderr:
                print(reply.stderr.decode("utf-8", "replace")[-8000:], file=sys.stderr)
            raise RuntimeError("FONT_WORKER_FAILED: " + mode + " exit " + str(reply.returncode))
        evidence[mode] = w.strict_json(reply.stdout)
        if mode == "context":
            need(evidence[mode]["reportlab_version"] == "5.1.2", "CONTEXT_CANDIDATE_VERSION")
        b.write_json(stage / (mode + ".json"), evidence[mode])
    result = w.font_result(evidence)
    record("Context probe scope", "C5 candidate-specific 5.1.2 adapter; historical 4.5.1 helper unchanged")
    summary = {"status": "LOCAL_STAGE_B_FONT_PASS_NOT_HOSTED_ACCEPTANCE", "source": SOURCE,
               "manifest": MANIFEST, "disposition": DECISION, "profile": PROFILE,
               "verified_font_inputs": 6, "modes": len(evidence), "passed": len(result["passed"]),
               "unit_cases_passed": evidence["unit"]["executed"], "coverage": w.COVERAGE,
               "pending": ["frontend", "final_regression", "Linux", "hosted"]}
    b.write_json(stage / "summary.json", summary)
    record("Final summary", json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2), flush=True)

if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "--worker":
            print(json.dumps(worker(Path(sys.argv[2]), sys.argv[3]), ensure_ascii=True))
        else:
            main()
    except Exception as exc:
        trace = traceback.format_exc()
        record("Exception traceback", trace)
        if isinstance(exc, subprocess.CalledProcessError):
            for name, value in (("stdout", exc.stdout), ("stderr", exc.stderr)):
                if value is not None:
                    record("Subprocess " + name, value.decode("utf-8", "replace") if isinstance(value, bytes) else value)
        # Worker traceback is captured by the parent diagnostic, not lost.
        print(trace, file=sys.stderr)
        if DIAGNOSTIC is not None:
            print("UPLOAD DIAGNOSTIC:", DIAGNOSTIC, flush=True)
        raise SystemExit(1)
