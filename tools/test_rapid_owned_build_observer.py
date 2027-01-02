"""Source-level accounting tests; no Windows process execution implied."""
import unittest
from unittest.mock import patch

from rapid_owned_build_observer import OwnedBuildObservation
from rapid_owned_job_observer import OwnedJobObservation


def observer(cls, total, active=0, ids=()):
    obj = cls.__new__(cls)
    obj.root = 1
    obj.observed_total = 0
    obj.no_limits = lambda: None
    obj.wait = lambda handle, timeout: 0

    def read(kind, row, **kwargs):
        if kind == 1:
            row.TotalProcesses = total
            row.ActiveProcesses = active
        elif kind == 3:
            row.NumberOfAssignedProcesses = len(ids)
            row.NumberOfProcessIdsInList = len(ids)
            for i, pid in enumerate(ids):
                row.ProcessIdList[i] = pid
        else:
            raise AssertionError(kind)
        return row

    obj._read = read
    return obj


class BuildAccountingTests(unittest.TestCase):
    def test_ordinary_qa_cap_unchanged(self):
        with self.assertRaisesRegex(RuntimeError, "OWNED_JOB_COUNT"):
            observer(OwnedJobObservation, 65).snapshot()

    def test_build_cumulative_over_64(self):
        self.assertEqual(observer(OwnedBuildObservation, 2000, 2, (5, 3)).snapshot(),
                         (2000, 2, (3, 5)))

    def test_live_and_total_bounds(self):
        self.assertEqual(observer(OwnedBuildObservation, 8192, 64, tuple(range(1, 65))).snapshot()[0:2],
                         (8192, 64))
        for total, active in ((8193, 0), (100, 65), (2, 3)):
            with self.subTest(total=total, active=active):
                with self.assertRaisesRegex(RuntimeError, "OWNED_BUILD_JOB_COUNT"):
                    observer(OwnedBuildObservation, total, active).snapshot()

    def test_unstable_inventory_refused(self):
        with self.assertRaisesRegex(RuntimeError, "OWNED_JOB_INVENTORY_UNSTABLE"):
            observer(OwnedBuildObservation, 100, 2, (5,)).snapshot()

    def test_total_drift_refused(self):
        obj = observer(OwnedBuildObservation, 99)
        obj.observed_total = 100
        with self.assertRaisesRegex(RuntimeError, "OWNED_JOB_TOTAL_DRIFT"):
            obj.snapshot()

    @patch("rapid_owned_build_observer.time.sleep")
    def test_repeated_zero_over_64_retained(self, sleep):
        obj = observer(OwnedBuildObservation, 201)
        self.assertTrue(obj.observed_drained(list(range(2, 202)), 201))
        sleep.assert_called_once_with(.05)

    @patch("rapid_owned_build_observer.time.sleep")
    def test_second_sample_drift_refused(self, sleep):
        obj = observer(OwnedBuildObservation, 200)
        samples = iter(((200, 0, ()), (201, 0, ())))
        obj.snapshot = lambda: next(samples)
        self.assertFalse(obj.observed_drained([2], 1))

    def test_unsettled_root_or_child_refused(self):
        for active_handle in (1, 2):
            obj = observer(OwnedBuildObservation, 200)
            obj.wait = lambda h, timeout: 258 if h == active_handle else 0
            self.assertFalse(obj.observed_drained([2], 1))

    def test_active_member_and_impossible_witness_count_refused(self):
        self.assertFalse(observer(OwnedBuildObservation, 200, 1, (2,)).observed_drained([2], 1))
        self.assertFalse(observer(OwnedBuildObservation, 1).observed_drained([2], 1))

    def test_invalid_witness_or_minimum_refused(self):
        obj = observer(OwnedBuildObservation, 200)
        for handles, minimum in (([1], 1), ([2, 2], 1), ([0], 1), ([], 0), ([], 8193), (list(range(2, 8194)), 1)):
            with self.subTest(count=len(handles), minimum=minimum):
                with self.assertRaisesRegex(RuntimeError, "OWNED_BUILD_(DRAIN|HANDLE)_SCOPE"):
                    obj.observed_drained(handles, minimum)


if __name__ == "__main__":
    unittest.main(verbosity=2)
