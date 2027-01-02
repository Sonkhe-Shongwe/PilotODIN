"""Stage exact migration sources only; no build, launch, install, or authority grant."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

BRANCH = "feature/live-dev-workspace-20261023"
ROOTS = ("backend", "frontend", "desktop", "tests", "contracts", "third_party", "examples", "fixtures")
MAX_BYTES = 64 * 1024 * 1024
MAX_FILES = 2000


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def git(root, *args, data=None):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")
    return subprocess.run(["git", *args], cwd=root, input=data, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=90, check=True, env=env).stdout


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def directory(path):
    info = path.lstat()
    need(stat.S_ISDIR(info.st_mode) and not path.is_symlink()
         and not getattr(info, "st_file_attributes", 0) & 0x400, "UNSAFE_DIRECTORY")


def safe_name(path):
    parts = path.split("/")
    need(len(parts) > 1 and parts[0] in ROOTS, "SOURCE_SCOPE")
    for part in parts:
        stem = part.split(".", 1)[0].rstrip(" ").upper()
        need(part not in ("", ".", "..") and not part.endswith((" ", "."))
             and not any(ord(c) < 32 or c in '\\:*?"<>|' for c in part)
             and stem not in {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
             and not re.fullmatch(r"(?:COM|LPT)[0-9¹²³]", stem)
             and part.lower() not in (".git", "node_modules", "dist", "__pycache__")
             and not part.lower().startswith(".env"), "UNSAFE_SOURCE_NAME")
    return parts


def entries(raw):
    rows = []
    seen = set()
    folded = {}
    total = 0
    for line in raw.split(b"\0"):
        if not line:
            continue
        meta, name = line.split(b"\t", 1)
        mode, kind, sha, size = meta.decode("ascii").split()
        path = name.decode("utf-8")
        parts = safe_name(path)
        for i in range(1, len(parts) + 1):
            spelling = "/".join(parts[:i])
            key = spelling.casefold()
            need(key not in folded or folded[key] == spelling, "CASE_COLLISION")
            folded[key] = spelling
        need(path not in seen and mode == "100644" and kind == "blob"
             and re.fullmatch(r"[0-9a-f]{40}", sha) and size.isascii() and size.isdecimal(), "SOURCE_ENTRY")
        seen.add(path)
        total += int(size)
        rows.append((path, sha, int(size)))
        need(len(rows) <= MAX_FILES and total <= MAX_BYTES, "SOURCE_BUDGET")
    need(rows, "EMPTY_SOURCE")
    return rows


def binding(state, candidate, tree):
    task = state.get("task", {})
    migration = task.get("local_first_migration", {})
    selected = migration.get("m03", {})
    need(migration.get("hosted_activation") == "SUSPENDED_DURING_MIGRATION"
         and selected.get("candidate") == candidate and selected.get("tree") == tree
         and selected.get("source_tree_verified") is True, "CANDIDATE_SCOPE")
    need(state.get("pending_runs") == [] and state.get("pending_operations") == []
         and state.get("operation", {}).get("state") == "RECONCILED"
         and not any(x.get("state") in ("ISSUED", "UNKNOWN") for x in state.get("authority", {}).get("restricted_active", [])), "UNRECONCILED")
    need(not str(task.get("owner_directed_halt", {}).get("status", "")).startswith("OWNER_STOP"), "OWNER_STOP")


def stage(root, head, candidate, tree):
    root = root.absolute()
    need(root.resolve(strict=True) == root, "ROOT_REDIRECT")
    for x in (head, candidate, tree):
        need(re.fullmatch(r"[0-9a-f]{40}", x), "EXACT_IDENTITY")
    need(git(root, "rev-parse", "--show-toplevel").decode().strip().replace("\\", "/").casefold() == root.as_posix().casefold(), "ROOT_SCOPE")
    def check_live():
        need(git(root, "rev-parse", "HEAD").decode().strip() == head
             and git(root, "branch", "--show-current").decode().strip() == BRANCH
             and not git(root, "status", "--porcelain"), "LIVE_CHECKOUT")
    check_live()
    state = json.loads(git(root, "show", head + ":CONTINUATION_STATE.json"))
    binding(state, candidate, tree)
    need(git(root, "rev-parse", candidate+"^{commit}").decode().strip() == candidate
         and git(root, "rev-parse", candidate+"^{tree}").decode().strip() == tree, "GIT_CANDIDATE")
    rows = entries(git(root, "ls-tree", "-r", "-l", "-z", candidate, "--", *ROOTS))
    parent = root / ".pilotodin-local"
    directory(parent)
    need(parent.resolve(strict=True) == parent, "WORKSPACE_REDIRECT")
    git(root, "check-ignore", "-q", "--", ".pilotodin-local/migration-stage-probe")
    check_live()
    work = Path(tempfile.mkdtemp(prefix="migration-source-", dir=parent))
    source = work / "source"
    source.mkdir()
    raw = git(root, "cat-file", "--batch", data=b"".join(sha.encode()+b"\n" for _, sha, _ in rows))
    stream = io.BytesIO(raw)
    manifest = []
    for path, sha, size in rows:
        need(stream.readline(128) == f"{sha} blob {size}\n".encode(), "BLOB_HEADER")
        data = stream.read(size)
        need(len(data) == size and stream.read(1) == b"\n" and blob(data) == sha, "BLOB_IDENTITY")
        dst = source.joinpath(*safe_name(path))
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("xb") as out:
            out.write(data)
        need(blob(dst.read_bytes()) == sha, "STAGED_IDENTITY")
        manifest.append({"path": path, "gitBlob": sha, "bytes": size, "sha256": hashlib.sha256(data).hexdigest()})
    need(not stream.read(1), "BLOB_TRAILING")
    check_live()
    report = {"scope": "SOURCE_STAGE_ONLY", "liveHead": head, "candidate": candidate, "tree": tree,
              "files": manifest, "executionAuthorised": False, "localExecutionAdmitted": False,
              "nativeHold": state.get("task", {}).get("local_native", {}).get("fourth", {}).get("local_relaunch_held") is not False}
    with (work / "manifest.json").open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2)
    return {"status": "SOURCE_STAGE_VERIFIED", "workspace": work.relative_to(root).as_posix(),
            "files": len(rows), "bytes": sum(x[2] for x in rows), "manifestSha256": hashlib.sha256((work/"manifest.json").read_bytes()).hexdigest(),
            "executionAuthorised": False, "formalCredit": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--tree", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(stage(Path.cwd(), args.expected_head, args.candidate, args.tree)))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc) if isinstance(exc, ValueError) and re.fullmatch(r"[A-Z_]+", str(exc)) else type(exc).__name__, "executionAuthorised": False}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
