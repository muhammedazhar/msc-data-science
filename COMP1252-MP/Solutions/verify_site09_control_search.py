"""Replay the May catalogue and three native preflights without network access."""
import argparse
import os
from pathlib import Path
import resource
import shutil
import sys
from tempfile import TemporaryDirectory

from bbox_sentinel_preflight import preflight_scene
from bbox_sentinel_transfer import checked_scene
from download import checked_report, find_scene
from search_site09_control import (REPORT, digest, evidence_hashes, fixed_inputs, load,
                                   require, run_guarded, verify_sentinel, write)
from verify_site09_native_preflight import archived_opener

BASE = REPORT.parent/'ValidationSite09V38'


def replay(output):
    _, paths = fixed_inputs()
    search = BASE/'search'
    protocol = load(search/'protocol.json')
    require(protocol['worker_sha256'] == digest(Path(__file__).with_name('search_site09_control.py'))
            and protocol['v37_result_sha256'] == digest(REPORT/'result.json')
            and evidence_hashes(search) == load(search/'metadata.json')['artifact_sha256'], 'Search changed')
    fixed = load(paths['preflight_protocol'])
    site = dict(fixed['site'], comparison_start_inclusive='2018-05-02', reference_end_inclusive='2018-05-27')
    verify_sentinel(search/'catalogue', output, [site], digest(search/'protocol.json'))
    plan, plan_sha = checked_report(search, 'plan', 'plan.json')
    ids = ['S2B_36UXA_20180517_0_L1C', 'S2B_36UXA_20180507_0_L1C', 'S2A_36UXA_20180502_0_L1C']
    require(plan['native_preflight_ids'] == ids and protocol['control'] == fixed['control'], 'Roster changed')
    rows = []
    for item in ids:
        directory = BASE/'preflight'/item
        report, checksum = checked_report(directory, 'preflight', 'preflight.json')
        feature, plots = find_scene(plan, item)
        receipts = load(directory/'requests.json')['provider']
        require(len(receipts) == 4, 'Expected four metadata requests')
        opener, remaining = archived_opener(directory, receipts)
        with TemporaryDirectory(dir=output) as temp:
            stage = Path(temp)
            result = preflight_scene(feature, plots, stage, opener=opener)
            result['plan_sha256'] = plan_sha
            write(stage/'preflight.json', result)
            require(next(remaining, None) is None and result == report
                    and evidence_hashes(stage) == evidence_hashes(directory)
                    == load(directory/'metadata.json')['artifact_sha256'], 'Native replay differs')
        checked_scene(report)
        grid = report['metadata']['grid_10m']
        require(grid['bounds'] == site['native_grid_bounds'] and grid['xdim'] == -grid['ydim'] == 10
                and report['metadata']['crs'] == site['grid']['crs']
                and all((x-y) % 10 == 0 for x, y in zip(site['grid']['bounds'], grid['bounds']))
                and [p['bbox'] for p in plots] == [site['core_bounds_wgs84'], site['qa_context_bounds_wgs84']]
                and (report['tile'], report['relative_orbit'], report['processing_baseline']) == ('36UXA',64,'02.06')
                and len(report['assets']) == 58, 'Native grid, coverage or compatibility differs')
        rows.append(dict(item_id=item, scene_id=report['scene_id'], preflight_sha256=checksum,
                         files=len(report['assets']), listed_bytes=report['measured_payload_bytes']))
    total = sum(row['listed_bytes'] for row in rows)
    budget = 2*total + 128*2**20 + 2*2**30
    free = shutil.disk_usage(BASE).free
    require(free >= budget, 'Insufficient staging space')
    write(output/'inventory.json', dict(verified=rows, listed_bytes=total, disk_free_bytes=free,
          conservative_budget_bytes=budget, network_requests=0, native_requests_replayed=12,
          satellite_pixel_reads=0, labels_approved=0, plan_sha256=plan_sha))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--worker-output', type=Path, help=argparse.SUPPRESS)
    parser.set_defaults(max_rss_mib=512, min_available_gib=1.5, max_seconds=300)
    args = parser.parse_args()
    if not args.worker_output:
        return run_guarded(args, script_path=__file__, operation='control-replay')
    os.nice(10)
    replay(args.worker_output)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(args.worker_output/'metadata.json', dict(worker_sha256=digest(__file__),
          artifact_sha256=evidence_hashes(args.worker_output),
          worker_high_water_rss_mib=round(peak/(2**20 if sys.platform == 'darwin' else 1024), 2)))


if __name__ == '__main__':
    main()
