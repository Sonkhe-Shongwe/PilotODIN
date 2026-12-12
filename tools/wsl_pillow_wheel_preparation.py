"""Held source-only WSL Pillow wheel preparation primitives.

No CLI activation, subprocess, network, installation or authority grant.
The caller must bind the verified WSL environment, licence disposition,
private scratch, journal, bounded runner and original admission checks
before using these functions. The original hosted builder remains unchanged.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import stat
import zipfile
from email.parser import BytesParser

PILLOW_COMMIT = "35a4496add72b26df649238d84a5be55a0b264ef"
REGISTRY_COMMIT = "ba33ef1a2fb3c6519e819cd767bb8fd1677f1323"
STATUS_SHA256 = "5be6e1e3bde13e619e5646ac18ac061b2588466a610013f7127f014c67ab0c7a"
LOCK_BLOB = "736a27560eccd492d817ccf26c56d3f0836c6ee4"
OLD_WHEEL_SHA = "1efce33464fee627feb788b97b6c709203b7eaa13a72c5226f3c2a51d08a714d"
FEATURES = ("jpeg", "zlib", "freetype", "tiff", "lcms", "webp",
            "jpeg2000", "avif", "raqm")
ROOT_KEYS = ("AVIF_ROOT", "JPEG_ROOT", "JPEG2K_ROOT", "TIFF_ROOT",
             "ZLIB_ROOT", "FREETYPE_ROOT", "HARFBUZZ_ROOT", "FRIBIDI_ROOT",
             "WEBP_ROOT", "LCMS_ROOT")
HELD_MACROS = {"ax_compare_version.m4", "xcb_util_common.m4",
               "xcb_util_m4_with_include_path.m4"}
MAX_WHEEL = 128 * 1024**2
MAX_EXPANDED = 512 * 1024**2


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_native_status(data, parse_status):
    """Use the exact pinned serial worker parser, not a second graph schema."""
    need(sha(data) == STATUS_SHA256, "NATIVE_STATUS_PIN")
    core = parse_status(data)
    need(len(core) == 40, "NATIVE_GRAPH")
    need(core.get(("brotli", "pilotodin-x64-linux")) == "1.2.1", "BROTLI_PIN")
    return core


def native_projection_plan(prefix):
    """Read-only inventory of a minimal include/lib projection.

    Do not copy share/xorg/aclocal, tools, buildtrees, source archives,
    registry, host binaries or native package metadata into build scratch.
    Return relative paths and link targets; the eventual materializer must
    check identity/custody again and never mutate the original prefix.
    """
    prefix = Path(prefix)
    need(prefix.is_absolute() and prefix.resolve() == prefix, "PREFIX_PATH")
    rows = []
    total = 0
    for name in ("include", "lib"):
        root = prefix / name
        need(root.is_dir() and not root.is_symlink(), "PROJECTION_ROOT")
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(prefix)
            st = p.lstat()
            need(p.name not in HELD_MACROS and p.suffix.lower() != ".m4",
                 "MACRO_IN_PROJECTION")
            need(st.st_uid == os.getuid() and p.parent.resolve().is_relative_to(root),
                 "PROJECTION_CUSTODY")
            if stat.S_ISDIR(st.st_mode):
                need(not st.st_mode & 0o022, "PROJECTION_DIRECTORY_MODE")
                continue
            if stat.S_ISLNK(st.st_mode):
                target = os.readlink(p)
                need(not Path(target).is_absolute(), "PROJECTION_ABSOLUTE_LINK")
                dest = p.resolve(strict=True)
                need(dest.is_relative_to(root) and dest.is_file()
                     and dest.name not in HELD_MACROS and dest.suffix.lower() != ".m4",
                     "PROJECTION_LINK_ESCAPE")
                rows.append((rel.as_posix(), "link", target))
                continue
            need(stat.S_ISREG(st.st_mode) and not st.st_mode & 0o022,
                 "PROJECTION_FILE_CUSTODY")
            total += st.st_size
            need(total <= 1024**3 and len(rows) < 20000, "PROJECTION_LIMIT")
            with p.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            rows.append((rel.as_posix(), "file", digest))
    need(rows and len(rows) <= 20000, "PROJECTION_COUNT")
    return rows


def build_environment(builder, prefix, scratch):
    """Fresh explicit environment; no inherited credential or Git settings.

    Local prefix must be the separate verified projection. This is not an
    independent filesystem/network sandbox. No macro search path is added.
    """
    builder, prefix, scratch = map(Path, (builder, prefix, scratch))
    need(all(x.is_absolute() for x in (builder, prefix, scratch)), "ABSOLUTE_PATH")
    need(prefix.is_relative_to(scratch) and prefix != scratch, "PROJECTION_SCOPE")
    env = {
        "PATH": str(builder.parent) + ":/usr/bin:/bin",
        "HOME": str(scratch / "home"), "TMPDIR": str(scratch / "tmp"),
        "XDG_CACHE_HOME": str(scratch / "home"),
        "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8",
        "PIP_CONFIG_FILE": "/dev/null", "PIP_NO_INDEX": "1",
        "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_INPUT": "1",
        "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "file",
        "MAX_CONCURRENCY": "1", "CMAKE_BUILD_PARALLEL_LEVEL": "1",
        "INCLUDE": str(prefix / "include"), "CPATH": str(prefix / "include"),
        "LIB": str(prefix / "lib"), "LIBRARY_PATH": str(prefix / "lib"),
        "LD_LIBRARY_PATH": str(prefix / "lib"),
        "PKG_CONFIG_LIBDIR": str(prefix / "lib/pkgconfig"),
        "PKG_CONFIG_PATH": str(prefix / "lib/pkgconfig"),
    }
    env.update({key: str(prefix) for key in ROOT_KEYS})
    return env


def build_arguments(builder, raw_dir):
    args = [str(builder), "-I", "-B", "-m", "pip", "--isolated",
            "--disable-pip-version-check", "--no-input", "wheel",
            "--no-index", "--no-build-isolation", "--no-deps", "--no-cache-dir",
            "--wheel-dir", str(raw_dir)]
    for feature in FEATURES:
        args += ["-C", feature + "=enable"]
    return args + ["-C", "raqm=vendor", "-C", "imagequant=disable",
                   "-C", "platform-guessing=disable", "-C", "xcb=enable", "."]


def repair_arguments(builder, final_dir, raw_wheel):
    return [str(builder), "-I", "-B", "-m", "auditwheel", "repair",
            "--plat", "manylinux_2_39_x86_64", "-w", str(final_dir),
            str(raw_wheel)]


def assemble_notice(original, target_rows, read_notice):
    """Preserve original hosted ordering and complete target notice bodies.

    Empty xcb-util-m4 marker remains documented; this function does not
    determine whether the underlying macros or generated code are licensed.
    """
    need(blob(original) == "c011511a4ab6bd2bc901608e6b4c0fad95fc410f", "PILLOW_NOTICE")
    selected = sorted((x for x in target_rows
                       if x["package"].endswith(":pilotodin-x64-linux")),
                      key=lambda x: x["package"])
    names = [x["package"].split(":")[0] for x in selected]
    need(len(names) == 27 and len(set(names)) == 27
         and {"brotli", "freetype", "xcb-util-m4"} <= set(names), "NOTICE_SET")
    parts = [original]
    for row, name in zip(selected, names):
        data = read_notice(name)
        need(len(data) == row["bytes"] and sha(data) == row["sha256"], "NOTICE_PIN")
        need(bool(data) or name == "xcb-util-m4", "NOTICE_EMPTY")
        parts += [("\n\n===== " + name + " =====\n").encode(), data]
    return b"".join(parts)


def verify_repaired_wheel(path, expected_notice):
    path = Path(path)
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and not path.is_symlink()
         and 0 < st.st_size <= MAX_WHEEL, "WHEEL_CUSTODY")
    need(re.fullmatch(r"pillow-13\.1\.0\.dev0-cp311-cp311-manylinux_2_39_x86_64(?:\.[A-Za-z0-9_]+)*\.whl",
                      path.name), "WHEEL_FILENAME")
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        names = [x.filename for x in infos]
        need(len(names) <= 30000 and len(names) == len(set(names))
             and sum(x.file_size for x in infos) <= MAX_EXPANDED, "WHEEL_BOUNDS")
        for name in names:
            rel = Path(name)
            need(not rel.is_absolute() and ".." not in rel.parts
                 and "\\" not in name, "WHEEL_MEMBER_PATH")
            need(rel.name not in HELD_MACROS and rel.suffix.lower() != ".m4",
                 "MACRO_IN_WHEEL")
        metas = [n for n in names if n.endswith(".dist-info/METADATA")]
        need(len(metas) == 1 and archive.getinfo(metas[0]).file_size <= 2*1024**2,
             "WHEEL_METADATA")
        meta = metas[0]
        data = archive.read(meta)
        md = BytesParser().parsebytes(data)
        need(md["Name"].lower() == "pillow" and md["Version"] == "13.1.0.dev0"
             and md["License-Expression"] == "MIT-CMU", "WHEEL_METADATA")
        notice = meta.rsplit("/", 1)[0] + "/licenses/LICENSE"
        need(notice in names and archive.read(notice) == expected_notice
             and b"===== brotli =====" in expected_notice
             and b"===== freetype =====" in expected_notice, "WHEEL_NOTICE")
        libs = [n for n in names if ".so" in n.lower()
                and ("brotlidec" in n.lower() or "brotlicommon" in n.lower())]
        need(len(libs) == 2 and any("brotlidec" in x.lower() for x in libs)
             and any("brotlicommon" in x.lower() for x in libs), "WHEEL_BROTLI")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"filename": path.name, "bytes": st.st_size, "sha256": digest,
            "metadata_sha256": sha(data), "notice_sha256": sha(expected_notice),
            "bundled_brotli": libs}


def substitute_lock(raw, digest):
    """Only the exact old Pillow archive hash is replaced; original lock retained."""
    raw = raw.replace(b"\r\n", b"\n")
    need(blob(raw) == LOCK_BLOB, "LOCK_PIN")
    need(re.fullmatch(r"[0-9a-f]{64}", digest) and digest != OLD_WHEEL_SHA,
         "NEW_WHEEL_HASH")
    old = ("pillow==13.1.0.dev0 --hash=sha256:" + OLD_WHEEL_SHA).encode()
    need(raw.count(old) == 1 and raw.count(OLD_WHEEL_SHA.encode()) == 1,
         "LOCK_SUBSTITUTION")
    result = raw.replace(old, old.replace(OLD_WHEEL_SHA.encode(), digest.encode()))
    need(result.replace(digest.encode(), OLD_WHEEL_SHA.encode()) == raw,
         "LOCK_OTHER_BYTES")
    return result


if __name__ == "__main__":
    raise SystemExit("HELD_SOURCE_ONLY: no reviewed local execution binding")
