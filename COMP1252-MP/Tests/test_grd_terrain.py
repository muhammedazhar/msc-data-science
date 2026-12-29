"""Check elevation registration and vertical datum conversion without network access."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np
import rasterio
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.grd_terrain import GEOID, _bilinear, heights


class TerrainTests(unittest.TestCase):
    def test_bilinear_on_a_point_grid_including_a_block_corner(self):
        rows, cols = np.indices((256, 256))
        values = (2 * rows + 3 * cols).astype("float32")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.tif"
            with rasterio.open(path, "w", driver="GTiff", width=256, height=256, count=1,
                               tiled=True, blockxsize=64, blockysize=64, crs="EPSG:4326",
                               transform=from_origin(-0.0005, 53.001, 0.001, 0.002), dtype="float32") as dst:
                dst.update_tags(AREA_OR_POINT="Point")
                dst.write(values, 1)
            payload = path.read_bytes()
        client = Mock()
        client.range.side_effect = lambda url, a, b: (payload[a:b+1], dict(size=len(payload), modified="known"))
        x, y = np.array([0, 127.25, 200.75]), np.array([0, 127.75, 193.5])
        args = client, "fixture", x * 0.001, 53 - y * 0.002, values.shape, 4326
        z = _bilinear(*args, 0, 53, 0.001, 0.002)
        np.testing.assert_allclose(z, 3 * x + 2 * y, atol=1e-8)
        with self.assertRaisesRegex(ValueError, "registration"):
            _bilinear(*args, -0.0005, 53, 0.001, 0.002)

    @patch("land_sources.grd_terrain.read_values")
    def test_ellipsoid_height_adds_geoid(self, read):
        read.side_effect = [np.full(8, 3.5), np.full(8, 46.5)]
        z, urls = heights(Mock(), [0.3, 0.301], [52.6, 52.6])
        np.testing.assert_allclose(z, [50, 50])
        self.assertTrue(urls[0].endswith("Copernicus_DSM_COG_10_N52_00_E000_00_DEM.tif"))
        self.assertEqual(urls[1], GEOID)
        self.assertEqual([call.args[4] for call in read.call_args_list], [(3600, 2400), (4321, 8640)])
        self.assertEqual([call.kwargs["grid"][0] for call in read.call_args_list], [4326, 4979])

    @patch("land_sources.grd_terrain.read_values")
    def test_missing_neighbour_and_bad_geoid(self, read):
        read.side_effect = [np.array([-32767, 1, 1, 1]), np.zeros(4), np.full(4, 500)]
        with self.assertRaisesRegex(ValueError, "terrain sample"):
            heights(Mock(), [-0.3], [52.6])
        self.assertIn("N52_00_W001_00", read.call_args.args[1])
        with self.assertRaisesRegex(ValueError, "undulation"):
            heights(Mock(), [1.3], [52.7])

    def test_reject_bad_inputs_crossings_and_extrapolation(self):
        client = Mock()
        for lon, lat in (([], []), ([np.nan], [52.5]), ([0], [49.5]), ([0.3], [52.3, 52.4]),
                         ([0.99, 1.01], [52.6, 52.6]), ([0.999999], [52.5])):
            with self.assertRaises(ValueError):
                heights(client, lon, lat)
        client.range.assert_not_called()
