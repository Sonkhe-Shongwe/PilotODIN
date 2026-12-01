"""Private WSL APT metadata/solver plan only. Never download debs or install."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import pwd
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time

OP = "P4-WSL-V2-NATIVE-PLAN-20261201"
KEY = "80a36b0a6de2f69f49d2df75ef473ccde121e9e190b9ea01d20a4f63778d5c31"
SIGNER = "F6ECB3762474EDA9D21B7022871920D1991BC93C"
ROOTS = ("gcc", "g++", "libc6-dev", "make", "cmake", "ninja-build",
         "pkg-config", "autoconf", "automake", "libtool", "libtool-bin",
         "nasm=2.16.01-1build1", "zip", "unzip", "m4", "bison", "flex",
         "gperf", "autoconf-archive=20220903-3")
MAX_PACKAGES = 180
MAX_BODY = 350 * 1024**2
MAX_INSTALLED = 1536 * 1024**2
MAX_FILE = 256 * 1024**2
MAX_METADATA = 1024**3


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def private(p):
    s = p.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid() and not s.st_mode & 0o077, "PRIVATE_DIR")
    return p


def once(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def parse_simulation(raw):
    rows = []
    for line in raw.splitlines():
        need(not line.startswith(("Remv ", "Purg ")), "SOLVER_REMOVAL")
        if not line.startswith("Inst "):
            continue
        m = re.fullmatch(r"Inst ([a-z0-9][a-z0-9+.\-]*(?::amd64)?)"
                         r"(?: \[([^\]]+)\])? \((\S+) .*?\[(amd64|all)\]\)", line)
        need(m is not None, "SOLVER_FORMAT")
        name, previous, version, arch = m.groups()
        rows.append(dict(package=name.split(":")[0], previous=previous, version=version, architecture=arch))
    need(0 < len(rows) <= MAX_PACKAGES and len({r["package"] for r in rows}) == len(rows), "SOLVER_COUNT")
    return rows


def metadata(raw, row):
    matches = set()
    for paragraph in raw.split("\n\n"):
        d = {}
        for line in paragraph.splitlines():
            if line and not line[0].isspace() and ": " in line:
                key, value = line.split(": ", 1)
                d[key] = value
        if (d.get("Package"), d.get("Version"), d.get("Architecture")) != (
                row["package"], row["version"], row["architecture"]):
            continue
        if not d.get("Filename") or not d.get("SHA256"):
            continue
        filename, digest = d["Filename"], d["SHA256"]
        need(re.fullmatch(r"pool/(main|universe)/[A-Za-z0-9+._~%/-]+\.deb", filename)
             and all(x not in ("", ".", "..") for x in filename.split("/"))
             and re.fullmatch(r"[a-f0-9]{64}", digest), "PACKAGE_METADATA")
        size = int(d["Size"])
        installed = int(d["Installed-Size"]) * 1024
        need(0 < size <= MAX_BODY and 0 < installed <= MAX_INSTALLED, "PACKAGE_SIZE")
        matches.add((filename, digest, size, installed))
    need(len(matches) == 1, "PACKAGE_METADATA_AMBIGUOUS_OR_MISSING")
    filename, digest, size, installed = matches.pop()
    return dict(row, filename=filename, sha256=digest, bytes=size, installed_bytes=installed)


def main():
    need(sys.platform == "linux" and os.getuid() != 0 and platform.machine() == "x86_64"
         and os.environ.get("WSL_DISTRO_NAME") == "Ubuntu-24.04"
         and "microsoft-standard-wsl2" in platform.release().lower(), "WSL_SCOPE")
    release = Path("/etc/os-release").read_text()
    need(re.search(r'^ID="?ubuntu"?$', release, re.M) and
         re.search(r'^VERSION_ID="?24\.04"?$', release, re.M), "NOBLE_SCOPE")
    os.umask(0o077)
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve() == home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+", str(home)), "HOME_SCOPE")
    base = private(home / "PilotODIN-DevBridge-v2")
    attempts = private(base / "attempts")
    need(shutil.disk_usage(base).free >= 8*1024**3, "DISK_FLOOR")
    work = base / "native-plan-20261201"
    marker = attempts / (OP + ".started.json")
    receipt = attempts / (OP + ".result.json")
    lock = base / "stage.lock"
    with os.fdopen(os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as guard:
        st = os.fstat(guard.fileno())
        need(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1
             and st.st_size == 2 and not st.st_mode & 0o022, "LOCK_IDENTITY")
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        need(not any(os.path.lexists(p) for p in (work, marker, receipt)), "NO_REPLAY")
        key = Path("/usr/share/keyrings/ubuntu-archive-keyring.gpg")
        with os.fdopen(os.open(key, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            st = os.fstat(f.fileno())
            need(stat.S_ISREG(st.st_mode) and st.st_uid == 0 and not st.st_mode & 0o022
                 and 0 < st.st_size <= 1024*1024, "KEYRING_TYPE")
            raw = f.read(1024*1024+1)
        need(hashlib.sha256(raw).hexdigest() == KEY, "KEYRING_HASH")
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "HOME": str(home)}
        owner = subprocess.check_output(["/usr/bin/dpkg-query", "-S", str(key)], env=env, timeout=20, text=True).strip()
        need(owner == "ubuntu-keyring: " + str(key), "KEYRING_OWNER")
        need(not subprocess.check_output(["/usr/bin/dpkg", "--verify", "ubuntu-keyring"], env=env, timeout=20).strip(), "KEYRING_PACKAGE")
        once(marker, {"operation": OP, "scope": "metadata-only"})
        work.mkdir(mode=0o700)
        for rel in ("lists", "lists/partial", "cache", "cache/archives", "cache/archives/partial", "logs"):
            (work / rel).mkdir()
        private_key = work / "ubuntu-keyring.gpg"
        private_key.write_bytes(raw)
        sources = work / "sources.list"
        sources.write_text("".join(f"deb [arch=amd64 signed-by={private_key},{SIGNER}] https://archive.ubuntu.com/ubuntu {suite} main universe\n"
                                   for suite in ("noble", "noble-updates", "noble-security")), encoding="ascii")
        conf = work / "apt.conf"
        options = {
            "Dir::Etc::parts": "-", "Dir::Etc::main": "/dev/null",
            "Dir::Etc::sourcelist": str(sources), "Dir::Etc::sourceparts": "-",
            "Dir::State::lists": str(work/"lists"), "Dir::State::status": "/var/lib/dpkg/status",
            "Dir::State::extended_states": str(work/"extended_states"),
            "Dir::Cache": str(work/"cache"), "Dir::Cache::archives": str(work/"cache/archives"),
            "Dir::Cache::pkgcache": "", "Dir::Cache::srcpkgcache": "",
            "Dir::Log": str(work/"logs"),
            "APT::Architecture": "amd64", "Acquire::Languages": "none",
            "Acquire::IndexTargets::deb::DEP-11::DefaultEnabled": "false",
            "Acquire::PDiffs": "false", "Acquire::Retries": "0",
            "Acquire::https::Timeout": "20", "Acquire::https::AllowRedirect": "false",
            "Acquire::https::Proxy": "DIRECT", "Acquire::https::Verify-Peer": "true",
            "Acquire::https::Verify-Host": "true", "Acquire::AllowInsecureRepositories": "false",
            "Acquire::AllowDowngradeToInsecureRepositories": "false",
            "APT::Get::AllowUnauthenticated": "false", "Acquire::Check-Valid-Until": "true",
            "Acquire::Check-Date": "true", "APT::Update::Error-Mode": "any",
            "APT::Install-Recommends": "false", "APT::Install-Suggests": "false",
        }
        conf.write_text("".join(f'{k} "{v}";\n' for k,v in options.items()) +
                        "#clear APT::Update::Pre-Invoke;\n#clear APT::Update::Post-Invoke;\n#clear APT::Update::Post-Invoke-Success;\n", encoding="ascii")
        env.update(APT_CONFIG=str(conf), HOME=str(work))
        deadline = time.monotonic() + 600
        counter = 0

        def limit():
            resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE))

        def run(argv, label, seconds):
            nonlocal counter
            counter += 1
            remain = min(seconds, int(deadline - time.monotonic()))
            need(remain > 0, "PLAN_DEADLINE")
            need(hashlib.sha256(private_key.read_bytes()).hexdigest() == KEY, "PRIVATE_KEYRING_DRIFT")
            out = work / "logs" / f"{counter:03d}.out"
            err = work / "logs" / f"{counter:03d}.err"
            with out.open("xb") as o, err.open("xb") as e:
                p = subprocess.Popen(argv, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=o, stderr=e,
                                     start_new_session=True, preexec_fn=limit)
                try:
                    code = p.wait(timeout=remain)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
                    raise ValueError("TIMEOUT_" + label)
            need(code == 0, "FAILED_" + label)
            need(sum(p.stat().st_size for p in work.rglob("*") if p.is_file()) <= MAX_METADATA, "METADATA_DISK_CAP")
            need(out.stat().st_size <= 4*1024**2, "OUTPUT_CAP")
            return out.read_text(encoding="utf-8", errors="strict")

        run(["/usr/bin/apt-get", "update"], "SIGNED_INDEX", 360)
        sim = run(["/usr/bin/apt-get", "-s", "--no-install-recommends", "install", *ROOTS], "SIMULATION", 60)
        rows = parse_simulation(sim)
        index = run(["/usr/bin/apt-cache", "show", *[r["package"]+"="+r["version"] for r in rows]], "PACKAGE_METADATA", 60)
        plan = [metadata(index, r) for r in rows]
        total = sum(r["bytes"] for r in plan)
        installed = sum(r["installed_bytes"] for r in plan)
        need(total <= MAX_BODY and installed <= MAX_INSTALLED, "PLAN_SIZE")
        need(not list((work/"cache/archives").glob("*.deb")), "UNEXPECTED_DEB")
        result = {"operation": OP, "status": "PASS_METADATA_ONLY", "signer": SIGNER,
                  "keyring_sha256": KEY, "roots": ROOTS, "packages": plan, "package_count": len(plan),
                  "archive_bytes": total, "installed_bytes_estimate": installed,
                  "installed_version_changes": [r["package"] for r in plan if r["previous"]],
                  "package_downloads": 0, "installation": "NOT_PERFORMED", "acceptance_credit": 0}
        once(receipt, result)
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        reason = str(exc) if isinstance(exc, ValueError) and re.fullmatch(r"[A-Z0-9_]+", str(exc)) else type(exc).__name__
        print(json.dumps({"operation": OP, "status": "STOP", "reason": reason, "acceptance_credit": 0}))
        sys.exit(1)
