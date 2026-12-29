"""Disposable native-grid fixtures for local field observation checks."""

from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from affine import Affine

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from field_quality_input import load_field


CRS = "EPSG:32631"
GRID = Affine(20, 0, 500000, 0, -20, 5800000)


def rectangle(left, top, right, bottom):
    """Make a fictional WGS84 polygon from fractional column and row bounds."""
    from rasterio.warp import transform

    corners = [(left, top), (left, bottom), (right, bottom), (right, top), (left, top)]
    x, y = zip(*(GRID * point for point in corners))
    lon, lat = transform(CRS, "EPSG:4326", x, y)
    return dict(type="Polygon", coordinates=[list(zip(lon, lat))])


def scene(path):
    return dict(path=path, pass_id="A", sensed="2025-06-01T10:00:00Z",
                received="2025-06-01T12:00:00Z")


class FieldInputTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name) / "input"
        (self.base / "tiles").mkdir(parents=True)
        self.spec = dict(field=rectangle(0, 0, 8, 8), target=rectangle(1, 1, 3, 3),
                         reference=rectangle(5, 5, 7, 7), scenes=[scene("tiles/a.tif")])
        self.data = np.arange(64, dtype=np.uint8).reshape(8, 8) % 12
        self.write_tile("tiles/a.tif")

    def write_tile(self, name, data=None, mask=None, **options):
        import rasterio

        if data is None:
            data = self.data
        settings = dict(driver="GTiff", crs=CRS, transform=GRID, width=data.shape[1],
                        height=data.shape[0], dtype=data.dtype, count=1, nodata=0)
        settings.update(options)
        with rasterio.Env(GDAL_TIFF_INTERNAL_MASK=True):
            with rasterio.open(self.base / name, "w", **settings) as output:
                output.write(data, 1)
                if mask is not None:
                    output.write_mask(mask)

    def test_native_cells_holes_and_metadata(self):
        self.spec["field"]["coordinates"] += rectangle(3, 3, 4, 4)["coordinates"]
        field, target, reference, scenes = load_field(self.spec, self.base)
        for mask in (field, target, reference):
            self.assertEqual(mask.dtype, np.bool_)
            self.assertEqual(mask.shape, (10, 10))
        self.assertEqual(field.sum(), 63)
        self.assertFalse(field[4, 4])
        self.assertTrue(target[2:4, 2:4].all())
        self.assertTrue(reference[6:8, 6:8].all())
        self.assertEqual(target.sum(), 4)
        self.assertEqual(reference.sum(), 4)
        result = scenes[0].copy()
        scl = result.pop("scl")
        self.assertEqual(scl.dtype, np.uint8)
        np.testing.assert_array_equal(scl, np.pad(self.data, 1))
        self.assertEqual(dict(result, path="tiles/a.tif"), scene("tiles/a.tif"))
        self.assertEqual(self.spec["scenes"], [scene("tiles/a.tif")])

    def test_partial_first_tile_whole_cell_offsets_and_internal_mask(self):
        mask = np.full((8, 8), 255, dtype=np.uint8)
        mask[1, 1] = 0
        self.write_tile("b.tiff", mask=mask, transform=GRID * Affine.translation(3, -2))
        self.spec["scenes"].insert(0, scene("b.tiff"))
        field, _, _, scenes = load_field(self.spec, self.base)
        self.assertEqual(field.sum(), 64)
        expected = np.zeros((10, 10), dtype=np.uint8)
        expected[:7, 4:] = self.data[1:, :6]
        expected[0, 5] = 0
        np.testing.assert_array_equal(scenes[0]["scl"], expected)
        np.testing.assert_array_equal(scenes[1]["scl"], np.pad(self.data, 1))

    def test_subpixel_regions_are_retained_as_empty_masks(self):
        self.spec.update(field=rectangle(0, 0, 0.25, 8), target=rectangle(0.01, 1, 0.2, 3),
                         reference=rectangle(0.01, 5, 0.2, 7))
        field, target, reference, scenes = load_field(self.spec, self.base)
        self.assertFalse(field.any() or target.any() or reference.any())
        self.assertEqual(scenes[0]["scl"].shape, (10, 3))

    def test_reject_invalid_polygons_and_unbounded_windows(self):
        open_ring = rectangle(0, 0, 8, 8)
        open_ring["coordinates"][0].pop()
        bow = rectangle(1, 1, 3, 3)
        ring = bow["coordinates"][0]
        ring[1], ring[2] = ring[2], ring[1]
        invalid = rectangle(1, 1, 3, 3)
        invalid["coordinates"][0][1] = (float("nan"), 52)
        for change in [dict(field=open_ring), dict(target=bow), dict(reference=invalid),
                       dict(target=rectangle(-1, 1, 3, 3)), dict(target=rectangle(4, 4, 5.1, 5.1)),
                       dict(field=rectangle(0, 0, 511, 8)), dict(scenes=[]),
                       dict(scenes=self.spec["scenes"] * 65)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                load_field(dict(self.spec, **change), self.base)

    def test_reject_wrong_grid_or_band(self):
        self.spec["scenes"].append(scene("b.tif"))
        for options in [dict(crs="EPSG:32632"), dict(crs="EPSG:4326"), dict(crs="EPSG:2263"),
                        dict(transform=GRID * Affine.translation(0.5, 0)),
                        dict(transform=GRID * Affine.translation(0, 40)),
                        dict(transform=GRID * Affine.scale(0.5)), dict(transform=GRID * Affine.rotation(1)),
                        dict(dtype="uint16"), dict(count=2), dict(nodata=255),
                        dict(data=np.full_like(self.data, 12))]:
            self.write_tile("b.tif", **options)
            with self.subTest(options=options), self.assertRaises(ValueError):
                load_field(self.spec, self.base)

    def test_reject_nonlocal_or_disguised_inputs(self):
        outside = self.base.parent / "outside.tif"
        self.write_tile(outside)
        (self.base / "link.tif").symlink_to(outside)
        (self.base / "other.bin").write_bytes((self.base / "tiles/a.tif").read_bytes())
        (self.base / "alias.tif").symlink_to("other.bin")
        (self.base / "other.tif").write_text('<VRTDataset rasterXSize="1" rasterYSize="1"/>')
        for name in [str(outside), "../outside.tif", "link.tif", "alias.tif", "other.tif",
                     "https://example.invalid/tile.tif", "/vsicurl/remote.tif", "absent.tif"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                load_field(dict(self.spec, scenes=[scene(name)]), self.base)

    def test_repeated_file_cannot_be_a_second_acquisition(self):
        (self.base / "copy.tif").symlink_to("tiles/a.tif")
        extra = dict(scene("copy.tif"), pass_id="B")
        with self.assertRaisesRegex(ValueError, "only once"):
            load_field(dict(self.spec, scenes=self.spec["scenes"] + [extra]), self.base)

    def test_late_file_does_not_set_the_grid_or_require_a_download(self):
        from field_round import assess
        late = dict(scene("unavailable.tif"), received="2025-06-02T12:00:00Z")
        case = dict(self.spec, id="X", scenes=[late] + self.spec["scenes"])
        spec = dict(as_of="2025-06-01T13:00:00Z", cases=[case])
        result = assess(spec, self.base)["cases"][0]
        self.assertEqual(result["excluded_late"], 1)
        self.assertEqual(result["quality"]["files"], 1)
        case["scenes"] = [late]
        result = assess(spec, self.base)["cases"][0]
        self.assertEqual(result["action"], "review")
        self.assertIsNone(result["quality"])


if __name__ == "__main__":
    unittest.main()
