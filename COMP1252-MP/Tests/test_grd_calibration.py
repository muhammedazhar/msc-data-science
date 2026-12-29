"""Synthetic Sentinel-1 GRD annotations. No network or image files."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.grd_calibration import calibrate


PRODUCT = "S1C_IW_GRDH_1SDV_20250727T061348_20250727T061350_003402_006D7F_9883"
HEADER = b"""<adsHeader><missionId>S1C</missionId><mode>IW</mode><swath>IW</swath>
<productType>GRD</productType><polarisation>VH</polarisation><imageNumber>002</imageNumber>
<absoluteOrbitNumber>3402</absoluteOrbitNumber><missionDataTakeId>28031</missionDataTakeId>
<startTime>2025-07-27T06:13:48.100000</startTime><stopTime>2025-07-27T06:13:50.100000</stopTime>
</adsHeader>"""
ANNOTATION = b"<product>" + HEADER + b"""<imageAnnotation>
<imageInformation><numberOfLines>3</numberOfLines><numberOfSamples>5</numberOfSamples>
<azimuthTimeInterval>1</azimuthTimeInterval><pixelValue>Detected</pixelValue>
<outputPixels>16 bit Unsigned Integer</outputPixels></imageInformation>
<processingInformation><detectionPerformed>true</detectionPerformed>
<srgrConversionApplied>true</srgrConversionApplied>
<thermalNoiseCorrectionPerformed>false</thermalNoiseCorrectionPerformed>
</processingInformation></imageAnnotation></product>"""


def vectors(tag, key, first, last):
    def vector(second, samples):
        return (f"<{tag}><azimuthTime>2025-07-27T06:13:{second}.100000</azimuthTime>"
                f'<pixel count="2">0 4</pixel><{key} count="2">{samples}</{key}></{tag}>')

    return (f'<{tag}List count="2">' + vector(48, first) + vector(50, last) + f"</{tag}List>").encode()


CALIBRATION = (b"<calibration>" + HEADER
               + vectors("calibrationVector", "sigmaNought", "2 6", "6 10") + b"</calibration>")
BLOCK = b"""<noiseAzimuthVector><swath>IW1</swath>
<firstAzimuthLine>0</firstAzimuthLine><lastAzimuthLine>2</lastAzimuthLine>
<firstRangeSample>0</firstRangeSample><lastRangeSample>4</lastRangeSample>
<line count="2">0 2</line><noiseAzimuthLut count="2">2 4</noiseAzimuthLut></noiseAzimuthVector>"""
NOISE = (b"<noise>" + HEADER + vectors("noiseRangeVector", "noiseRangeLut", "1 5", "3 7")
         + b'<noiseAzimuthVectorList count="1">' + BLOCK + b"</noiseAzimuthVectorList></noise>")


def run_sample(**changes):
    args = dict(product=PRODUCT, band="vh", annotation=ANNOTATION, calibration=CALIBRATION,
                noise=NOISE, rows=[1], cols=[2], dn=[10])
    return calibrate(**{**args, **changes})


class CalibrationTests(unittest.TestCase):
    def test_interpolate_before_squaring_and_keep_raw_uint16_from_overflowing(self):
        # Centre sigma LUT = 6. Noise power = 4 range times 3 azimuth.
        values = run_sample(rows=[2, 1, 0], cols=[4, 2, 0], dn=np.array([8, 10, 300], dtype="uint16"))
        np.testing.assert_allclose(values, [(64 - 28) / 100, (100 - 12) / 36, (90000 - 2) / 4])

    def test_already_corrected_skips_noise_subtraction(self):
        np.testing.assert_allclose(run_sample(annotation=ANNOTATION.replace(b"false", b"true")), [100/36])

    def test_different_azimuth_factors_on_either_side_of_a_swath_transition(self):
        first = BLOCK.replace(b">4</lastRange", b">1</lastRange")
        second = (BLOCK.replace(b"IW1", b"IW2").replace(b">0</firstRange", b">2</firstRange")
                  .replace(b">2 4</noiseAzimuthLut", b">4 6</noiseAzimuthLut"))
        tables = (NOISE.replace(b'count="1"', b'count="2"').replace(BLOCK, first + second)
                  .replace(b'count="2">0 4</pixel>', b'count="4">0 1 2 4</pixel>')
                  .replace(b'count="2">1 5', b'count="4">1 1 3 3')
                  .replace(b'count="2">3 7', b'count="4">1 1 3 3'))
        got = run_sample(rows=[1, 1], cols=[1, 2], dn=[10, 10], noise=tables)
        np.testing.assert_allclose(got, [(100 - 1*3) / 25, (100 - 3*5) / 36])

    def test_signed_samples_only_for_subsequent_linear_resampling(self):
        with self.assertRaises(ValueError):
            run_sample(dn=[2])
        np.testing.assert_allclose(run_sample(dn=[2], keep_signed=True), [-8/36])

    def test_wrong_identity(self):
        for change in (dict(band="vv"), dict(product=PRODUCT.replace("006D7F", "006D7E")),
                       dict(noise=NOISE.replace(b"S1C", b"S1A")),
                       dict(calibration=CALIBRATION.replace(b"3402", b"3401")),
                       dict(calibration=CALIBRATION.replace(b"48.1", b"48.2"))):
            with self.subTest(field=list(change)), self.assertRaises(ValueError):
                run_sample(**change)

    def test_unsupported_or_ambiguous_annotations(self):
        for change in (dict(annotation=ANNOTATION.replace(b"false", b"unknown")),
                       dict(annotation=ANNOTATION.replace(b"Detected", b"Complex")),
                       dict(annotation=b"<!DOCTYPE product>" + ANNOTATION),
                       dict(noise=NOISE[:-4]),
                       dict(noise=NOISE.replace(b"1 5", b"0 5")),
                       dict(noise=NOISE.replace(b">0</firstRangeSample>", b">3</firstRangeSample>")),
                       dict(noise=NOISE.replace(b'count="1"', b'count="2"').replace(BLOCK, BLOCK + BLOCK)),
                       dict(calibration=CALIBRATION.replace(b"2 6", b"NaN 6")),
                       dict(calibration=CALIBRATION.replace(b"0 4", b"4 0")),
                       dict(calibration=CALIBRATION.replace(b'count="2"', b'count="3"'))):
            with self.subTest(field=list(change)), self.assertRaises(ValueError):
                run_sample(**change)

    def test_missing_or_invalid_raw_data(self):
        for change in (dict(dn=[0]), dict(dn=[65535]), dict(dn=[np.nan]), dict(rows=[1.5]),
                       dict(cols=[5]), dict(rows=[-1]), dict(cols=[1, 2]), dict(rows=[], cols=[], dn=[])):
            with self.subTest(field=list(change)), self.assertRaises(ValueError):
                run_sample(**change, keep_signed=True)
