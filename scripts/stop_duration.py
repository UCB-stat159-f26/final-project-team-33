"""Helper functions for Question 1: stop duration and calls for service.

Question 1 asks how long police stops last depending on whether the stop
began with a call for service, and whether that difference holds for both
pedestrian and vehicle stops. These functions load the 2025 stop data,
summarize durations by group, and measure how certain the differences are.
"""

from pathlib import Path

import numpy as np
import pandas as pd


# The 2025 stop extract made by scripts/prepare_bpd_2025.py.
STOPS_2025 = Path(__file__).resolve().parents[1] / "data" / "bpd" / "2025" / "stops.csv"

# Short labels for the two stop types we compare. Bicycle stops are dropped
# because there are only about 70 of them in 2025, too few to compare.
STOP_TYPES = {"Vehicular Stop": "Vehicle", "Pedestrian Stop": "Pedestrian"}


def load_stops(path=STOPS_2025):
    """Load the stop data with one row per stop.

    The published file has one row per person stopped, so a stop involving
    three people appears three times with the same duration. Counting it three
    times would give stops with many people too much weight, so we keep one
    row per stop (LEA_Record_ID).

    Parameters
    ----------
    path : str or pathlib.Path
        CSV file of stops with the BPD column names.

    Returns
    -------
    pandas.DataFrame
        One row per vehicle or pedestrian stop, with columns
        ``stop_id`` (str), ``stop_type`` ("Vehicle" or "Pedestrian"),
        ``call_for_service`` (bool) and ``duration_min`` (float, minutes).
    """
    raw = pd.read_csv(path, dtype=str)

    # One row per stop: every person in a stop shares the same duration.
    stops = raw.drop_duplicates("LEA_Record_ID")

    # Keep only the two stop types the question compares.
    stops = stops[stops["TypeOfStopDesc"].isin(STOP_TYPES)]

    return pd.DataFrame({
        "stop_id": stops["LEA_Record_ID"],
        "stop_type": stops["TypeOfStopDesc"].map(STOP_TYPES),
        # The flag is published as "Y" or "N".
        "call_for_service": stops["CallForService"].eq("Y"),
        "duration_min": pd.to_numeric(stops["StopDuration"]),
    }).reset_index(drop=True)


def summarize_durations(stops):
    """Count stops and give duration quartiles for each group.

    We report medians rather than means because durations are very skewed:
    most stops take about 10 minutes, but a few last many hours and would pull
    a mean far up.

    Parameters
    ----------
    stops : pandas.DataFrame
        Output of :func:`load_stops`.

    Returns
    -------
    pandas.DataFrame
        One row per (stop_type, call_for_service) group, with columns
        ``n_stops``, ``q25``, ``median`` and ``q75`` (minutes).
    """
    grouped = stops.groupby(["stop_type", "call_for_service"])["duration_min"]
    return pd.DataFrame({
        "n_stops": grouped.size(),
        "q25": grouped.quantile(0.25),
        "median": grouped.median(),
        "q75": grouped.quantile(0.75),
    }).reset_index()


def bootstrap_median_diff(with_call, without_call, n_boot=5000, seed=159):
    """Estimate the difference in median duration and its 95% interval.

    We resample each group with replacement many times and recompute the
    difference in medians each time. The middle 95% of those differences is a
    percentile bootstrap confidence interval. It does not assume durations
    follow a normal distribution, which they clearly do not.

    Parameters
    ----------
    with_call : array-like of float
        Durations (minutes) of stops that began with a call for service.
    without_call : array-like of float
        Durations (minutes) of stops that did not.
    n_boot : int
        Number of bootstrap resamples.
    seed : int
        Random seed, so the interval is the same every time it is run.

    Returns
    -------
    dict
        ``diff`` (float): observed median(with_call) - median(without_call);
        ``ci_low`` and ``ci_high`` (float): the 95% interval for that difference.
    """
    with_call = np.asarray(with_call, dtype=float)
    without_call = np.asarray(without_call, dtype=float)
    rng = np.random.default_rng(seed)

    # Draw all resamples at once: each row is one bootstrap sample.
    boot_with = rng.choice(with_call, size=(n_boot, with_call.size), replace=True)
    boot_without = rng.choice(without_call, size=(n_boot, without_call.size), replace=True)
    diffs = np.median(boot_with, axis=1) - np.median(boot_without, axis=1)

    return {
        "diff": float(np.median(with_call) - np.median(without_call)),
        "ci_low": float(np.percentile(diffs, 2.5)),
        "ci_high": float(np.percentile(diffs, 97.5)),
    }


def permutation_test_median(with_call, without_call, n_perm=5000, seed=159):
    """Two-sided permutation test for a difference in median duration.

    If starting with a call for service made no difference, the "call" and
    "no call" labels would be interchangeable. We shuffle the labels many times
    and count how often the shuffled difference in medians is at least as large
    as the one we observed. That share is the p-value.

    Parameters
    ----------
    with_call : array-like of float
        Durations (minutes) of stops that began with a call for service.
    without_call : array-like of float
        Durations (minutes) of stops that did not.
    n_perm : int
        Number of label shuffles.
    seed : int
        Random seed, so the p-value is the same every time it is run.

    Returns
    -------
    float
        Two-sided p-value. It counts the observed split as one of the
        shuffles, so it is never exactly zero.
    """
    with_call = np.asarray(with_call, dtype=float)
    without_call = np.asarray(without_call, dtype=float)
    rng = np.random.default_rng(seed)

    observed = abs(np.median(with_call) - np.median(without_call))
    pooled = np.concatenate([with_call, without_call])
    n_with = with_call.size

    extreme = 0
    for _ in range(n_perm):
        shuffled = rng.permutation(pooled)
        diff = abs(np.median(shuffled[:n_with]) - np.median(shuffled[n_with:]))
        if diff >= observed:
            extreme += 1

    # Adding 1 to both counts includes the observed labelling as a shuffle.
    return (extreme + 1) / (n_perm + 1)


def compare_by_stop_type(stops, n_boot=5000, n_perm=5000, seed=159):
    """Run the call vs. no-call comparison separately for each stop type.

    Parameters
    ----------
    stops : pandas.DataFrame
        Output of :func:`load_stops`.
    n_boot, n_perm : int
        Numbers of bootstrap resamples and permutation shuffles.
    seed : int
        Random seed passed to both procedures.

    Returns
    -------
    pandas.DataFrame
        One row per stop type, with columns ``stop_type``,
        ``median_with_call``, ``median_without_call``, ``diff``, ``ci_low``,
        ``ci_high`` and ``p_value``.
    """
    rows = []
    for stop_type, group in stops.groupby("stop_type"):
        with_call = group.loc[group["call_for_service"], "duration_min"]
        without_call = group.loc[~group["call_for_service"], "duration_min"]
        boot = bootstrap_median_diff(with_call, without_call, n_boot, seed)
        rows.append({
            "stop_type": stop_type,
            "median_with_call": float(np.median(with_call)),
            "median_without_call": float(np.median(without_call)),
            **boot,
            "p_value": permutation_test_median(with_call, without_call, n_perm, seed),
        })
    return pd.DataFrame(rows)
