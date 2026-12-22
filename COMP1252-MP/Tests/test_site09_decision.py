"""Protect the V40 decision without opening source imagery or running a model."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'Solutions'))
from curated_pilot_review import _clear_claim
from site09_references import BASE, PROTOCOL, digest, load
from validation_review import validate_validation_review


class Site09DecisionTests(unittest.TestCase):
    def setUp(self):
        self.case = load(BASE/'timeline/case.json')
        self.decision = load(BASE/'decision.json')

    def test_fixed_inventory_and_review_bindings(self):
        protocol = load(PROTOCOL)
        first = BASE.parent/'ValidationSite09ReviewV39'
        self.assertEqual(self.decision['protocol_sha256'], digest(PROTOCOL))
        self.assertEqual(protocol['v39_protocol_sha256'], digest(first/'visual_protocol.json'))
        self.assertEqual(protocol['review_sha256'], digest(BASE/'review.json'))
        review = load(BASE/'review.json')
        self.assertEqual(review['assessment_sha256'], digest(BASE/'second-review.md'))
        self.assertEqual(review['prior_integrity_sha256'], digest(first/'final_integrity.json'))
        self.assertEqual(review['group_id'], self.case['group_id'])
        self.assertEqual(review['pair_id'], self.case['pair_id'])
        self.assertFalse(review['model_predictions_seen'])
        for name, expected in self.case['artifact_sha256'].items():
            self.assertEqual(digest(BASE/'timeline'/name), expected)
        self.assertEqual(self.decision['timeline_replay_sha256'], digest(BASE/'timeline_replay/verification.json'))
        self.assertEqual(self.decision['reference_replay_sha256'], digest(BASE/'reference_replay/replay.json'))
        self.assertEqual(load(BASE/'timeline_replay/verification.json')['snapshots_sha256'],
                         digest(BASE/'capture_metadata.json'))
        self.assertEqual(len(protocol['timeline']), 13)
        self.assertEqual([(r['scene_id'], r['acquisition_date']) for r in protocol['timeline']],
                         [(r['scene_id'], r['date']) for r in self.case['timeline']])

    def test_rejection_cannot_supply_negatives_or_dates(self):
        decision = validate_validation_review(self.case, self.decision)
        self.assertEqual(self.decision, decision)
        self.assertEqual(decision['decision_status'], 'rejected')
        self.assertIs(decision['evaluation_approved'], False)
        self.assertIs(decision['training_approved'], False)
        self.assertIsNone(decision['stable_pair'])
        self.assertIsNone(decision['observed_change_interval'])
        with self.assertRaisesRegex(ValueError, 'forest then clearing'):
            validate_validation_review(self.case, dict(self.decision, visual_review='accepted',
                                                       temporal_label_review='accepted'))

    def test_missing_date_changed_packet_or_prediction_refused(self):
        for change in (dict(observations=self.decision['observations'][1:]),
                       dict(used_model_predictions=True), dict(artifact_sha256={}),
                       dict(prepared_case_sha256='0'*64)):
            with self.assertRaises(ValueError):
                validate_validation_review(self.case, dict(self.decision, **change))

    def test_opening_claims_preserve_full_context(self):
        visible, clear = [], []
        for row, review in zip(self.case['timeline'], self.decision['observations'], strict=True):
            self.assertEqual(row['scene_id'], review['scene_id'])
            self.assertFalse(row['context_incomplete'])
            for field, area, count in [('target_state', 'target_metrics', 289),
                                       ('control_state', 'control_detail', 256)]:
                metrics = row[area]['context']
                self.assertEqual(metrics['region_pixels'], count)
                self.assertEqual(review[field] == 'obscured', metrics['unusable_pixels'] > 0)
            if row['target_metrics']['context_clear'] and row['control_detail']['context_clear']:
                clear.append(row['date'])
            if review['target_state'] == 'clearing_visible':
                _clear_claim(row, 'event_metrics', self.case['target_pixels'], self.case['config_id'])
                visible.append(row['date'])
            self.assertNotEqual(review['target_state'], 'forest')
            self.assertNotEqual(review['control_state'], 'stable_forest')
        self.assertEqual(len(clear), 7)
        self.assertNotIn('2018-06-04', clear)
        self.assertEqual(visible, ['2018-06-21', '2018-07-31', '2018-08-05'])
