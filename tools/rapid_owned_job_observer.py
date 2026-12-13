"""Independent accounting for an exclusive, unnamed Windows QA job.

Observation only: no security/token changes, kill-on-close, job termination,
process enumeration outside the job, or formal acceptance. A caller must
launch its exact owned root suspended, assign before resuming, and retain
the root handle. Broker-created or otherwise out-of-job roles, scratch and
protected endpoints require separate independent evidence.
"""
import ctypes as C
from ctypes import wintypes as W
import os
import time


class Accounting(C.Structure):
    _fields_ = [(x, C.c_int64) for x in
                ("TotalUserTime", "TotalKernelTime", "ThisPeriodTotalUserTime",
                 "ThisPeriodTotalKernelTime")] + [(x, W.DWORD) for x in
                ("TotalPageFaultCount", "TotalProcesses", "ActiveProcesses",
                 "TotalTerminatedProcesses")]


class Limits(C.Structure):
    _fields_ = [("PerProcessUserTimeLimit", C.c_int64),
                ("PerJobUserTimeLimit", C.c_int64), ("LimitFlags", W.DWORD),
                ("MinimumWorkingSetSize", C.c_size_t), ("MaximumWorkingSetSize", C.c_size_t),
                ("ActiveProcessLimit", W.DWORD), ("Affinity", C.c_size_t),
                ("PriorityClass", W.DWORD), ("SchedulingClass", W.DWORD)]


class ProcessList(C.Structure):
    _fields_ = [("NumberOfAssignedProcesses", W.DWORD),
                ("NumberOfProcessIdsInList", W.DWORD),
                ("ProcessIdList", C.c_size_t * 64)]


def require(ok, code):
    if not ok:
        raise RuntimeError(code)


class OwnedJobObservation:
    """A fresh unnamed job with no limit/security modifications.

    The API is for a trusted caller in exclusive disposable synthetic scope,
    not an in-process adversarial boundary. Never attach an arbitrary PID.
    A zero count alone is not evidence that any session ran or settled.
    """
    def __init__(self):
        require(os.name == "nt" and C.sizeof(C.c_void_p) == 8, "OWNED_JOB_WINDOWS_X64")
        self.api = C.WinDLL("kernel32", use_last_error=True)
        def bind(name, result, *args):
            fn = getattr(self.api, name)
            fn.restype, fn.argtypes = result, args
            return fn
        self.create = bind("CreateJobObjectW", W.HANDLE, C.c_void_p, W.LPCWSTR)
        self.assign = bind("AssignProcessToJobObject", W.BOOL, W.HANDLE, W.HANDLE)
        self.query = bind("QueryInformationJobObject", W.BOOL, W.HANDLE, C.c_int,
                          C.c_void_p, W.DWORD, C.POINTER(W.DWORD))
        self.member = bind("IsProcessInJob", W.BOOL, W.HANDLE, W.HANDLE, C.POINTER(W.BOOL))
        self.wait = bind("WaitForSingleObject", W.DWORD, W.HANDLE, W.DWORD)
        self.close_handle = bind("CloseHandle", W.BOOL, W.HANDLE)
        self.job = self.create(None, None)
        require(bool(self.job), "OWNED_JOB_CREATE")
        self.root = None
        self.observed_total = 0
        try:
            self.no_limits()
            require(self.snapshot() == (0, 0, ()), "OWNED_JOB_NOT_EMPTY")
        except BaseException:
            self.close()
            raise

    def _read(self, kind, obj, *, exact=True):
        require(bool(self.job), "OWNED_JOB_CLOSED")
        returned = W.DWORD()
        require(bool(self.query(self.job, kind, C.byref(obj), C.sizeof(obj),
                                C.byref(returned))), "OWNED_JOB_QUERY")
        require((returned.value == C.sizeof(obj)) if exact else
                (8 <= returned.value <= C.sizeof(obj)), "OWNED_JOB_QUERY_LENGTH")
        return obj

    def no_limits(self):
        # A fresh job must remain without UI/security/resource/breakaway flags.
        require(self._read(2, Limits()).LimitFlags == 0, "OWNED_JOB_LIMITS")

    def counts(self):
        a = self._read(1, Accounting())
        require(0 <= a.ActiveProcesses <= a.TotalProcesses <= 64, "OWNED_JOB_COUNT")
        return a.TotalProcesses, a.ActiveProcesses

    def snapshot(self):
        self.no_limits()
        before = self.counts()
        p = self._read(3, ProcessList(), exact=False)
        after = self.counts()
        require(before == after and p.NumberOfAssignedProcesses == p.NumberOfProcessIdsInList ==
                after[1], "OWNED_JOB_INVENTORY_UNSTABLE")
        ids = tuple(sorted(p.ProcessIdList[:after[1]]))
        require(len(set(ids)) == len(ids) and all(x > 0 for x in ids), "OWNED_JOB_PID_SCOPE")
        require(after[0] >= self.observed_total, "OWNED_JOB_TOTAL_DRIFT")
        self.observed_total = after[0]
        return after[0], after[1], ids

    def contains(self, process_handle):
        require(bool(self.job) and bool(process_handle), "OWNED_JOB_HANDLE")
        member = W.BOOL()
        require(bool(self.member(process_handle, self.job, C.byref(member))), "OWNED_JOB_MEMBER_QUERY")
        return bool(member.value)

    def admit_suspended_root(self, root_handle, root_pid):
        # Trusted caller created this exact handle suspended; no PID-based attach.
        require(self.root is None and type(root_pid) is int and root_pid > 0 and
                bool(root_handle) and self.wait(root_handle, 0) == 258 and
                self.snapshot() == (0, 0, ()), "OWNED_JOB_ROOT_SCOPE")
        require(bool(self.assign(self.job, root_handle)), "OWNED_JOB_ASSIGN")
        require(self.contains(root_handle) and self.snapshot() == (1, 1, (root_pid,)),
                "OWNED_JOB_ROOT_MEMBERSHIP")
        self.root = root_handle

    def observed_drained(self, handles, minimum_total):
        # Caller must retain every known witness handle; don't infer exit from PID.
        require(self.root is not None and type(minimum_total) is int and
                1 <= minimum_total <= 64 and len(handles) <= 64, "OWNED_JOB_DRAIN_SCOPE")
        total, active, ids = self.snapshot()
        if total < minimum_total or active != 0 or ids:
            return False
        if any(self.wait(h, 0) != 0 for h in (self.root, *handles)):
            return False
        # Independently query a second time after all retained handles signaled.
        time.sleep(.05)
        return self.snapshot() == (total, 0, ())

    def close(self):
        if self.job:
            h, self.job = self.job, None
            require(bool(self.close_handle(h)), "OWNED_JOB_CLOSE")
