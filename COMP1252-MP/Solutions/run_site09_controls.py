"""Bind, screen and replay all three May baselines against the frozen June pair."""
import argparse
import os
from pathlib import Path
import resource
import sys

from bbox_sentinel_transfer import checked_scene, scene_receipts, validate_metadata
from bind_site09_publications import _checked_local_assets
from download import checked_report
from plan_site09_stage2 import prepare_geometry
from run_site09_stage2 import (ROOT, REPORT, PROTOCOL, digest, evidence_hashes, fixed_inputs,
                               load, require, require_phase, unchanged_assets, write)
from screen_site09_stage2 import (POLICY, _capture, _frozen_masks, archived_observation,
                                 bound_inputs, count_band_requests, load_archived_observations,
                                 observation_metrics, relative)
from validate_sample import run_guarded
from verify_site09_migration import local_product, verify_site

BASE = REPORT.parent/'ValidationSite09V38'
CACHE = ROOT/'Datasets/ValidationPilot/v38/cache'
DATES = ('2018-05-17', '2018-05-07', '2018-05-02')
JUNE = '2018-06-01'
END = '2018-06-21'


def phase(name):
    folder = BASE/name
    meta = load(folder/'metadata.json')
    require(meta['worker_sha256'] == digest(__file__) and meta['mode'] == name
            and meta['artifact_sha256'] == evidence_hashes(folder), 'Phase differs: '+name)
    return load(folder/(name+'.json'))


def june_inputs():
    verify_site()
    protocol, paths = fixed_inputs()
    checksum = digest(PROTOCOL)
    original = require_phase('prepare', checksum)
    scenes = {day: load(REPORT/'publication'/day/'download.json')['final_metadata']
              for day in ('2018-05-22', JUNE, END)}
    bound = dict(prepare_geometry(protocol, paths, scenes), scenes=scenes, protocol_sha256=checksum,
                 source_asset_receipts=original['source_asset_receipts'])
    bound['masks'] = _frozen_masks(bound)
    screen, observations = load_archived_observations(REPORT/'screen', bound)
    require(all(screen['control_qa_by_date'][day]['qa_status'] == 'clear' for day in (JUNE, END))
            and screen['control_qa_by_date']['2018-05-22']['qa_status'] == 'flagged'
            and require_phase('verify-screen', checksum)['review_candidate_pair_ids'] == [bound['pair']['pair_id']]
            and require_phase('verify-features', checksum)['audit_sha256'] == digest(REPORT/'features/audit.json'),
            'June endpoints or retained May rejection differ')
    return bound, observations


def binding(scene, receipts, grid):
    from assess_pixel_quality import object_hash

    rasters = set(scene['cloud_band_paths'].values()) | set(scene['feature_band_paths'].values())
    quality = scene['quality_paths']
    masks = [quality['cloud']] + [path for kind in ('nodata', 'satura', 'defect', 'tecqua')
                                  for path in quality[kind]]
    require(len(rasters) == 11 and len(receipts) == 58, 'Unexpected source inventory')
    source = object_hash(dict(metadata_uid=scene['metadata_uid'],
                              raster_stats={p: receipts[p]['stat'] for p in rasters},
                              quality_hashes={p: receipts[p]['sha256'] for p in masks}))
    key = object_hash(dict(source=source, grid=grid, config_id=POLICY))
    return dict(scene_id=scene['scene_id'], scene_path=scene['path'], grid=grid, source_id=source,
                metadata_uid=scene['metadata_uid'], cache_key=key, cache_path=relative(CACHE/POLICY/(key+'.npz')),
                qa_source_stats={p: r['stat'] for p, r in receipts.items()})


def prepare(bound):
    inventory = BASE/'replay/inventory.json'
    require(digest(inventory) == load(BASE/'replay/metadata.json')['artifact_sha256']['inventory.json'],
            'Preflight replay changed')
    sources = {}
    for row in load(inventory)['verified']:
        item = row['item_id']
        source, pin = checked_report(BASE/'preflight'/item, 'preflight', 'preflight.json')
        folder = BASE/'publication'/item
        report, report_pin = checked_report(folder, 'download', 'download.json')
        local = local_product(report)
        day = source['acquisition_date']
        require(pin == row['preflight_sha256'] == report['preflight_sha256']
                and report['scene_id'] == source['scene_id'] == row['scene_id']
                and report['transaction_state'] in ('complete', 'existing_verified')
                and report['payload_bytes'] == row['listed_bytes']
                and scene_receipts(local, source, report['source_receipts']) == report['source_receipts'],
                'Published source differs: '+day)
        scene = validate_metadata(local, source, checked_scene(source), None)
        require(scene == report['final_metadata'], 'Native metadata differs')
        assets = _checked_local_assets(local, local.relative_to(ROOT), source, report)
        pair = bound['pair']
        baseline = dict(pair_id='site-09-control-baseline-'+day+'-'+JUNE,
                        group_id=pair['group_id'], grid=pair['grid'], split=pair['split'],
                        pre_date=day, pre_path=scene['path'], pre_scene_id=scene['scene_id'],
                        post_date=JUNE, post_path=pair['pre_path'], post_scene_id=pair['pre_scene_id'])
        sources[day] = dict(download_sha256=report_pin, preflight_sha256=pin, pair=baseline,
                            assets=assets, binding=binding(scene, assets, pair['grid']),
                            resources=load(folder/'metadata.json')['resources'])
    require(tuple(sources) == DATES, 'Incomplete roster')
    return dict(sources=sources, target_pair_id=bound['pair']['pair_id'], control=bound['control'],
                inventory_sha256=digest(inventory), v37_protocol_sha256=digest(PROTOCOL), policy=POLICY)


def metrics(obs, masks):
    value = observation_metrics(obs, masks['control'], masks['control_context'])
    incomplete = obs['metadata']['context_incomplete']
    return dict(value, off_crop_context_incomplete=incomplete,
                qa_status='clear' if value['context_clear'] and not incomplete else 'flagged')


def screen(output, sources, masks):
    import assess_pixel_quality as quality
    import rasterio

    identity = quality.model_identity()
    require(quality.policy_id(identity) == POLICY, 'Frozen policy or QA runtime differs')
    reader = quality.ObservationReader(CACHE, identity)
    (output/'cache_evidence').mkdir()
    records = {}
    with rasterio.Env(GDAL_CACHEMAX=32*2**20, GDAL_NUM_THREADS='1'), count_band_requests(quality) as counts:
        for day, source in sources.items():
            obs, record = _capture(output, reader, day, source['binding'])
            records[day] = dict(record, metrics=metrics(obs, masks))
    require(reader.misses+reader.hits == 3 and counts['requests'] == 11*reader.misses, 'QA budget differs')
    return dict(records=records, source_windows=counts['requests'], cache_misses=reader.misses,
                cache_hits=reader.hits, lineage_sha256=digest(BASE/'prepare/metadata.json'))


def replay_screen(sources, masks):
    screen_data = phase('screen')
    require(screen_data['lineage_sha256'] == digest(BASE/'prepare/metadata.json'), 'Detached QA')
    observations = {}
    for day, source in sources.items():
        row = screen_data['records'][day]
        obs = archived_observation(BASE/'screen', row['cache_receipt'], row['observation'], source['binding'])
        require(metrics(obs, masks) == row['metrics'], 'Replayed control metrics differ')
        if row['metrics']['qa_status'] == 'clear':
            observations[day] = obs
    return observations


def features(output, sources, bound, june, replay):
    import numpy as np
    import assess_pixel_quality as quality
    from check_site09_stage2_features import _feature_report, read_tensor
    from prepare_validation_review import read_validation_features

    clear = replay_screen(sources, bound['masks'])
    target = REPORT/'features/target-endpoint-features.npz'
    audit = load(REPORT/'features/audit.json')
    require(digest(target) == audit['tensor_archive']['target_endpoints']['sha256'], 'June tensor changed')
    endpoints = read_tensor(target)
    _, bindings = bound_inputs(bound)
    results = {}
    with count_band_requests(quality) as count:
        for day, obs in clear.items():
            pair = sources[day]['pair']
            path = (BASE/'features' if replay else output)/(day+'.npz')
            if not replay:
                expected = sources[day]['binding']['qa_source_stats'] | bindings[JUNE]['qa_source_stats']
                summary = dict(checks={'replayed_context_clear': metrics(obs, bound['masks'])['qa_status'] == 'clear'},
                               processing_errors=[], source_file_stats=expected)
                values, valid, measured = read_validation_features(pair, summary)
                require(measured == expected, 'Feature sources differ')
                np.savez_compressed(path, features=values, feature_valid=valid)
            require(path.stat().st_size <= 2*2**20, 'Oversized tensor')
            baseline = read_tensor(path)
            if not replay:
                require(np.array_equal(values, baseline[0], equal_nan=True)
                        and np.array_equal(valid, baseline[1]), 'Tensor round trip differs')
            report = _feature_report(bound, {'control_baseline': pair, 'target_endpoints': bound['pair']},
                                     {}, {**june, day: obs},
                                     {'control_baseline': baseline, 'target_endpoints': endpoints},
                                     {}, 'clear_on_all_three_dates')
            require(report['pairs']['target_endpoints'] == audit['pairs']['target_endpoints'],
                    'Frozen target feature metrics changed')
            results[day] = dict(metrics=report['pairs']['control_baseline'], tensor_sha256=digest(path),
                                inputs_ready=report['stage3_inputs_ready'],
                                common_pixels=report['shared_observation_valid_pixels_compared'])
    require(count['requests'] == (0 if replay else 14*len(clear)), 'Unexpected feature reads')
    result = dict(baselines=results, omitted_for_qa=[day for day in DATES if day not in clear],
                  qa_sha256=digest(BASE/'screen/metadata.json'), labels_approved=0,
                  first_visible_interval=None, forest_model_executions=0)
    if replay:
        require(result == phase('features'), 'Feature replay differs')
        return dict(verified_features_sha256=digest(BASE/'features/metadata.json'),
                    qa_observations_replayed=len(sources), feature_baselines_replayed=len(clear),
                    source_windows=0, ready_for_review=[d for d, r in results.items() if r['inputs_ready']],
                    validation_eligible=False, labels_approved=0)
    return result


def worker(mode, output):
    bound, june = june_inputs()
    if mode == 'prepare':
        return prepare(bound)
    lineage = phase('prepare')
    sources = lineage['sources']
    require(tuple(sources) == DATES and lineage['target_pair_id'] == bound['pair']['pair_id']
            and lineage['control'] == bound['control'] and lineage['policy'] == POLICY
            and lineage['inventory_sha256'] == digest(BASE/'replay/inventory.json'), 'Lineage changed')
    assets = {p: row for source in sources.values() for p, row in source['assets'].items()}
    require(len(assets) == 174, 'Expected three separate sources')
    unchanged_assets(assets)
    if mode == 'screen':
        result = screen(output, sources, bound['masks'])
    else:
        result = features(output, sources, bound, june, mode == 'verify')
    unchanged_assets(assets)
    unchanged_assets(bound['source_asset_receipts'])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('prepare', 'screen', 'features', 'verify'), required=True)
    parser.add_argument('--worker-output', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--output', type=Path, help='Optional new directory for another offline verification')
    args = parser.parse_args()
    if args.output and args.mode != 'verify':
        parser.error('Only verification can use another output directory')
    args.output = args.output or BASE/args.mode
    args.max_rss_mib, args.min_available_gib, args.max_seconds = 512, 1.5, 300
    if not args.worker_output:
        return run_guarded(args, script_path=__file__, operation='site09-'+args.mode)
    os.nice(10)
    result = worker(args.mode, args.worker_output)
    require('torch' not in sys.modules, 'Unexpected forest runtime')
    write(args.worker_output/(args.mode+'.json'), result)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(args.worker_output/'metadata.json', dict(mode=args.mode, worker_sha256=digest(__file__),
          artifact_sha256=evidence_hashes(args.worker_output), forest_model_executions=0, labels_approved=0,
          worker_high_water_rss_mib=round(peak/(2**20 if sys.platform == 'darwin' else 1024), 2)))


if __name__ == '__main__':
    main()
