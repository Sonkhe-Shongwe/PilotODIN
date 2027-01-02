"""Same-job upstream Pillow build and locked graph substitution, no distribution."""
from email.parser import BytesParser, Parser
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import zipfile

from . import pillow_source_build as build, profile_operations as operations
from . import python_stage as p, validation_witnesses as w

# Publisher PyPI file identities (only the builder environment).
COMMON = (
    ("setuptools", "84.2.1", "setuptools-84.2.1-py3-none-any.whl", "ef556dc6d6bb953bdfc52519a0059592c52b6e3b8ad51cf8256dffceb55b0610", "ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2"),
    ("pybind11", "3.1.0", "pybind11-3.1.0-py3-none-any.whl", "33fd8762f7ee3e4e4be6d1d846cffb4916dd9bb02b2f800d3603718a0efe494c", "b8488090f8acffbcb6b5d6a85571a6827a0a2981ffb75e5a0b27b87c4a6b7dd0"),
)
WINDOWS = (
    ("delvewheel", "1.13.2", "delvewheel-1.13.2-py3-none-any.whl", "e405ed05a24fb628232b68c4a0c701865bf0c2b3eb79cfbd14b1cde11c55edea", "acdb03e1d7040982db65e525065f08163e9dedad54eeb8c7038be61f76c08816"),
    ("pefile", "2024.8.26", "pefile-2024.8.26-py3-none-any.whl", "541612b82f791c7f50ddec566873d5bdd245baa1491bac11d15ffb98aecc8f8b", "76f8b485dcd3b1bb8166f1128d395fa3d87af26360c2358fb75b80019b957c6f"),
)
LINUX = (
    ("auditwheel", "6.8.1", "auditwheel-6.8.1-py3-none-any.whl", "52bd879d404d56e486dcbda0e83261c1f686eec67f6498d460f9955df96d365e", "9cc3a9038d970c843ede84c6ebd3d837350162f6bb1843c11bda8a5d6b5fe39a"),
    ("pyelftools", "0.33", "pyelftools-0.33-py3-none-any.whl", "462af9697576603dae937727827505a6126a066affb227034e77e6f9068910da", "f215ad5f47d3f1373a21496a6c9e0707c622840d0622f23ff7ce08678b020036"),
    ("patchelf", "0.17.2.4", "patchelf-0.17.2.4-py3-none-manylinux1_x86_64.manylinux_2_5_x86_64.musllinux_1_1_x86_64.whl", "7e19f7821ef31aab01fa7dc8ebe697ece88ec4f7a0fdd3155dab2dfee4b00e5c", "d9b35ebfada70c02679ad036407d9724ffe1255122ba4ac5e4be5868618a5689"),
)


def prepare(adapter, profile, reviewed):
    scratch = adapter.scratch
    work = scratch / "pillow-builder"
    work.mkdir()
    archives = work / "archives"
    archives.mkdir()
    env = dict(adapter.env)
    env["PATH"] = os.pathsep.join([env["PATH"], os.environ["PATH"]])
    for key in ("ProgramFiles", "ProgramFiles(x86)", "ProgramData", "NUMBER_OF_PROCESSORS",
                "PROCESSOR_IDENTIFIER", "SystemDrive", "CommonProgramFiles", "CommonProgramFiles(x86)"):
        if key in os.environ:
            env[key] = os.environ[key]
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
    # Review the exact PDFium notice routing before costly native compilation.
    from .notice_policy import primary_notice_candidates
    pdfium, = [r for r in profile["wheels"] if r["name"] == "pypdfium2"]
    decision = reviewed["archives"][pdfium["filename"]]
    operations.require_stage_use(reviewed, [pdfium])
    primary_notice_candidates(pdfium, decision, decision["required_notice_sha256"])
    print("C5_PDFIUM_NOTICE_PLAN_READY", flush=True)
    if os.name != "nt":
        from . import linux_build_preflight
        linux_build_preflight.prepare(adapter, work, env)
    curl = adapter.tools["curl"]
    def run(argv, cwd=work, seconds=120):
        return adapter.run(tuple(map(str, argv)), cwd=cwd, env=env, seconds=seconds)
    def download(url, path, digest, cap, redirect=False, exact=None):
        w.need(url.startswith(("https://files.pythonhosted.org/", "https://github.com/microsoft/vcpkg-tool/releases/download/2026-10-29/")), "BUILDER_URL")
        args = (curl, "--disable", "--silent", "--show-error", "--fail", "--proto", "=https",
                "--proto-redir", "=https", "--noproxy", "*", "--retry", "0", "--connect-timeout", "10",
                "--max-time", "120", "--max-filesize", str(cap), "--header", "Accept-Encoding: identity")
        args += ("--location", "--max-redirs", "1") if redirect else ("--max-redirs", "0")
        if os.name == "nt":
            args += ("--no-ssl-auto-client-cert",)
        run(args + ("--output", path, "--url", url), seconds=130)
        size = path.stat().st_size
        w.need(path.is_file() and not path.is_symlink() and 0 < size <= cap and
               (exact is None or size == exact) and build.sha(path) == digest, "BUILDER_INPUT_IDENTITY")
        print("C5_BUILDER_INPUT", path.name, size, digest, flush=True)

    pip = profile["pip"]
    pip_path = archives / pip["filename"]
    download(pip["url"], pip_path, pip["sha256"], pip["bytes"], exact=pip["bytes"])
    operations.verify_staged_archive(pip_path, pip, reviewed["archives"][pip["filename"]])
    builder = p.bootstrap_python(adapter.tools["interpreter"], pip_path, profile,
                                 reviewed["archives"][pip["filename"]]["wheel_expectation"]["metadata_sha256"],
                                 work, env, adapter.run)
    packaging, = [row for row in profile["wheels"] if row["name"] == "packaging"]
    pkg_path = archives / packaging["filename"]
    download(packaging["url"], pkg_path, packaging["sha256"], packaging["bytes"], exact=packaging["bytes"])
    operations.verify_staged_archive(pkg_path, packaging, reviewed["archives"][pkg_path.name])
    rows = COMMON + (WINDOWS if os.name == "nt" else LINUX)
    lines = ["packaging==" + packaging["version"] + " --hash=sha256:" + packaging["sha256"]]
    for name, version, filename, blob, digest in rows:
        url = "https://files.pythonhosted.org/packages/" + blob[:2] + "/" + blob[2:4] + "/" + blob[4:] + "/" + filename
        download(url, archives / filename, digest, 2 * 1024**2)
        lines.append(name + "==" + version + " --hash=sha256:" + digest)
    lock = work / "builder-lock.txt"
    lock.write_text("\n".join(lines) + "\n", encoding="ascii")
    run((builder, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check",
         "--no-input", "install", "--no-index", "--no-deps", "--only-binary=:all:",
         "--require-hashes", "--no-cache-dir", "--find-links", archives, "-r", lock), seconds=180)
    run((builder, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check", "check"))
    env["PATH"] = str(builder.parent) + os.pathsep + env["PATH"]
    def checkout(repository, commit, dest):
        dest.mkdir()
        run((adapter.tools["git"], "init", "--quiet"), cwd=dest)
        run((adapter.tools["git"], "config", "--local", "core.autocrlf", "false"), cwd=dest)
        run((adapter.tools["git"], "-c", "credential.helper=", "-c", "http.sslVerify=true",
             "fetch", "--quiet", "--depth=1", "--no-tags",
             "https://github.com/" + repository + ".git", commit), cwd=dest, seconds=240)
        run((adapter.tools["git"], "checkout", "--quiet", "--detach", "FETCH_HEAD"), cwd=dest)
        w.need(run((adapter.tools["git"], "rev-parse", "HEAD"), cwd=dest).decode().strip() == commit,
               "BUILDER_SOURCE_IDENTITY")
    pillow_src, registry = work / "pillow", work / "vcpkg"
    checkout("python-pillow/Pillow", build.PILLOW_SOURCE, pillow_src)
    checkout("microsoft/vcpkg", build.VCPKG_SOURCE, registry)
    host = "Windows" if os.name == "nt" else "Linux"
    name, size, digest = build.VCPKG_TOOL[host]
    tool = registry / name
    asset = "vcpkg.exe" if os.name == "nt" else "vcpkg-glibc"
    download("https://github.com/microsoft/vcpkg-tool/releases/download/2026-10-29/" + asset,
             tool, digest, size, redirect=True, exact=size)
    if os.name != "nt":
        tool.chmod(0o700)
    output = work / "native-build"
    adapter.run((str(builder), "-B", "-m", "qa.c5_managed_dev.pillow_source_build",
                 "--pillow-source", str(pillow_src), "--vcpkg-source", str(registry),
                 "--workspace", str(output)), cwd=w.ROOT, env=env, seconds=3300, source_build=True)
    built = json.loads((output / "build-receipt.json").read_text(encoding="utf-8"))
    wheel = output / "wheelhouse" / built["filename"]
    w.need(wheel.parent == output / "wheelhouse" and wheel.is_file() and not wheel.is_symlink()
           and 0 < wheel.stat().st_size == built["bytes"] <= p.MAX_WHEEL
           and build.sha(wheel) == built["sha256"], "SOURCE_WHEEL_IDENTITY")
    records = [Parser().parsestr(x) for x in built["native_status"].split("\n\n") if x.strip()]
    target = "pilotodin-x64-" + host.lower()
    core = [x for x in records if x.get("Package") == "brotli" and x.get("Architecture") == target and not x.get("Feature")]
    w.need(len(core) == 1 and core[0].get("Version") == "1.2.1" and core[0].get("Status") == "install ok installed",
           "SOURCE_BROTLI_VERSION")
    w.need(any(x.get("Package") == "freetype" and x.get("Architecture") == target and x.get("Feature") == "brotli"
               and x.get("Status") == "install ok installed" for x in records), "SOURCE_FREETYPE_BROTLI")
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        w.need(len(names) == len(set(names)) and sum(x.file_size for x in archive.infolist()) <= 512*1024**2,
               "SOURCE_WHEEL_BOUNDS")
        meta, = [n for n in names if n.endswith(".dist-info/METADATA")]
        metadata = archive.read(meta)
        md = BytesParser().parsebytes(metadata)
        w.need(md["Name"].lower() == "pillow" and md["Version"] == "13.1.0.dev0" and
               md["License-Expression"] == "MIT-CMU", "SOURCE_WHEEL_METADATA")
        primary, = [n for n in names if n == meta.rsplit("/",1)[0] + "/licenses/LICENSE"]
        notice = archive.read(primary)
        w.need(notice == (pillow_src / "LICENSE").read_bytes() and b"===== brotli =====" in notice
               and b"===== freetype =====" in notice, "SOURCE_WHEEL_NOTICES")
        native = [n for n in names if ("brotlidec" in n.lower() or "brotlicommon" in n.lower())
                  and (n.lower().endswith(".dll") if os.name == "nt" else ".so" in n.lower())]
        w.need(len(native) == 2 and any("brotlidec" in x.lower() for x in native)
               and any("brotlicommon" in x.lower() for x in native), "SOURCE_BROTLI_BUNDLED")
    old, = [row for row in profile["wheels"] if row["name"] == "pillow"]
    original_lock = p.check_lock((w.ROOT / "backend/locks" / (profile["id"] + ".txt")).read_bytes(), profile)
    old_name, old_sha = old["filename"], old["sha256"]
    decision = reviewed["archives"].pop(old_name)
    # Existing internal-use scope, separate measured identity for source-built bytes.
    old.update(filename=wheel.name, bytes=built["bytes"], sha256=built["sha256"],
               metadata_sha256=hashlib.sha256(metadata).hexdigest(),
               url="file:///same-job-source-build/" + wheel.name, transport="PILLOW_SAME_JOB_SOURCE_BUILD")
    decision.update(sha256=old["sha256"], expected_primary_notice_sha256=hashlib.sha256(notice).hexdigest(),
                    scope="Pinned official source, vcpkg hash-verified native inputs, Brotli 1.2.1, notices retained; internal synthetic development only; no redistribution.",
                    evidence=[build.PILLOW_SOURCE, build.VCPKG_SOURCE])
    reviewed["archives"][wheel.name] = decision
    operations.verify_staged_archive(wheel, old, decision)
    runtime_lock = original_lock.replace(old_sha.encode(), old["sha256"].encode())
    w.need(original_lock.count(old_sha.encode()) == 1, "SOURCE_LOCK_SUBSTITUTION")
    profile["wheel_lock_blob"] = w.blob(runtime_lock)
    p.check_lock(runtime_lock, profile)
    bounds = profile["application_bounds"]
    bounds.update(body_bytes=sum(row["bytes"] for row in [profile["pip"], *profile["wheels"], *profile["fonts"], *profile["npm_archives"]]),
                  requests=83, publisher_response_max_bytes=0)
    # Retain selected inputs only; no new package download or cross-job custody.
    local = scratch / "source-built-inputs"
    local.mkdir()
    for item in (wheel, pip_path, pkg_path):
        shutil.copyfile(item, local / item.name)
    adapter.local_wheels = {item.name: local / item.name for item in (wheel, pip_path, pkg_path)}
    adapter.runtime_lock = runtime_lock
    adapter.rows = {row["filename"]: row for row in [profile["pip"], *profile["wheels"], *profile["fonts"], *profile["npm_archives"]]}
    print("C5_SOURCE_WHEEL_BOUND", wheel.name, old["bytes"], old["sha256"], old["metadata_sha256"],
          decision["expected_primary_notice_sha256"], flush=True)
    build.remove_owned_builder_tree(work)
    return hashlib.sha256(json.dumps({"original_disposition": adapter.disposition_sha, "built": old,
                                       "notice": decision["expected_primary_notice_sha256"],
                                       "source": build.PILLOW_SOURCE, "registry": build.VCPKG_SOURCE},
                                      sort_keys=True).encode()).hexdigest()


def check_installed(python, scratch, env, run):
    code = """import os,sys,pathlib,ctypes
from PIL import features
required=['jpg','zlib','freetype2','libtiff','littlecms2','webp','jpg_2000','avif','raqm','fribidi','harfbuzz']
if os.name!='nt': required.append('xcb')
if not all(features.check(x) for x in required) or features.check('libimagequant') or features.version('freetype2')!='2.15.0':
    raise RuntimeError('Pillow feature or FreeType mismatch')
root=pathlib.Path(sys.prefix).resolve()
libs=[p for p in root.rglob('*') if p.is_file() and 'brotlidec' in p.name.lower() and (p.suffix.lower()=='.dll' if os.name=='nt' else '.so' in p.name)]
if len(libs)!=1: raise RuntimeError('Brotli decoder not unique')
lib=libs[0].resolve()
if os.name=='nt':
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.GetModuleHandleW.argtypes=[ctypes.c_wchar_p]
    k.GetModuleHandleW.restype=ctypes.c_void_p
    if not k.GetModuleHandleW(str(lib)): raise RuntimeError('Brotli decoder not loaded from wheel')
else:
    if not any(line.rstrip().endswith(str(lib)) for line in pathlib.Path('/proc/self/maps').read_text().splitlines()):
        raise RuntimeError('Brotli decoder not loaded from wheel')
decoder=ctypes.CDLL(str(lib))
decoder.BrotliDecoderVersion.restype=ctypes.c_uint32
if decoder.BrotliDecoderVersion()!=((1<<24)|(2<<12)|1): raise RuntimeError('Brotli decoder version mismatch')
print('C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK')
"""
    raw = run((str(python), "-I", "-B", "-c", code), cwd=scratch, env=env, seconds=60)
    w.need(raw.decode().strip() == "C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK", "SOURCE_PILLOW_RUNTIME")
    print("C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK", flush=True)
