"""Bound M1 source-only regression. No package installation or product launch."""
import hashlib
import importlib.metadata as md
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import sys

BRANCH = "feature/live-dev-workspace-20261023"
CANDIDATE = "60595a6deb83e996e71c661febff526ab6c0be36"
TREE = "4db2a1448031b7f4a1c496e461cb4c46153b23b2"
ATTEMPT = "M1-SOURCE-REGRESSION-20261205-E"
LOCK = "backend/locks/windows-x64-cp311-source-test.txt"
LOCK_BLOB = "92303177614bf0fa659c51814298e293c4a9edf9"
SCRIPT = "tools/m1_scoped_source_regression.py"

def require(condition, code):
    if not condition:
        raise ValueError(code)

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def git(*args):
    p = subprocess.run(["git", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
    require(p.returncode == 0, "GIT_" + args[0].upper().replace("-", "_"))
    return p.stdout

def line(*args):
    return git(*args).decode("utf-8").strip()

def canon(name):
    return re.sub(r"[-_.]+", "-", name).lower()

def decode_raw_blobs(entries, output):
    stream = io.BytesIO(output)
    for name, (sha, size) in entries.items():
        header = stream.readline(128)
        expected = f"{sha} blob {size}\n".encode("ascii")
        require(header == expected, "RAW_BLOB_HEADER_MISMATCH")
        data = stream.read(size)
        require(len(data) == size and stream.read(1) == b"\n", "RAW_BLOB_FRAME_MISMATCH")
        require(blob(data) == sha, "SOURCE_BLOB_MISMATCH")
        yield name, data
    require(stream.read(1) == b"", "RAW_BLOB_TRAILING_DATA")


def raw_blob_output(entries):
    request = b"".join(sha.encode("ascii") + b"\n" for sha, _ in entries.values())
    expected_size = sum(len(f"{sha} blob {size}\n".encode("ascii")) + size + 1
                        for sha, size in entries.values())
    require(expected_size < 12 * 1024 * 1024, "RAW_BLOB_BATCH_LIMIT")
    result = subprocess.run(["git", "cat-file", "--batch"], input=request,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
    require(result.returncode == 0, "GIT_CAT_FILE")
    require(len(result.stdout) == expected_size, "RAW_BLOB_BATCH_LENGTH_MISMATCH")
    return result.stdout


def main():
    expected = sys.argv[1]
    require(bool(re.fullmatch("[a-f0-9]{40}", expected)), "HEAD_FORMAT")
    stage = Path(os.environ["TEMP"]).resolve() / ("PilotODIN-" + ATTEMPT)
    try:
        stage.mkdir()
    except FileExistsError:
        print(json.dumps({"operation": ATTEMPT, "status": "ALREADY_ATTEMPTED_NO_REPLAY"}))
        return 2
    receipt = {"operation": ATTEMPT, "head": expected, "candidate": CANDIDATE,
               "status": "STOP", "stage": "IDENTITY", "acceptance_credit": 0}
    code = 1
    try:
        prior_a = stage.parent / "PilotODIN-M1-SOURCE-REGRESSION-20261205-A"
        prior_b = stage.parent / "PilotODIN-M1-SOURCE-REGRESSION-20261205-B" / "receipt.json"
        require(not os.path.lexists(prior_a), "PREDECESSOR_A_MARKER_PRESENT")
        require(prior_b.is_file() and prior_b.stat().st_size < 16384, "PREDECESSOR_B_RECEIPT_MISSING")
        old = json.loads(prior_b.read_text(encoding="utf-8"))
        require(all(old.get(k) == v for k, v in {
            "operation": "M1-SOURCE-REGRESSION-20261205-B",
            "head": "0c2cc8da363df4189411b32dd3ea7ddb96bf91f7",
            "candidate": "53fce655f5f9e6226c2702b90ec8016e6206b86c", "status": "STOP", "stage": "SOURCE",
            "reason": "SOURCE_BLOB_MISMATCH", "acceptance_credit": 0
        }.items()), "PREDECESSOR_B_RECEIPT_MISMATCH")
        prior_c = stage.parent / "PilotODIN-M1-SOURCE-REGRESSION-20261205-C" / "receipt.json"
        require(prior_c.is_file() and prior_c.stat().st_size < 16384, "PREDECESSOR_C_RECEIPT_MISSING")
        previous_c = json.loads(prior_c.read_text(encoding="utf-8"))
        expected_c = json.loads("{\"operation\":\"M1-SOURCE-REGRESSION-20261205-C\",\"head\":\"86078000e4b40493e8d8823ceb2917b38cdfc014\",\"candidate\":\"53fce655f5f9e6226c2702b90ec8016e6206b86c\",\"status\":\"STOP\",\"stage\":\"FOCUSED_PYTEST\",\"acceptance_credit\":0,\"source_expected_bytes\":3746722,\"source_files_verified\":288,\"lock_entries\":49,\"lock_matches\":49,\"mismatch_names\":[],\"extra_names\":[],\"pip_check_exit\":0,\"compiled\":277,\"test_exit\":1,\"test_summary\":[\"1 failed in 17.42s\"],\"failed_test\":[\"FAILED tests/test_owned_server.py::M1OrdinaryLiveDevTests::test_real_dev_factory_deterministic_journey_and_reopen\"],\"reason\":\"FOCUSED_TESTS_FAILED\"}")
        require(previous_c == expected_c, "PREDECESSOR_C_RECEIPT_MISMATCH")
        prior_d = stage.parent / "PilotODIN-M1-SOURCE-REGRESSION-20261205-D" / "receipt.json"
        require(prior_d.is_file() and prior_d.stat().st_size < 16384, "PREDECESSOR_D_RECEIPT_MISSING")
        previous_d = json.loads(prior_d.read_text(encoding="utf-8"))
        expected_d = json.loads("{\"operation\":\"M1-SOURCE-REGRESSION-20261205-D\",\"head\":\"b8ead76246e0b1ee704dc66d0715fafb84302f55\",\"candidate\":\"31017df80872afebf277451bd3409638f51f291e\",\"status\":\"STOP\",\"stage\":\"FOCUSED_PYTEST\",\"acceptance_credit\":0,\"source_expected_bytes\":3747480,\"source_files_verified\":288,\"lock_entries\":49,\"lock_matches\":49,\"mismatch_names\":[],\"extra_names\":[],\"pip_check_exit\":0,\"compiled\":277,\"test_exit\":1,\"test_summary\":[\"1 failed, 7 passed in 18.82s\"],\"failed_test\":[\"FAILED tests/test_p4_persistent_owned_http.py::test_explicit_deterministic_only_owner_does_not_require_model\"],\"reason\":\"FOCUSED_TESTS_FAILED\"}")
        require(previous_d == expected_d, "PREDECESSOR_D_RECEIPT_MISMATCH")
        require(os.name == "nt" and sys.version_info[:2] == (3,11) and struct.calcsize("P")==8,
                "WINDOWS_X64_CP311_REQUIRED")
        venv = Path(os.environ["LOCALAPPDATA"]) / "PilotODIN-C5" / "venv"
        require(Path(sys.executable).resolve() == (venv/"Scripts/python.exe").resolve()
                and Path(sys.prefix).resolve() == venv.resolve(), "RETAINED_C5_INTERPRETER")
        require(Path(line("rev-parse","--show-toplevel")).resolve()==Path.cwd().resolve(),
                "RUN_FROM_REPO_ROOT")
        require(line("branch","--show-current")==BRANCH, "WRONG_LOCAL_BRANCH")
        require(line("remote","get-url","origin").lower().removesuffix(".git") in
                ("https://github.com/sonkhe-shongwe/pilotodin","git@github.com:sonkhe-shongwe/pilotodin",
                 "ssh://git@github.com/sonkhe-shongwe/pilotodin"), "WRONG_ORIGIN")
        require(not git("status","--porcelain","--untracked-files=normal"), "LOCAL_WORK_PRESENT_PRESERVE")
        require(line("ls-remote","--exit-code","origin","refs/heads/"+BRANCH).split()
                == [expected,"refs/heads/"+BRANCH], "REMOTE_HEAD_CHANGED")
        git("merge-base","--is-ancestor","HEAD",expected)
        state = json.loads(git("show",expected+":CONTINUATION_STATE.json"))
        op = state["operation"]
        bound = op["owner_local_verification"]
        require(op["state"]=="ISSUED" and bound["attempt"]==ATTEMPT
                and bound["candidate"]==CANDIDATE and bound["tree"]==TREE
                and bound["script"]["path"]==SCRIPT
                and line("rev-parse",expected+":"+SCRIPT)==bound["script"]["blob_sha"],
                "LIVE_BINDING_MISMATCH")
        receipt["stage"]="SOURCE"
        git("fetch","--no-tags","--no-write-fetch-head","origin",CANDIDATE)
        require(line("rev-parse",CANDIDATE+"^{tree}")==TREE, "CANDIDATE_TREE_MISMATCH")
        entries = {}
        for item in git("ls-tree","-r","-l","-z",CANDIDATE,"--","backend","tests").split(b"\0"):
            if not item:
                continue
            meta,name = item.split(b"\t",1)
            mode,kind,sha,size_text = meta.decode("ascii").split()
            name=name.decode("utf-8")
            path=PurePosixPath(name)
            require(mode in ("100644","100755") and kind=="blob", "NONREGULAR_SOURCE")
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in name
                    and ":" not in name and path.parts[0] in ("backend","tests"), "UNSAFE_SOURCE_PATH")
            size=int(size_text)
            require(0 <= size < 8 * 1024 * 1024 and re.fullmatch(r"[a-f0-9]{40}", sha), "RAW_BLOB_SIZE_OR_SHA")
            require(name not in entries, "DUPLICATE_SOURCE_PATH")
            entries[name]=(sha,size)
        require(len(entries)==288 and len({x.casefold() for x in entries})==288, "SOURCE_INVENTORY_MISMATCH")
        source=stage/"source"
        source.mkdir()
        receipt["source_expected_bytes"]=sum(size for _,size in entries.values())
        receipt["source_files_verified"]=0
        output=raw_blob_output(entries)
        names=list(entries)
        decoded=decode_raw_blobs(entries,output)
        for name in names:
            receipt["source_next_path"]=name
            actual_name,data=next(decoded)
            require(actual_name==name, "SOURCE_ORDER_MISMATCH")
            target=source.joinpath(*PurePosixPath(name).parts)
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("xb") as f:
                f.write(data)
            receipt["source_files_verified"]+=1
        require(next(decoded,None) is None, "SOURCE_INCOMPLETE")
        receipt.pop("source_next_path",None)
        receipt["stage"]="ENVIRONMENT"
        raw=(source/LOCK).read_bytes()
        require(blob(raw)==LOCK_BLOB,"LOCK_BLOB_MISMATCH")
        locked={}
        for text in raw.decode("utf-8").splitlines():
            if not text.strip() or text.startswith(("#","--")):
                continue
            m=re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==(\S+)\s+--hash=sha256:",text)
            require(m is not None,"LOCK_FORMAT")
            locked[canon(m[1])]=m[2]
        actual={}
        for dist in md.distributions():
            name=canon(dist.metadata["Name"])
            require(name not in actual,"DUPLICATE_DISTRIBUTION")
            actual[name]=dist.version
        mismatches=sorted(k for k,v in locked.items() if actual.get(k)!=v)
        extras=sorted(set(actual)-set(locked)-{"pip","setuptools","wheel"})
        receipt.update(lock_entries=len(locked),lock_matches=len(locked)-len(mismatches),
                       mismatch_names=mismatches,extra_names=extras)
        require(not mismatches and not extras,"INSTALLED_LOCK_MISMATCH_NO_INSTALL")
        env={k:v for k,v in os.environ.items() if k.upper() in
             {"SYSTEMROOT","WINDIR","PATH","COMSPEC","PATHEXT","SYSTEMDRIVE",
              "NUMBER_OF_PROCESSORS","PROCESSOR_ARCHITECTURE","PROCESSOR_IDENTIFIER","OS"}}
        for key,leaf in (("TEMP","tmp"),("TMP","tmp"),("LOCALAPPDATA","local"),
                         ("APPDATA","roaming"),("USERPROFILE","profile"),("HOME","profile"),
                         ("PILOTODIN_HOME","collection-home")):
            target=stage/leaf
            target.mkdir(exist_ok=True)
            env[key]=str(target)
        env.update(PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
                   PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1")
        receipt["stage"]="PIP_CHECK"
        with (stage/"pip-check.log").open("wb") as log:
            p=subprocess.run([sys.executable,"-I","-B","-m","pip","check"],
                cwd=source,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=45)
        receipt["pip_check_exit"]=p.returncode
        require(p.returncode==0,"PIP_CHECK_FAILED")
        receipt["stage"]="COMPILE"
        files=sorted(source.rglob("*.py"))
        for path in files:
            compile(path.read_bytes(),str(path.relative_to(source)),"exec")
        receipt["compiled"]=len(files)
        receipt["stage"]="FOCUSED_PYTEST"
        args=[sys.executable,"-B","-s","-m","pytest","-q","-x","-p","no:cacheprovider",
              "--basetemp",str(stage/"pytest-temp"),
              "tests/test_owned_server.py::M1OrdinaryLiveDevTests::test_real_dev_factory_deterministic_journey_and_reopen",
              "tests/test_p4_persistent_owned_http.py",
              "tests/test_c1_product_integration.py",
              "tests/test_c1_resource_autonomy.py"]
        with (stage/"pytest.log").open("wb") as log:
            p=subprocess.run(args,cwd=source,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=420)
        receipt["test_exit"]=p.returncode
        logtext=(stage/"pytest.log").read_text(encoding="utf-8",errors="replace")
        receipt["test_summary"]=[x[:240] for x in logtext.splitlines()
            if re.match(r"^=+.*(?:passed|failed|error|skipped|no tests ran).*=+$",x)
            or re.match(r"^\d+ (?:passed|failed|skipped|error)",x)][-1:]
        receipt["failed_test"]=[x[:240] for x in logtext.splitlines()
            if re.match(r"^(FAILED|ERROR) tests/",x)][:1]
        require(p.returncode==0,"FOCUSED_TESTS_FAILED")
        receipt["status"]="SOURCE_REGRESSION_PASS"
        code=0
    except subprocess.TimeoutExpired:
        receipt.update(status="UNKNOWN",reason="TIMEOUT_SETTLEMENT_UNKNOWN_NO_REPLAY")
    except ValueError as exc:
        text=str(exc)
        receipt["reason"]=text if re.fullmatch(r"[A-Z0-9_]+",text) else "VALIDATION_ERROR"
    except BaseException as exc:
        receipt["reason"]=type(exc).__name__
        if isinstance(exc,KeyboardInterrupt):
            receipt["status"]="UNKNOWN"
    finally:
        (stage/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
        print(json.dumps(receipt,separators=(",",":")))
    return code

if __name__=="__main__":
    raise SystemExit(main())
