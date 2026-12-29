"""Offline checks on synthetic ASF provider metadata."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.asf import publication


PREFIX = "S1A_IW_GRDH_1SDV_20250401T100000_20250401T100025_001234_005678_"
PRODUCT = PREFIX + "ABCD"
STAMP = "2025-04-01T11:00:00Z"


def granule(name=PRODUCT, inserted=STAMP):
    dates = [dict(Type="Update", Date="2025-04-15T10:30:00Z")]
    if inserted:
        dates.append(dict(Type="Insert", Date=inserted))
    source = dict(IdentifierType="ProducerGranuleId", Identifier=name)
    return {"meta": {"provider-id": "ASF", "concept-id": "G1-ASF"},
            "umm": {"GranuleUR": name + "-GRD_HD", "ProviderDates": dates,
                    "DataGranule": {"Identifiers": [source], "ProductionDateTime": STAMP}}}


class ASFTests(unittest.TestCase):
    def lookup(self, *rows):
        client = Mock()
        client.json.return_value = dict(hits=len(rows), items=list(rows))
        result = publication(client, PRODUCT)
        query = parse_qs(urlsplit(client.json.call_args.args[0]).query)
        self.assertEqual(query["granule_ur"], [PREFIX + "????-GRD_HD"])
        return result

    def test_exact_match_has_priority_and_insertion_is_not_publication(self):
        earlier = granule(PREFIX + "0001", "2025-04-01T10:30:00Z")
        row = self.lookup(earlier, granule())
        self.assertEqual(row["product"], PRODUCT)
        self.assertEqual(row["inserted"], STAMP)
        self.assertIsNone(row["alternate"])
        self.assertIsNone(row["published"])

    def test_no_fallback_to_update_or_production(self):
        row = self.lookup(granule(inserted=None))
        self.assertIsNone(row["inserted"])
        self.assertIsNone(row["published"])

    def test_different_identifier_stays_separate_from_requested_product(self):
        row = self.lookup(granule(PREFIX + "A111", None), granule(PREFIX + "B222"),
                          granule(PREFIX + "C333", "2025-04-01T12:00:00Z"))
        self.assertIsNone(row["inserted"])
        self.assertIsNone(row["published"])
        self.assertEqual(row["alternate"]["product"], PREFIX + "B222")
        self.assertEqual(row["alternate"]["inserted"], STAMP)
        self.assertIsNone(row["alternate"]["published"])
        self.assertIsNone(self.lookup()["alternate"])

    def test_reject_other_pass_duplicate_and_impossible_time(self):
        with self.assertRaises(ValueError):
            self.lookup(granule(PRODUCT.replace("001234", "001235")))
        with self.assertRaises(ValueError):
            self.lookup(granule(), granule())
        with self.assertRaises(ValueError):
            self.lookup(granule(inserted="2025-04-01T09:00:00Z"))

    def test_reject_incomplete_results_and_inexact_queries(self):
        client = Mock()
        with self.assertRaises(ValueError):
            publication(client, PREFIX + "*")
        client.json.assert_not_called()
        client.json.return_value = dict(hits=2, items=[granule()])
        with self.assertRaises(ValueError):
            publication(client, PRODUCT)
