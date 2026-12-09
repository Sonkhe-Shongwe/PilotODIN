"""Build an internal Pillow wheel from pinned public upstream sources.

This is a build step, not a workflow or authority to activate one. It runs only
in a bound disposable GitHub runner with reviewed, prepared build tools and
fresh scratch. Keep the wheel and its notices inside that same job.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import time

PILLOW_SOURCE = "35a4496add72b26df649238d84a5be55a0b264ef"
VCPKG_SOURCE = "ba33ef1a2fb3c6519e819cd767bb8fd1677f1323"
VCPKG_TOOL = {
    "Windows": ("vcpkg.exe", 6836024, "191ee64b0887af80aad3eff6c5e888ab733d3ef2182885ed4747b4574c201834"),
    "Linux": ("vcpkg", 8639624, "8b10d43c1392a2d51622b1e439cb952289dcf56cbb595eb935847e79fe00d303"),
}
NATIVE_PORTS = [
    "brotli", "freetype", "harfbuzz", "fribidi", "libjpeg-turbo",
    "zlib", "libpng", "tiff", "lcms", "openjpeg", "libwebp",
    {"name": "libavif", "features": ["aom", "dav1d"]},
]
REQUIRED_FEATURES = (
    "jpeg", "zlib", "freetype", "tiff", "lcms", "webp", "jpeg2000", "avif", "raqm",
)
ROOT_KEYS = (
    "AVIF_ROOT", "JPEG_ROOT", "JPEG2K_ROOT", "TIFF_ROOT", "ZLIB_ROOT",
    "FREETYPE_ROOT", "HARFBUZZ_ROOT", "FRIBIDI_ROOT", "WEBP_ROOT", "LCMS_ROOT",
)
SECONDS = 3240


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def need(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def windows_zlib_import_alias(prefix: Path) -> bool:
    """Expose the pinned vcpkg zlib import library under a Pillow-recognised name."""
    lib = prefix / "lib"
    header = prefix / "include" / "zlib.h"
    original = lib / "libz.lib"
    alias = lib / "zlib.lib"
    for path in (header, original):
        st = path.lstat()
        need(stat.S_ISREG(st.st_mode) and not getattr(st, "st_file_attributes", 0) & 0x400
             and path.resolve() == path and st.st_size > 0, "Unexpected zlib build input")
    for existing in (lib / "z.lib", alias, lib / "zdll.lib"):
        need(not existing.exists() and not existing.is_symlink(), "Ambiguous zlib import library")
    with original.open("rb") as inp, alias.open("xb") as out:
        shutil.copyfileobj(inp, out)
    need(sha(original) == sha(alias), "zlib import alias identity mismatch")
    return True


def remove_owned_builder_tree(root: Path) -> None:
    """Retry only read-only Git pack-file deletion in owned runner scratch."""
    runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    root = root.resolve(strict=True)
    need(root != runner and root.is_relative_to(runner), "Cleanup scope")
    def onerror(func, name, exc_info):
        path = Path(name)
        if os.name != "nt" or func is not os.unlink or not isinstance(exc_info[1], PermissionError):
            raise exc_info[1]
        relative = path.relative_to(root)
        parts = relative.parts
        st = path.lstat()
        need(path.resolve() == path and stat.S_ISREG(st.st_mode)
             and getattr(st, "st_file_attributes", 0) & 1
             and not getattr(st, "st_file_attributes", 0) & 0x400
             and tuple(parts[-4:-1]) == (".git", "objects", "pack")
             and path.suffix in (".idx", ".pack", ".rev"), "Unexpected cleanup refusal")
        for parent in path.parents:
            if parent == runner:
                break
            need(not getattr(parent.lstat(), "st_file_attributes", 0) & 0x400,
                 "Cleanup reparse point")
        path.chmod(stat.S_IREAD | stat.S_IWRITE)
        func(path)
    shutil.rmtree(root, onerror=onerror)


def build(source: Path, registry: Path, workspace: Path) -> Path:
    host = platform.system()
    need(os.environ.get("GITHUB_ACTIONS") == "true" and host == "Windows",
         "Disposable GitHub runner required")
    need(sys.version_info[:2] == (3, 11) and platform.machine().lower() in ("amd64", "x86_64"),
         "CPython 3.11 x64 required")
    runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    source, registry, workspace = (p.resolve() for p in (source, registry, workspace))
    need(all(p.is_relative_to(runner) and p != runner for p in (source, registry, workspace)),
         "All build inputs and outputs must be in runner-owned scratch")
    need(len({source, registry, workspace}) == 3 and
         not any(x.is_relative_to(y) for x in (source, registry, workspace)
                 for y in (source, registry, workspace) if x != y),
         "Build directories must be separate")
    need(not workspace.exists(), "Fresh build workspace required")
    for checkout, expected in ((source, PILLOW_SOURCE), (registry, VCPKG_SOURCE)):
        actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True, timeout=20).strip()
        need(actual == expected, "Upstream checkout identity mismatch")
        status = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"],
                                         cwd=checkout, text=True, timeout=20)
        need(not status.strip(), "Tracked upstream source is modified")
    need(json.loads((source / ".github/dependencies.json").read_text())["brotli"] == "1.2.1",
         "Unexpected Pillow Brotli source pin")
    need(json.loads((registry / "ports/brotli/vcpkg.json").read_text())["version"] == "1.2.1",
         "Unexpected vcpkg Brotli source pin")
    name, size, digest = VCPKG_TOOL[host]
    tool = registry / name
    need(tool.is_file() and not tool.is_symlink() and tool.stat().st_size == size and sha(tool) == digest,
         "vcpkg executable identity mismatch")
    workspace.mkdir()
    (workspace / 'downloads').mkdir()
    deadline = time.monotonic() + SECONDS
    env = dict(os.environ)
    for key in list(env):
        if key.upper().startswith(("PIP_", "VCPKG_", "PYTHONPATH", "PYTHONHOME")):
            env.pop(key)
    env.update(VCPKG_DISABLE_METRICS="1", VCPKG_BINARY_SOURCES="clear",
               VCPKG_MAX_CONCURRENCY="2", VCPKG_DOWNLOADS=str(workspace / "downloads"),
               PIP_CONFIG_FILE=os.devnull, PIP_NO_INDEX="1",
               PIP_DISABLE_PIP_VERSION_CHECK="1", MAX_CONCURRENCY="2")
    def run(argv, cwd=workspace):
        remaining = int(deadline - time.monotonic())
        need(remaining > 0, "Pillow build time budget exhausted")
        stage = "vcpkg" if argv[0] == tool else ("wheel" if "wheel" in argv else "repair")
        print("PILLOW_NATIVE_STEP", stage, "START", flush=True)
        try:
            subprocess.run([str(x) for x in argv], cwd=cwd, env=env, check=True, timeout=remaining)
        except subprocess.CalledProcessError as exc:
            print("PILLOW_NATIVE_STEP", stage, "EXIT", exc.returncode, flush=True)
            raise
        except subprocess.TimeoutExpired:
            print("PILLOW_NATIVE_STEP", stage, "TIMEOUT", flush=True)
            raise
        print("PILLOW_NATIVE_STEP", stage, "PASS", flush=True)

    manifest = workspace / "manifest"
    manifest.mkdir()
    triplets = workspace / "triplets"
    triplets.mkdir()
    installed = workspace / "installed"
    target = "pilotodin-x64-" + host.lower()
    triplet = ("set(VCPKG_TARGET_ARCHITECTURE x64)\n"
               "set(VCPKG_CRT_LINKAGE dynamic)\n"
               "set(VCPKG_LIBRARY_LINKAGE dynamic)\n"
               "set(VCPKG_BUILD_TYPE release)\n")
    ports = list(NATIVE_PORTS)
    if host == "Linux":
        triplet += ("set(VCPKG_CMAKE_SYSTEM_NAME Linux)\n"
                    "set(VCPKG_FIXUP_ELF_RPATH ON)\n"
                    "set(X_VCPKG_FORCE_VCPKG_X_LIBRARIES ON)\n")
        ports.append("libxcb")
    (triplets / (target + ".cmake")).write_text(triplet, encoding="utf-8")
    (manifest / "vcpkg.json").write_text(json.dumps({
        "name": "pilotodin-dev-pillow-native", "version-string": "1",
        "builtin-baseline": VCPKG_SOURCE, "dependencies": ports,
    }), encoding="utf-8")
    if host == "Linux":
        nasm = Path(env["C5_NASM_PATH"])
        need(nasm.is_file() and not nasm.is_symlink() and nasm.resolve() == nasm
             and nasm.is_relative_to(runner) and shutil.which("nasm", path=env["PATH"]) == str(nasm)
             and sha(nasm) == env["C5_NASM_SHA256"], "Reviewed NASM binding drift")
    overlay = workspace / "overlay-ports"
    overlay.mkdir()
    port = registry / "ports" / "openjpeg"
    expected = {
        "pkgconfig.diff": "6fb3b0caa49bbac3dd140fb638f884d34c4dde81",
        "portfile.cmake": "c09bf7ec1ee19e046fc9a976e97200652a8d5cba",
        "third-party.diff": "4cc471bb6b7536810796134581b3799efc2f8a80",
        "usage": "52fbf29e8d6723b08e9d60d360cfa60d305a6eea",
        "vcpkg.json": "09dac1337e5415c9ebc3d758bb95bb92fa28f50b",
    }
    def blob(path):
        data = path.read_bytes()
        return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
    need(set(x.name for x in port.iterdir()) == set(expected), "Unexpected OpenJPEG port inventory")
    for name, digest in expected.items():
        item = port / name
        need(item.is_file() and not item.is_symlink() and blob(item) == digest, "OpenJPEG port preimage")
    dest = overlay / "openjpeg"
    shutil.copytree(port, dest)
    inputs = Path(__file__).resolve().parent
    for name, overlay_filename, digest in (
        ("portfile.PROPOSED.cmake", "portfile.cmake", "1e846c0f336680ac7a7fdf36ad81e2679bc99aa0"),
        ("openjpeg.diff", "pilotodin-osv-2025-219.diff", "1db1164e84eba072ba9e049502cf5c54dddf7fb0"),
    ):
        item = inputs / name
        need(blob(item) == digest, "Overlay input pin")
        (dest / overlay_filename).write_bytes(item.read_bytes())
    print("PILLOW_OVERLAY_PREPARED", "1e846c0f336680ac7a7fdf36ad81e2679bc99aa0", "1db1164e84eba072ba9e049502cf5c54dddf7fb0", flush=True)
    # Standard vcpkg port integrity, source hashes and immutable registry.
    run([tool, "install", "--triplet=" + target,
         "--host-triplet=" + ("x64-windows" if host == "Windows" else "x64-linux"),
         "--x-manifest-root=" + str(manifest), "--x-install-root=" + str(installed),
         "--overlay-triplets=" + str(triplets), "--overlay-ports=" + str(overlay), "--binarysource=clear", "--disable-metrics"])
    prefix = installed / target
    need((prefix / "include").is_dir() and (prefix / "lib").is_dir(), "Native build output missing")
    if host == "Windows":
        windows_zlib_import_alias(prefix)
        print("C5_SOURCE_ZLIB_IMPORT_ALIAS_VERIFIED", flush=True)
    # Preserve applicable notices in the job and include them with the built wheel.
    notices = sorted((prefix / "share").glob("*/copyright"))
    need({"brotli", "freetype", "openjpeg", "fribidi"}.issubset({x.parent.name for x in notices}), "Native licence notices missing")
    license_file = source / "LICENSE"
    with license_file.open("ab") as out:
        for notice in notices:
            out.write(("\n\n===== " + notice.parent.name + " =====\n").encode())
            out.write(notice.read_bytes())
    for key in ROOT_KEYS:
        env[key] = str(prefix)
    def prepend(key, value):
        env[key] = str(value) + (os.pathsep + env[key] if env.get(key) else "")
    prepend("INCLUDE", prefix / "include")
    prepend("LIB", prefix / "lib")
    prepend("CPATH", prefix / "include")
    prepend("LIBRARY_PATH", prefix / "lib")
    prepend("PKG_CONFIG_PATH", prefix / "lib" / "pkgconfig")
    prepend("PATH", prefix / "bin")
    if host == "Linux":
        prepend("LD_LIBRARY_PATH", prefix / "lib")
    raw = workspace / "raw-wheel"
    raw.mkdir()
    settings = [item for feature in REQUIRED_FEATURES for item in ("-C", feature + "=enable")]
    settings += ["-C", "raqm=vendor", "-C", "imagequant=disable",
                 "-C", "platform-guessing=disable", "-C",
                 "xcb=enable" if host == "Linux" else "xcb=disable"]
    # The builder Python environment must have its separately bound, locked
    # setuptools/pybind11/repair tools. Do not resolve build dependencies here.
    run([sys.executable, "-m", "pip", "wheel", "--no-index", "--no-build-isolation",
         "--no-deps", "--wheel-dir", raw, *settings, "."], cwd=source)
    wheels = list(raw.glob("pillow-13.1.0.dev0-cp311-cp311-*.whl"))
    need(len(wheels) == 1, "Expected one CP311 Pillow wheel")
    final = workspace / "wheelhouse"
    final.mkdir()
    if host == "Windows":
        run([sys.executable, "-m", "delvewheel", "repair", "--add-path", prefix / "bin",
             "-w", final, wheels[0]])
    else:
        run([sys.executable, "-m", "auditwheel", "repair", "--plat", "manylinux_2_39_x86_64",
             "-w", final, wheels[0]])
    candidates = list(final.glob("pillow-13.1.0.dev0-cp311-cp311-*.whl"))
    need(len(candidates) == 1, "Expected one repaired CP311 wheel")
    wheel = candidates[0]
    receipt = {
        "state": "BUILT_NOT_FUNCTIONALLY_VALIDATED",
        "pillow_source": PILLOW_SOURCE, "vcpkg_source": VCPKG_SOURCE,
        "filename": wheel.name, "bytes": wheel.stat().st_size, "sha256": sha(wheel),
        "notices": {x.parent.name: sha(x) for x in notices},
        "native_status": (installed / "vcpkg" / "status").read_text(encoding="utf-8"),
    }
    (workspace / "build-receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps({k: receipt[k] for k in ("state", "filename", "bytes", "sha256")}), flush=True)
    return wheel


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pillow-source", required=True, type=Path)
    parser.add_argument("--vcpkg-source", required=True, type=Path)
    parser.add_argument("--workspace", required=True, type=Path)
    args = parser.parse_args()
    build(args.pillow_source, args.vcpkg_source, args.workspace)
