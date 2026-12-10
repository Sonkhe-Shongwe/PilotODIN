import os, re, shutil, stat
from pathlib import Path
from build import need

def remove_owned_builder_tree(root: Path) -> None:
    """Retry only read-only Git pack-file deletion in owned runner scratch."""
    runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    need(root == root.resolve(strict=True) and root.parent == runner and root != runner, "Cleanup scope")
    need(not getattr(root.lstat(), "st_file_attributes", 0) & 0x400, "Cleanup reparse point")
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
             and ((tuple(parts[-4:-1]) == (".git", "objects", "pack")
                   and re.fullmatch(r"pack-[0-9a-f]{40}\.(idx|pack|rev)", parts[-1]))
                  or (len(parts) >= 4 and tuple(parts[-4:-2]) == (".git", "objects")
                      and re.fullmatch(r"[0-9a-f]{2}", parts[-2])
                      and re.fullmatch(r"[0-9a-f]{38}", parts[-1]))), "Unexpected cleanup refusal")
        for parent in path.parents:
            if parent == runner:
                break
            need(not getattr(parent.lstat(), "st_file_attributes", 0) & 0x400,
                 "Cleanup reparse point")
        path.chmod(stat.S_IREAD | stat.S_IWRITE)
        func(path)
    shutil.rmtree(root, onerror=onerror)

