"""Search dated site-09 reference metadata and reproduce the responses offline."""

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import resource
import sys

from inventory_unseen_validation_references import build_references, verify_references
from inventory_unseen_validation_sites import ROOT, digest, load, require, write
from preflight_fresh_validation_sources import evidence_hashes
from validate_sample import run_guarded

BASE = ROOT/'Docs/Reviews/ValidationSite09V40'
PROTOCOL = BASE/'protocol.json'


def inventory(args, output):
    protocol = load(PROTOCOL)
    site = protocol['reference_site']
    require(site['site_id'] == 'site-09' and site['grid'] == load(
        BASE.parent/'ValidationSite09ReviewV39/packet/packet.json')['grid'], 'Unexpected reference site')
    if args.mode == 'verify':
        verify_references(args.source, output, [site], digest(PROTOCOL))
    else:
        build_references(output, [site], digest(PROTOCOL), datetime.now(timezone.utc).isoformat(),
                         retry_from=args.source)


def guarded(worker, script, modes):
    parser = argparse.ArgumentParser(description=worker.__doc__)
    parser.add_argument('--mode', required=True, choices=modes)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--worker-output', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    require((args.mode in ('verify', 'retry')) == bool(args.source), 'Provide --source for verification or retry')
    args.max_rss_mib, args.min_available_gib, args.max_seconds = 512, 1.5, 300
    if not args.worker_output:
        return run_guarded(args, script_path=script, operation=Path(script).stem)
    os.nice(10)
    checksum = digest(PROTOCOL)
    output = args.worker_output
    worker(args, output)
    require(checksum == digest(PROTOCOL) and 'torch' not in sys.modules, 'Protocol or model scope changed')
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(output/'metadata.json', dict(mode=args.mode, protocol_sha256=checksum,
          worker_sha256=digest(script), artifact_sha256=evidence_hashes(output),
          labels_approved=0, forest_model_executions=0,
          worker_high_water_rss_mib=round(peak/(2**20 if sys.platform == 'darwin' else 1024), 2)))


if __name__ == '__main__':
    guarded(inventory, __file__, ('search', 'retry', 'verify'))
