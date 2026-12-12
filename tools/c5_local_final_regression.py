"""Owner-invoked Windows final regression; no hosted guard override."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import traceback


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


front = load("local_frontend", "c5_local_frontend.py")
inputs = load("final_inputs", "c5_final_inputs.py")
post = load("postbuild", "c5_frontend_postbuild.py")
a, b = front.a, front.b
need, plain = a.need, a.plain
TREE_SHA = "cb90a97919d3bfc7950d540413e990b80a715dde8d2a45c595a09e48bafd0b73"
STAGE = None


def ordinary_dir(path):
    need(stat.S_ISDIR(plain(path).st_mode), "DIRECTORY_IDENTITY: " + str(path))


def json_file(path, cap=2*1024**2):
    st = plain(path)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 < st.st_size <= cap,
         "RECEIPT_IDENTITY: " + path.name)
    return json.loads(path.read_bytes(), object_pairs_hook=post.unique_pairs)


def write(path, doc):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(doc, stream, indent=2)


def verify_tools(root):
    stage = root / "final-tools"
    ordinary_dir(stage)
    inputs.reconcile_inputs(root / "final-toolchain-inputs")
    inputs.reconcile_components(root / "final-toolchain-components")
    tree_path = stage / "tree.json"
    tree = json_file(tree_path)
    need(front.sha_file(tree_path) == TREE_SHA and len(tree) == 780, "EXTRACTED_TREE_IDENTITY")
    rust = stage / "rust/bin/rustc.exe"
    pwsh = stage / "pwsh/pwsh.exe"
    tools = {}
    for name, path in (("rustc", rust), ("pwsh", pwsh)):
        row = tree[path.relative_to(stage).as_posix()]
        need(row["sha256"] == inputs.TOOL_HASHES[name], "REVIEWED_EXECUTABLE_HASH")
        tools[name] = {"path": str(path), **row, "matches_reviewed_hosted_binary": True}
    expected = {"status": "LOCAL_TOOLCHAIN_EXTRACTED_NOT_EXECUTED",
                "archives": {"rustc": {"members":82,"bytes":461920496},
                             "rust-std": {"members":64,"bytes":124111058},
                             "pwsh": {"members":661,"bytes":256675473}},
                "files":780,"tools":tools,"rust_target":inputs.TARGET,"tree_sha256":TREE_SHA}
    need(json_file(stage / "summary.json") == expected, "TOOL_EXTRACTION_SUMMARY")
    seen = set()
    for directory, folders, files in os.walk(stage, followlinks=False):
        base = Path(directory)
        for name in folders:
            ordinary_dir(base / name)
        for name in files:
            path = base / name
            key = path.relative_to(stage).as_posix()
            if key in ("tree.json", "summary.json"):
                continue
            need(key in tree, "UNEXPECTED_TOOL_FILE: " + key)
            row = tree[key]
            inputs.check_file(path, row["bytes"], row["sha256"])
            seen.add(key)
    need(seen == set(tree), "MISSING_TOOL_FILES")
    return rust, pwsh


def live_status_ok(raw):
    allowed = {b'?? PilotODIN-dev-backup-20261129-124943/', b'?? frontend/src-tauri/gen/'}
    return set(raw.splitlines()) <= allowed


def main():
    global STAGE
    need(os.name == "nt" and not os.environ.get("GITHUB_ACTIONS"), "LOCAL_WINDOWS_ONLY")
    root = Path(os.environ["LOCALAPPDATA"]) / "PilotODIN-C5"
    need(len(sys.argv) == 2 and Path(sys.argv[1]) == root and root.resolve() == root, "LOCAL_ROOT")
    for folder in (root, *root.parents):
        ordinary_dir(folder)
    prior = root / "final-regression"
    ordinary_dir(prior)
    need({p.name for p in prior.iterdir()} == {"diagnostic.txt"}, "PRIOR_REGRESSION_OUTPUT_SET")
    prior_log = prior / "diagnostic.txt"
    st = plain(prior_log)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 < st.st_size <= 1048576, "PRIOR_DIAGNOSTIC_IDENTITY")
    need(hashlib.sha256(prior_log.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
         == "da6f384dbeab6c922b4eeecf5f9ef7bd893f5480ac1e8e13f069d153efb7cc70", "PRIOR_DIAGNOSTIC_HASH")
    stage = root / "final-regression-r2"
    need(not stage.exists() and not stage.is_symlink(), "FINAL_STAGE_EXISTS; PRESERVE")
    stage.mkdir()
    STAGE = stage
    front.DIAG = stage / "diagnostic.txt"
    front.DIAG.write_text("PilotODIN C5 local Windows final regression; not hosted acceptance\n", encoding="utf-8")
    print("Diagnostic file:", front.DIAG, flush=True)
    run = front.run
    git = shutil.which("git")
    need(git is not None, "GIT_UNAVAILABLE")
    need(run((git, "branch", "--show-current"), a.ROOT).decode().strip()
         == "feature/live-dev-workspace-20261023", "WRONG_BRANCH")
    status = run((git, "status", "--porcelain=v1", "--untracked-files=normal"), a.ROOT)
    need(live_status_ok(status), "LIVE_CHECKOUT_UNREVIEWED_CHANGES")
    front.record("Live checkout status", "Only the two previously observed untracked paths may remain; their contents are not used.")
    print("Live checkout verified; existing untracked directories preserved", flush=True)
    rust, pwsh = verify_tools(root)
    print("780 extracted files and reviewed executable identities verified", flush=True)
    node, _ = front.verify_toolchain(root)
    python = root / "venv/Scripts/python.exe"
    ordinary_dir(python.parent.parent)
    ordinary_dir(python.parent)
    need(stat.S_ISREG(plain(python).st_mode), "PYTHON_IDENTITY")
    old = root / "stage-b-frontend-r3/source"
    ordinary_dir(old)
    need(run((git, "rev-parse", "HEAD"), old).decode().strip() == a.SOURCE
         and not run((git, "status", "--porcelain"), old).strip(), "PRIOR_FRONTEND_SOURCE")
    source = stage / "source"
    run((git, "-c", "core.autocrlf=false", "worktree", "add", "--detach", source, a.SOURCE), a.ROOT, seconds=180)
    need(run((git, "rev-parse", "HEAD"), source).decode().strip() == a.SOURCE
         and not run((git, "status", "--porcelain"), source).strip(), "EXACT_SOURCE")
    raw = run((git, "show", a.SOURCE + ":qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json"), source)
    dr = run((git, "show", a.DECISION_SOURCE + ":qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json"), source)
    need(a.digest(raw) == a.MANIFEST and a.digest(dr) == a.DECISION, "REVIEW_IDENTITY")
    sys.path.insert(0, str(source))
    from qa.c5_managed_dev import validation_witnesses as w, profile_operations as ops
    from qa.c5_managed_dev import python_stage as p, validation_coordinator as c
    from qa.c5_managed_dev import functional_regression as original, final_witnesses as final
    def source_blob(relative, expected):
        path = source / relative
        need(stat.S_ISREG(plain(path).st_mode), "SOURCE_FILE")
        need(a.digest(path.read_bytes().replace(b"\r\n", b"\n")) == expected, "SOURCE_BLOB")
    source_blob("qa/c5_managed_dev/functional_regression.py", "cd4ef4c3d21cf504c526310669900935e63442e8")
    source_blob("qa/c5_managed_dev/final_witnesses.py", "5882a7779701c346ece9c5bea5f523567d7d64eb")
    plan, decision = w.read_plan(raw), json.loads(dr)
    profile, = [row for row in plan["profiles"] if row["id"] == a.PROFILE]
    reviewed = decision["profiles"][a.PROFILE]
    need(reviewed["rustc"]["sha256"] == inputs.TOOL_HASHES["rustc"]
         and reviewed["powershell"]["sha256"] == inputs.TOOL_HASHES["pwsh"], "TOOL_REVIEW_IDENTITY")
    stage_a = root / "stage-a-r3"
    need(b.read_json(stage_a / "summary.json", w) == b.EXPECTED_A, "STAGE_A_SUMMARY")
    selector = plan["stage_a"]["test_file"]
    c.receipt_pair(b.read_json(stage_a / "collection/receipt.json", w),
                   b.read_json(stage_a / "execution/receipt.json", w),
                   selector, [selector+"::"+n for n in plan["stage_a"]["expected_node_ids"]])
    need(b.read_json(root / "stage-b-python-r2/summary.json", w) == front.font.EXPECTED_B, "PYTHON_SUMMARY")
    font_stage = root / "stage-b-font-r4"
    need(b.read_json(font_stage / "summary.json", w) == front.EXPECTED_FONT, "FONT_SUMMARY")
    evidence = {mode:b.read_json(font_stage / (mode+".json"),w) for mode in w.MODES}
    need(evidence["context"]["reportlab_version"] == "5.1.2" and w.font_result(evidence)["state"] == "PASS", "FONT_RECEIPTS")
    completed = root / "stage-b-frontend-r5"
    expected_frontend = {"status":"LOCAL_STAGE_B_FRONTEND_PASS_NOT_HOSTED_ACCEPTANCE","source":a.SOURCE,
        "manifest":a.MANIFEST,"disposition":a.DECISION,"profile":a.PROFILE,"node":"22.23.5","npm":"10.9.9",
        "node_zip_sha256":front.TOOL_HASH,"verified_archives":30,"passed":4,"failed":0,
        "pending":["final_regression","Linux","hosted"]}
    need(b.read_json(completed / "summary.json",w) == expected_frontend, "FRONTEND_SUMMARY")
    expected = list(w.FRONTEND_NODES)
    need(b.read_json(completed / "outcomes.json",w) == {"collected":expected,"passed":expected,"state":"PASS"}, "FRONTEND_OUTCOMES")
    rows = profile["npm_archives"]
    ops.require_stage_use(reviewed, [profile["pip"], *profile["wheels"], *rows])
    # Reverify retained exact archives, not the old test executions.
    extra = old.parent / "archives"
    ordinary_dir(extra)
    need({path.name for path in extra.iterdir()} == {row["filename"] for row in rows}, "NPM_ARCHIVE_SET")
    for row in rows:
        front.verify_local_archive(extra / row["filename"], row, reviewed["archives"][row["filename"]], w, ops)
    wheels = root / "stage-b-python/wheelhouse"
    ordinary_dir(wheels)
    need({path.name for path in wheels.iterdir()} == {row["filename"] for row in profile["wheels"]}, "PYTHON_WHEEL_SET")
    for row in profile["wheels"]:
        b.verify_wheel(wheels / row["filename"], row, reviewed["archives"][row["filename"]], ops, p)
    b.verify_wheel(stage_a / "wheelhouse" / profile["pip"]["filename"], profile["pip"], reviewed["archives"][profile["pip"]["filename"]], ops, p)
    lock = old / "frontend/package-lock.json"
    w.checked_bytes(lock, lock.stat().st_size, git_blob=w.LOCK_PIN)
    graph = post.graph(old / "frontend", {row["id"]:row["version"] for row in rows}, postbuild=True)
    need(graph == b.read_json(completed / "recovery.json",w)["postbuild_graph"], "FRONTEND_GRAPH_DRIFT")
    env = b.clean_environment(stage, python, Path(os.environ["SystemRoot"]))
    env["PATH"] = str(node.parent) + os.pathsep + env["PATH"]
    env.update(PYTHONPYCACHEPREFIX=str(stage / "pycache"), PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD="1",
               NPM_CONFIG_OFFLINE="true", NPM_CONFIG_IGNORE_SCRIPTS="true", NPM_CONFIG_AUDIT="false",
               NPM_CONFIG_FUND="false", POWERSHELL_TELEMETRY_OPTOUT="1", POWERSHELL_UPDATECHECK="Off")
    version = run((python,"-I","-B","-c","import sys,platform; print(sys.version_info[:3],platform.machine(),sys.prefix)"),stage,env).decode().strip()
    need(version == "(3, 11, 9) AMD64 " + str(root/"venv"), "PYTHON_VERSION")
    pip = profile["pip"]
    pip_meta = reviewed["archives"][pip["filename"]]["wheel_expectation"]["metadata_sha256"]
    b.inventory(python,profile["wheels"],stage,env,pip_meta,p)
    need(b.native_check(python,profile,source,stage,env) == b.EXPECTED_A["native_sha256"], "NATIVE_IDENTITY")
    need(run((python,"-I","-B","-c",b.REPORTLAB_PROBE,source,root,
              "d60e6262cb1e3d19cbea70e250ade9c5ee1bc0ab"),stage,env,seconds=30).decode().strip()
         == "REPORTLAB_512_STATIC_CONTEXT_OK", "REPORTLAB_CONTEXT")
    rv = run((rust,"--version","--verbose"),stage,env,seconds=30).decode().splitlines()
    need("release: 1.100.0" in rv and "host: x86_64-pc-windows-msvc" in rv, "RUST_VERSION")
    sysroot = run((rust,"--print","sysroot"),stage,env,seconds=30).decode().strip()
    need(Path(sysroot).resolve() == rust.parent.parent.resolve(), "RUST_SYSROOT")
    psver = run((pwsh,"-NoLogo","-NoProfile","-NonInteractive","-Command","$PSVersionTable.PSVersion.ToString()"),stage,env,seconds=30).decode().strip()
    need(psver == "7.6.10", "POWERSHELL_VERSION")
    need(run((node,"--version"),stage,env,seconds=30).decode().strip() == "v22.23.5", "NODE_VERSION")
    print("Prior receipts, installed graph and tool runtime identities verified", flush=True)
    # Preserve the hosted entrypoint and its guard unchanged. Project only
    # its exact Windows commands into the approved local synthetic scope.
    py = (str(python),"-B")
    pytest = py+("-m","pytest","-q","-p","no:cacheprovider")
    script = "$ErrorActionPreference='Stop'; foreach ($file in @("+",".join("'"+v+"'" for v in original.WINDOWS_ENTRYPOINTS)+")) { $tokens=$null; $errors=$null; [void][System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path $file).Path,[ref]$tokens,[ref]$errors); if($errors.Count){throw 'C5 entrypoint parser failed'} }"
    rusts, output = final.rust_commands(rust,a.PROFILE,source/final.RUST_SOURCE,stage)
    commands = (
        ("windows:dev-compatibility",py+("-c","import sys; from pathlib import Path; from tools import live_dev; live_dev.verify_python_environment(Path(sys.executable),Path(sys.prefix),Path('backend/requirements.txt'))"),source),
        ("windows:npm-installed",(node,"frontend/scripts/verify-npm-lock.mjs","--installed"),old),
        ("windows:parse-entrypoints",(pwsh,"-NoProfile","-NonInteractive","-Command",script),source),
        ("windows:guard-fixtures",pytest+("tests/test_c5_build_input_preflight.py",),source),
        ("windows:bundle-refusals",pytest+("tests/test_build_e_offline_inference.py","-k","bundle_preflight"),source),
        ("windows:local-numerical",py+("qa/p4_research/measure_local_answers.py",),source),
        ("windows:owned-processes",pytest+("tests/test_packaged_engine_smoke.py","tests/test_desktop_runner_process_smoke.py","tests/test_workspace_boundary.py","tests/test_owned_server.py"),source),
        ("rust:object",rusts[0],source),
    )
    need(tuple(key for key,_,_ in commands) == original.WINDOWS, "REGRESSION_COMMAND_SET")
    results = {}
    for index,(key,argv,cwd) in enumerate(commands,1):
        print("C5 FINAL",index,"/8",key,flush=True)
        result = run(argv,cwd,env,seconds=300)
        if key == "rust:object":
            st = plain(output)
            need(stat.S_ISREG(st.st_mode) and st.st_size > 0, "RUST_OBJECT")
        results[key] = hashlib.sha256(result).hexdigest()
        write(stage / ("check-"+str(index)+".json"),{"key":key,"exit":0,"stdout_sha256":results[key]})
        print("PASS",key,flush=True)
    original.verify_result(a.PROFILE,{"state":"PASS","commands":results,"browser":{}})
    summary = {"status":"LOCAL_WINDOWS_FINAL_REGRESSION_PASS_NOT_HOSTED_ACCEPTANCE","source":a.SOURCE,
               "manifest":a.MANIFEST,"disposition":a.DECISION,"profile":a.PROFILE,
               "tool_tree_sha256":TREE_SHA,"passed":len(results),"failed":0,
               "commands":results,"pending":["Linux","hosted"]}
    write(stage/"summary.json",summary)
    front.record("Final summary",json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2),flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        front.record("Failure",traceback.format_exc())
        if STAGE is not None:
            print("UPLOAD DIAGNOSTIC:",STAGE/"diagnostic.txt",flush=True)
        raise SystemExit(1)
