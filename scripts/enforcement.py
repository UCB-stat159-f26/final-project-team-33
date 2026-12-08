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
