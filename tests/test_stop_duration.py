"""Tests for the Question 1 helper functions in scripts/stop_duration.py.

Run from the repository root (so that ``scripts`` can be imported):

    python -m unittest discover -s tests -p 'test_stop_duration.py'
"""

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from scripts.stop_duration import (
    bootstrap_median_diff,
    compare_by_stop_type,
    load_stops,
    permutation_test_median,
    summarize_durations,
)


def write_tiny_stops(folder):
    """Write a five-row stop file in the BPD format and return its path."""
    rows = pd.DataFrame({
        # Stop A has two people, so it appears twice.
        "LEA_Record_ID": ["A", "A", "B", "C", "D"],
        "TypeOfStopDesc": ["Vehicular Stop", "Vehicular Stop", "Pedestrian Stop",
                           "Bicycle Stop", "Vehicular Stop"],
        "CallForService": ["Y", "Y", "N", "N", "N"],
        "StopDuration": ["20", "20", "10", "5", "8"],
    })
    path = Path(folder) / "stops.csv"
    rows.to_csv(path, index=False)
    return path


class LoadStopsTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.stops = load_stops(write_tiny_stops(self.folder.name))

    def tearDown(self):
        self.folder.cleanup()

    def test_one_row_per_stop(self):
        # Stop A must be counted once, not once per person.
        self.assertEqual(list(self.stops["stop_id"]), ["A", "B", "D"])

    def test_bicycle_stops_dropped(self):
        self.assertNotIn("C", set(self.stops["stop_id"]))

    def test_columns_converted(self):
        first = self.stops.iloc[0]
        self.assertEqual(first["stop_type"], "Vehicle")
        self.assertTrue(first["call_for_service"])
        self.assertEqual(first["duration_min"], 20.0)


class SummarizeDurationsTest(unittest.TestCase):
    def test_counts_and_medians(self):
        stops = pd.DataFrame({
            "stop_type": ["Vehicle"] * 4,
            "call_for_service": [True, True, False, False],
            "duration_min": [10.0, 30.0, 4.0, 6.0],
        })
        summary = summarize_durations(stops).set_index("call_for_service")
        self.assertEqual(summary.loc[True, "n_stops"], 2)
        self.assertEqual(summary.loc[True, "median"], 20.0)
        self.assertEqual(summary.loc[False, "median"], 5.0)


class BootstrapTest(unittest.TestCase):
    def test_constant_groups_give_exact_interval(self):
        # With no spread in either group, every resample gives the same difference.
        result = bootstrap_median_diff([20, 20, 20], [8, 8, 8], n_boot=200)
        self.assertEqual(result, {"diff": 12.0, "ci_low": 12.0, "ci_high": 12.0})

    def test_same_seed_same_answer(self):
        a = bootstrap_median_diff([1, 5, 9, 30], [2, 3, 4, 7], n_boot=300, seed=1)
        b = bootstrap_median_diff([1, 5, 9, 30], [2, 3, 4, 7], n_boot=300, seed=1)
        self.assertEqual(a, b)

    def test_interval_contains_estimate(self):
        result = bootstrap_median_diff([15, 20, 25, 30, 40], [5, 8, 10, 12, 9], n_boot=500)
        self.assertLessEqual(result["ci_low"], result["diff"])
        self.assertGreaterEqual(result["ci_high"], result["diff"])


class PermutationTest(unittest.TestCase):
    def test_identical_groups_not_significant(self):
        p = permutation_test_median([5, 10, 15], [5, 10, 15], n_perm=200)
        self.assertEqual(p, 1.0)

    def test_clearly_different_groups_significant(self):
        # Every duration in the first group is longer than every one in the second.
        p = permutation_test_median(range(40, 60), range(0, 20), n_perm=500)
        self.assertLess(p, 0.01)

    def test_p_value_never_zero(self):
        p = permutation_test_median([100] * 10, [1] * 10, n_perm=100)
        self.assertGreater(p, 0)


class CompareByStopTypeTest(unittest.TestCase):
    def test_one_row_per_stop_type(self):
        stops = pd.DataFrame({
            "stop_type": ["Vehicle"] * 4 + ["Pedestrian"] * 4,
            "call_for_service": [True, True, False, False] * 2,
            "duration_min": [20.0, 22.0, 8.0, 9.0, 18.0, 20.0, 10.0, 11.0],
        })
        result = compare_by_stop_type(stops, n_boot=100, n_perm=100).set_index("stop_type")
        self.assertEqual(sorted(result.index), ["Pedestrian", "Vehicle"])
        self.assertEqual(result.loc["Vehicle", "diff"], 12.5)


if __name__ == "__main__":
    unittest.main()
