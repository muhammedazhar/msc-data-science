#!/usr/bin/env python3
"""Render a fixed model-blind site-09 packet from the verified V37 and V38 archives."""

import argparse
import os
from pathlib import Path
import resource
import sys
import tempfile

from prepare_july_visual_review import board, colour_map, detail_box, panel, rgb
from preflight_fresh_validation_sources import evidence_hashes
from inventory_earlier_validation_sources import RESOURCES, ROOT, digest, require, rooted, write
from preflight_fresh_validation_sources import load


REVIEW = ROOT/'Docs/Reviews/ValidationSite09ReviewV39'
DATES = ('2018-05-02', '2018-05-07', '2018-06-01', '2018-06-21')
PROTOCOL = REVIEW/'visual_protocol.json'
PAIR_ID = 'derived-site09-66a58879a1929d691a75'
GROUP_ID = 'group-faa31cc6bc71cba37762'
DISPLAY = {
    'rgb_reflectance': [0, .30], 'ndvi': [-.1, .9], 'ndvi_difference': [-.5, .5],
    'resampling': 'nearest', 'control_display_box_col_row': [38, 0, 64, 26],
}
DAYS = ('2 May 2018', '7 May 2018', '1 June 2018', '21 June 2018')
FULL = (0, 0, 64, 64)
NDVI_PALETTE = ('#973b26', '#d3a96e', '#eae7ca', '#83a77a', '#23513f')
CHANGE_PALETTE = ('#9d2f28', '#e3b08a', '#f3f1e8', '#89b9ab', '#246554')


def verified_packet_inputs():
    from run_site09_controls import (BASE, REPORT, features, june_inputs, phase,
                                     replay_screen, unchanged_assets)

    protocol = load(PROTOCOL)
    require(protocol['schema_version'] == 39 and protocol['site_id'] == 'site-09'
            and protocol['pair_id'] == PAIR_ID and protocol['group_id'] == GROUP_ID
            and protocol['target_dates'] == list(DATES[2:]) and protocol['control_dates'] == list(DATES)
            and protocol['display'] == DISPLAY and protocol['resources'] == RESOURCES,
            'Unexpected site-09 review scope')
    for name, expected in protocol['input_and_code_sha256'].items():
        require(digest(rooted(name)) == expected, 'Review input changed: '+name)
    bound, june = june_inputs()
    sources = phase('prepare')['sources']
    for source in sources.values():
        unchanged_assets(source['assets'])
    proof = features(None, sources, bound, june, replay=True)
    require(proof == phase('verify') == load(BASE/'result.json')['replay']
            and sorted(proof['ready_for_review']) == list(DATES[:2])
            and bound['pair']['pair_id'] == PAIR_ID and bound['pair']['group_id'] == GROUP_ID
            and bound['control'] == protocol['control']
            and bound['control'] == load(rooted(protocol['reference_review']))['alternate_control'],
            'Frozen pair, control or baseline verification differs')
    may = replay_screen(sources, bound['masks'])
    observations = {day: (may if day in may else june)[day] for day in DATES}
    records = {**load(REPORT/'screen/screen.json')['observations'], **phase('screen')['records']}
    require(all(observations[d]['metadata']['grid'] == bound['pair']['grid'] for d in DATES),
            'Observation grid differs')
    return bound, bound['masks'], observations, records


def columns(days, values, box, scale, overlays=()):
    return [(day, panel(value, box, scale, overlays)) for day, value in zip(days, values, strict=True)]


def rgb_views(output, observations, masks):
    rgbs = [rgb(observations[day]['rgb']) for day in DATES]
    control_box = tuple(DISPLAY['control_display_box_col_row'])
    target_box = detail_box(masks['anchor_target'])
    model_blind = 'Matched reflectance 0–0.30 · north up · 10 m source pixels'
    board(output/'target-rgb-plain.png', 'Site-09 | Target comparison', model_blind,
          columns(DAYS[2:], rgbs[2:], FULL, 8), '1 June and 21 June 2018')
    board(output/'control-rgb-plain.png', 'Site-09 | Control comparison', model_blind,
          columns(DAYS, rgbs, control_box, 12), 'Same northeast window on each date')
    target_lines = [(masks['anchor_context'], '#70eff3'), (masks['anchor_target'], '#ffdb63'),
                    (masks['anchor_interior'], '#ffffff'), (masks['cumulative_pre'], '#ff7ac8')]
    board(output/'target-rgb-outlined.png', 'Site-09 | Target detail', model_blind,
          columns(DAYS[2:], rgbs[2:], target_box, 12, target_lines),
          'Yellow target · white interior · cyan context · pink earlier catalogue polygons')
    control_lines = [(masks['control_context'], '#70eff3'), (masks['control'], '#ffdb63')]
    board(output/'control-rgb-outlined.png', 'Site-09 | Fixed control', model_blind,
          columns(DAYS, rgbs, control_box, 12, control_lines), 'Yellow control · cyan context')


def ndvi_views(output, observations, masks):
    import numpy as np

    def palette(colours):
        return [tuple(bytes.fromhex(item[1:])) for item in colours]

    arrays = [observations[date]['ndvi'] for date in DATES]
    paired_change = arrays[3] - arrays[2]
    bands = [colour_map(array, DISPLAY['ndvi'], palette(NDVI_PALETTE)) for array in arrays]
    change = colour_map(paired_change, DISPLAY['ndvi_difference'], palette(CHANGE_PALETTE))
    board(output/'target-ndvi.png', 'Site-09 | Target vegetation index',
          'NDVI −0.1 to 0.9 · change −0.5 to +0.5',
          columns((*DAYS[2:], 'Change, 21 June − 1 June'), [*bands[2:], change],
                  detail_box(masks['anchor_target']), 12, [(masks['anchor_target'], '#ffdb63')]),
          'Change panel: rust = decrease, green = increase · yellow target')
    board(output/'control-ndvi.png', 'Site-09 | Control vegetation index', 'NDVI −0.1 to 0.9 on each date',
          columns(DAYS, bands, tuple(DISPLAY['control_display_box_col_row']), 12,
                  [(masks['control'], '#ffdb63')]), 'Yellow control')
    summaries = {}
    for name in ('anchor_target', 'anchor_interior', 'anchor_context', 'control', 'control_context'):
        mask = masks[name]
        series = arrays if name.startswith('control') else arrays[2:]
        dates = DATES if name.startswith('control') else DATES[2:]
        values = [array[mask] for array in series]
        require(all(np.isfinite(sample).all() for sample in values), 'Nonfinite cached NDVI: '+name)
        change_values = values[-1] - values[-2]
        summaries[name] = {
            'pixels': int(mask.sum()),
            'median_by_date': {day: float(np.median(sample)) for day, sample in zip(dates, values, strict=True)},
            'pair_median_change': float(np.median(change_values)),
            'pair_pixels_decreased': int(np.count_nonzero(change_values < 0)),
        }
    return summaries


def packet(output):
    lineage, masks, observations, screen = verified_packet_inputs()
    rgb_views(output, observations, masks)
    stats = ndvi_views(output, observations, masks)
    write(output/'packet.json', {
        'site_id': 'site-09', 'pair_id': PAIR_ID, 'group_id': GROUP_ID, 'grid': lineage['pair']['grid'],
        'target_dates': list(DATES[2:]), 'control_dates': list(DATES),
        'scene_ids': {day: observations[day]['metadata']['scene_id'] for day in DATES},
        'source_cache_sha256_by_date': {day: screen[day]['cache_receipt']['sha256'] for day in DATES},
        'mask_sha256': lineage['geometry']['mask_sha256'], 'ndvi_descriptive_only': stats,
        'source_jp2_reads': 0, 'forest_model_executions': 0, 'cloud_classifier_calls': 0,
        'labels_approved': 0, 'validation_eligible': False,
    })
    return evidence_hashes(output)


def worker(args, output):
    expected = digest(PROTOCOL)
    if args.mode == 'prepare':
        artifacts = packet(output)
        payload = {'artifact_sha256': artifacts}
    else:
        original = args.packet.resolve()
        require(original.is_relative_to(REVIEW), 'Review packet must be in the V39 report directory')
        metadata = load(original/'metadata.json')
        require(metadata['execution_status'] == 'completed' and metadata['mode'] == 'prepare'
                and metadata['protocol_sha256'] == expected and metadata['artifact_sha256'] == evidence_hashes(original),
                'Prepared V39 packet binding differs')
        with tempfile.TemporaryDirectory(dir=output) as directory:
            artifacts = packet(Path(directory))
        require(artifacts == metadata['artifact_sha256'], 'V39 packet replay differs')
        payload = {'verified_artifact_sha256': artifacts, 'verified_packet_metadata_sha256': digest(original/'metadata.json')}
    require(digest(PROTOCOL) == expected and 'torch' not in sys.modules,
            'Protocol changed or forest runtime imported')
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(output/'metadata.json', {
        'schema_version': 39, 'protocol_sha256': expected, 'execution_status': 'completed', 'mode': args.mode,
        'source_jp2_reads': 0, 'model_executions': 0, 'labels_approved': 0,
        'worker_high_water_rss_mib': round(peak/(2**20 if sys.platform == 'darwin' else 1024), 2), **payload,
    })


def main():
    from validate_sample import THREAD_VARIABLES, run_guarded

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('prepare', 'verify'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--packet', type=Path)
    parser.add_argument('--worker-output', type=Path, help=argparse.SUPPRESS)
    parser.set_defaults(max_rss_mib=512, min_available_gib=1.5, max_seconds=300)
    args = parser.parse_args()
    if (args.mode == 'verify') != (args.packet is not None):
        parser.error('Only verify mode uses --packet')
    for name in THREAD_VARIABLES:
        os.environ[name] = '1'
    if args.worker_output:
        os.nice(10)
        worker(args, args.worker_output)
    else:
        run_guarded(args, script_path=__file__, operation='site09-model-blind-packet',
                    gdal_cache_mib=16, warp_memory_mib=0)


if __name__ == '__main__':
    main()
