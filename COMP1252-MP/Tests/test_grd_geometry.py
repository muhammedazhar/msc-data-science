"""Independent geometry checks using a straight northbound orbit at the equator."""
from math import acos, cos, degrees, hypot, radians, sin
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.grd_geometry import grid_error, locate


EARTH = 6378137
SATELLITE = EARTH + 700000
MID_RANGE = hypot(SATELLITE - EARTH * cos(radians(4)), EARTH * sin(radians(4)))


def point(column):
    # One metre in slant range corresponds to two metres in ground range.
    distance = MID_RANGE + (column - 50) * 5
    angle = (SATELLITE**2 + EARTH**2 - distance**2) / (2 * SATELLITE * EARTH)
    return degrees(acos(angle))


def annotation():
    def orbit(second):
        return f"""<orbit><time>2025-01-01T00:00:{second:02d}</time><frame>Earth Fixed</frame>
          <position><x>{SATELLITE}</x><y>0</y><z>{7500 * (second - 5)}</z></position>
          <velocity><x>0</x><y>0</y><z>7500</z></velocity></orbit>"""

    def conversion(second):
        return f"""<coordinateConversion>
          <azimuthTime>2025-01-01T00:00:{second:02d}</azimuthTime>
          <sr0>{MID_RANGE - 250}</sr0><gr0>0</gr0>
          <srgrCoefficients count="2">0 2</srgrCoefficients>
          <grsrCoefficients count="2">{MID_RANGE - 250} 0.5</grsrCoefficients>
          </coordinateConversion>"""

    def tie(column):
        return f"""<geolocationGridPoint><longitude>{point(column)}</longitude>
          <latitude>0</latitude><height>0</height><line>4000</line>
          <pixel>{column}</pixel></geolocationGridPoint>"""

    return f"""<product><adsHeader><productType>GRD</productType><mode>IW</mode></adsHeader>
      <generalAnnotation><orbitList count="2">{orbit(0)}{orbit(10)}</orbitList></generalAnnotation>
      <imageAnnotation><imageInformation>
        <productFirstLineUtcTime>2025-01-01T00:00:01</productFirstLineUtcTime>
        <productLastLineUtcTime>2025-01-01T00:00:09</productLastLineUtcTime>
        <numberOfLines>8001</numberOfLines><numberOfSamples>101</numberOfSamples>
        <azimuthTimeInterval>0.001</azimuthTimeInterval><rangePixelSpacing>10</rangePixelSpacing>
      </imageInformation><processingInformation>
        <srgrConversionApplied>true</srgrConversionApplied>
        <bistaticDelayCorrectionApplied>true</bistaticDelayCorrectionApplied>
        <ellipsoidName>WGS84</ellipsoidName></processingInformation></imageAnnotation>
      <coordinateConversion><coordinateConversionList count="2">
        {conversion(0)}{conversion(10)}</coordinateConversionList></coordinateConversion>
      <geolocationGrid><geolocationGridPointList count="2">{tie(25)}{tie(75)}
      </geolocationGridPointList></geolocationGrid></product>""".encode()


class TestGeometry(unittest.TestCase):
    def test_geocodes_right_looking_points_and_accounts_for_delay(self):
        rows, cols = locate(annotation(), [point(25), 4, point(75)], [0]*3, [0]*3)
        expected = 4000 + np.array([125, 0, -125]) / 299792.458
        np.testing.assert_allclose(rows, expected, rtol=0, atol=0.00001)
        np.testing.assert_allclose(cols, [25, 50, 75], rtol=0, atol=0.00001)

    def test_height_changes_range(self):
        _, cols = locate(annotation(), [4, 4], [0, 0], [0, 100])
        self.assertLess(cols[1], cols[0] - 15)

    def test_interpolates_ground_range_polynomial(self):
        data = annotation().replace(b">0 2<", b">0 1<", 1).replace(b">0 2<", b">0 3<")
        _, cols = locate(data, [4, 4], [0, 0], [0, 0])
        self.assertAlmostEqual(cols[0], 50, places=6)

    def test_rejects_left_look_outside_and_invalid_height(self):
        for lon, lat, h in [(-4, 0, 0), (5, 0, 0), (4, 1, 0), (4, 0, np.nan)]:
            with self.subTest(lon=lon, lat=lat, height=h), self.assertRaises(ValueError):
                locate(annotation(), [lon], [lat], [h])

    def test_rejects_inconsistent_or_unsupported_metadata(self):
        for old, new in [(b"Earth Fixed", b"Inertial"), (b"8001", b"8002"),
                         (b">true<", b">false<"), (b'count="2"', b'count="3"'),
                         (b">0 2<", b">nan 2<")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                grid_error(annotation().replace(old, new))

    def test_checks_whole_tie_grid(self):
        self.assertLess(grid_error(annotation()), 0.001)
        with self.assertRaisesRegex(ValueError, "half a pixel"):
            grid_error(annotation().replace(b"<pixel>75", b"<pixel>74"))
