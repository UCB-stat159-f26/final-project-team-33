"""Extract calendar-year 2025 records from the Berkeley Police Department releases."""

import csv
import gzip
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo


DATA = Path(__file__).resolve().parents[1] / "data" / "bpd"
BERKELEY = ZoneInfo("America/Los_Angeles")


def stop_date(value):
    """Parse a published month/day/year stop date (str) as a calendar date."""
    return datetime.strptime(value, "%m/%d/%Y").date()


def call_date(value):
    """Convert an offset-bearing dispatch timestamp (str) to its Berkeley date."""
    timestamp = value.replace("/", "-").replace("Z", "+00:00")
    if timestamp.endswith("+00"):
        timestamp += ":00"
    created = datetime.fromisoformat(timestamp)
    if created.tzinfo is None:
        raise ValueError("expected a dispatch timestamp with a UTC offset")
    return created.astimezone(BERKELEY).date()


def collision_date(value):
    """Parse the published ISO collision date (str) as a calendar date."""
    return date.fromisoformat(value)


SOURCES = (
    ("stops_2024_onward.csv", "stops.csv", "StopDate", stop_date),
    ("calls_for_service_current.csv.gz", "calls_for_service.csv", "CreateDatetime", call_date),
    ("collisions.csv", "collisions.csv", "Date", collision_date),
)


def extract_year(source, destination, field, parse_date):
    """Write 2025 rows from source to destination (Paths) and return their count.

    field is the source date column name (str). parse_date maps a nonempty field
    value (str) to a local date. Empty dates are skipped. Invalid dates fail the
    extraction and identify the source record.
    """
    open_source = gzip.open if source.suffix == ".gz" else open
    count = 0
    with open_source(source, "rt", encoding="utf-8-sig", newline="") as src, \
            destination.open("w", encoding="utf-8", newline="") as dst:
        rows = csv.reader(src)
        writer = csv.writer(dst, quoting=csv.QUOTE_ALL, lineterminator="\n")
        header = next(rows)
        index = header.index(field)
        writer.writerow(header)
        for number, row in enumerate(rows, start=2):
            value = row[index].strip() if index < len(row) else ""
            if not value:
                continue
            try:
                local_date = parse_date(value)
            except ValueError as exc:
                raise ValueError(f"{source.name}, record {number}, {field}={value!r}") from exc
            if local_date.year == 2025:
                writer.writerow(row)
                count += 1
    return count


def main():
    """Build three CSVs from data/bpd/raw and print their record counts."""
    destination = DATA / "2025"
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as directory:
        staging = Path(directory)
        for name, output, field, parse_date in SOURCES:
            count = extract_year(DATA / "raw" / name, staging / output, field, parse_date)
            print(f"{output}: {count:,} rows")
        for _, output, _, _ in SOURCES:
            (staging / output).replace(destination / output)


if __name__ == "__main__":
    main()
