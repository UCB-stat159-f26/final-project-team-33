"""Helper functions for Question 4: is traffic enforcement aimed at where crashes happen?

The Q4 analysis has to put two datasets on the same footing before they can be
compared:

* Collisions record their location in Web Mercator x/y (meters), while stops use
  latitude/longitude, so collisions are converted first (``mercator_to_lonlat``).
* Neither dataset has an area code, so every point is matched to a census tract
  or police beat polygon (``assign_area``).
* Collisions record their primary cause and stops record the offenses involved,
  both as California Vehicle Code (VC) text. We pull out the section numbers
  (``parse_vc_sections``) and sort them into shared categories (``categorize_vc``)
  so that crash causes and stop reasons can be compared directly.
* To measure whether areas with more crashes also get more stops, we use a
  Spearman rank correlation with a bootstrap confidence interval
  (``bootstrap_spearman``).
* To measure how stops scale with crashes, we fit Poisson and negative binomial
  regressions of stops on injury collisions (``fit_stops_model``).
"""

import re

import geopandas as gpd
import numpy as np
import pandas as pd


# Radius of the sphere used by Web Mercator (EPSG:3857), in metres.
EARTH_RADIUS_M = 6378137.0


def mercator_to_lonlat(x, y):
    """Convert Web Mercator coordinates (EPSG:3857) to longitude and latitude (EPSG:4326).

    The BPD collision data stores locations as Web Mercator x/y in metres, while
    the stop data and the boundary files use longitude/latitude in degrees. This
    is the standard inverse of the spherical Mercator projection, so it needs no
    mapping library.

    Parameters
    ----------
    x : float or array-like of float
        Easting in metres (the collision ``x`` column).
    y : float or array-like of float
        Northing in metres (the collision ``y`` column).

    Returns
    -------
    tuple of (numpy.ndarray, numpy.ndarray)
        Longitude and latitude in degrees, with the same shape as the inputs.
        Missing inputs (NaN) stay NaN.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)

    # Longitude is linear in x: divide by the radius to get radians.
    lon = np.degrees(x / EARTH_RADIUS_M)
    # Latitude needs the inverse Gudermannian function, because Mercator
    # stretches distances more and more as you move away from the equator.
    lat = np.degrees(2.0 * np.arctan(np.exp(y / EARTH_RADIUS_M)) - np.pi / 2.0)
    return lon, lat


def assign_area(lon, lat, areas, id_col):
    """Find which area polygon each point falls in.

    Used to give every stop and collision a census tract or police beat, so the
    two datasets can be counted by area.

    Parameters
    ----------
    lon : pandas.Series or array-like of float
        Longitude of each point, in degrees.
    lat : pandas.Series or array-like of float
        Latitude of each point, in degrees. Must be the same length as ``lon``.
    areas : geopandas.GeoDataFrame
        Area polygons, for example read from ``data/boundaries/*.geojson``.
        Reprojected to EPSG:4326 if it uses another coordinate system.
    id_col : str
        Column of ``areas`` holding the area identifier (for example ``"Sector"``
        for beats or ``"tractce10"`` for census tracts).

    Returns
    -------
    pandas.Series
        The area identifier for each point, in input order. If ``lon`` is a
        Series its index is kept; otherwise the index is 0..n-1. Points that are
        missing or fall outside every polygon get NaN.

    Raises
    ------
    KeyError
        If ``id_col`` is not a column of ``areas``.
    ValueError
        If ``lon`` and ``lat`` have different lengths.
    """
    if id_col not in areas.columns:
        raise KeyError(f"{id_col!r} is not a column of the areas table")

    # Keep the caller's index so the result lines up with their dataframe.
    index = lon.index if isinstance(lon, pd.Series) else None
    lon = np.asarray(lon, dtype=float)
    lat = np.asarray(lat, dtype=float)
    if lon.shape != lat.shape:
        raise ValueError("lon and lat must have the same length")
    if index is None:
        index = pd.RangeIndex(len(lon))

    # Both layers must use the same coordinate system for the join to be valid.
    if areas.crs is not None and areas.crs.to_epsg() != 4326:
        areas = areas.to_crs(epsg=4326)

    points = gpd.GeoDataFrame(
        {"_row": np.arange(len(lon))},
        geometry=gpd.points_from_xy(lon, lat),
        crs="EPSG:4326",
    )
    # Points with missing coordinates cannot be placed, so leave them out of the
    # join; they come back as NaN below.
    points = points[~(np.isnan(lon) | np.isnan(lat))]

    joined = gpd.sjoin(points, areas[[id_col, "geometry"]], how="left", predicate="within")
    # A point exactly on a shared border can match two polygons. Keep the first
    # match so each point is counted in exactly one area.
    joined = joined.drop_duplicates(subset="_row", keep="first")

    result = pd.Series(np.nan, index=range(len(lon)), dtype=object, name=id_col)
    result.loc[joined["_row"].to_numpy()] = joined[id_col].to_numpy()
    result.index = index
    return result


# A section number such as "22350", "4000" or "23123.5", following "VC".
# Subsections such as "(A)(1)" are deliberately dropped: the analysis works at
# the section level, and the two datasets write subsections inconsistently.
_VC_PATTERN = re.compile(r"\bVC\s*(\d+(?:\.\d+)?)", flags=re.IGNORECASE)


def parse_vc_sections(text):
    """Extract California Vehicle Code section numbers from free text.

    Handles both formats in the BPD data:

    * collisions: ``"VC 21950(a): Failure to yield to pedestrian in crosswalk"``
    * stops: ``"VC 16028(A) FAIL PROVE FIN RSP:PO REQ (I)|VC 4000(A)(1) NO REG..."``,
      where several offenses are joined by ``|`` or ``,``.

    Codes from other laws (Penal Code ``PC``, Health and Safety ``HS``, Berkeley
    Municipal Code ``BMC``) are ignored, because Q4 is about traffic offenses.

    Parameters
    ----------
    text : str or None
        One cell of a collision cause or stop offense column. Missing values
        (None or NaN) are allowed.

    Returns
    -------
    list of str
        Section numbers in the order they first appear, without duplicates,
        for example ``["16028", "4000"]``. Empty if there are none.
    """
    # pd.isna catches None and float NaN, which pandas uses for empty cells.
    if text is None or (not isinstance(text, str) and pd.isna(text)):
        return []

    sections = []
    for section in _VC_PATTERN.findall(str(text)):
        if section not in sections:  # keep order, drop repeats
            sections.append(section)
    return sections


# Shared categories for crash causes and stop offenses, keyed by VC section.
#
# The first six groups are driving behaviours that cause collisions (they match
# the collision data's own "PCF Category" labels). The last four are offenses
# that do not, by themselves, cause crashes: equipment, paperwork, parking and
# phone use. Phone use has no matching crash cause in the BPD collision data,
# so it is kept separate rather than folded into a crash category.
# The sections listed cover the common codes seen in both datasets
# (October 2020 onward); anything else falls into "other".
_VC_CATEGORIES = {
    "speed": [
        "22348", "22349", "22350", "22351", "22352", "22356",
    ],
    "right_of_way": [
        "21800", "21801", "21802", "21803", "21804", "21806",
    ],
    "pedestrian": [
        # Drivers failing to yield to pedestrians, and pedestrians' own
        # violations (crossing against signals or outside crosswalks).
        "21456", "21949", "21950", "21951", "21952", "21954", "21955",
    ],
    "signs_signals": [
        "21451", "21452", "21453", "21454", "21455", "21457", "21461",
        "21461.5", "21462", "22101", "22450", "22454", "22451", "22452", "38300",
    ],
    "turning_lane_unsafe_driving": [
        # Unsafe turns and lane changes, following too closely, wrong-way and
        # reckless driving.
        "21235", "21650", "21651", "21654", "21655", "21657", "21658",
        "21659", "21660", "21663", "21703", "21750", "21751", "21752",
        "21754", "21755", "21760", "21460", "22100", "22102", "22103", "22105", "22106",
        "22107", "22108", "22109", "22110", "23103", "23104", "23109",
    ],
    "dui": [
        "21200.5", "23140", "23152", "23153", "23222", "23224",
    ],
    "phone": [
        "23123", "23123.5", "23124",
    ],
    "equipment": [
        # Lights, windows, mufflers, tyres, seat belts and similar.
        "24002", "24250", "24251", "24252", "24400", "24409", "24600",
        "24601", "24603", "24607", "25950", "26101", "26708", "26710", "27150",
        "27151", "27315", "27360", "27400", "27465", "27803",
    ],
    "registration_license": [
        # Registration, plates, driver's licence and proof of insurance.
        "4000", "4152.5", "4159", "4454", "4462", "4463", "4464", "5200", "5201",
        "5202", "5204", "12500", "12951", "14601", "16028",
    ],
    "parking_stopping": [
        "22400", "22500", "22502", "22515", "22517",
    ],
}

# Flip the lists into a lookup table: section -> category.
VC_CATEGORY = {
    section: category
    for category, sections in _VC_CATEGORIES.items()
    for section in sections
}


def categorize_vc(section):
    """Map a Vehicle Code section to a shared crash-cause/stop-reason category.

    The same table is used for collision causes and for stop offenses, which is
    what lets Q4 compare "what causes crashes" with "what officers stop people
    for" in the same terms.

    Parameters
    ----------
    section : str
        A section number as returned by ``parse_vc_sections``, for example
        ``"22350"`` or ``"14601.2"``.

    Returns
    -------
    str
        One of ``"speed"``, ``"right_of_way"``, ``"pedestrian"``,
        ``"signs_signals"``, ``"turning_lane_unsafe_driving"``, ``"dui"``,
        ``"phone"``, ``"equipment"``, ``"registration_license"``,
        ``"parking_stopping"``, or ``"other"`` for sections not in the table.
        A decimal sub-number that is not listed falls back to its base section,
        so ``"14601.2"`` is treated as ``"14601"``.
    """
    section = str(section).strip()
    if section in VC_CATEGORY:
        return VC_CATEGORY[section]

    # e.g. "14601.2" (driving with a licence suspended for DUI) -> "14601".
    base = section.split(".")[0]
    return VC_CATEGORY.get(base, "other")


def bootstrap_spearman(x, y, n_boot=10_000, ci=0.95, seed=159):
    """Spearman rank correlation with a percentile bootstrap confidence interval.

    Q4 asks whether areas that rank high on injury collisions also rank high on
    traffic stops. Spearman's rho answers that using ranks only, so one very
    busy area cannot dominate the result. With only 14 to 33 areas, the
    p-value alone says little about how precise rho is, so we also bootstrap:
    resample the areas with replacement (keeping each area's pair of counts
    together), recompute rho each time, and take the middle ``ci`` share of
    those values as the interval.

    Parameters
    ----------
    x, y : array-like of float
        Paired values, one per area (for example injury collisions and traffic
        stops). Must be the same length, at least 3, with no missing values.
    n_boot : int, default 10,000
        Number of bootstrap resamples.
    ci : float, default 0.95
        Confidence level of the interval, between 0 and 1.
    seed : int, default 159
        Random seed, so the interval is the same every time the analysis runs.

    Returns
    -------
    dict
        ``rho`` (Spearman correlation on the original data), ``p_value``
        (two-sided test of rho = 0 from scipy), ``ci_low`` and ``ci_high``
        (bootstrap interval), ``n`` (number of areas), and ``n_boot_used``
        (resamples kept; a resample is dropped if one variable is constant in
        it, because rho is undefined then).

    Raises
    ------
    ValueError
        If the inputs differ in length, have fewer than 3 values, or contain
        missing values.
    """
    # Imported here so the rest of the module does not depend on scipy.
    from scipy.stats import spearmanr, rankdata

    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if x.shape != y.shape or x.ndim != 1:
        raise ValueError("x and y must be one-dimensional and the same length")
    if len(x) < 3:
        raise ValueError("need at least 3 paired values")
    if np.isnan(x).any() or np.isnan(y).any():
        raise ValueError("x and y must not contain missing values")

    rho, p_value = spearmanr(x, y)

    rng = np.random.default_rng(seed)
    n = len(x)
    # Each row of `idx` is one resample of area positions, drawn with replacement.
    idx = rng.integers(0, n, size=(n_boot, n))
    boot = np.empty(n_boot)
    for b in range(n_boot):
        xb, yb = x[idx[b]], y[idx[b]]
        # Spearman's rho is the Pearson correlation of the ranks (ties averaged).
        rx, ry = rankdata(xb), rankdata(yb)
        if rx.std() == 0 or ry.std() == 0:
            boot[b] = np.nan  # undefined when every value is tied
        else:
            boot[b] = np.corrcoef(rx, ry)[0, 1]

    kept = boot[~np.isnan(boot)]
    alpha = (1 - ci) / 2
    ci_low, ci_high = np.quantile(kept, [alpha, 1 - alpha])

    return {
        "rho": float(rho),
        "p_value": float(p_value),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "n": n,
        "n_boot_used": int(len(kept)),
    }


def fit_stops_model(counts, crash_col="injury_collisions", stops_col="traffic_stops",
                    log_controls=()):
    """Fit count regressions of traffic stops on injury collisions across areas.

    The model is

        log(expected stops) = b0 + b1 * log(crashes) [+ b2 * log(control) ...]

    so ``b1`` is an elasticity: if an area has 1% more injury collisions, it is
    expected to have about ``b1``% more stops. ``b1 = 1`` means stops rise in
    proportion to crashes (every area gets the same number of stops per
    crash), ``b1 < 1`` means high-crash areas get fewer stops per crash, and
    ``b1 = 0`` means stops do not depend on crashes at all.

    Stops are counts, so we first fit a Poisson regression and measure
    overdispersion: how much more the counts vary than a Poisson model allows
    (Pearson chi-square divided by residual degrees of freedom; about 1 under
    Poisson). When it is well above 1, the Poisson standard errors are too
    small, so we also fit a negative binomial regression, which adds a
    parameter (``alpha``) for the extra variation. The negative binomial fit is
    the one to report.

    Parameters
    ----------
    counts : pandas.DataFrame
        One row per area, with the stop count, crash count and any controls.
    crash_col : str, default "injury_collisions"
        Column with the crash count. Must be positive in every row, because
        the model uses its logarithm.
    stops_col : str, default "traffic_stops"
        Column with the stop count (the outcome). Non-negative whole numbers.
    log_controls : sequence of str, default ()
        Extra columns entered as logarithms, for example ``["population"]``.
        Must be positive in every row.

    Returns
    -------
    dict
        ``poisson`` and ``negbin`` (fitted statsmodels results), ``dispersion``
        (Pearson chi-square / df from the Poisson fit), ``slope`` (the
        negative binomial b1), ``slope_ci`` (its 95% confidence interval as a
        tuple), ``p_slope_0`` and ``p_slope_1`` (two-sided p-values for
        b1 = 0 and b1 = 1), ``alpha`` (negative binomial dispersion) and ``n``
        (number of areas).

    Raises
    ------
    ValueError
        If a crash or control value is zero, negative or missing, or a stop
        count is negative or missing.
    """
    import statsmodels.api as sm

    stops = counts[stops_col].to_numpy(dtype=float)
    if np.isnan(stops).any() or (stops < 0).any():
        raise ValueError(f"{stops_col} must be non-negative with no missing values")

    # Design matrix: a constant plus the log of the crash count and each control.
    design = pd.DataFrame(index=counts.index)
    for col in [crash_col, *log_controls]:
        values = counts[col].to_numpy(dtype=float)
        if np.isnan(values).any() or (values <= 0).any():
            raise ValueError(f"{col} must be positive in every row (the model uses its log)")
        design[f"log_{col}"] = np.log(values)
    design = sm.add_constant(design, has_constant="add")
    slope_name = f"log_{crash_col}"

    # A named Series so model summaries label the outcome (e.g. "traffic_stops").
    stops = pd.Series(stops, index=counts.index, name=stops_col)
    poisson = sm.GLM(stops, design, family=sm.families.Poisson()).fit()
    dispersion = poisson.pearson_chi2 / poisson.df_resid

    # disp=0 silences the optimizer's progress messages.
    negbin = sm.NegativeBinomial(stops, design).fit(disp=0, maxiter=200)
    slope = negbin.params[slope_name]
    se = negbin.bse[slope_name]
    ci_low, ci_high = negbin.conf_int().loc[slope_name]

    # Wald tests of b1 = 0 (no relation) and b1 = 1 (stops proportional to crashes).
    from scipy.stats import norm
    p_slope_0 = 2 * norm.sf(abs(slope / se))
    p_slope_1 = 2 * norm.sf(abs((slope - 1) / se))

    return {
        "poisson": poisson,
        "negbin": negbin,
        "dispersion": float(dispersion),
        "slope": float(slope),
        "slope_ci": (float(ci_low), float(ci_high)),
        "p_slope_0": float(p_slope_0),
        "p_slope_1": float(p_slope_1),
        "alpha": float(negbin.params["alpha"]),
        "n": int(len(counts)),
    }
