"""Check relocation boundaries without reading any satellite files."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'Solutions'))
import verify_site09_migration as migration


class MigrationTests(unittest.TestCase):
    def test_only_the_checkout_prefix_can_change(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()/'COMP1252-MP'
            relative = 'Datasets/Sentinel-2/S2A_example'
            (root/relative).mkdir(parents=True)
            old = '/old/COMP1252-MP/'+relative
            report = dict(scene_id='S2A_example', product_path=old,
                          final_metadata={'product_path': relative})
            with patch.object(migration, 'ROOT', root):
                self.assertEqual(migration.local_product(report), root/relative)
                self.assertEqual(report['product_path'], old)
                for path in (old+'2', relative, old.replace('old', 'old/..'), old.replace('Datasets', 'Other')):
                    with self.assertRaises(ValueError):
                        migration.local_product(dict(report, product_path=path))

    def test_same_size_corruption_fails(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            path = root/'test'
            path.write_bytes(b'one')
            expected = migration.digest(path)
            with patch.object(migration, 'SOURCES', root):
                migration.verify_file(path, 'sha256', expected, 3)
                path.write_bytes(b'two')
                with self.assertRaises(ValueError):
                    migration.verify_file(path, 'sha256', expected, 3)
