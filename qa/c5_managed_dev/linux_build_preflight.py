"""Standard authenticated APT preparation for the bounded Linux source-test job."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import time

SIGNER = "F6ECB3762474EDA9D21B7022871920D1991BC93C"
KEYRING = "/usr/share/keyrings/ubuntu-archive-keyring.gpg"
# Observed package-verified bytes from run 46328238013; not independent host attestation.
KEYRING_SHA256 = "80a36b0a6de2f69f49d2df75ef473ccde121e9e190b9ea01d20a4f63778d5c31"
SPECS = {
    "nasm": ("2.16.01-1build1", "amd64"),
    "autoconf-archive": ("20220903-3", "all"),
}
PACKAGE_CAP = 1024 * 1024
APT_SECONDS = 240


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def prepare(adapter, work, env):
    need(os.name == "posix" and os.geteuid() != 0 and os.uname().machine == "x86_64"
         and os.environ.get("GITHUB_ACTIONS") == "true"
         and os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "NOBLE_HOSTED_SCOPE")
    release = Path("/etc/os-release").read_text()
    need(re.search(r'^ID="?ubuntu"?$', release, re.M)
         and re.search(r'^VERSION_ID="?24\.04"?$', release, re.M)
         and re.search(r'^UBUNTU_CODENAME="?noble"?$', release, re.M), "NOBLE_OS_SCOPE")
    for name in ("cc", "c++", "make", "perl", "pkg-config", "aclocal", "autoreconf", "libtoolize"):
        need(shutil.which(name, path=env["PATH"]), "NATIVE_PREREQUISITE_" + name)
    aclocal = shutil.which("aclocal", path=env["PATH"])
    macros = Path(adapter.run((aclocal, "--print-ac-dir"), cwd=work, env=env, seconds=20).decode().strip())
    need(macros.is_absolute() and (macros / "libtool.m4").is_file(), "NATIVE_LIBTOOL_MACRO")
    missing_macro = not (macros / "ax_check_compile_flag.m4").is_file()

    apt = work / "noble-inputs"
    apt.mkdir(mode=0o700)
    for rel in ("lists", "lists/partial", "cache", "cache/archives", "cache/archives/partial", "download"):
        (apt / rel).mkdir()
    # APT performs signature and index/package hash verification itself.
    # Restrict to the official Noble base archive and documented 2018 signer.
    # No global APT config, third-party sources, sudo or maintainer scripts.
    keyring = Path(KEYRING)
    st = keyring.resolve(strict=True).stat()
    print("C5_APT_KEYRING", str(keyring), st.st_uid, st.st_gid, oct(stat.S_IMODE(st.st_mode)), flush=True)
    need(stat.S_ISREG(st.st_mode), "APT_KEYRING_NOT_REGULAR")
    def local(argv, seconds=30):
        return adapter.run(tuple(map(str, argv)), cwd=apt, env=env, seconds=seconds)
    owner = local(("/usr/bin/dpkg-query", "-S", KEYRING)).decode().strip()
    need(owner == "ubuntu-keyring: " + KEYRING, "APT_KEYRING_PACKAGE_OWNER")
    verified = local(("/usr/bin/dpkg", "--verify", "ubuntu-keyring")).decode().strip()
    need(not verified, "APT_KEYRING_PACKAGE_INTEGRITY")
    # The preceding runner had mode 0777 on the system keyring. Never use
    # that mutable path directly for authentication. Read a bounded regular
    # root-owned file without following links and pin the previously observed
    # package-verified bytes; use only an owned private copy for APT.
    fd = os.open(keyring, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        need(stat.S_ISREG(info.st_mode) and info.st_uid == 0
             and 0 < info.st_size <= 1024 * 1024, "APT_KEYRING_SOURCE")
        raw = stream.read(1024 * 1024 + 1)
    need(len(raw) == info.st_size and hashlib.sha256(raw).hexdigest() == KEYRING_SHA256,
         "APT_KEYRING_PIN")
    private_keyring = apt / "ubuntu-archive-keyring.gpg"
    with os.fdopen(os.open(private_keyring, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                          0o600), "wb") as stream:
        stream.write(raw)
    def verify_private_keyring():
        info = private_keyring.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
             and stat.S_IMODE(info.st_mode) == 0o600 and info.st_size == len(raw)
             and hashlib.sha256(private_keyring.read_bytes()).hexdigest() == KEYRING_SHA256,
             "APT_PRIVATE_KEYRING")
    verify_private_keyring()
    print("C5_APT_KEYRING_PACKAGE_VERIFIED", KEYRING_SHA256, flush=True)
    # Installed-package verification and a historical pin do not independently
    # attest the host. Preserve the exact signing fingerprint and APT checks.
    (apt / "sources.list").write_text(
        f"deb [arch=amd64 signed-by={private_keyring},{SIGNER}] https://archive.ubuntu.com/ubuntu noble universe\n",
        encoding="ascii")
    conf = apt / "apt.conf"
    options = {
        "Dir::Etc::parts": "-", "Dir::Etc::main": "/dev/null",
        "Dir::Etc::sourcelist": str(apt / "sources.list"), "Dir::Etc::sourceparts": "-",
        "Dir::State::lists": str(apt / "lists"), "Dir::State::status": "/var/lib/dpkg/status",
        "Dir::Cache": str(apt / "cache"), "Dir::Cache::archives": str(apt / "cache/archives"),
        "APT::Architecture": "amd64", "Acquire::Languages": "none",
        "Acquire::IndexTargets::deb::DEP-11::DefaultEnabled": "false",
        "Acquire::PDiffs": "false", "Acquire::Retries": "0",
        "Acquire::https::Timeout": "15", "Acquire::https::AllowRedirect": "false",
        "Acquire::https::Proxy": "DIRECT", "Acquire::https::Verify-Peer": "true",
        "Acquire::https::Verify-Host": "true", "Acquire::AllowInsecureRepositories": "false",
        "Acquire::AllowDowngradeToInsecureRepositories": "false",
        "APT::Get::AllowUnauthenticated": "false", "Acquire::Check-Valid-Until": "true",
        "Acquire::Check-Date": "true", "APT::Update::Error-Mode": "any",
    }
    conf.write_text("".join(f'{k} "{v}";\n' for k, v in options.items()), encoding="utf-8")
    child = dict(env, APT_CONFIG=str(conf), LC_ALL="C")
    deadline = time.monotonic() + APT_SECONDS
    def run(argv, seconds=30, cwd=apt):
        remaining = min(seconds, int(deadline - time.monotonic()))
        need(remaining > 0, "APT_PREREQUISITE_DEADLINE")
        try:
            return adapter.run(tuple(map(str, argv)), cwd=cwd, env=child, seconds=remaining)
        except ValueError:
            # Report the failing standard APT operation, with bounded public
            # diagnostic lines only. No new retry or additional network access.
            print("C5_APT_FAILED", Path(argv[0]).name, argv[1], flush=True)
            err = adapter.scratch / ("command-" + str(adapter.counter) + ".err")
            if err.is_file() and not err.is_symlink():
                with err.open("rb") as stream:
                    raw = stream.read(8192).decode("utf-8", "replace")
                for line in [x for x in raw.splitlines() if x.startswith(("E:", "W:", "Err:"))][:12]:
                    print("C5_APT_DIAGNOSTIC", re.sub(r"https?://\S+", "[URL]", line)[:400], flush=True)
            raise
    verify_private_keyring()
    run(("/usr/bin/apt-get", "update"), seconds=180)
    verify_private_keyring()
    print("C5_APT_SIGNED_NOBLE_READY", SIGNER, flush=True)
    for name in ("nasm", "autoconf-archive") if missing_macro else ("nasm",):
        version, arch = SPECS[name]
        download = apt / "download" / name
        download.mkdir()
        # APT download verifies the authenticated package index hash and does
        # not install dependencies or execute package maintainer scripts.
        verify_private_keyring()
        run(("/usr/bin/apt-get", "download", name + "=" + version), seconds=60, cwd=download)
        verify_private_keyring()
        deb = download / (name + "_" + version + "_" + arch + ".deb")
        need(list(download.iterdir()) == [deb] and deb.is_file() and not deb.is_symlink()
             and 0 < deb.stat().st_size <= PACKAGE_CAP, "APT_PACKAGE_ARCHIVE")
        digest = hashlib.sha256(deb.read_bytes()).hexdigest()
        for field, expected in (("Package", name), ("Version", version), ("Architecture", arch)):
            need(local(("/usr/bin/dpkg-deb", "-f", deb, field)).decode().strip() == expected,
                 "APT_PACKAGE_FIELD_" + name + "_" + field)
        root = apt / name
        root.mkdir()
        local(("/usr/bin/dpkg-deb", "-x", deb, root))
        notice = root / "usr/share/doc" / name / "copyright"
        need(notice.is_file() and not notice.is_symlink() and notice.stat().st_size > 0, "APT_PACKAGE_NOTICE")
        print("C5_APT_PACKAGE_BOUND", name, version, deb.stat().st_size, digest,
              hashlib.sha256(notice.read_bytes()).hexdigest(), flush=True)
        if name == "nasm":
            binary = root / "usr/bin/nasm"
            need(binary.is_file() and not binary.is_symlink() and binary.resolve() == binary, "NASM_EXTRACTED_IDENTITY")
            actual = local((binary, "-v")).decode().strip()
            need(actual == "NASM version 2.16.01" or actual.startswith("NASM version 2.16.01 "), "NASM_RUNTIME_VERSION")
            env["PATH"] = str(binary.parent) + os.pathsep + env["PATH"]
            env["C5_NASM_PATH"] = str(binary)
            env["C5_NASM_SHA256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
        else:
            folder = root / "usr/share/aclocal"
            need((folder / "ax_check_compile_flag.m4").is_file(), "APT_AUTOCONF_MACRO")
            env["ACLOCAL_PATH"] = str(folder)
    print("C5_APT_PREREQUISITES_READY", flush=True)
