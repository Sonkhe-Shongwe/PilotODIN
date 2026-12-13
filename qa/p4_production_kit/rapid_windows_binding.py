"""RAPID same-job Windows development binding; no installer or model inference."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
import tomllib

from assembly_controller import (BASELINE, OP, ComponentRunner, assemble,
                                 copy_exact, git_blob, identity, require, PROJECTION, projection_changes,
                                 private_compile_environment)

MODEL_REV = "daeb8e2d528a760970442092f6bf1e55c3b659eb"
MODEL_REPO = "ggml-org/Qwen3-1.7B-GGUF"
MODEL_FILE = "Qwen3-1.7B-Q4_K_M.gguf"
MODEL = {"bytes": 1282439264,
         "sha256": "d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5"}
LOCK = "f635ba1f8257266c242429e2b44ae94b039329b9"
TARGET = "x86_64-pc-windows-msvc"
RUNTIME_REV = "2924a0e26b10f75e3f970443d5fca204cea4cae1"
MIT_BLOB = "e7dca554bcb802f98408383a864404e3aa4eacca"
ROOT = Path(__file__).resolve().parents[2]
GIT = Path(r"C:\Program Files\Git\bin\git.exe")
CURL = Path(r"C:\Windows\System32\curl.exe")
CONTROL_REF = "refs/heads/qa/standing-hosted-engineering"

def emit(label, **data):
    print("RAPID_" + label, json.dumps(data, sort_keys=True), flush=True)

def cargo_aliases(source, target, count):
    # Ask NTFS for actual names instead of assuming Cargo's layout.
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    first, next_name, close = k.FindFirstFileNameW, k.FindNextFileNameW, k.FindClose
    first.argtypes = [w.LPCWSTR, w.DWORD, ctypes.POINTER(w.DWORD), w.LPWSTR]
    first.restype = w.HANDLE
    next_name.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD), w.LPWSTR]
    next_name.restype = w.BOOL
    close.argtypes = [w.HANDLE]
    close.restype = w.BOOL
    buf = ctypes.create_unicode_buffer(32768)
    length = w.DWORD(len(buf))
    handle = first(str(source), 0, ctypes.byref(length), buf)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    names = []
    try:
        while True:
            name = buf.value
            require(name.startswith("\\") and not name.startswith("\\\\")
                    and ":" not in name, "CARGO_ALIAS_NAME")
            alias = Path(source.anchor) / name.lstrip("\\")
            require(alias.is_relative_to(target), "CARGO_ALIAS_OUTSIDE_TARGET")
            require(alias.resolve(strict=True) == alias and not alias.is_symlink()
                    and stat.S_ISREG(alias.lstat().st_mode)
                    and not getattr(alias.lstat(), "st_file_attributes", 0) & 0x400
                    and os.path.samefile(alias, source), "CARGO_ALIAS_IDENTITY")
            names.append(alias)
            require(len(names) <= count, "CARGO_ALIAS_COUNT")
            length.value = len(buf)
            if not next_name(handle, ctypes.byref(length), buf):
                error = ctypes.get_last_error()
                if error != 38:  # ERROR_HANDLE_EOF
                    raise ctypes.WinError(error)
                break
    finally:
        close(handle)
    require(len(set(names)) == count and source in names, "CARGO_ALIAS_COUNT")
    emit("CARGO_ALIAS_RECONCILED", count=count,
         relative=sorted(p.relative_to(target).as_posix() for p in names))
    return names


def stage_cargo_binary(source, destination, target):
    # The build output may have two names; the private launch copy may not.
    require(target.resolve(strict=True) == target and source.is_relative_to(target)
            and source.resolve(strict=True) == source
            and destination.parent.resolve(strict=True) == destination.parent,
            "CARGO_OUTPUT_PATH")
    info = source.lstat()
    emit("CARGO_OUTPUT_STAT", bytes=info.st_size, links=info.st_nlink,
         regular=stat.S_ISREG(info.st_mode),
         reparse=bool(getattr(info, "st_file_attributes", 0) & 0x400))
    require(stat.S_ISREG(info.st_mode) and not source.is_symlink()
            and not getattr(info, "st_file_attributes", 0) & 0x400
            and info.st_size > 0, "CARGO_OUTPUT_TYPE")
    require(info.st_nlink in (1, 2), "CARGO_ALIAS_SCOPE")
    if info.st_nlink == 2:
        cargo_aliases(source, target, 2)
    keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")
    digest = hashlib.sha256()
    with source.open("rb") as src, destination.open("xb") as dst:
        opened = os.fstat(src.fileno())
        # Windows path stat and descriptor stat may expose different metadata.
        # Compare each observation with its own kind and verify the actual bytes
        # against a fresh read of the unchanged source path.
        emit("CARGO_STAT_VIEW", differing=[k for k in keys
             if getattr(opened, k) != getattr(info, k)])
        require(stat.S_ISREG(opened.st_mode) and opened.st_size == info.st_size,
                "CARGO_OUTPUT_OPEN_TYPE_OR_SIZE")
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(chunk)
            dst.write(chunk)
        closed_view = os.fstat(src.fileno())
        require(all(getattr(closed_view, k) == getattr(opened, k)
                    for k in keys), "CARGO_OUTPUT_READ_DRIFT")
    after = source.lstat()
    require(all(getattr(after, k) == getattr(info, k) for k in keys), "CARGO_OUTPUT_DRIFT")
    expected = {"bytes": info.st_size, "sha256": digest.hexdigest()}
    with source.open("rb") as check:
        require(hashlib.file_digest(check, "sha256").hexdigest() == expected["sha256"],
                "CARGO_SOURCE_COPY_HASH")
    final = source.lstat()
    require(all(getattr(final, k) == getattr(info, k) for k in keys),
            "CARGO_SOURCE_RECHECK_DRIFT")
    require(identity(destination) == expected, "CARGO_LAUNCH_COPY_IDENTITY")
    return expected


def handoff_probe(root):
    # Same function and strict identity as the integrated build, no downloads.
    root.mkdir()
    target = root / "target"
    release = target / "triple" / "release"
    release.mkdir(parents=True)
    elsewhere = target / "nonstandard-output"
    elsewhere.mkdir()
    launch = root / "launch"
    launch.mkdir()
    single = release / "single.exe"
    single.write_bytes(b"single synthetic payload")
    require(stage_cargo_binary(single, launch / single.name, target) == identity(single),
            "PROBE_SINGLE")
    double = release / "double.exe"
    payload = b"two links, no deps directory"
    double.write_bytes(payload)
    os.link(double, elsewhere / "arbitrary-name.exe")
    require(not (release / "deps").exists(), "PROBE_DEPS_PRESENT")
    expected = {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
    require(stage_cargo_binary(double, launch / double.name, target) == expected,
            "PROBE_DOUBLE")
    require(not os.path.samefile(double, launch / double.name), "PROBE_COPY_ALIAS")
    foreign = release / "outside.exe"
    foreign.write_bytes(b"outside target link")
    os.link(foreign, root / "outside-link.exe")
    try:
        stage_cargo_binary(foreign, launch / foreign.name, target)
    except ValueError as exc:
        require(str(exc) == "CARGO_ALIAS_OUTSIDE_TARGET", "PROBE_WRONG_REJECTION")
    else:
        raise ValueError("PROBE_OUTSIDE_NOT_REJECTED")
    require(not (launch / foreign.name).exists(), "PROBE_REJECTED_OUTPUT")
    emit("HANDOFF_PROBE_PASS", single=True, two_links=True, no_deps=True,
         external_link_rejected=True, independent_copy=True)


class Binding:
    def __init__(self, candidate, runner, *, uninstrumented_kit=False):
        require(type(uninstrumented_kit) is bool, "UNINSTRUMENTED_SCOPE")
        self.uninstrumented_kit = uninstrumented_kit
        self.candidate, self.runner = candidate, runner
        self.work = runner / (OP + "-binding")
        self.deadline = time.monotonic() + 13800
        self.seq = 0
        self.env = dict(os.environ)
        for name in tuple(self.env):
            if name.upper().startswith(("GIT_", "CARGO_", "RUSTFLAGS", "RUSTC_", "PIP_", "PYTHONPATH", "PYTHONHOME", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")):
                self.env.pop(name)
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1",
                        PILLOW_OPERATION=OP, PYTHONDONTWRITEBYTECODE="1",
                        PATH=str(GIT.parent) + os.pathsep + self.env["PATH"])
        self.pwsh = Path(shutil.which("pwsh") or "")
        self.components = ComponentRunner(candidate, runner, sys.executable, self.pwsh, self.run,
                                          locked_openmp=uninstrumented_kit)

    def run(self, argv, cwd=None, seconds=120, native=False, env=None):
        seconds = min(seconds, int(self.deadline - time.monotonic()))
        require(seconds > 0, "AGGREGATE_DEADLINE")
        self.seq += 1
        log = self.work / ("command-%03d.log" % self.seq)
        args = list(map(str, argv))
        emit("COMMAND_START", id=self.seq, exe=Path(args[0]).name, seconds=seconds)
        with log.open("xb") as out:
            p = subprocess.Popen(args, cwd=cwd or self.work, env=env or self.env,
                                 stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
            end = time.monotonic() + seconds
            while p.poll() is None:
                if time.monotonic() >= end or log.stat().st_size > 64 * 1024**2:
                    p.kill()
                    p.wait(timeout=15)
                    emit("COMMAND_INTERRUPTED", id=self.seq, owned_descendants="not independently verified")
                    raise RuntimeError("COMMAND_TIMEOUT_OR_OUTPUT_BOUND")
                time.sleep(.25)
        require(log.stat().st_size <= 64 * 1024**2, "COMMAND_OUTPUT_BOUND")
        data = log.read_bytes()
        output = data.decode("utf-8", errors="replace")
        for line in output.splitlines():
            if re.match(r"^(PILLOW_(?:HOST|RESULT|ENGINE|SETTLEMENT)|FRONTEND_(?:RESULT|DIST|SETTLEMENT)|M01_(?:HOST_ADMISSION_PASS|RUNTIME_QUALIFICATION|SETTLEMENT|RUNTIME_SAME_JOB_HANDOFF_READY)|RAPID_SMOKE_)", line):
                print(line[:3000], flush=True)
        emit("COMMAND_END", id=self.seq, exit=p.returncode, bytes=len(data),
             sha256=hashlib.sha256(data).hexdigest())
        if p.returncode:
            for line in output.splitlines()[-18:]:
                print(re.sub(r"https?://\S+", "[url]", line)[:1600], flush=True)
            raise RuntimeError("COMMAND_FAILED_%03d" % self.seq)
        return output.strip()

    def preflight(self, candidate, roots):
        require(os.name == "nt" and sys.version_info[:3] == (3, 11, 9)
                and self.env.get("GITHUB_ACTIONS") == "true"
                and self.env.get("GITHUB_REPOSITORY") == "Sonkhe-Shongwe/PilotODIN"
                and self.env.get("GITHUB_REF") == CONTROL_REF
                and self.env.get("GITHUB_RUN_ATTEMPT") == "1"
                and self.env.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and self.env.get("RUNNER_ARCH") == "X64", "HOST_SCOPE")
        require(GIT.is_file() and CURL.is_file() and self.pwsh.is_file(), "MANAGED_TOOLS")
        require(candidate == self.candidate and candidate.resolve(strict=True) == candidate
                and candidate.parent == self.runner and not self.work.exists(), "OWNED_SCRATCH")
        require(not any(k.startswith("WEBVIEW2_") or k in ("PILOTODIN_HOME", "TAURI_CONFIG")
                        for k in self.env), "PROFILE_OVERRIDE")
        for key in ("LOCALAPPDATA", "APPDATA"):
            require(not os.path.lexists(Path(self.env[key]) / "com.pilotodin.studio"), "EXISTING_APP_PROFILE")
        self.work.mkdir()
        head = self.run([GIT, "-C", candidate, "rev-parse", "HEAD"])
        require(head == self.env["RAPID_CANDIDATE"], "CANDIDATE_HEAD")
        require(not self.run([GIT, "-C", candidate, "status", "--porcelain"]), "CANDIDATE_DIRTY")
        free = shutil.disk_usage(self.runner).free
        require(free >= 10 * 1024**3, "DISK_SPACE")
        emit("HOST", image=self.env.get("IMAGEVERSION"), disk_free=free, python=sys.version.split()[0],
             candidate=head)

    def download(self, url, path, maximum, seconds):
        require(not path.exists() and url.startswith("https://"), "DOWNLOAD_SCOPE")
        self.run([CURL, "--disable", "--fail", "--silent", "--show-error", "--location",
                  "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "8",
                  "--max-time", str(seconds-10), "--max-filesize", str(maximum),
                  "--output", path, url], seconds=seconds)
        require(0 < path.stat().st_size <= maximum, "DOWNLOAD_BYTES")
        return identity(path)

    def admit_toolchain(self):
        # Bind the existing provider-managed compiler, not a moving download.
        rustup = Path(shutil.which("rustup") or "")
        require(rustup.is_file(), "RUSTUP_MISSING")
        tc = "stable-x86_64-pc-windows-msvc"
        self.cargo = Path(self.run([rustup, "which", "--toolchain", tc, "cargo"]))
        self.rustc = Path(self.run([rustup, "which", "--toolchain", tc, "rustc"]))
        require(self.cargo.is_file() and self.rustc.is_file()
                and self.cargo.parent == self.rustc.parent, "RUST_TOOLCHAIN")
        self.rust_identity = {str(p): identity(p) for p in (self.cargo, self.rustc)}
        version = self.run([self.rustc, "-vV"])
        require("host: " + TARGET in version, "RUST_HOST")
        target_lib = Path(self.run([self.rustc, "--print", "target-libdir", "--target", TARGET]))
        require(target_lib.is_dir() and any(target_lib.glob("libstd-*.rlib")), "RUST_TARGET")
        vswhere = Path(self.env["PROGRAMFILES(X86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
        require(vswhere.is_file(), "VSWHERE")
        vs = Path(self.run([vswhere, "-latest", "-version", "[17.0,18.0)",
                            "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                            "-property", "installationPath"]))
        require(vs.is_dir(), "VS_INSTALLATION")
        vctools = (vs / "VC/Auxiliary/Build/Microsoft.VCToolsVersion.default.txt").read_text().strip()
        vc = vs / "VC/Tools/MSVC" / vctools
        sdk = Path(self.env["PROGRAMFILES(X86)"]) / "Windows Kits/10"
        sdks = sorted((p for p in (sdk / "Lib").iterdir()
                       if (p / "um/x64/kernel32.lib").is_file()
                       and (p / "ucrt/x64/ucrt.lib").is_file()
                       and (sdk / "bin" / p.name / "x64/rc.exe").is_file()),
                      key=lambda p: tuple(map(int, p.name.split("."))))
        require(bool(sdks), "WINDOWS_SDK")
        sdkver = sdks[-1].name
        vcbin = vc / "bin/Hostx64/x64"
        require((vcbin / "link.exe").is_file() and (vcbin / "cl.exe").is_file(), "MSVC_X64")
        self.cargo_env = dict(self.env)
        self.cargo_env.update(
            RUSTC=str(self.rustc), CARGO_HOME=str(self.work / "cargo-home"),
            CARGO_TARGET_DIR=str(self.work / "cargo-target"), CARGO_BUILD_JOBS="2",
            CARGO_REGISTRIES_CRATES_IO_PROTOCOL="sparse", CARGO_NET_RETRY="0",
            CARGO_HTTP_TIMEOUT="120",
            PATH=os.pathsep.join(map(str, (vcbin, sdk / "bin" / sdkver / "x64", self.env["PATH"]))),
            LIB=os.pathsep.join(map(str, (vc / "lib/x64", sdk / "Lib" / sdkver / "ucrt/x64", sdk / "Lib" / sdkver / "um/x64"))),
            INCLUDE=os.pathsep.join(map(str, (vc / "include", sdk / "Include" / sdkver / "ucrt", sdk / "Include" / sdkver / "shared", sdk / "Include" / sdkver / "um", sdk / "Include" / sdkver / "winrt"))),
            CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_LINKER=str(vcbin / "link.exe"))
        emit("TOOLCHAIN", rust=version, cargo=self.run([self.cargo, "--version"]),
             msvc=vctools, sdk=sdkver, linker=identity(vcbin / "link.exe"))
        # Check every source pin against Git before expensive acquisitions.
        baseline = self.work / "projection-baseline"
        baseline.mkdir()
        self.run([GIT, "init", "--quiet"], cwd=baseline)
        self.run([GIT, "config", "--local", "core.autocrlf", "false"], cwd=baseline)
        self.run([GIT, "-c", "credential.helper=", "-c", "http.sslVerify=true", "fetch", "--quiet", "--depth=1", "--no-tags", "https://github.com/Sonkhe-Shongwe/PilotODIN.git", BASELINE], cwd=baseline, seconds=240)
        self.run([GIT, "checkout", "--quiet", "--detach", "FETCH_HEAD"], cwd=baseline)
        require(self.run([GIT, "rev-parse", "HEAD"], cwd=baseline) == BASELINE, "EARLY_BASELINE_HEAD")
        projection_changes(baseline, self.candidate)
        require(git_blob(self.candidate / "backend/dataset_publication.py") == "7e7b431af7f8d6e40e64c935bc44a9ecb95b997c", "EARLY_ENGINE_CORRECTION_PIN")
        for rel,before,after in (
            ("backend/report_charts.py","766f18caa5f154648cede680752336c9116fdf54","5b5ec3e4feea71f1d7cd9aaf3f1d265098daaef8"),
            ("backend/reports.py","54395f3bc9beb240551bb5c7c68678affaa8a64d","98174675a718ea2c22d4ea853ab0cac9490baa20"),
        ):
            require(git_blob(baseline/rel)==before and git_blob(self.candidate/rel)==after,"EARLY_REPORT_PROJECTION")
        emit("PRODUCTION_PROJECTION_ADMITTED", paths=len(PROJECTION))
    def admit_inputs(self):
        self.admit_toolchain()
        self.components.runtime_admission()
        self.model = self.work / MODEL_FILE
        metadata = self.work / "model-publisher.json"
        self.download("https://huggingface.co/api/models/" + MODEL_REPO + "/revision/" + MODEL_REV,
                      metadata, 2 * 1024**2, 120)
        publisher = json.loads(metadata.read_text(encoding="utf-8"))
        require(publisher.get("sha") == MODEL_REV
                and publisher.get("cardData", {}).get("license") == "apache-2.0"
                and MODEL_FILE in {x.get("rfilename") for x in publisher.get("siblings", [])},
                "MODEL_PUBLISHER_METADATA")
        self.apache = self.work / "Qwen3-Apache-2.0-LICENSE.txt"
        self.download("https://www.apache.org/licenses/LICENSE-2.0.txt", self.apache, 65536, 120)
        license_text = self.apache.read_text(encoding="utf-8")
        require("Apache License" in license_text and "Version 2.0, January 2004" in license_text
                and "END OF TERMS AND CONDITIONS" in license_text, "APACHE_NOTICE")
        require(self.download("https://huggingface.co/" + MODEL_REPO + "/resolve/" + MODEL_REV
                              + "/" + MODEL_FILE + "?download=true", self.model,
                              MODEL["bytes"], 900) == MODEL, "MODEL_PIN")
        with self.model.open("rb") as stream:
            require(stream.read(4) == b"GGUF", "MODEL_HEADER")
        emit("MODEL_CUSTODY", model=MODEL, revision=MODEL_REV, license="Apache-2.0", inference=False)

    def engine(self):
        result = self.components.engine()
        emit("FROZEN_CONTENT", **result["rights"])
        return result

    def frontend(self):
        return self.components.frontend()

    def runtime(self):
        return self.components.runtime()

    def verify_source(self, product, expected):
        require(self.run([GIT, "-C", product, "rev-parse", "HEAD"]) == expected, "PRODUCT_HEAD")
        expected_changes = {"M backend/dataset_publication.py"}
        if self.uninstrumented_kit:
            expected_changes.update({"M backend/analytics.py","M backend/reports.py","M backend/report_charts.py"})
            for rel,digest in (
                ("backend/report_charts.py","5b5ec3e4feea71f1d7cd9aaf3f1d265098daaef8"),
                ("backend/reports.py","98174675a718ea2c22d4ea853ab0cac9490baa20"),
            ):
                require(git_blob(product/rel)==digest,"REPORT_CORRECTION_IDENTITY")
            require(git_blob(product / "backend/analytics.py") == "c59f9e104bedbe6283c6a2be92d4e34cf8ad01ea",
                    "ANALYTICS_CORRECTION_IDENTITY")
        actual_changes = self.run([GIT, "-C", product, "status", "--porcelain", "--untracked-files=no"]).splitlines()
        require(len(actual_changes) == len(expected_changes) and
                {line.strip() for line in actual_changes} == expected_changes, "ENGINE_CORRECTION_SCOPE")
        require(git_blob(product / "backend/dataset_publication.py") == "7e7b431af7f8d6e40e64c935bc44a9ecb95b997c", "ENGINE_CORRECTION_IDENTITY")
        projection_changes(product, self.candidate)

    def resources(self, runtime_identity):
        root = self.runner / (OP + "-runtime")
        source = root / "src"
        require(self.run([GIT, "-C", source, "rev-parse", "HEAD"]) == RUNTIME_REV, "RUNTIME_SOURCE")
        mit = source / "LICENSE"
        require(git_blob(mit) == MIT_BLOB, "RUNTIME_LICENSE_PIN")
        notes = self.work / "THIRD-PARTY-SOURCES.txt"
        notes.write_text(
            "PilotODIN disposable development only; no redistribution or inference.\n"
            "Model: " + MODEL_REPO + " @ " + MODEL_REV + "\n"
            "Original model: Qwen/Qwen3-1.7B; publisher declares Apache-2.0.\n"
            "GGUF SHA-256: " + MODEL["sha256"] + "\n"
            "Runtime: ggml-org/llama.cpp @ " + RUNTIME_REV + " (MIT); hardened static backend.\n"
            "Toolchain: llvm-mingw 20261202, UCRT x86_64; runtime recipe verifies linked archives.\n",
            encoding="utf-8")
        notice_files = {"llama.cpp-MIT-LICENSE.txt": mit,
                        "Qwen3-Apache-2.0-LICENSE.txt": self.apache,
                        "THIRD-PARTY-SOURCES.txt": notes}
        extra = self.work / "runtime-third-party-notices.txt"
        paths = [source / p for p in ("licenses/LICENSE-jsonhpp", "vendor/cpp-httplib/LICENSE",
                 "vendor/hash/xxhash/LICENSE", "vendor/hash/rotate-bits/LICENSE.md",
                 "vendor/hash/sha256/LICENSE")]
        tc = root / "llvm/llvm-mingw-20261202-ucrt-x86_64"
        paths += [tc / p for p in ("LICENSE.TXT", "x86_64-w64-mingw32/share/mingw32/COPYING",
                  "x86_64-w64-mingw32/share/mingw32/COPYING.MinGW-w64.txt",
                  "x86_64-w64-mingw32/share/mingw32/COPYING.MinGW-w64-runtime.txt")]
        with extra.open("xb") as out:
            for p in paths:
                require(p.is_file() and 0 < p.stat().st_size <= 2*1024**2, "RUNTIME_NOTICE")
                out.write(("\n===== " + p.relative_to(root).as_posix() + " =====\n").encode())
                out.write(p.read_bytes())
        notice_files[extra.name] = extra
        expected = {"runtime_profile": "static-b12864", "model": MODEL,
                    "server": runtime_identity, "dlls": {},
                    "notices": {k: identity(v) for k, v in notice_files.items()}}
        sys.path.insert(0, str(self.candidate))
        assets = importlib.import_module("desktop.verify_inference_assets")
        return self.model, notice_files, expected, assets

    def compile_and_verify(self, product, manifest):
        crate = product / "frontend/src-tauri"
        lock = crate / "Cargo.lock"
        require(git_blob(lock) == LOCK, "CARGO_LOCK")
        packages = tomllib.loads(lock.read_text(encoding="utf-8"))["package"]
        for p in packages:
            if "source" in p:
                require(p["source"] == "registry+https://github.com/rust-lang/crates.io-index"
                        and re.fullmatch("[0-9a-f]{64}", p.get("checksum", "")), "CARGO_REGISTRY_PIN")
        self.run([self.cargo, "fetch", "--locked", "--target", TARGET], cwd=crate,
                 seconds=900, env=self.cargo_env)
        require(git_blob(lock) == LOCK and all(identity(Path(p)) == d for p,d in self.rust_identity.items()),
                "BUILD_INPUT_DRIFT")
        self.cargo_env["CARGO_NET_OFFLINE"] = "true"
        self.cargo_env = private_compile_environment(self.cargo_env, self.uninstrumented_kit)
        emit("WITNESS_BUILD_SCOPE", diagnostic_only=not self.uninstrumented_kit,
             production_profile=True, release_qualified=False)
        self.run([self.cargo, "build", "--frozen", "--release", "--target", TARGET,
                  "--features", "tauri/custom-protocol", "--bin", "pilotodin-desktop"],
                 cwd=crate, seconds=3600, native=True, env=self.cargo_env)
        require(git_blob(lock) == LOCK, "CARGO_LOCK_DRIFT")
        if self.uninstrumented_kit:
            # Production assets staged; only the generated library test copy gets
            # the verified v6 manifest. Never patch or launch the product binary.
            release_root = Path(self.cargo_env["CARGO_TARGET_DIR"]) / TARGET / "release"
            production_exe = release_root / "pilotodin-desktop.exe"
            production_hash = stage_cargo_binary(production_exe, self.work / "desktop-before-test.exe",
                                                 Path(self.cargo_env["CARGO_TARGET_DIR"]))
            output = self.run([self.cargo,"test","--frozen","--release","--target",TARGET,
                               "--features","tauri/custom-protocol","--lib","--no-run",
                               "--message-format=json"],cwd=crate,seconds=1200,native=True,env=self.cargo_env)
            rows = []
            for line in output.splitlines():
                if line.startswith("{"):
                    row = json.loads(line)
                    if (row.get("reason")=="compiler-artifact"
                            and row.get("target",{}).get("name")=="pilotodin_desktop"
                            and row.get("profile",{}).get("test") is True and row.get("executable")):
                        rows.append(row["executable"])
            require(len(set(rows))==1,"TEST_EXECUTABLE_COUNT")
            original = Path(rows[0]).resolve(strict=True)
            require(original.is_relative_to(Path(self.cargo_env["CARGO_TARGET_DIR"]))
                    and original.is_file() and re.fullmatch(r"pilotodin_desktop-[a-f0-9]+\.exe",original.name)
                    and original != production_exe,"TEST_EXECUTABLE_SCOPE")
            original_hash = identity(original)
            script = self.candidate / "qa/p4_production_kit/rapid_native_test_manifest.ps1"
            output = self.run([self.pwsh,"-NoProfile","-NonInteractive","-File",script,
                               "-Root",self.work,"-Original",original],cwd=crate,seconds=180,
                              native=True,env=self.cargo_env)
            require("PDP_NATIVE_TEST_MANIFEST_TERMINAL_PASS" in output
                    and "C1-FIXTURE-MANIFEST-V6-VERIFIED" in output,"TEST_MANIFEST_RECEIPT")
            for module, count, ignored in (("dataset_file::tests",4,1),
                                            ("report_file::tests",9,0),
                                            ("desktop_profile::tests",6,0)):
                matches = re.findall(r"^PDP_AFFECTED_NATIVE_TEST_PASS "+re.escape(module)+
                                     r" passed=(\d+) ignored=(\d+)\s*$",output,re.M)
                require(matches==[(str(count),str(ignored))],"FULL_CRATE_TEST_SCOPE")
                emit("PDP_FULL_CRATE_TEST_PASS",module=module,passed=count,ignored=ignored)
            require(identity(original)==original_hash and git_blob(lock)==LOCK,"POST_TEST_IDENTITY_DRIFT")
            emit("PDP_NATIVE_MANIFEST_VERIFIED",original=original_hash,
                 ordinary_tests=19,ignored=1)
        release = Path(self.cargo_env["CARGO_TARGET_DIR"]) / TARGET / "release"
        exe = release / "pilotodin-desktop.exe"
        require(exe.is_file(), "DESKTOP_BINARY_MISSING")
        copies = [(crate / "binaries/pilotodin-engine-x86_64-pc-windows-msvc.exe", release / "pilotodin-engine.exe"),
                  (crate / "binaries/pilotodin-inference-x86_64-pc-windows-msvc.exe", release / "pilotodin-inference.exe")]
        for folder in ("models", "licenses"):
            (release / folder).mkdir(exist_ok=True)
            copies.extend((p, release / folder / p.name) for p in (crate / "resources" / folder).iterdir())
        for src, dst in copies:
            if dst.exists():
                require(identity(src) == identity(dst), "BUILT_RESOURCE_DRIFT")
            else:
                copy_exact(src, dst, identity(src))
        require(not (release / "bundle").exists(), "UNEXPECTED_INSTALLER")
        launch = self.work / "desktop-launch"
        launch.mkdir()
        launch_exe = launch / exe.name
        binary = stage_cargo_binary(exe, launch_exe, Path(self.cargo_env["CARGO_TARGET_DIR"]))
        if self.uninstrumented_kit:
            require(binary==production_hash,"PRODUCTION_BINARY_POST_TEST_DRIFT")
            emit("PDP_PRODUCTION_BINARY_UNCHANGED", identity=binary)
        for _, built in copies:
            dst = launch / built.relative_to(release)
            dst.parent.mkdir(parents=True, exist_ok=True)
            copy_exact(built, dst, identity(built))
        emit("DESKTOP_BUILD_PASS", binary=binary, locked=True, release=True,
             identifier="com.pilotodin.studio", inference=False, installer=False,
             diagnostic_witness=not self.uninstrumented_kit)
        # Independently hash every staged launch file against its source.
        launch_inventory = {}
        for src, built in copies:
            rel = built.relative_to(release)
            actual = identity(launch / rel)
            require(actual == identity(src), "LAUNCH_RESOURCE_DRIFT")
            launch_inventory[rel.as_posix()] = actual
        require(identity(launch_exe) == binary, "LAUNCH_BINARY_DRIFT")
        require(not (launch / "llama-runtime").exists(), "STATIC_PRIVATE_RUNTIME_PRESENT")
        emit("PRODUCTION_PROFILE_KIT_PASS", binary=binary, resources=launch_inventory,
             desktop_launched=False, inference=False, installer=False, redistribution=False,
             diagnostic_witness=not self.uninstrumented_kit)
        # Private notice evidence stays outside the inference verifier's exact resources.
        rights_root = self.runner / (OP + "-engine") / "engine/rights-evidence"
        rights = json.loads((rights_root / "inventory.json").read_text(encoding="utf-8"))
        require(rights["engine"] == launch_inventory["pilotodin-engine.exe"], "LAUNCH_RIGHTS_IDENTITY")
        evidence = launch / "third-party-review"
        evidence.mkdir()
        for row in rights["notices"]:
            copy_exact(rights_root / row["file"], evidence / row["file"],
                       {k: row[k] for k in ("bytes", "sha256")})
        copy_exact(rights_root / "inventory.json", evidence / "inventory.json",
                   identity(rights_root / "inventory.json"))
        emit("PRIVATE_NOTICE_HANDOFF", files=len(rights["notices"]), redistribution=False)
        if self.uninstrumented_kit:
            # Compile-only private candidate. Do not run the diagnostic journey
            # against an uninstrumented binary or imply rights/admission.
            from engine_openmp_selection import verify_frozen_assets
            locked = verify_frozen_assets(rights["contents"]["assets"])
            emit("UNINSTRUMENTED_PRIVATE_KIT_BUILT", binary=binary, resources=launch_inventory,
                 locked_openmp=locked, desktop_launched=False, redistribution=False,
                 production_admitted=False, formal_credit=0)
            return {"binary": binary, "scope": "UNINSTRUMENTED_PRIVATE_KIT_BUILD_ONLY",
                    "inference": False, "desktop_launched": False, "redistribution": False}
        output = self.run([self.pwsh, "-NoProfile", "-NonInteractive", "-File",
                           self.candidate / "qa/p4_production_kit/rapid_responsiveness.ps1",
                           "-Exe", launch_exe, "-Scratch", self.work,
                           "-AuditPython", sys.executable,
                           "-AuditScript", self.candidate / "qa/p4_production_kit/rapid_quality_audit.py"],
                          seconds=900, native=True)
        require("RAPID_SMOKE_JOURNEY_PASS" in output and "RAPID_SMOKE_EXACT_PATH_SETTLED" in output
                and "RAPID_SMOKE_EXPORT_CANCEL_PASS" in output and "RAPID_SMOKE_EXPORT_CSV_SAVED" in output
                and "RAPID_SMOKE_EXPORT_XLSX_SAVED" in output, "NATIVE_QUALITY_JOURNEY_CONTRACT")
        require(identity(launch_exe) == binary, "LAUNCH_BINARY_DRIFT")
        emit("PRODUCTION_PROFILE_JOURNEY_PASS", startup=True, import_profile=True,
             quality_versions=True, native_exports=True, close_reopen=True, exact_path_settled=True,
             independent_full_descendant_settlement=False, inference=False, installer=False,
             redistribution=False)
        return {"binary": binary, "scope": "unpackaged production-profile analytics Quality approval/cancel/undo/restore/export and close/reopen", "inference": False}

    def settle(self, roots, result):
        # Do not delete profiles or foreign data. Provider owns runner teardown.
        emit("RESULT", **result, scratch="disposable runner; no output transfer", formal_credit=0)

if __name__ == "__main__":
    runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    handoff_probe(runner / "rapid-handoff-preflight")
    assemble(runner, ROOT, Binding(ROOT, runner))
