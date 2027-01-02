"""Build-only extension of the existing owned Windows job observer.

The ordinary QA observer remains unchanged. A Cargo build may create many
short-lived children; its cumulative count is not its concurrent PID count.
This class adds no process creation, termination, job limits or authority.
The caller still needs exact command admission, completion, output validation,
retained identities and independent external-role/scratch settlement.
"""
import time

from rapid_owned_job_observer import Accounting, OwnedJobObservation, require


class OwnedBuildObservation(OwnedJobObservation):
    # Initial bounded engineering ceiling, not measured product process usage.
    MAX_TOTAL = 8192
    MAX_ACTIVE = 64  # Existing ProcessList capacity; never widen that buffer.

    def counts(self):
        a = self._read(1, Accounting())
        require(0 <= a.ActiveProcesses <= min(a.TotalProcesses, self.MAX_ACTIVE)
                and a.TotalProcesses <= self.MAX_TOTAL, "OWNED_BUILD_JOB_COUNT")
        return a.TotalProcesses, a.ActiveProcesses

    def observed_drained(self, handles, minimum_total):
        require(self.root is not None and type(minimum_total) is int
                and 1 <= minimum_total <= self.MAX_TOTAL
                and len(handles) < self.MAX_TOTAL, "OWNED_BUILD_DRAIN_SCOPE")
        require(all(bool(h) for h in handles) and self.root not in handles
                and len(set(handles)) == len(handles), "OWNED_BUILD_HANDLE_SCOPE")
        total, active, ids = self.snapshot()
        if total < minimum_total or len(handles) + 1 > total or active != 0 or ids:
            return False
        if any(self.wait(h, 0) != 0 for h in (self.root, *handles)):
            return False
        time.sleep(.05)
        return self.snapshot() == (total, 0, ())
