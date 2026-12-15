"""Bound NI-A synthetic regression, derived from the retained M1 raw-blob runner.
No installation, provider/model transmission, ordinary launch, CI or promotion.
"""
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
CANDIDATE = "65b1893a920e9e4dd4db4bfea82aaa073606f326"
TREE = "1ac3cd5f164a21a28b66c580b53a86914c569c4f"
ATTEMPT = "NI-A-SYNTHETIC-20261206-A"
LOCK = "backend/locks/windows-x64-cp311-source-test.txt"
LOCK_BLOB = "92303177614bf0fa659c51814298e293c4a9edf9"
SCRIPT = "tools/ni_a_scoped_source_regression.py"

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
        # Distinct NI-A operation, not a replay of any historical M1/M2 binding.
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
        require(line("rev-parse","HEAD")==expected, "LOCAL_HEAD_MISMATCH")
        state = json.loads(git("show",expected+":CONTINUATION_STATE.json"))
        op = state["operation"]
        bound = op["owner_local_verification"]
        require(op["state"]=="ISSUED" and op["id"]==ATTEMPT and bound["attempt"]==ATTEMPT
                and bound["candidate"]==CANDIDATE and bound["tree"]==TREE
                and bound["script"]["path"]==SCRIPT
                and line("rev-parse",expected+":"+SCRIPT)==bound["script"]["blob_sha"],
                "LIVE_BINDING_MISMATCH")
        receipt["stage"]="SOURCE"
        git("fetch","--no-tags","--no-write-fetch-head","origin",CANDIDATE)
        require(line("rev-parse",CANDIDATE+"^{tree}")==TREE, "CANDIDATE_TREE_MISMATCH")
        entries = {}
        for item in git("ls-tree","-r","-l","-z",CANDIDATE,"--","backend","tests","tools/live_dev.py").split(b"\0"):
            if not item:
                continue
            meta,name = item.split(b"\t",1)
            mode,kind,sha,size_text = meta.decode("ascii").split()
            name=name.decode("utf-8")
            path=PurePosixPath(name)
            require(mode in ("100644","100755") and kind=="blob", "NONREGULAR_SOURCE")
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in name
                    and ":" not in name and (path.parts[0] in ("backend","tests")
                        or name=="tools/live_dev.py"), "UNSAFE_SOURCE_PATH")
            size=int(size_text)
            require(0 <= size < 8 * 1024 * 1024 and re.fullmatch(r"[a-f0-9]{40}", sha), "RAW_BLOB_SIZE_OR_SHA")
            require(name not in entries, "DUPLICATE_SOURCE_PATH")
            entries[name]=(sha,size)
        require(len(entries)==292 and len({x.casefold() for x in entries})==292
                and sum(size for _,size in entries.values())==3770550, "SOURCE_INVENTORY_MISMATCH")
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
        # New witness is not part of the verified candidate inventory.
        extra=source/"tests"/"test_ni_guarded_http_witness.py"
        witness="\"\"\"Supplementary authenticated in-process witness; separate from candidate bytes.\"\"\"\nimport pytest\nfrom backend import main, ai_provider as ai, network_policy as policy\nfrom backend.request_auth import RequestTrust\nfrom tests.fixture_http import fixture_client\nfrom tests.test_c1_product_integration import product_composition\nfrom tests.test_ni_local_only import restricted\n\n@pytest.mark.parametrize(\"composition\", [\"legacy\", \"owned\"])\ndef test_guarded_local_only(product_composition, restricted, monkeypatch, composition):\n    app = main.app if composition == \"legacy\" else product_composition[0]\n    trust = RequestTrust(\"dev\", 18042, \"a\"*64, \"http://127.0.0.1:5173\")\n    def forbidden(*args, **kwargs):\n        pytest.fail(\"Restricted HTTP reached project or settings mutation\")\n    for name in (\"project_or_404\", \"_owned_ai_insight\"):\n        monkeypatch.setattr(main, name, forbidden)\n    for name in (\"update_settings\", \"set_key\", \"resolve_cloud_consent_revision\"):\n        monkeypatch.setattr(ai, name, forbidden)\n    path=\"/api/projects/synthetic/ai/insight\"\n    body={\"selected_provider\":\"gemini\",\"cloud_intent\":True}\n    with fixture_client(app, trust=trust, authenticated=False) as client:\n        assert client.post(path,json=body).status_code==401\n    with fixture_client(app, trust=trust) as client:\n        for response in (\n            client.post(path,json=body),\n            client.put(\"/api/ai/settings\",json={}),\n            client.put(\"/api/ai/key\",json={\"provider\":\"gemini\",\"remove\":True}),\n        ):\n            assert response.status_code==403\n            assert response.json()[\"detail\"]==policy.LOCAL_ONLY_REASON\n        health=client.get(\"/api/health\")\n        assert health.status_code==200\n        assert health.json()[\"network_mode\"]==\"local-only\"\n        assert health.json()[\"cloud_ai\"] is False\n        settings=client.get(\"/api/ai/settings\")\n        assert settings.status_code==200\n        assert settings.json()[\"network_mode\"]==\"local-only\"\n        assert settings.json()[\"cloud_enabled\"] is False\n        for provider in ai.PROVIDERS:\n            result=client.post(\"/api/ai/test/\"+provider,json={\"cloud_intent\":True})\n            assert result.status_code==200 and result.json()[\"status\"]==\"policy_blocked\"\n        result=client.post(\"/api/ai/verify-connected\")\n        assert result.status_code==200 and result.json()[\"status\"]==\"policy_blocked\"\n"
        with extra.open("xb") as f:
            f.write(witness.encode("ascii"))
        receipt["supplemental_test_blob"]=blob(witness.encode("ascii"))
        audit="import ipaddress, sys\ndef guard(event,args):\n    host=None\n    if event in (\"socket.connect\",\"socket.sendto\"):\n        address=args[1]\n        if not isinstance(address,tuple) or not address:\n            raise RuntimeError(\"NI_SYNTHETIC_SOCKET_ADDRESS_REFUSED\")\n        host=address[0]\n    elif event in (\"socket.getaddrinfo\",\"socket.gethostbyname\",\"socket.gethostbyname_ex\",\"socket.gethostbyaddr\"):\n        host=args[0]\n    elif event==\"socket.getnameinfo\":\n        host=args[0][0]\n    elif event in (\"subprocess.Popen\",\"os.system\",\"os.startfile\",\"os.posix_spawn\"):\n        raise RuntimeError(\"NI_SYNTHETIC_CHILD_PROCESS_REFUSED\")\n    if host is not None:\n        try:\n            allowed=ipaddress.ip_address(host).is_loopback\n        except ValueError:\n            allowed=host==\"localhost\"\n        if not allowed:\n            raise RuntimeError(\"NI_SYNTHETIC_NONLOOPBACK_REFUSED\")\nsys.addaudithook(guard)\nimport pytest\nraise SystemExit(pytest.main(sys.argv[1:]))\n"
        args=[sys.executable,"-B","-c",audit,"-q","-x","-p","no:cacheprovider",
              "--basetemp",str(stage/"pytest-temp"),
              "tests/test_ni_local_only.py",
              "tests/test_ni_guarded_http_witness.py",
              "tests/test_c4_cloud_intent.py",
              "tests/test_c4_ai_settings.py",
              "tests/test_c4_settings_http.py",
              "tests/test_c1_product_integration.py"]
        with (stage/"pytest.log").open("wb") as log:
            p=subprocess.run(args,cwd=source,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
        receipt["test_exit"]=p.returncode
        logtext=(stage/"pytest.log").read_text(encoding="utf-8",errors="replace")
        receipt["test_summary"]=[x[:240] for x in logtext.splitlines()
            if re.match(r"^=+.*(?:passed|failed|error|skipped|no tests ran).*=+$",x)
            or re.match(r"^\d+ (?:passed|failed|skipped|error)",x)][-1:]
        receipt["failed_test"]=[x[:240] for x in logtext.splitlines()
            if re.match(r"^(FAILED|ERROR) tests/",x)][:1]
        require(p.returncode==0,"FOCUSED_TESTS_FAILED")
        require(bool(receipt["test_summary"]) and re.fullmatch(r"[1-9]\d* passed(?:, \d+ warnings?)? in [\d.]+s(?: \([0-9:]+\))?", receipt["test_summary"][0]), "FOCUSED_RESULT_NOT_ALL_PASS")
        receipt["status"]="NI_BACKEND_SYNTHETIC_PASS"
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
