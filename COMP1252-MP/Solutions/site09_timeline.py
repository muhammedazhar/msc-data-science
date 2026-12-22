"""Check all local dates in the frozen site-09 window and replay the review boards."""

from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from prepare_curated_pilot import select_timeline
from prepare_validation_manual import render_packet
from run_site09_controls import (BASE as V38, JUNE, END, POLICY, ROOT, _capture, archived_observation,
                                 binding, count_band_requests, features, june_inputs, observation_metrics,
                                 phase, relative, unchanged_assets)
from site09_references import BASE, PROTOCOL, digest, evidence_hashes, guarded, load, require, write
from verify_site09_migration import SOURCES, verify_file

LOCAL = ROOT/'Datasets/ValidationPilot/v40'
NEW_CACHE = LOCAL/'cache'


def fixed_dates():
    protocol = load(PROTOCOL)
    scenes = []
    for path in SOURCES.glob('S2*_MSIL1C_*'):
        fields = path.name.split('_')
        day = datetime.strptime(fields[2][:8], '%Y%m%d').date().isoformat()
        scenes.append(dict(tile=fields[5][1:], acquisition_date=day, scene_id=path.name))
    rows, window = select_timeline(scenes, '36UXA', END)
    require(rows == protocol['timeline'] and window == protocol['window'] and len(rows) == 13,
            'Complete local timeline differs from predeclared V40 dates')
    return rows


def existing(bound, june):
    sources = phase('prepare')['sources']
    require(features(None, sources, bound, june, replay=True) == phase('verify'),
            'V38 replay differs')
    result = dict(june)
    for day in ('2018-05-07', '2018-05-17'):
        row = phase('screen')['records'][day]
        result[day] = archived_observation(V38/'screen', row['cache_receipt'],
                                           row['observation'], sources[day]['binding'])
    return result


def source_binding(row, grid):
    """Check the original SAFE manifest or the V24/V30 SHA-256 pins for this source."""
    from pixelqa_scene_metadata import qa_scene_metadata
    from prepare_validation_manual import digest as stream_hash

    scene = row['scene_id']
    local = SOURCES/scene
    meta = qa_scene_metadata(local, ROOT)
    require(meta['metadata_usable'] and all(meta[key] == value for key, value in row.items())
            and meta['crs'] == grid['crs'], 'Unexpected native metadata')
    safe = ROOT/meta['path']
    names = set(meta['cloud_band_paths'].values()) | set(meta['feature_band_paths'].values())
    paths = meta['quality_paths']
    names.add(paths['cloud'])
    for kind in ('nodata','satura','defect','tecqua'):
        names.update(paths[kind])
    names.update(relative(p) for p in safe.glob('GRANULE/*/MTD_TL.xml'))
    names.add(relative(safe/'MTD_MSIL1C.xml'))
    manifest = safe/'manifest.safe'
    require(len(names) == 58 and safe.resolve() == safe and safe.parent == local, 'Invalid native inventory')
    if manifest.exists():
        pins = {relative(safe/node.find('fileLocation').get('href')): node
                for node in ElementTree.parse(manifest).iter('byteStream')}
    else:
        folder = 'ValidationSite03ScreenV30' if '_R107_' in scene else 'ValidationFreshSourcesV24'
        pins = load(BASE.parent/folder/'screen/screen.json')['source_asset_receipts']
    assets = {}
    for name in sorted(names):
        path = ROOT/name
        pin = pins[name]
        if manifest.exists():
            verify_file(path, 'md5', pin.find('checksum').text, int(pin.get('size')))
        else:
            verify_file(path, 'sha256', pin['sha256'], pin['bytes'])
        stat = path.stat()
        assets[name] = dict(stat=[stat.st_size, stat.st_mtime_ns], sha256=stream_hash(path))
    record = binding(meta, assets, grid)
    record['cache_path'] = relative(NEW_CACHE/POLICY/(record['cache_key']+'.npz'))
    return record, assets


def prepare(output, rows, bound, observations):
    bindings, assets = {}, {}
    for row in rows:
        day = row['acquisition_date']
        if day not in observations:
            bindings[day], pins = source_binding(row, bound['pair']['grid'])
            assets.update(pins)
    require(len(bindings) == 8 and len(assets) == 464, 'Expected eight additional sources')
    unchanged_assets(assets)
    write(output/'sources.json', dict(bindings=bindings, assets=assets, policy=POLICY,
          dates=rows, original_pair=bound['pair'], control=bound['control']))


def capture(output, bindings):
    import assess_pixel_quality as quality
    import rasterio

    identity = quality.model_identity()
    require(quality.policy_id(identity) == POLICY, 'Frozen cloud policy differs')
    reader = quality.ObservationReader(NEW_CACHE, identity)
    (output/'cache_evidence').mkdir()
    records = {}
    calls = 0
    predict = reader.detector.get_cloud_probability_maps

    def counted(*args, **kwargs):
        nonlocal calls
        require(calls < 8, 'Cloud execution budget exceeded')
        calls += 1
        return predict(*args, **kwargs)

    reader.detector.get_cloud_probability_maps = counted
    with rasterio.Env(GDAL_CACHEMAX=32*2**20, GDAL_NUM_THREADS='1'), count_band_requests(quality) as counts:
        for day, record in bindings.items():
            _, records[day] = _capture(output, reader, day, record)
    require(calls == reader.misses and reader.misses+reader.hits == 8
            and counts['requests'] == 11*calls, 'Unexpected cloud or source read count')
    write(output/'observations.json', dict(records=records, cloud_calls=calls, windows=counts['requests'],
          hits=reader.hits, source_pin=digest(BASE/'sources/metadata.json')))


def checked(directory, mode):
    meta = load(directory/'metadata.json')
    require(meta['worker_sha256'] == digest(__file__) and meta['mode'] == mode
            and meta['protocol_sha256'] == digest(PROTOCOL) and meta['artifact_sha256'] == evidence_hashes(directory),
            'Completed phase differs: '+mode)


def render(output, source, rows, bound, observations, bindings):
    data = load(source/'observations.json')
    require(data['source_pin'] == digest(BASE/'sources/metadata.json') and data['records'].keys() == bindings.keys(),
            'Detached observation snapshots')
    for day, record in data['records'].items():
        observations[day] = archived_observation(source, record['cache_receipt'], record['observation'], bindings[day])
    masks, pair = bound['masks'], bound['pair']
    timeline, ordered = [], []
    for row in rows:
        day = row['acquisition_date']
        obs = observations[day]
        info = obs['metadata']
        require(info['scene_id'] == row['scene_id'] and info['grid'] == pair['grid']
                and info['config_id'] == POLICY, 'Source or grid mismatch')
        target = observation_metrics(obs, masks['anchor_target'], masks['anchor_context'])
        control = observation_metrics(obs, masks['control'], masks['control_context'])
        timeline.append(dict(date=day, scene_id=row['scene_id'], metadata_usable=True, observation=info,
                             event_metrics=target['roi'], target_metrics=target, control_metrics=control['roi'],
                             control_detail=control, context_incomplete=info['context_incomplete']))
        ordered.append(obs)
    arrays = dict(target=masks['anchor_target'], target_context=masks['anchor_context'],
                  controls=[masks['control']], control_contexts=[masks['control_context']],
                  pair_pre=pair['pre_scene_id'], pair_post=pair['post_scene_id'])
    proposal = dict(bound['control'], control_id='control-1', proposal_found=True)
    views = render_packet(output, ordered, timeline, arrays, [proposal])
    write(output/'case.json', dict(pair=pair, pair_id=pair['pair_id'], group_id=pair['group_id'],
          event_id=bound['site']['event_id'], split='validation', config_id=POLICY, timeline=timeline,
          target_pixels=int(masks['anchor_target'].sum()), positive_interior_pixels=int(masks['anchor_interior'].sum()),
          control_proposal=proposal, views=views, artifact_sha256=evidence_hashes(output),
          source_receipts_sha256=digest(source/'observations.json'), training_approved=False, evaluation_approved=False))


def worker(args, output):
    rows = fixed_dates()
    bound, june = june_inputs()
    observations = existing(bound, june)
    require(bound['control'] == load(PROTOCOL)['control'], 'Control changed')
    if args.mode == 'sources':
        return prepare(output, rows, bound, observations)
    checked(BASE/'sources', 'sources')
    prepared = load(BASE/'sources/sources.json')
    require(prepared['dates'] == rows and prepared['original_pair'] == bound['pair']
            and prepared['control'] == bound['control'], 'Prepared lineage differs')
    unchanged_assets(prepared['assets'])
    if args.mode == 'capture':
        require(args.output.resolve() == LOCAL/'observations', 'Keep snapshots in the local V40 folder')
        capture(output, prepared['bindings'])
    else:
        source = LOCAL/'observations'
        checked(source, 'capture')
        if args.mode == 'packet':
            render(output, source, rows, bound, observations, prepared['bindings'])
        else:
            checked(args.source, 'packet')
            with TemporaryDirectory(dir=output) as stage:
                render(Path(stage), source, rows, bound, observations, prepared['bindings'])
                require(evidence_hashes(Path(stage)) == evidence_hashes(args.source), 'Timeline replay differs')
            write(output/'verification.json', dict(timeline_dates=len(rows), original_band_windows=0,
                  cloud_calls=0, packet_metadata_sha256=digest(args.source/'metadata.json'),
                  snapshots_sha256=digest(source/'metadata.json'), byte_identical=True))
    unchanged_assets(prepared['assets'])


if __name__ == '__main__':
    guarded(worker, __file__, ('sources', 'capture', 'packet', 'verify'))
