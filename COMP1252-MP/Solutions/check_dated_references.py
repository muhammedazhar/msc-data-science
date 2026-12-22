"""Check fixed V40 Landsat metadata and sample later site-09 Wayback releases."""

from datetime import datetime
from hashlib import sha256
import json

from inventory_2019_reference_sources import (archive, interpret, wayback_records, wayback_releases,
                                              wayback_request)
from prepare_stage1_candidate_review import REPORT
from search_stage1_landsat import SCENE_ID, USGS_ITEMS, _fetch, locked_preview_metadata_url
from site09_references import BASE, PROTOCOL, digest, guarded, load, require, write


def access(url, cache):
    if url not in cache:
        status, http, _, body = _fetch(url)
        receipt = dict(url=url, status=status, http=http, bytes=len(body or b''),
                       sha256=sha256(body).hexdigest() if body else None)
        # Never follow or retain the temporary image link in an export response.
        payload = {}
        if status == 'received':
            try:
                payload = json.loads(body)
            except ValueError:
                receipt['status'] = 'invalid_json'
        cache[url] = receipt, payload if isinstance(payload, dict) else {}
    return cache[url]


def check_source(site, source, cache):
    from pyproj import Transformer
    from shapely.geometry import box, shape
    from shapely.ops import transform

    scene = source['scene_id']
    url = locked_preview_metadata_url(site, source['object_id'])
    require(SCENE_ID.fullmatch(scene) and source['usgs_item_url'] == USGS_ITEMS+scene
            and source['locked_preview_metadata_url'] == url, 'Changed scene or export request')
    item_receipt, item = access(USGS_ITEMS+scene, cache)
    export_receipt, export = access(url, cache)
    fields = item.get('properties', {})
    captured = fields.get('datetime')
    time_delta = None
    if captured:
        time_delta = (datetime.fromisoformat(captured.replace('Z', '+00:00')) -
                      datetime.fromisoformat(source['capture_timestamp_utc'].replace('Z', '+00:00'))).total_seconds()
    bounds = site['grid']['bounds']
    covered = False
    if item.get('geometry'):
        project = Transformer.from_crs('EPSG:4326', 'EPSG:32636', always_xy=True)
        covered = transform(project.transform, shape(item['geometry'])).covers(box(*bounds))
    extent = export.get('extent', {})
    crop = [extent.get(k) for k in ('xmin', 'ymin', 'xmax', 'ymax')]
    wkid = extent.get('spatialReference', {}).get('wkid')
    size = [export.get('width'), export.get('height')]
    verified = (item.get('id') == scene and time_delta is not None and abs(time_delta) < 1
                and captured[:10] == source['capture_date_utc'] and covered
                and fields.get('landsat:collection_category') == source['collection_tier']
                and fields.get('eo:cloud_cover') == source['scene_cloud_percent']
                and crop == bounds and size == [43, 43] and wkid == 32636 and bool(export.get('href')))
    return dict(scene_id=scene, raster_id=source['object_id'], usgs=item_receipt, export=export_receipt,
                usgs_id=item.get('id'), timestamp=captured, difference_seconds=time_delta, covers_crop=covered,
                tier=fields.get('landsat:collection_category'), cloud_percent=fields.get('eo:cloud_cover'),
                bounds=crop, wkid=wkid, size=size, verified=verified)


def landsat(output):
    roster = {s['site_id']: s for s in load(REPORT/'roster/roster.json')['sites']}
    comparison = BASE/'comparison/comparison.json'
    sites = load(comparison)['sites']
    require(load(BASE/'comparison/metadata.json')['artifact_sha256'][comparison.name] == digest(comparison),
            'Changed comparison')
    results, cache = {}, {}
    for wave in ('04', '05', '06'):
        path = BASE/f'wave-{wave}.json'
        for pair in load(path)['reference_pairs']:
            key = pair['site_id']
            require(key not in results and sites[key]['subjects_sha256'] == digest(path)
                    and pair['group_id'] == sites[key]['group_id'] == roster[key]['group_id'], 'Lead differs')
            results[key] = {side: check_source(roster[key], pair[side], cache) for side in ('before', 'after')}
    require(results.keys() == sites.keys() and len(results) == 7, 'Incomplete reference roster')
    write(output/'access.json', dict(comparison_sha256=digest(comparison), unique_requests=len(cache),
          sites=results, image_requests=0))


def wayback(output, source):
    config = BASE/'references/raw/wayback-config.response'
    require(digest(config) == load(BASE/'references/metadata.json')['artifact_sha256']['raw/'+config.name],
            'Changed release list')
    releases = wayback_releases(load(config))
    site = load(PROTOCOL)['reference_site']
    # One release per half year after the initial search. Do not rank by capture date.
    selected = {}
    for release in releases:
        day = release['release_date']
        if '2019' <= day[:4] <= '2026':
            selected.setdefault((day[:4], day[5:7] > '06'), release)
    require(len(selected) == 16, 'Expected 16 half-year samples')
    original = load(source/'releases.json') if source else None
    (output/'raw').mkdir()
    results = {}
    for release in selected.values():
        key = release['metadata_release']
        url = wayback_request(site, key)
        if original is None:
            receipt, payload = archive(output, key, url, lambda _, endpoint: _fetch(endpoint))
        else:
            saved = original['queries'][key]
            raw = source/'raw'/f'{key}.response'
            body = raw.read_bytes() if 'response_file' in saved else None
            def replay(_, endpoint):
                return saved['transport_status'], saved['http_status'], saved['transport_error'], body
            receipt, payload = archive(output, key, url, replay)
        results[key] = interpret(receipt, payload, lambda obj: wayback_records(obj, site, release))
    result = dict(config_sha256=digest(config), queries=results)
    if source:
        require(result == original, 'Supplementary metadata replay differs')
    write(output/'releases.json', result)


def worker(args, output):
    if args.mode == 'landsat':
        landsat(output)
    else:
        wayback(output, args.source)


if __name__ == '__main__':
    guarded(worker, __file__, ('landsat', 'wayback', 'verify'))
