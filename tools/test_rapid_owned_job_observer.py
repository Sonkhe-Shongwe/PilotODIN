"""Actual Windows-only, bounded synthetic owned-job witness.
No PilotODIN binaries, owner profiles, network, privileges, or storage.
"""
import _winapi as W
import ctypes as C
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rapid_owned_job_observer import OwnedJobObservation, require


def until(check, seconds=12):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        result = check()
        if result:
            return result
        time.sleep(.05)
    raise RuntimeError("FIXTURE_DEADLINE")


def role(mode, root):
    if mode == "leaf":
        (root / "leaf-ready").write_text(str(os.getpid()), encoding="ascii")
        until(lambda: (root / "release").is_file(), 20)
        return 0
    if mode == "root":
        child = subprocess.Popen([sys.executable, "-I", "-B", __file__,
                                  "leaf", str(root)], cwd=root)
        until(lambda: (root / "leaf-ready").is_file())
        require(child.poll() is None, "FIXTURE_LEAF_NOT_LIVE")
        # Deliberate assertion exit, while its child remains alive.
        return 17
    raise RuntimeError("FIXTURE_MODE")


def fixture():
    require(os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true" and
            os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
            os.environ.get("GITHUB_REPOSITORY") == "Sonkhe-Shongwe/PilotODIN" and
            os.environ.get("GITHUB_REF") == "refs/heads/qa/standing-hosted-engineering" and
            os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "FIXTURE_HOST_SCOPE")
    root = Path(tempfile.mkdtemp(prefix="rapid-job-observation-", dir=os.environ["RUNNER_TEMP"]))
    job = OwnedJobObservation()
    ph = th = leaf = None
    resumed = False
    passed = False
    try:
        require(job.snapshot() == (0, 0, ()), "FIXTURE_EMPTY")
        try:
            job.observed_drained([], 1)
        except RuntimeError as e:
            require(str(e) == "OWNED_JOB_DRAIN_SCOPE", "FIXTURE_EMPTY_REFUSAL")
        else:
            raise RuntimeError("FIXTURE_EMPTY_ACCEPTED")
        print("RAPID_JOB_EMPTY_REFUSED", flush=True)
        argv = [sys.executable, "-I", "-B", __file__, "root", str(root)]
        ph, th, pid, _ = W.CreateProcess(sys.executable, subprocess.list2cmdline(argv),
                                         None, None, False, 4, None, str(root),
                                         subprocess.STARTUPINFO())
        job.admit_suspended_root(ph, pid)
        require(not job.observed_drained([], 1), "FIXTURE_LIVE_ROOT_FALSE_PASS")
        resume = C.WinDLL("kernel32", use_last_error=True).ResumeThread
        resume.argtypes, resume.restype = [wintypes.HANDLE], wintypes.DWORD
        require(resume(th) == 1, "FIXTURE_RESUME")
        resumed = True
        W.CloseHandle(th)
        th = None
        until(lambda: (root / "leaf-ready").is_file())
        leaf_pid = int((root / "leaf-ready").read_text(encoding="ascii"))
        require(leaf_pid != pid and leaf_pid > 0, "FIXTURE_LEAF_PID")
        leaf = W.OpenProcess(0x00100000 | 0x1000, False, leaf_pid)
        require(job.contains(leaf), "FIXTURE_LEAF_NOT_MEMBER")
        require(W.WaitForSingleObject(ph, 10000) == 0 and W.GetExitCodeProcess(ph) == 17,
                "FIXTURE_ROOT_EXIT")
        def only_leaf():
            try:
                return job.snapshot() == (2, 1, (leaf_pid,))
            except RuntimeError as e:
                if str(e) == "OWNED_JOB_INVENTORY_UNSTABLE":
                    return False
                raise
        until(only_leaf)
        require(not job.observed_drained([leaf], 2) and W.WaitForSingleObject(leaf, 0) == 258,
                "FIXTURE_RESIDUAL_FALSE_PASS")
        print("RAPID_JOB_RESIDUAL_REFUSED total=2 active=1 rootExit=17", flush=True)
        (root / "release").write_text("release", encoding="ascii")
        require(W.WaitForSingleObject(leaf, 10000) == 0 and W.GetExitCodeProcess(leaf) == 0,
                "FIXTURE_LEAF_EXIT")
        require(until(lambda: job.observed_drained([leaf], 2)), "FIXTURE_DRAIN")
        print("RAPID_JOB_DRAIN_OBSERVED total=2 active=0 retainedHandles=2", flush=True)
        require(job.snapshot() == (2, 0, ()), "FIXTURE_POST_DRAIN")
        passed = True
    finally:
        # Only release our exact harmless fixture. No job-wide kill or foreign PID action.
        if not passed:
            try:
                (root / "release").write_text("release", encoding="ascii")
                if ph is not None and not resumed and W.WaitForSingleObject(ph, 0) == 258:
                    W.TerminateProcess(ph, 1)  # exact never-resumed fixture root only
                    W.WaitForSingleObject(ph, 5000)
            except Exception:
                print("RAPID_JOB_FIXTURE_SETTLEMENT_UNKNOWN", flush=True)
        for handle in (leaf, th, ph):
            if handle is not None:
                W.CloseHandle(handle)
        job.close()
    print("RAPID_JOB_FIXTURE_TERMINAL_PASS productBuild=false formalCredit=0", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        sys.exit(role(sys.argv[1], Path(sys.argv[2])))
    require(len(sys.argv) == 1, "FIXTURE_ARGUMENTS")
    fixture()
