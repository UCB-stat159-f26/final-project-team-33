"""Tests for the Question 4 helper functions in scripts/enforcement.py.

Run from the repository root (so that ``scripts`` can be imported):

    python -m unittest discover -s tests -p 'test_enforcement.py'

pytest also runs these tests, because it understands unittest classes.
"""

import math
import unittest
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box

from scripts.enforcement import (
    EARTH_RADIUS_M,
    VC_CATEGORY,
    _VC_CATEGORIES,
    assign_area,
    bootstrap_spearman,
    categorize_vc,
    fit_stops_model,
    mercator_to_lonlat,
    parse_vc_sections,
)


BOUNDARIES = Path(__file__).resolve().parents[1] / "data" / "boundaries"


def lonlat_to_mercator(lon, lat):
    """Forward Web Mercator projection, used only to build test inputs."""
    x = EARTH_RADIUS_M * math.radians(lon)
    y = EARTH_RADIUS_M * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return x, y


class MercatorToLonLatTest(unittest.TestCase):
    def test_origin_maps_to_origin(self):
        lon, lat = mercator_to_lonlat(0.0, 0.0)
        self.assertAlmostEqual(float(lon), 0.0)
        self.assertAlmostEqual(float(lat), 0.0)

    def test_round_trip_berkeley_city_hall(self):
        # Projecting a known Berkeley point forward and back should return it.
        x, y = lonlat_to_mercator(-122.2705, 37.8695)
        lon, lat = mercator_to_lonlat(x, y)
        self.assertAlmostEqual(float(lon), -122.2705, places=6)
        self.assertAlmostEqual(float(lat), 37.8695, places=6)

    def test_real_collision_lands_in_berkeley(self):
        # First row of data/bpd/raw/collisions.csv (Adeline St & Harmon St).
        lon, lat = mercator_to_lonlat(-13611162.156479014, 4558214.009118099)
        self.assertTrue(-122.32 < float(lon) < -122.23)
        self.assertTrue(37.84 < float(lat) < 37.91)

    def test_arrays_keep_shape_and_nan(self):
        lon, lat = mercator_to_lonlat([0.0, np.nan, 100.0], [0.0, 5.0, np.nan])
        self.assertEqual(lon.shape, (3,))
        self.assertTrue(np.isnan(lon[1]))
        self.assertTrue(np.isnan(lat[2]))
        self.assertFalse(np.isnan(lon[0]))


class AssignAreaTest(unittest.TestCase):
    def setUp(self):
        # Two unit squares side by side, sharing the border at lon = 1.
        self.areas = gpd.GeoDataFrame(
            {"name": ["west", "east"]},
            geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)],
            crs="EPSG:4326",
        )

    def test_points_inside_outside_and_missing(self):
        lon = [0.5, 1.5, 5.0, np.nan]
        lat = [0.5, 0.5, 5.0, 0.5]
        result = assign_area(lon, lat, self.areas, "name")
        self.assertEqual(result.iloc[0], "west")
        self.assertEqual(result.iloc[1], "east")
        self.assertTrue(pd.isna(result.iloc[2]))  # outside both squares
        self.assertTrue(pd.isna(result.iloc[3]))  # missing coordinate

    def test_keeps_series_index(self):
        lon = pd.Series([0.5, 1.5], index=[10, 20])
        lat = pd.Series([0.5, 0.5], index=[10, 20])
        result = assign_area(lon, lat, self.areas, "name")
        self.assertEqual(list(result.index), [10, 20])
        self.assertEqual(result.loc[20], "east")

    def test_each_point_gets_at_most_one_area(self):
        # A point strictly inside one square must not be duplicated, and the
        # output always has one row per input point.
        lon = [0.25, 0.75, 1.25, 1.75]
        lat = [0.5, 0.5, 0.5, 0.5]
        result = assign_area(lon, lat, self.areas, "name")
        self.assertEqual(len(result), 4)
        self.assertEqual(list(result), ["west", "west", "east", "east"])

    def test_reprojects_areas_in_other_crs(self):
        # The same squares stored in Web Mercator should give the same answer.
        areas_mercator = self.areas.to_crs(epsg=3857)
        result = assign_area([0.5, 1.5], [0.5, 0.5], areas_mercator, "name")
        self.assertEqual(list(result), ["west", "east"])

    def test_bad_inputs_raise(self):
        with self.assertRaises(KeyError):
            assign_area([0.5], [0.5], self.areas, "not_a_column")
        with self.assertRaises(ValueError):
            assign_area([0.5, 1.5], [0.5], self.areas, "name")

    def test_real_boundaries_contain_city_hall(self):
        # Integration check with the committed boundary files.
        tracts = gpd.read_file(BOUNDARIES / "census_tracts_2010.geojson")
        beats = gpd.read_file(BOUNDARIES / "police_beats.geojson")
        tract = assign_area([-122.2705], [37.8695], tracts, "tractce10").iloc[0]
        beat = assign_area([-122.2705], [37.8695], beats, "Sector").iloc[0]
        self.assertFalse(pd.isna(tract))
        self.assertFalse(pd.isna(beat))


class ParseVcSectionsTest(unittest.TestCase):
    def test_collision_format(self):
        text = "VC 21950(a): Failure to yield to pedestrian in crosswalk"
        self.assertEqual(parse_vc_sections(text), ["21950"])

    def test_several_offenses_with_pipes_and_commas(self):
        text = (
            "VC 16028(A) FAIL PROVE FIN RSP:PO REQ (I)|VC 4000(A)(1) NO REG (I),"
            "VC 23123.5(A) NO HND HLD DEVICE W/DRIVE (I)"
        )
        self.assertEqual(parse_vc_sections(text), ["16028", "4000", "23123.5"])

    def test_ignores_other_codes(self):
        text = "PC 148.9(A) GIVE FALSE ID TO PO (M),VC 23152(A) DUI ALCOHOL (M),HS 11350(A)"
        self.assertEqual(parse_vc_sections(text), ["23152"])
        self.assertEqual(parse_vc_sections("BMC 14.68.130: riding on sidewalk"), [])

    def test_removes_repeats_but_keeps_order(self):
        text = "VC 22350 UNSAFE SPEED|VC 5200(A) PLATES|VC 22350 UNSAFE SPEED"
        self.assertEqual(parse_vc_sections(text), ["22350", "5200"])

    def test_missing_values(self):
        self.assertEqual(parse_vc_sections(None), [])
        self.assertEqual(parse_vc_sections(np.nan), [])
        self.assertEqual(parse_vc_sections(""), [])
        self.assertEqual(parse_vc_sections("Unknown / Not Stated"), [])


class CategorizeVcTest(unittest.TestCase):
    def test_known_sections(self):
        self.assertEqual(categorize_vc("22350"), "speed")
        self.assertEqual(categorize_vc("21802"), "right_of_way")
        self.assertEqual(categorize_vc("21950"), "pedestrian")
        self.assertEqual(categorize_vc("21453"), "signs_signals")
        self.assertEqual(categorize_vc("22107"), "turning_lane_unsafe_driving")
        self.assertEqual(categorize_vc("23152"), "dui")
        self.assertEqual(categorize_vc("23123.5"), "phone")
        self.assertEqual(categorize_vc("24250"), "equipment")
        self.assertEqual(categorize_vc("5200"), "registration_license")
        self.assertEqual(categorize_vc("22500"), "parking_stopping")

    def test_decimal_falls_back_to_base_section(self):
        self.assertEqual(categorize_vc("14601.2"), "registration_license")
        self.assertEqual(categorize_vc("4000.1"), "registration_license")

    def test_unknown_sections_are_other(self):
        self.assertEqual(categorize_vc("99999"), "other")
        self.assertEqual(categorize_vc(""), "other")

    def test_strips_whitespace(self):
        self.assertEqual(categorize_vc(" 22350 "), "speed")

    def test_no_section_in_two_categories(self):
        # If a section were listed twice, the lookup would silently keep only
        # one of its categories.
        listed = sum(len(sections) for sections in _VC_CATEGORIES.values())
        self.assertEqual(listed, len(VC_CATEGORY))

    def test_works_with_parser_output(self):
        sections = parse_vc_sections("VC 22350 UNSAFE SPEED|VC 5200(A) PLATES")
        self.assertEqual([categorize_vc(s) for s in sections],
                         ["speed", "registration_license"])


class BootstrapSpearmanTest(unittest.TestCase):
    def test_perfect_agreement_and_reversal(self):
        x = [1, 2, 3, 4, 5, 6, 7, 8]
        same = bootstrap_spearman(x, [10, 20, 30, 40, 50, 60, 70, 80], n_boot=500)
        self.assertAlmostEqual(same["rho"], 1.0)
        self.assertAlmostEqual(same["ci_low"], 1.0)
        reverse = bootstrap_spearman(x, x[::-1], n_boot=500)
        self.assertAlmostEqual(reverse["rho"], -1.0)
        self.assertAlmostEqual(reverse["ci_high"], -1.0)

    def test_only_ranks_matter(self):
        # A huge value in one area changes nothing, because only order counts.
        x = [1, 2, 3, 4, 5, 6]
        a = bootstrap_spearman(x, [3, 1, 4, 2, 6, 5], n_boot=500)
        b = bootstrap_spearman(x, [3, 1, 4, 2, 600, 5], n_boot=500)
        self.assertAlmostEqual(a["rho"], b["rho"])

    def test_interval_contains_estimate_and_is_reproducible(self):
        rng = np.random.default_rng(0)
        x = rng.poisson(20, size=30)
        y = x * 5 + rng.poisson(40, size=30)
        first = bootstrap_spearman(x, y, n_boot=2000, seed=1)
        second = bootstrap_spearman(x, y, n_boot=2000, seed=1)
        self.assertEqual(first, second)  # same seed, same answer
        self.assertLessEqual(first["ci_low"], first["rho"])
        self.assertGreaterEqual(first["ci_high"], first["rho"])
        self.assertEqual(first["n"], 30)

    def test_drops_resamples_where_rho_is_undefined(self):
        # With 3 points, some resamples repeat one point three times, so every
        # value ties and rho is undefined; those are dropped, not counted as 0.
        result = bootstrap_spearman([1, 2, 3], [1, 3, 2], n_boot=1000)
        self.assertLess(result["n_boot_used"], 1000)
        self.assertGreater(result["n_boot_used"], 0)

    def test_bad_inputs_raise(self):
        with self.assertRaises(ValueError):
            bootstrap_spearman([1, 2, 3], [1, 2])
        with self.assertRaises(ValueError):
            bootstrap_spearman([1, 2], [1, 2])
        with self.assertRaises(ValueError):
            bootstrap_spearman([1, 2, np.nan], [1, 2, 3])


def simulate_areas(n, slope, alpha=None, seed=0):
    """Fake area counts with a known crash slope, for testing fit_stops_model.

    Stops are Poisson when alpha is None, otherwise negative binomial with
    dispersion alpha (variance = mu + alpha * mu**2).
    """
    rng = np.random.default_rng(seed)
    crashes = rng.integers(2, 60, size=n)
    population = rng.integers(1000, 9000, size=n)
    mu = np.exp(1.5 + slope * np.log(crashes))
    if alpha is None:
        stops = rng.poisson(mu)
    else:
        size = 1 / alpha
        stops = rng.negative_binomial(size, size / (size + mu))
    return pd.DataFrame({"injury_collisions": crashes, "traffic_stops": stops,
                         "population": population})


class FitStopsModelTest(unittest.TestCase):
    def test_recovers_known_slope(self):
        fit = fit_stops_model(simulate_areas(400, slope=1.0, alpha=0.5))
        self.assertAlmostEqual(fit["slope"], 1.0, delta=0.15)
        low, high = fit["slope_ci"]
        self.assertTrue(low < 1.0 < high)
        self.assertLess(fit["p_slope_0"], 0.001)   # clearly related to crashes
        self.assertEqual(fit["n"], 400)

    def test_detects_overdispersion(self):
        overdispersed = fit_stops_model(simulate_areas(400, slope=1.0, alpha=0.5))
        poisson_like = fit_stops_model(simulate_areas(400, slope=1.0, alpha=None))
        self.assertGreater(overdispersed["dispersion"], 3)
        self.assertAlmostEqual(poisson_like["dispersion"], 1.0, delta=0.3)
        self.assertAlmostEqual(overdispersed["alpha"], 0.5, delta=0.2)

    def test_slope_below_one_is_detected(self):
        fit = fit_stops_model(simulate_areas(400, slope=0.3, alpha=0.3))
        self.assertLess(fit["slope_ci"][1], 1.0)
        self.assertLess(fit["p_slope_1"], 0.001)

    def test_log_controls_enter_the_model(self):
        fit = fit_stops_model(simulate_areas(100, slope=1.0, alpha=0.5),
                              log_controls=["population"])
        self.assertIn("log_population", fit["negbin"].params.index)
        self.assertIn("log_injury_collisions", fit["negbin"].params.index)

    def test_bad_inputs_raise(self):
        areas = simulate_areas(20, slope=1.0, alpha=0.5)
        zero_crash = areas.assign(injury_collisions=0)
        with self.assertRaises(ValueError):
            fit_stops_model(zero_crash)
        negative_stops = areas.assign(traffic_stops=-1)
        with self.assertRaises(ValueError):
            fit_stops_model(negative_stops)


if __name__ == "__main__":
    unittest.main()
