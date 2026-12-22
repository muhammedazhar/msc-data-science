"""Compare all seven unreviewed groups without using pixels or predictions."""

from tempfile import TemporaryDirectory
from pathlib import Path

from check_stage1_control_map import check_control_map
from rank_stage1_site_candidates import rank_reference_candidates, rank_sentinel_options
from run_stage1_site_search import (PROTOCOL, REPORT, V28_PROTOCOL, checked_phase, checked_protocol,
                                    select_sentinel_sites, verified_protocol)
from site09_references import BASE, digest, evidence_hashes, guarded, load, require, write


def compare(output, archived=None):
    verified_protocol()
    pin = digest(PROTOCOL)
    _, paths, _ = checked_protocol(V28_PROTOCOL)
    checked_phase(REPORT/'roster', 'roster.json', 'roster', pin)
    checked_phase(REPORT/'references', 'landsat.json', 'references', pin)
    roster = load(REPORT/'roster/roster.json')
    ranked = rank_reference_candidates(roster, load(REPORT/'references/landsat.json'))
    v36 = REPORT/'result-v36.json'
    remaining = load(v36)['unreviewed_group_metadata']
    groups = {g['group_id']: g['best_tier1_metadata_site_id'] for g in remaining}
    require(len(groups) == 7 and not groups.keys() & set(load(v36)['manual_exposed_group_ids']),
            'Exposure or group inventory differs')
    old = load(archived/'comparison.json')['sites'] if archived else {}
    results = {}
    for wave in ('04','05','06'):
        subjects = BASE/f'wave-{wave}.json'
        search = BASE/f'sentinel-{wave}'
        checked_phase(search, 'sentinel.json', 'sentinel', pin)
        proof = load(BASE/f'verify-sentinel-{wave}/verification.json')
        require(proof['status'] == 'passed' and proof['replayed_archive_sha256'] == digest(search/'metadata.json')
                and load(subjects)['v36_sha256'] == digest(v36), 'Detached Sentinel search or replay')
        sites = select_sentinel_sites(subjects, roster['sites'], pin)
        rows = load(search/'sentinel.json')['sites']
        for site, row, ref in zip(sites, rows, load(subjects)['reference_pairs'], strict=True):
            group = site['group_id']
            key = site['site_id']
            candidates = [r for r in ranked if r['group_id'] == group]
            expected = groups.pop(group) or candidates[0]['site_id']
            require(key == expected and ref in candidates and key not in results, 'Reference selection differs')
            options = rank_sentinel_options(site, row, ref)
            previous = (old[key]['map'], archived) if archived else None
            control = check_control_map(site, paths, output, archived=previous)
            results[key] = dict(group_id=group, items=len(row['items']), options=len(options),
                                best=options[0] if options else None, map=control,
                                reference_tiers=[ref[k]['collection_tier'] for k in ('before','after')],
                                subjects_sha256=digest(subjects), search_sha256=digest(search/'metadata.json'))
    require(not groups, 'Missing groups')
    write(output/'comparison.json', dict(sites=results, imagery_reviewed=False, labels_approved=0,
          items=sum(r['items'] for r in results.values()), options=sum(r['options'] for r in results.values())))


def worker(args, output):
    if args.mode == 'compare':
        compare(output)
        return
    source = args.source.resolve()
    original = load(source/'metadata.json')
    require(original['worker_sha256'] == digest(__file__) and original['mode'] == 'compare'
            and original['artifact_sha256'] == evidence_hashes(source), 'Original comparison differs')
    with TemporaryDirectory(dir=output) as stage:
        compare(Path(stage), source)
        require(evidence_hashes(Path(stage)) == original['artifact_sha256'], 'Comparison replay differs')
    write(output/'verification.json', dict(verified_sha256=digest(source/'metadata.json'),
                                          groups=7, network_requests=0))


if __name__ == '__main__':
    guarded(worker, __file__, ('compare', 'verify'))
