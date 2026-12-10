import csv
import gzip
import unittest
from datetime import date, datetime, timezone
from itertools import zip_longest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.prepare_bpd_2025 import DATA, SOURCES, call_date, collision_date, extract_year, stop_date


class BerkeleyDatesTest(unittest.TestCase):
    def test_dispatch_year_boundaries(self):
        cases = {
            "2025/01/01 07:59:59+00": date(2024, 12, 31),
            "2025/01/01 08:00:00+00": date(2025, 1, 1),
            "2026/01/01 07:59:59+00": date(2025, 12, 31),
            "2026/01/01 08:00:00+00": date(2026, 1, 1),
            "2025/07/01 06:59:59+00": date(2025, 6, 30),
            "2025/07/01 07:00:00+00": date(2025, 7, 1),
        }
        for timestamp, expected in cases.items():
            with self.subTest(timestamp=timestamp):
                self.assertEqual(call_date(timestamp), expected)

    def test_reported_calendar_dates(self):
        self.assertEqual(stop_date("12/31/2025"), date(2025, 12, 31))
        self.assertEqual(collision_date("2025-01-01"), date(2025, 1, 1))
        with self.assertRaises(ValueError):
            call_date("2025/01/01 12:00:00")

    def test_csv_fields_order_and_duplicates(self):
        header = ["id", "CreateDatetime", "Notes", ""]
        first = ["0007", "2026/01/01 07:59:59+00", 'a, "quote"\nand a newline', ""]
        second = ["0007", "2025/01/01 08:00:00+00", " ", "tail"]
        rows = [header, first, ["8", "", "", ""], first, second,
                ["9", "2025/01/01 07:59:59+00", "", ""]]
        with TemporaryDirectory() as directory:
            source = Path(directory) / "input.csv.gz"
            output = Path(directory) / "output.csv"
            with gzip.open(source, "wt", encoding="utf-8-sig", newline="") as src:
                csv.writer(src).writerows(rows)
            self.assertEqual(extract_year(source, output, "CreateDatetime", call_date), 3)
            with output.open(encoding="utf-8", newline="") as dst:
                self.assertEqual(list(csv.reader(dst)), [header, first, first, second])

    def test_missing_and_invalid_dates(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "input.csv"
            output = Path(directory) / "output.csv"
            source.write_text("id,Date\n001\n002,2025-03-04\n", encoding="utf-8")
            self.assertEqual(extract_year(source, output, "Date", collision_date), 1)
            source.write_text("id,Date\n003,2025-02-30\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "record 2"):
                extract_year(source, output, "Date", collision_date)



class FrozenExtractsTest(unittest.TestCase):
    def test_saved_rows_match_the_raw_releases(self):
        start = datetime(2025, 1, 1, 8, tzinfo=timezone.utc)
        end = datetime(2026, 1, 1, 8, tzinfo=timezone.utc)

        def selected(value, field):
            if not value:
                return False
            if field == "StopDate":
                return value.rsplit("/", 1)[-1] == "2025"
            if field == "Date":
                return value.startswith("2025-")
            stamp = value.replace("/", "-").replace("Z", "+00:00")
            if stamp.endswith("+00"):
                stamp += ":00"
            return start <= datetime.fromisoformat(stamp) < end

        for name, output, field, _ in SOURCES:
            with self.subTest(output=output):
                opener = gzip.open if name.endswith(".gz") else open
                with opener(DATA / "raw" / name, "rt", encoding="utf-8-sig", newline="") as src, \
                        (DATA / "2025" / output).open(encoding="utf-8", newline="") as dst:
                    raw_rows, saved_rows = csv.reader(src), csv.reader(dst)
                    header = next(raw_rows)
                    self.assertEqual(next(saved_rows), header)
                    idx = header.index(field)
                    expected = (row for row in raw_rows
                                if idx < len(row) and selected(row[idx].strip(), field))
                    count = 0
                    for actual, original in zip_longest(saved_rows, expected):
                        self.assertEqual(actual, original)
                        count += 1
                    self.assertGreater(count, 0)

if __name__ == "__main__":
    unittest.main()
