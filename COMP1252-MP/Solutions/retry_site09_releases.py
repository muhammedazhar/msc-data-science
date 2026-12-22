"""Retry only the ten timed-out release queries and keep the first pass intact."""

from shutil import copyfile

from inventory_2019_reference_sources import (archive, fetch, interpret, wayback_records,
                                              wayback_releases, wayback_request)
from site09_references import BASE, PROTOCOL, digest, evidence_hashes, guarded, load, require, write


def retry(args, output):
    source = args.source.resolve()
    metadata = load(source/'metadata.json')
    require(source == BASE/'later_releases' and metadata['mode'] == 'wayback'
            and metadata['artifact_sha256'] == evidence_hashes(source)
            and metadata['protocol_sha256'] == digest(PROTOCOL), 'Expected original release search')
    original = load(source/'releases.json')
    config = BASE/'references/raw/wayback-config.response'
    require(digest(config) == original['config_sha256'], 'Changed Wayback catalogue')
    releases = {row['metadata_release']: row for row in wayback_releases(load(config))}
    site = load(PROTOCOL)['reference_site']
    pending = [key for key, row in original['queries'].items() if row['status'] == 'request_failed']
    require(len(original['queries']) == 16 and len(pending) == 10, 'Unexpected retry scope')
    (output/'raw').mkdir()
    for key, row in original['queries'].items():
        url = wayback_request(site, key)
        require(row['url'] == url and key in releases, 'Unexpected release request')
        if key in pending:
            receipt, payload = archive(output, key, url, lambda _, endpoint: fetch(endpoint))
            original['queries'][key] = interpret(receipt, payload,
                                                 lambda obj: wayback_records(obj, site, releases[key]))
        else:
            path = source/'raw'/f'{key}.response'
            require(row['status'] == 'complete' and row['response_sha256'] == digest(path),
                    'Missing original response')
            copyfile(path, output/'raw'/path.name)
    write(output/'releases.json', original)
    write(output/'retry.json', dict(original_metadata_sha256=digest(source/'metadata.json'),
                                   retried=pending, attempts_per_timeout=1))


if __name__ == '__main__':
    guarded(retry, __file__, ('retry',))
