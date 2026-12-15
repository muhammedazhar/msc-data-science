"""Verify migrated V37 inputs without rewriting historical paths or receipts."""

import argparse
import hashlib
import os
from pathlib import Path
import resource
import sys
import xml.etree.ElementTree as ET

from run_site09_stage2 import (ROOT, REPORT, PROTOCOL, PHASES, digest, fixed_inputs,
                               load, require, require_phase, write)
from validate_sample import run_guarded

SOURCES = ROOT/'Datasets/Sentinel-2'
REVIEWS = REPORT.parent


def local_product(report):
    """Only accept the exact relative scene identity under an archived project root."""
    scene = report['scene_id']
    relative = Path('Datasets/Sentinel-2')/scene
    old = Path(report['product_path'])
    require(Path(scene).name == scene and scene.startswith('S2') and old.is_absolute()
            and '..' not in old.parts and old.parts[-4:] == (ROOT.name, *relative.parts)
            and report['final_metadata']['product_path'] == str(relative),
            'Archived product identity differs')
    local = ROOT/relative
    require(local.resolve() == local and local.is_dir(), 'Missing or redirected scene')
    return local


def verify_file(path, algorithm, expected, size):
    require(path.is_relative_to(SOURCES) and path.resolve() == path and path.stat().st_size == size,
            'Invalid file or size: '+str(path))
    checksum = hashlib.new(algorithm)
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            checksum.update(block)
    require(checksum.hexdigest() == expected, 'Checksum mismatch: '+str(path))


def verify_archive():
    receipts = {}
    caches = {}
    for folder in sorted(REVIEWS.glob('*/screen')):
        if not folder.parent.name.endswith(('V11','V15','V18','V24','V27','V30','V37')):
            continue
        record = load(folder/'screen.json')
        for name, row in record['source_asset_receipts'].items():
            if set(row) == {'stat'}:  # Original SAFE assets have manifest MD5 checks below.
                continue
            pin = (row['sha256'], row['bytes'])
            require(receipts.setdefault(ROOT/name, pin) == pin, 'Inconsistent source receipts')
        for row in record.get('cache_receipts', []):
            require(caches.setdefault(row['path'], row['sha256']) == row['sha256'], 'Cache receipts differ')
    persistence = load(REVIEWS/'ValidationPersistenceV20/publication/result.json')
    for scene, rows in persistence['source_receipts'].items():
        for name, row in rows.items():
            receipts[SOURCES/scene/name] = (row['sha256'], row['bytes'])
    require(len(receipts) == 1218, 'Expected 21 published scenes')
    for name, checksum in caches.items():
        require(digest(ROOT/name) == checksum, 'Cache differs: '+name)
    for path, (checksum, size) in receipts.items():
        verify_file(path, 'sha256', checksum, size)
    original = set()
    manifests = sorted(SOURCES.glob('*/*.SAFE/manifest.safe'))
    require(len(manifests) == 50, 'Expected 50 original manifests')
    for manifest in manifests:
        for entry in ET.parse(manifest).iter('byteStream'):
            path = manifest.parent/entry.find('fileLocation').get('href')
            check = entry.find('checksum')
            require(check.get('checksumName') == 'MD5' and path not in original, 'Invalid manifest')
            verify_file(path, 'md5', check.text, int(entry.get('size')))
            original.add(path)
    require(len(original) == 4753, 'Original inventory differs')
    return dict(original_manifest_md5=len(original), published_sha256=len(receipts),
                verified_bytes=sum(p.stat().st_size for p in original.union(receipts)),
                archived_cache_sha256=len(caches))


def verify_site():
    from bbox_sentinel_transfer import validate_metadata
    from bind_site09_publications import _checked_preflight, _checked_local_assets
    from plan_site09_stage2 import prepare_geometry
    from run_site03_quality import prior_assets

    protocol, paths = fixed_inputs()
    checksum = digest(PROTOCOL)
    phases = {mode: require_phase(mode, checksum) for mode in PHASES}
    lineage = phases['prepare']
    plan = load(paths['acquisition_plan'])
    scenes, receipts = {}, {}
    for row in plan['roster']:
        day = row['date']
        folder = paths['publication_'+day].parent
        require(digest(folder/'download.json') == load(folder/'metadata.json')['artifact_sha256']['download.json'],
                'Publication receipt changed')
        report = load(folder/'download.json')
        local = local_product(report)
        source, pin, product = _checked_preflight(row, plan['site'])
        require(report['preflight_sha256'] == pin and report['scene_id'] == row['scene_id'], 'Unexpected source')
        receipts.update(_checked_local_assets(local, local.relative_to(ROOT), source, report))
        scenes[day] = validate_metadata(local, source, product, None)
        require(scenes[day] == report['final_metadata'], 'Native metadata changed')
    require(receipts == lineage['source_asset_receipts'], 'V37 source receipts changed')
    geometry = prepare_geometry(protocol, paths, scenes)
    require(all(geometry[k] == lineage[k] for k in ('pair','site','control','geometry')), 'Geometry changed')
    annotations = ROOT/'Datasets/AnnotationSources'
    rows = load(annotations/'sources.json')['sources']
    require(len(rows) == 4 and all(digest(annotations/r['filename']) == r['sha256'] for r in rows),
            'Annotation sources changed')
    return dict(protocol_sha256=checksum, prior_fingerprints=len(prior_assets(paths)),
                annotation_sources=len(rows), phases_verified=list(phases), pair_id=lineage['pair']['pair_id'],
                products=[s['product_path'] for s in scenes.values()])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--worker-output', type=Path, help=argparse.SUPPRESS)
    parser.set_defaults(max_rss_mib=512, min_available_gib=1.5, max_seconds=300)
    args = parser.parse_args()
    if not args.worker_output:
        return run_guarded(args, script_path=__file__, operation='migration')
    os.nice(10)
    report = {**verify_site(), **verify_archive(), 'worker_sha256': digest(__file__)}
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report['worker_high_water_rss_mib'] = round(peak/(2**20 if sys.platform == 'darwin' else 1024), 2)
    write(args.worker_output/'metadata.json', report)


if __name__ == '__main__':
    main()
