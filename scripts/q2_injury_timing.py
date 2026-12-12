"""Berkeley-local timing of injury-related traffic calls and reported collisions."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

import pandas as pd


CALL_CODES = ("1180", "1181", "20001")
INJURY_LABELS = ("Serious Injury", "Minor Injury", "Possible Injury", "Unspecified Injury")
DATA_REVISION = "aba8e17e49b02413255e513ad01fba41a8b206ad"
RELEASE = (
    "https://huggingface.co/datasets/stat159-f26-team33/stat159-team33-bpd"
    f"/resolve/{DATA_REVISION}/2025"
)
SHA256 = {
    "calls_for_service.csv": "5e448b0998f4ebd1a2b856dd971bbe85983461e858452a2c93a650141c7841c4",
    "collisions.csv": "426a1e01dad9f8f70739c0de89d8185f31c3ebb6e77fa5bdcf8b14cc8307dcaa",
}


def read_2025(folder: Path, name: str) -> pd.DataFrame:
    """Load one verified 2025 CSV as a DataFrame of text fields.

    folder is the local data directory (Path). name is a calls or collision
    filename (str). If absent locally, read the team's copy into memory.
    Raise ValueError if the bytes differ from the original 2025 extract.
    """
    expected = SHA256[name]
    path = folder / name
    if path.is_file():
        data = path.read_bytes()
    else:
        with urlopen(f"{RELEASE}/{name}", timeout=60) as response:
            data = response.read()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"{name} differs from the 2025 snapshot. Check the file version.")
    return pd.read_csv(BytesIO(data), dtype=str, keep_default_na=False)


def _validate_records(ids: pd.Series, times: pd.Series) -> None:
    """Check pandas Series of IDs and local timestamps for the frozen 2025 release.

    Return None on success. Raise ValueError for missing or repeated identifiers,
    missing times, or observations outside the local study year.
    """
    if ids.isna().any() or ids.astype(str).str.strip().eq("").any() or not ids.is_unique:
        raise ValueError(f"Expected distinct, nonempty {ids.name} values.")
    if times.isna().any() or not times.dt.year.eq(2025).all():
        raise ValueError("Expected a valid Berkeley timestamp in 2025 for every record.")


def call_times(calls: pd.DataFrame, codes: tuple[str, ...] = CALL_CODES) -> pd.Series:
    """Return local creation times for the selected traffic call codes.

    calls is a 2025 BPD calls DataFrame. codes is a tuple of exact dispatch
    codes as strings. The returned pandas Series preserves the original index.
    It contains local wall times without a timezone, after conversion from UTC.
    """
    utc = pd.to_datetime(calls["CreateDatetime"], format="%Y/%m/%d %H:%M:%S%z", utc=True)
    local = utc.dt.tz_convert("America/Los_Angeles").dt.tz_localize(None)
    _validate_records(calls["Incident_Number"], local)
    call_code = calls["Call_Type"].str.extract(r"^CFS (\d+) - ", expand=False)
    return local[call_code.isin(codes)]


def collision_times(
    collisions: pd.DataFrame, severities: tuple[str, ...] = INJURY_LABELS
) -> pd.Series:
    """Return local occurrence times for reports with the selected severity labels.

    collisions is a 2025 BPD collision DataFrame. severities is a tuple of
    published strings. Each qualifying report contributes one timestamp to
    the returned pandas Series, regardless of the number of people injured.
    """
    local = pd.to_datetime(
        collisions["Date"] + " " + collisions["Time"], format="%Y-%m-%d %H:%M:%S"
    )
    _validate_records(collisions["ObjectId"], local)
    if not local.dt.hour.eq(pd.to_numeric(collisions["Hour"])).all():
        raise ValueError("Reported Hour disagrees with the local collision time.")
    return local[collisions["Injury Severity"].isin(severities)]


def timing_profile(
    calls: pd.Series, collisions: pd.Series, width: int = 1, offset: int = 0
) -> pd.DataFrame:
    """Count two Series of local event times in fixed clock intervals.

    width is an integer number of hours dividing 24. offset is the first
    starting hour, from 0 to width minus 1. Intervals include their left
    endpoint and wrap at midnight. Each event keeps its own local day group.
    The result is a DataFrame of
    counts, totals and percentages for each source and day group. Empty
    intervals have count zero. Empty groups have undefined percentages.
    """
    if not isinstance(width, int) or width < 1 or 24 % width:
        raise ValueError("Interval width must be a positive integer divisor of 24.")
    if not isinstance(offset, int) or not 0 <= offset < width:
        raise ValueError("Interval offset must be an integer from zero to width minus one.")
    frames = []
    for source, times in (("Calls", calls), ("Collisions", collisions)):
        weekend = times.dt.day_of_week >= 5
        groups = (("All days", times), ("Weekdays", times[~weekend]), ("Weekends", times[weekend]))
        for group, values in groups:
            starts = (values.dt.hour - offset) % 24 // width * width + offset
            counts = starts.value_counts().reindex(range(offset, 24, width), fill_value=0)
            frames.append(pd.DataFrame({
                "source": source,
                "day_group": group,
                "width_hours": width,
                "start_hour": counts.index,
                "count": counts.to_numpy(),
                "total": len(values),
                "percent": 100 * counts.to_numpy() / len(values) if len(values) else float("nan"),
            }))
    return pd.concat(frames, ignore_index=True)


def peak_bins(profile: pd.DataFrame) -> pd.DataFrame:
    """Return the highest-count intervals in a timing_profile DataFrame.

    The result keeps all tied rows for each source, day group and interval
    width. Groups with no records have no peak.
    """
    keys = ["source", "day_group", "width_hours"]
    highest = profile.groupby(keys)["count"].transform("max")
    return profile.loc[profile["count"].eq(highest) & highest.gt(0)].copy()


def month_check(calls: pd.Series, collisions: pd.Series) -> pd.DataFrame:
    """Recompute peaks after omitting each month from two local timestamp Series.

    Return a DataFrame of all hourly and four-hour peak rows, including ties.
    omitted_month is the calendar month removed from both series in a given run.
    """
    runs = []
    for month in range(1, 13):
        calls_left = calls[calls.dt.month != month]
        collisions_left = collisions[collisions.dt.month != month]
        for width in (1, 4):
            peaks = peak_bins(timing_profile(calls_left, collisions_left, width))
            runs.append(peaks.assign(omitted_month=month))
    return pd.concat(runs, ignore_index=True)
