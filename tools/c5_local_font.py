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

spec = importlib.util.spec_from_file_location("local_stage_b", Path(__file__).with_name("c5_local_stage_b.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
a = b.a
ROOT, SOURCE, MANIFEST, DECISION, PROFILE = a.ROOT, a.SOURCE, a.MANIFEST, a.DECISION, a.PROFILE
need, run, plain = a.need, a.run, a.plain
EXPECTED_B = {"status":"LOCAL_STAGE_B_PYTHON_PASS_NOT_HOSTED_ACCEPTANCE","source":"107918b873b54c5221fcd952faf93ae3a0b137c2","manifest":"ea4de3f3123bba0f952b76327a3ab8f3d6d8e206","disposition":"a7bf119643b765332410ff7a0474ac051babbf63","profile":"windows-x64-cp311-source-test","verified_wheels":50,"additional_wheels":41,"selectors_passed":19,"mixed_cases_passed":12,"reused_selectors":11,"passed":104,"failed":0,"skipped":0,"pending":["font","frontend","final_regression","Linux","hosted"]}

def worker(root, mode):
    stage = root / "stage-b-font-r2"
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
    from p2_pdf_unicode_context_devqa import (probe_in_memory, selected_review_sources,
        register_scoped_faces, verified_font_coverage, FONT_NAMES)
    from p2_pdf_font_coverage_probe import audit
    from p2_pdf_tounicode_research import local_experiment
    if mode == "unit":
        return run_unit_worker()
    if mode in ("baseline", "corrected"):
        return render_child(mode)
    if mode == "context":
        return probe_in_memory(fonts, entries)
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
    # The reported DNS timeout occurred before any verified font or witness.
    failed = root / "stage-b-font"
    old_fonts = failed / "process-home" / "localappdata" / "PilotODIN" / "DevQA" / "font-candidates"
    for folder in (failed, failed / "source", failed / "process-home",
                   failed / "process-home" / "localappdata", old_fonts.parent.parent,
                   old_fonts.parent, old_fonts):
        need(stat.S_ISDIR(plain(folder).st_mode), "Prior font directory identity")
    need({x.name for x in failed.iterdir()} == {"source", "process-home", "fixture-home"},
         "Prior font stage has unexpected results; preserve and report")
    need(run((git, "rev-parse", "HEAD"), failed / "source", capture=True).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), failed / "source", capture=True).strip(),
         "Prior font source changed")
    for member in old_fonts.iterdir():
        st = plain(member)
        need(member.name == "NotoSans[wdth,wght].ttf" and stat.S_ISREG(st.st_mode)
             and st.st_nlink == 1 and st.st_size == 0, "Prior font transfer contains data; preserve and report")
    # One separate retry, retaining the previous stage and all earlier evidence.
    stage = root / "stage-b-font-r2"
    need(not stage.exists() and not stage.is_symlink(), "Font recovery exists; preserve and report")
    stage.mkdir()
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
    curl = system / "System32" / "curl.exe"
    need(curl.is_file() and "Schannel" in run((curl, "--version"), stage, env, capture=True).decode(),
         "Expected Windows Schannel curl")
    for index, row in enumerate(rows, 1):
        name = row["filename"]
        approved = reviewed["archives"][name]
        need(Path(name).name == name and "/" not in name and chr(92) not in name
             and row["url"].startswith("https://raw.githubusercontent.com/google/fonts/e7db6ca603fd4862010383ff17ffd6cc4ffac1c0/")
             and approved["git_blob_sha1"] == row["git_blob_sha1"]
             and approved["paired_notice"] is True, "FONT_INPUT")
        dest = fonts / name
        need(not dest.exists(), "Font destination exists")
        print("CHECKING FONT", index, "/6", name, flush=True)
        run((curl, "--disable", "--silent", "--show-error", "--fail", "--proto", "=https",
             "--max-redirs", "0", "--noproxy", "*", "--retry", "0", "--connect-timeout", "30",
             "--max-time", "120", "--max-filesize", str(row["bytes"]), "--no-ssl-auto-client-cert",
             "--header", "Accept-Encoding: identity", "--output", dest, "--url", row["url"]),
            stage, env, 130)
        ops.verify_staged_archive(dest, row, approved)
        print("VERIFIED", name, flush=True)
    evidence = {}
    for mode in w.MODES:
        print("C5 FONT CHECK", mode, flush=True)
        home = stage / ("font-home-" + mode)
        home.mkdir()
        child = dict(env, PILOTODIN_HOME=str(home))
        reply = run((python, "-I", "-B", Path(__file__).resolve(), "--worker", root, mode),
                    source, child, 180, True)
        evidence[mode] = w.strict_json(reply)
        b.write_json(stage / (mode + ".json"), evidence[mode])
    result = w.font_result(evidence)
    summary = {"status": "LOCAL_STAGE_B_FONT_PASS_NOT_HOSTED_ACCEPTANCE", "source": SOURCE,
               "manifest": MANIFEST, "disposition": DECISION, "profile": PROFILE,
               "verified_font_inputs": 6, "modes": len(evidence), "passed": len(result["passed"]),
               "unit_cases_passed": evidence["unit"]["executed"], "coverage": w.COVERAGE,
               "pending": ["frontend", "final_regression", "Linux", "hosted"]}
    b.write_json(stage / "summary.json", summary)
    print(json.dumps(summary, indent=2), flush=True)

if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "--worker":
            print(json.dumps(worker(Path(sys.argv[2]), sys.argv[3]), ensure_ascii=True))
        else:
            main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print("LOCAL FONT STAGE STOPPED:", exc, file=sys.stderr)
        raise SystemExit(1)
