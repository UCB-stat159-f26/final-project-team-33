import unittest
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import matplotlib
import pandas as pd

matplotlib.use("Agg")
from matplotlib import pyplot as plt

from scripts.q2_figure import timing_figure
from scripts.q2_injury_timing import (
    RELEASE, SHA256, call_times, collision_times, month_check, peak_bins, read_2025,
    timing_profile,
)


class InjuryTimingTests(unittest.TestCase):
    def test_local_and_remote_versions(self):
        name = "collisions.csv"
        data = b"ObjectId,Notes\n001,\n"
        with TemporaryDirectory() as folder, patch.dict(SHA256, {name: sha256(data).hexdigest()}):
            path = Path(folder) / name
            with patch("scripts.q2_injury_timing.urlopen", return_value=BytesIO(data)) as fetch:
                remote = read_2025(path.parent, name)
                fetch.assert_called_once_with(f"{RELEASE}/{name}", timeout=60)
                self.assertFalse(path.exists())
                path.write_bytes(data)
                local = read_2025(path.parent, name)
                pd.testing.assert_frame_equal(local, remote)
                self.assertEqual(local.iloc[0].tolist(), ["001", ""])
                path.write_bytes(b"unverified")
                with self.assertRaisesRegex(ValueError, "snapshot"):
                    read_2025(path.parent, name)
                self.assertEqual(fetch.call_count, 1)

    def test_call_codes_and_pacific_dates(self):
        calls = pd.DataFrame({
            "Incident_Number": ["001", "002", "003", "004", "005", "006"],
            "Call_Type": [
                "CFS 1180 - Major Injuries", "CFS 1181 - Minor Injuries",
                "CFS 20001 - Hit & Run Injuries", "CFS 1183 - Unknown Injuries",
                "CFS 1182 - Non Injury", "CFS 20002 - Hit & Run Prop.",
            ],
            "CreateDatetime": [
                "2025/01/04 07:30:00+00", "2025/07/05 07:30:00+00",
                "2026/01/01 07:59:59+00", "2025/06/01 12:00:00+00",
                "2025/06/02 12:00:00+00", "2025/06/03 12:00:00+00",
            ],
        })
        actual = call_times(calls)
        self.assertEqual(actual.dt.strftime("%Y-%m-%d %H:%M").tolist(), [
            "2025-01-03 23:30", "2025-07-05 00:30", "2025-12-31 23:59",
        ])
        calls.loc[1, "Incident_Number"] = "001"
        with self.assertRaisesRegex(ValueError, "Incident_Number"):
            call_times(calls)

    def test_severity_selection_and_reported_hour(self):
        reports = pd.DataFrame({
            "ObjectId": list(range(6)), "Date": "2025-07-04", "Time": "23:30:00",
            "Hour": "23", "Injury Severity": [
                "Serious Injury", "Minor Injury", "Possible Injury",
                "Unspecified Injury", "No Injury", "Fatal",
            ],
        })
        actual = collision_times(reports)
        self.assertEqual(actual.index.tolist(), [0, 1, 2, 3])
        self.assertTrue(actual.eq(pd.Timestamp("2025-07-04 23:30")).all())
        reports.loc[0, "Hour"] = "06"
        with self.assertRaisesRegex(ValueError, "Hour"):
            collision_times(reports)

    def test_boundaries_percentages_and_ties(self):
        times = pd.Series(pd.to_datetime([
            "2025-01-03 23:59", "2025-01-04 00:00", "2025-01-05 03:59",
            "2025-01-05 04:00", "2025-01-05 07:59",
        ]))
        profile = timing_profile(times, times.iloc[:1], width=4)
        weekend = profile[profile.day_group == "Weekends"]
        calls = weekend[weekend.source == "Calls"]
        self.assertEqual(calls["count"].tolist(), [2, 2, 0, 0, 0, 0])
        self.assertEqual(calls.percent.tolist(), [50, 50, 0, 0, 0, 0])
        self.assertEqual(peak_bins(weekend).start_hour.tolist(), [0, 4])
        self.assertTrue(weekend[weekend.source == "Collisions"].percent.isna().all())
        with self.assertRaises(ValueError):
            timing_profile(times, times, width=5)

    def test_shifted_intervals_wrap_midnight_and_preserve_local_weekends(self):
        times = pd.Series(pd.to_datetime([
            "2025-01-03 23:50", "2025-01-04 00:10", "2025-01-04 02:59",
            "2025-01-04 03:00", "2025-01-05 06:59", "2025-01-06 00:05",
        ]))
        profile = timing_profile(times, times, width=4, offset=3)
        calls = profile[profile.source == "Calls"]
        weekend = calls[calls.day_group == "Weekends"].set_index("start_hour")
        self.assertEqual(weekend.loc[23, "count"], 2)
        self.assertEqual(weekend.loc[3, "count"], 2)
        self.assertEqual(weekend["count"].sum(), 4)
        weekday = calls[calls.day_group == "Weekdays"]
        self.assertEqual(peak_bins(weekday).start_hour.tolist(), [23])
        self.assertEqual(peak_bins(weekday)["count"].tolist(), [2])
        for offset in (-1, 4):
            with self.assertRaisesRegex(ValueError, "offset"):
                timing_profile(times, times, width=4, offset=offset)

    def test_omits_same_month_from_both_sources(self):
        calls = pd.Series(pd.to_datetime(["2025-01-02 17:00", "2025-02-03 10:00"]))
        crashes = pd.Series(pd.to_datetime(["2025-01-02 16:00", "2025-02-03 10:45"]))
        runs = month_check(calls, crashes)
        self.assertEqual(runs.omitted_month.nunique(), 12)
        jan = runs.query("omitted_month == 1 and day_group == 'Weekdays'")
        self.assertEqual(jan[jan.width_hours == 1].start_hour.tolist(), [10, 10])
        self.assertEqual(jan[jan.width_hours == 4].start_hour.tolist(), [8, 8])

    def test_figure_shows_all_hours_and_tied_peaks(self):
        times = pd.Series(pd.to_datetime([
            "2025-01-03 17:00", "2025-01-04 11:00", "2025-01-05 12:00",
        ]))
        profile = pd.concat([timing_profile(times, times, w) for w in (1, 4)])
        fig = timing_figure(profile)
        self.addCleanup(plt.close, fig)
        self.assertEqual([len(ax.patches) for ax in fig.axes], [48, 48, 12, 12])
        weekend = fig.axes[1]
        self.assertEqual([len(points.get_offsets()) for points in weekend.collections], [2, 2])
        self.assertEqual(weekend.patches[11].get_height(), 50)


if __name__ == "__main__":
    unittest.main()
