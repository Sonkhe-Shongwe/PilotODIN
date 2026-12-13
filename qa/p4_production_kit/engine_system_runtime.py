"""Private Windows engine packaging: exact OS-runtime TOC selection.
No redistribution decision, no OpenMP replacement and no installer use.
"""
import ast
import ctypes
import json
from pathlib import Path, PureWindowsPath
import sys

# Exact operation74 residual names, excluding VCOMP140.DLL.
OS_RUNTIME = frozenset([
    "api-ms-win-core-console-l1-1-0.dll",
    "api-ms-win-core-datetime-l1-1-0.dll",
    "api-ms-win-core-debug-l1-1-0.dll",
    "api-ms-win-core-errorhandling-l1-1-0.dll",
    "api-ms-win-core-fibers-l1-1-0.dll",
    "api-ms-win-core-fibers-l1-1-1.dll",
    "api-ms-win-core-file-l1-1-0.dll",
    "api-ms-win-core-file-l1-2-0.dll",
    "api-ms-win-core-file-l2-1-0.dll",
    "api-ms-win-core-handle-l1-1-0.dll",
    "api-ms-win-core-heap-l1-1-0.dll",
    "api-ms-win-core-interlocked-l1-1-0.dll",
    "api-ms-win-core-kernel32-legacy-l1-1-1.dll",
    "api-ms-win-core-libraryloader-l1-1-0.dll",
    "api-ms-win-core-localization-l1-2-0.dll",
    "api-ms-win-core-memory-l1-1-0.dll",
    "api-ms-win-core-namedpipe-l1-1-0.dll",
    "api-ms-win-core-processenvironment-l1-1-0.dll",
    "api-ms-win-core-processthreads-l1-1-0.dll",
    "api-ms-win-core-processthreads-l1-1-1.dll",
    "api-ms-win-core-profile-l1-1-0.dll",
    "api-ms-win-core-rtlsupport-l1-1-0.dll",
    "api-ms-win-core-string-l1-1-0.dll",
    "api-ms-win-core-synch-l1-1-0.dll",
    "api-ms-win-core-synch-l1-2-0.dll",
    "api-ms-win-core-sysinfo-l1-1-0.dll",
    "api-ms-win-core-sysinfo-l1-2-0.dll",
    "api-ms-win-core-timezone-l1-1-0.dll",
    "api-ms-win-core-util-l1-1-0.dll",
    "api-ms-win-crt-conio-l1-1-0.dll",
    "api-ms-win-crt-convert-l1-1-0.dll",
    "api-ms-win-crt-environment-l1-1-0.dll",
    "api-ms-win-crt-filesystem-l1-1-0.dll",
    "api-ms-win-crt-heap-l1-1-0.dll",
    "api-ms-win-crt-locale-l1-1-0.dll",
    "api-ms-win-crt-math-l1-1-0.dll",
    "api-ms-win-crt-private-l1-1-0.dll",
    "api-ms-win-crt-process-l1-1-0.dll",
    "api-ms-win-crt-runtime-l1-1-0.dll",
    "api-ms-win-crt-stdio-l1-1-0.dll",
    "api-ms-win-crt-string-l1-1-0.dll",
    "api-ms-win-crt-time-l1-1-0.dll",
    "api-ms-win-crt-utility-l1-1-0.dll",
    "ucrtbase.dll"
])


def require(ok, code):
    if not ok:
        raise ValueError(code)


def filter_binaries(rows, resolved):
    """Remove only the exact root BINARY rows proven available from System32."""
    require(isinstance(resolved, (set, frozenset)) and resolved <= OS_RUNTIME,
            "SYSTEM_RUNTIME_PROOF_SCOPE")
    kept, removed, seen = [], [], set()
    for row in rows:
        require(isinstance(row, (tuple, list)) and len(row) == 3
                and all(isinstance(v, str) for v in row), "BINARY_TOC_SHAPE")
        dest, source, kind = row
        # Do not flatten names: nested wheel assets are not system-runtime rows.
        key = dest.casefold()
        if key not in OS_RUNTIME:
            kept.append(row)
            continue
        require(key not in seen, "SYSTEM_RUNTIME_DUPLICATE")
        seen.add(key)
        require(kind == "BINARY" and PureWindowsPath(source).name.casefold() == key,
                "SYSTEM_RUNTIME_TOC_IDENTITY")
        if key in resolved:
            removed.append(key)
        else:
            kept.append(row)
    return kept, sorted(removed)


def resolve_system_runtime():
    """Read-only loader probe: restricted system search and actual mapped path."""
    require(sys.platform == "win32" and ctypes.sizeof(ctypes.c_void_p) == 8,
            "SYSTEM_RUNTIME_WINDOWS_X64")
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True, winmode=0x800)
    load, unload = kernel.LoadLibraryExW, kernel.FreeLibrary
    load.argtypes = (wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD)
    load.restype = wintypes.HMODULE
    unload.argtypes = (wintypes.HMODULE,)
    unload.restype = wintypes.BOOL
    module_name = kernel.GetModuleFileNameW
    module_name.argtypes = (wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD)
    module_name.restype = wintypes.DWORD
    system_dir = kernel.GetSystemDirectoryW
    system_dir.argtypes = (wintypes.LPWSTR, wintypes.UINT)
    system_dir.restype = wintypes.UINT
    buf = ctypes.create_unicode_buffer(32768)
    n = system_dir(buf, len(buf))
    require(0 < n < len(buf), "SYSTEM_DIRECTORY")
    root = Path(buf.value).resolve(strict=True)
    resolved, refused = set(), {}
    for name in sorted(OS_RUNTIME):
        handle = load(name, None, 0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
        if not handle:
            refused[name] = "LOAD_" + str(ctypes.get_last_error())
            continue
        try:
            n = module_name(handle, buf, len(buf))
            if not 0 < n < len(buf):
                refused[name] = "MODULE_PATH"
            else:
                try:
                    mapped = Path(buf.value).resolve(strict=True)
                    if mapped.parent != root:
                        refused[name] = "OUTSIDE_SYSTEM32"
                    else:
                        resolved.add(name)
                except (OSError, RuntimeError):
                    refused[name] = "MODULE_PATH_UNVERIFIED"
        finally:
            require(bool(unload(handle)), "SYSTEM_RUNTIME_HANDLE_RELEASE")
    return resolved, refused


def rewrite_spec(body, helper):
    """Insert a single transformation after the generated Analysis assignment."""
    require(isinstance(body, str) and len(body) <= 65536, "SPEC_BOUND")
    nodes = ast.parse(body).body
    def assignments(name, call):
        return [(i, n) for i, n in enumerate(nodes)
                if isinstance(n, ast.Assign) and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name) and n.targets[0].id == name
                and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name)
                and n.value.func.id == call]
    analysis, exe = assignments("a", "Analysis"), assignments("exe", "EXE")
    require(len(analysis) == len(exe) == 1 and analysis[0][0] < exe[0][0],
            "SPEC_ANALYSIS_EXE_SHAPE")
    require(any(isinstance(x, ast.Attribute) and x.attr == "binaries"
                and isinstance(x.value, ast.Name) and x.value.id == "a"
                for x in exe[0][1].value.args), "SPEC_BINARY_CONSUMER")
    require(not any(isinstance(x, ast.Name) and x.id.startswith("_pilot_system_runtime")
                    for x in ast.walk(ast.parse(body))), "SPEC_ALREADY_REWRITTEN")
    lines = body.splitlines(keepends=True)
    insert = analysis[0][1].end_lineno
    code = ("\nimport runpy as _pilot_system_runtime_runpy\n"
            f"_pilot_system_runtime = _pilot_system_runtime_runpy.run_path({str(helper)!r})\n"
            "_pilot_system_runtime_ok, _pilot_system_runtime_refused = _pilot_system_runtime['resolve_system_runtime']()\n"
            "a.binaries, _pilot_system_runtime_removed = _pilot_system_runtime['filter_binaries'](a.binaries, _pilot_system_runtime_ok)\n"
            "print('PILOT_SYSTEM_RUNTIME_REMOVED', len(_pilot_system_runtime_removed), flush=True)\n")
    result = "".join(lines[:insert]) + code + "".join(lines[insert:])
    compile(result, "<private-engine-spec>", "exec")
    return result


def self_test():
    import unittest
    class Tests(unittest.TestCase):
        def test_population(self):
            self.assertEqual(len(OS_RUNTIME), 44)
            self.assertNotIn("vcomp140.dll", OS_RUNTIME)
        def test_exact_selection(self):
            rows = [(n, "C:/sdk/"+n, "BINARY") for n in sorted(OS_RUNTIME)]
            rows += [("VCOMP140.DLL", "C:/vc/VCOMP140.DLL", "BINARY"),
                     ("wheel/ucrtbase.dll", "C:/wheel/ucrtbase.dll", "BINARY"),
                     ("api-ms-win-new.dll", "C:/sdk/api-ms-win-new.dll", "BINARY")]
            kept, removed = filter_binaries(rows, OS_RUNTIME)
            self.assertEqual(kept, rows[-3:])
            self.assertEqual(set(removed), OS_RUNTIME)
        def test_partial_proof(self):
            row = ("UCRTBASE.DLL", "C:/sdk/ucrtbase.dll", "BINARY")
            self.assertEqual(filter_binaries([row], set()), ([row], []))
            self.assertEqual(filter_binaries([row], {"ucrtbase.dll"}), ([], ["ucrtbase.dll"]))
        def test_refuse_foreign_proof(self):
            with self.assertRaises(ValueError):
                filter_binaries([], {"vcomp140.dll"})
        def test_refuse_duplicate(self):
            row = ("ucrtbase.dll", "C:/sdk/ucrtbase.dll", "BINARY")
            with self.assertRaises(ValueError):
                filter_binaries([row, row], OS_RUNTIME)
        def test_refuse_wrong_type_or_source(self):
            for row in [("ucrtbase.dll", "C:/sdk/ucrtbase.dll", "DATA"),
                        ("ucrtbase.dll", "C:/sdk/other.dll", "BINARY")]:
                with self.subTest(row=row), self.assertRaises(ValueError):
                    filter_binaries([row], OS_RUNTIME)
        def test_rewrite(self):
            spec = "a = Analysis(['main.py'])\npyz = PYZ(a.pure)\nexe = EXE(pyz, a.binaries, a.datas)\n"
            result = rewrite_spec(spec, "C:/trusted/helper.py")
            self.assertLess(result.index("a = Analysis"), result.index("a.binaries,"))
            self.assertLess(result.index("a.binaries,"), result.index("exe = EXE"))
            with self.assertRaises(ValueError):
                rewrite_spec(result, "C:/trusted/helper.py")
        def test_refuse_wrong_spec(self):
            for spec in ["a = Analysis([])\nexe = EXE(a.datas)\n",
                         "a = Analysis([])\na = Analysis([])\nexe = EXE(a.binaries)\n"]:
                with self.subTest(spec=spec), self.assertRaises(ValueError):
                    rewrite_spec(spec, "C:/trusted/helper.py")
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    require(result.wasSuccessful(), "SYSTEM_RUNTIME_FIXTURE_FAILED")
    print("RAPID_SYSTEM_RUNTIME_FIXTURES_PASS", result.testsRun, flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    elif sys.argv[1:] == ["--host-check"]:
        good, refused = resolve_system_runtime()
        print("RAPID_SYSTEM_RUNTIME_HOST " + json.dumps(
            {"resolved": sorted(good), "refused": refused,
             "total": len(OS_RUNTIME), "redistribution_admitted": False}, sort_keys=True), flush=True)
        require(len(good)+len(refused)==len(OS_RUNTIME), "SYSTEM_RUNTIME_COUNT")
    else:
        raise SystemExit("STOP: exact fixture or read-only host-check required")
