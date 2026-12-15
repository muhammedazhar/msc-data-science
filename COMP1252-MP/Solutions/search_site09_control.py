"""Inventory the full May control window and replay the catalogue offline."""
import argparse
from datetime import date, timedelta
import os
from pathlib import Path
import resource
import sys

from inventory_unseen_validation_sites import (build_sentinel, verify_sentinel, scene_compatibility,
                                              evidence_hashes, load, digest, require, write)
from inventory_earlier_validation_sources import canonical, sha
from run_site09_stage2 import REPORT, PROTOCOL, fixed_inputs
from validate_sample import run_guarded


def inventory(output):
    _, paths = fixed_inputs()
    prior = load(REPORT/'result.json')
    require(prior['protocol_sha256'] == digest(PROTOCOL)
            and prior['positive_pair'] == ['2018-06-01', '2018-06-21']
            and prior['control_observations']['2018-05-22']['cloud_pixels'] == 256,
            'Unexpected V37 result')
    before = date.fromisoformat(prior['positive_pair'][0])
    start, end = [(before-timedelta(days=n)).isoformat() for n in (30, 5)]
    original = load(paths['preflight_protocol'])
    site = dict(original['site'], comparison_start_inclusive=start, reference_end_inclusive=end)
    protocol = dict(start=start, end=end, v37_result_sha256=digest(REPORT/'result.json'),
                    control=original['control'], pair_id=prior['pair_id'], worker_sha256=digest(__file__))
    write(output/'protocol.json', protocol)
    pin = digest(output/'protocol.json')
    archive = output/'catalogue'
    archive.mkdir()
    result = build_sentinel(archive, [site], pin)
    row = result['sites'][0]
    require(row['pagination_complete'], row.get('error', 'Incomplete search'))
    write(archive/'metadata.json', dict(mode='sentinel', execution_status='completed',
          protocol_sha256=pin, artifact_sha256=evidence_hashes(archive)))
    verify_sentinel(archive, output, [site], pin)

    june = load(REPORT/'preflight/2018-06-01/preflight.json')
    features = {f['id']: f for page in row['pages']
                for f in load(archive/'catalogue/site-09'/page['response'])['features']}
    compatible = [item for item in row['items'] if not item['blockers'] and scene_compatibility(item, june)]
    compatible.sort(key=lambda x: (x['acquisition_date'], x['scene_id']), reverse=True)
    rejected = load(REPORT/'preflight/2018-05-22/preflight.json')['scene_id']
    require(any(i['scene_id'] == rejected for i in compatible), 'Missing known rejection')
    candidates = []
    for item in compatible:
        if item['acquisition_date'] == '2018-05-22':
            continue
        feature = features[item['item_id']]
        require(sha(canonical(feature)) == item['item_sha256'], 'Catalogue feature differs')
        candidates.append(feature)
    require(len(candidates) <= 5 and len({x['properties']['datetime'][:10] for x in candidates})
            == len(candidates), 'Review duplicate variants or date cap before preflight')
    plan = dict(plots=[dict(plot, candidates=candidates) for plot in june['plots']],
                protocol_sha256=pin, retained_cloud_rejection=rejected, compatible=compatible,
                native_preflight_ids=[f['id'] for f in candidates], labels_approved=0)
    write(output/'plan.json', plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--worker-output', type=Path, help=argparse.SUPPRESS)
    parser.set_defaults(max_rss_mib=512, min_available_gib=1.5, max_seconds=300)
    args = parser.parse_args()
    if not args.worker_output:
        return run_guarded(args, script_path=__file__, operation='site09-control')
    os.nice(10)
    inventory(args.worker_output)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(args.worker_output/'metadata.json', dict(schema_version=1, command='plan',
          artifact_sha256=evidence_hashes(args.worker_output), satellite_pixel_reads=0,
          worker_high_water_rss_mib=round(peak/(2**20 if sys.platform == 'darwin' else 1024), 2)))


if __name__ == '__main__':
    main()
