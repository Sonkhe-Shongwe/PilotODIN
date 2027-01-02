"""Own the exact native QA command from suspended creation to observed drain.

Trusted hosted binding only. No arbitrary PID attach, external process kill,
job limits, profile cleanup, code correction or proof of broker settlement.
A failed/uncertain session never becomes recoverable from this witness alone.
"""
import ctypes as C
from ctypes import wintypes
import json
import msvcrt
import os
from pathlib import Path
import subprocess
import time
import _winapi as W

from rapid_owned_job_observer import OwnedJobObservation, require


def run_owned_qa(argv, *, work, env, seconds, session, journal_identity):
    """Run a trusted exact command; write a single exclusive scoped witness.

    Callers own all host/admission/endpoint/role checks and decide whether the
    actual QA result passes. A timeout leaves settlement UNKNOWN, never retry.
    This is a single-threaded exclusive disposable runner; only three explicit
    stdio handles are inherited by the suspended command.
    """
    work = Path(work)
    require(work.is_absolute() and work.resolve(strict=True) == work and
            work.is_dir(), "NATIVE_JOB_SCRATCH")
    require(type(seconds) is int and 1 <= seconds <= 900 and session == 1,
            "NATIVE_JOB_BOUND")
    args = list(map(str, argv))
    exe = Path(args[0])
    require(exe.is_absolute() and exe.resolve(strict=True) == exe and exe.is_file(),
            "NATIVE_JOB_EXE")
    receipt = work / "native-job-observation.json"
    log = work / "native-job-qa.log"
    require(not os.path.lexists(receipt) and not os.path.lexists(log),
            "NATIVE_JOB_ALREADY_STARTED")
    require(set(journal_identity) == {"operation", "run", "attempt", "candidate",
                                     "tree", "startSequence", "kitManifest"} and
            type(journal_identity["startSequence"]) is int and
            journal_identity["startSequence"] > 0, "NATIVE_JOB_IDENTITY")
    job = OwnedJobObservation()
    ph = th = None
    witnesses = {}
    resumed = False
    drain = False
    total = None
    exit_code = None
    failure = "NATIVE_JOB_INTERRUPTED"
    begin = time.monotonic()
    end = begin + seconds
    try:
        with log.open("xb") as out, open(os.devnull, "rb") as inp:
            handles = [msvcrt.get_osfhandle(f.fileno()) for f in (inp, out)]
            startup = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESTDHANDLES,
                                             hStdInput=handles[0], hStdOutput=handles[1],
                                             hStdError=handles[1],
                                             lpAttributeList={"handle_list": handles})
            try:
                for h in handles:
                    os.set_handle_inheritable(h, True)
                ph, th, pid, _ = W.CreateProcess(str(exe), subprocess.list2cmdline(args),
                                                 None, None, True, 4, env, str(work), startup)
            finally:
                for h in handles:
                    os.set_handle_inheritable(h, False)
            job.admit_suspended_root(ph, pid)
            resume = C.WinDLL("kernel32", use_last_error=True).ResumeThread
            resume.argtypes, resume.restype = [wintypes.HANDLE], wintypes.DWORD
            require(resume(th) == 1, "NATIVE_JOB_RESUME")
            resumed = True
            W.CloseHandle(th)
            th = None
            while time.monotonic() < end:
                require(log.stat().st_size <= 64 * 1024**2, "NATIVE_JOB_OUTPUT_BOUND")
                try:
                    total, active, ids = job.snapshot()
                except RuntimeError as e:
                    if str(e) != "OWNED_JOB_INVENTORY_UNSTABLE":
                        raise
                    time.sleep(.05)
                    continue
                # Hold exact handles for observed live members; a disappeared
                # member is not silently accepted as an independently observed role.
                for child in ids:
                    if child == pid:
                        require(W.WaitForSingleObject(ph, 0) == 258, "NATIVE_JOB_ROOT_PID_DRIFT")
                        continue
                    if child in witnesses:
                        require(W.WaitForSingleObject(witnesses[child], 0) == 258,
                                "NATIVE_JOB_MEMBER_PID_DRIFT")
                        continue
                    h = W.OpenProcess(0x00100000 | 0x1000, False, child)
                    if not job.contains(h):
                        W.CloseHandle(h)
                        raise RuntimeError("NATIVE_JOB_MEMBER_DRIFT")
                    witnesses[child] = h
                if active == 0 and W.WaitForSingleObject(ph, 0) == 0:
                    exit_code = W.GetExitCodeProcess(ph)
                    if job.observed_drained(list(witnesses.values()), 1):
                        drain = True
                        break
                time.sleep(.05)
            require(drain, "NATIVE_JOB_DRAIN_TIMEOUT")
            require(log.stat().st_size <= 64 * 1024**2, "NATIVE_JOB_OUTPUT_BOUND")
        failure = None
    finally:
        # No termination of a resumed command or any foreign process.
        if ph is not None and not resumed and W.WaitForSingleObject(ph, 0) == 258:
            W.TerminateProcess(ph, 1)
            W.WaitForSingleObject(ph, 5000)
        for h in (*witnesses.values(), th, ph):
            if h is not None:
                W.CloseHandle(h)
        job.close()
        # Even a positive owned-job drain does not establish all native roles,
        # protected endpoints, scratch, or QA assertion recoverability.
        value = dict(schema=1, scope="OWNED_JOB_OBSERVATION_ONLY",
                     identity=journal_identity, session=session,
                     status="OBSERVED_DRAIN" if drain and failure is None else "UNKNOWN",
                     total=total, retainedHandles=(1 + len(witnesses)) if ph is not None else 0,
                     exitCode=exit_code, repeatedZero=drain and failure is None,
                     externalRolesQualified=False, endpointsQualified=False,
                     scratchQualified=False, recoverable=False)
        with receipt.open("x", encoding="utf-8") as f:
            json.dump(value, f, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
    require(log.stat().st_size <= 64 * 1024**2, "NATIVE_JOB_OUTPUT_BOUND")
    data = log.read_bytes()
    return exit_code, data.decode("utf-8", errors="replace")
