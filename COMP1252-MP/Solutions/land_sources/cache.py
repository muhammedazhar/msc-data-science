"""Bounded public GETs. Each immutable response is also an offline replay fixture."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlsplit

import requests
from urllib3.exceptions import HTTPError

from .radar import HOST

LIMIT = 8 * 2**20
HOSTS = {HOST, "planetarycomputer.microsoft.com", "sentinel-cogs.s3.us-west-2.amazonaws.com",
         "sentinel-s1-l1c.s3.eu-central-1.amazonaws.com", "catalogue.dataspace.copernicus.eu",
         "copernicus-dem-30m.s3.eu-central-1.amazonaws.com", "cdn.proj.org",
         "dap.ceda.ac.uk", "api.stac.ceda.ac.uk",
         "landsatlook.usgs.gov", "cmr.earthdata.nasa.gov", "services2.arcgis.com",
         "environment.data.gov.uk", "earth-search.aws.element84.com", "data.source.coop"}


class IntegrityError(RuntimeError):
    """Do not turn corrupt cache entries or mixed file versions into a data gap."""


def iso(stamp):
    return stamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class Cache:
    def __init__(self, root, download=False):
        self.root = Path(root)
        self.download = download
        self.receipts = {}
        self.versions = {}
        self.calls = self.transferred = 0
        self.session = requests.Session()
        self.session.trust_env = False  # No local credentials or environment configuration.
        self.session.headers.update({"Accept-Encoding": "identity", "User-Agent": "LandMonitoring/1.0"})

    def get(self, url):
        return self._read(url, None)[0]

    def json(self, url):
        return json.loads(self.get(url))

    def range(self, url, start, end):
        if not 0 <= start <= end < start + LIMIT:
            raise ValueError("Invalid byte window")
        return self._read(url, [int(start), int(end)])

    def _read(self, url, bounds):
        parts = urlsplit(url)
        if (parts.scheme != "https" or parts.netloc not in HOSTS or parts.fragment
                or (parts.netloc == HOST and parts.query)):
            raise ValueError("Expected an unsigned public data reference")
        request = {"url": url, "range": bounds}
        key = sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
        path = self.root / key
        if not path.exists():
            if not self.download:
                raise FileNotFoundError("Missing cache entry " + key)
            started = iso(datetime.now(timezone.utc))
            before = time.perf_counter()
            data, info = self._fetch(url, bounds)
            elapsed = time.perf_counter() - before
            record = dict(request=request, **info, sha256=sha256(data).hexdigest(),
                          started=started, seconds=round(elapsed, 6),
                          fetched=iso(datetime.now(timezone.utc)), length=len(data))
            self.root.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=self.root) as temp:
                stage = Path(temp)
                (stage / "body").write_bytes(data)
                (stage / "receipt.json").write_text(json.dumps(record, sort_keys=True))
                stage.rename(path)
        try:
            record = json.loads((path / "receipt.json").read_bytes())
            body = path / "body"
            if record["request"] != request or body.stat().st_size != record["length"] or record["length"] > LIMIT:
                raise IntegrityError("Incorrect request or length " + key)
            data = body.read_bytes()
            if sha256(data).hexdigest() != record["sha256"]:
                raise IntegrityError("Checksum mismatch " + key)
            if bounds:
                version = (record["etag"], record["size"], record["modified"])
                if (not record["etag"] or self.versions.setdefault(url, version) != version
                        or len(data) != bounds[1] - bounds[0] + 1 or bounds[1] >= record["size"]):
                    raise IntegrityError("Inconsistent byte ranges " + key)
        except (OSError, KeyError, TypeError, ValueError) as error:
            raise IntegrityError("Incomplete cache entry " + key) from error
        self.receipts[key] = record
        return data, record

    def _request(self, url, headers):
        if self.calls >= 900 or self.transferred + LIMIT > 512 * 2**20:
            raise OSError("Download budget reached")
        self.calls += 1
        return self.session.get(url, headers=headers, timeout=(6, 18), stream=True, allow_redirects=False)

    def _fetch(self, url, bounds):
        # Never place transient Planetary Computer access links in logs or cache keys.
        headers = {} if bounds is None else {"Range": "bytes=%d-%d" % tuple(bounds)}
        for attempt in range(2):
            try:
                target = url
                if urlsplit(url).netloc == HOST:
                    target = self._public_link(url)
                with self._request(target, headers) as response:
                    if response.status_code in (502, 503, 504) and not attempt:
                        time.sleep(1)
                        continue
                    if response.status_code != (206 if bounds else 200):
                        raise OSError(f"Unexpected HTTP status {response.status_code}")
                    info = response.headers
                    size = None
                    if bounds:
                        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", info.get("Content-Range", ""))
                        if not match or [int(x) for x in match.groups()[:2]] != bounds or not info.get("ETag"):
                            raise OSError("Invalid partial response")
                        size = int(match[3])
                    limit = bounds[1] - bounds[0] + 1 if bounds else LIMIT
                    data = response.raw.read(limit + 1)
                    self.transferred += len(data)
                    if (not data or len(data) > limit or (bounds and len(data) != limit)
                            or int(info.get("Content-Length", len(data))) != len(data)):
                        raise OSError("Unexpected response length")
                    modified = info.get("Last-Modified")
                    created = info.get("x-ms-creation-time")
                    return data, dict(size=size or len(data), etag=info.get("ETag"),
                                      created=iso(parsedate_to_datetime(created)) if created else None,
                                      modified=iso(parsedate_to_datetime(modified)) if modified else None)
            except (requests.RequestException, HTTPError):
                if attempt:
                    raise OSError("Public download failed") from None
                time.sleep(1)

    def _public_link(self, url):
        from urllib.parse import urlencode

        api = "https://planetarycomputer.microsoft.com/api/sas/v1/sign?" + urlencode({"href": url})
        with self._request(api, {}) as response:
            if response.status_code != 200:
                raise OSError(f"Public link unavailable ({response.status_code})")
            link = json.loads(response.raw.read(16384)).get("href", "")
            if link.partition("?")[0] != url:
                raise OSError("Unexpected public link")
            return link
