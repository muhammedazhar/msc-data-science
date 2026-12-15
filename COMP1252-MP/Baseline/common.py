"""Shared constants and helpers for the held-out baseline experiment.

Every script in this folder imports from here, so the grid, the band list,
the validity rule and the input features are defined in one place.
"""

import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ANNOTATIONS = HERE.parent / "Datasets" / "AnnotationSources"
MANIFEST = HERE / "manifest.json"
RESULTS = HERE / "Results"

# Public Sentinel-2 Level-2A archive (Cloud-Optimised GeoTIFFs, no login).
ARCHIVE = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
ARCHIVE_PREFIX = "sentinel-s2-l2a-cogs"

# Annotation files per tile. The two 36UYA files form one 2019 series.
SOURCES = {
    "36UXA": ["36UXA_time-dependent.geojson"],
    "36UYA": ["36UYA_Spring_time-dependent.geojson",
              "36UYA_Summer_time-dependent.geojson"],
}

EPSG = 32636            # UTM zone 36N, the native grid of both tiles
TILE_PIXELS = 10980     # 10 m pixels per tile side
BLOCK = 1024            # block side in 10 m pixels (10.24 km), as in the archive files
BANDS_10M = ["B02", "B03", "B04", "B08"]
BANDS_20M = ["B8A", "B11", "B12"]
BANDS = BANDS_10M + BANDS_20M

# Scene classification values treated as unusable: no data, saturated or
# defective, cloud shadow, cloud (medium and high probability), thin cirrus.
INVALID_SCL = (0, 1, 3, 8, 9, 10)

MAX_GAP_DAYS = 70       # longest interval between the two dates of a pair
MIN_VALID_FRACTION = 0.5  # share of a block that must be usable on both dates
SEED = 42
FOLDS = 5

GDAL_ENV = dict(
    GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
    CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
    GDAL_HTTP_MAX_RETRY=5,
    GDAL_HTTP_RETRY_DELAY=2,
    GDAL_CACHEMAX=512,
)


def load_manifest(path=MANIFEST):
    return json.loads(Path(path).read_text())


def fold_for(group_id, seed=SEED):
    """Seeded hash fold, 0 to FOLDS - 1. The hash score is the one used by
    Solutions/audit_annotations.py on the curated-pilot branch; here it is cut
    into equal bands so that every location is held out exactly once."""
    digest = hashlib.sha256(f"{seed}:{group_id}".encode()).hexdigest()[:16]
    return min(FOLDS - 1, int(int(digest, 16) / 2**64 * FOLDS))


def block_window(row, col):
    """Pixel window (x offset, y offset, width, height) of a block at 10 m."""
    x, y = col * BLOCK, row * BLOCK
    return x, y, min(BLOCK, TILE_PIXELS - x), min(BLOCK, TILE_PIXELS - y)


def block_bounds(origin, row, col):
    """Ground bounds (min x, min y, max x, max y) of a block in metres."""
    x, y, w, h = block_window(row, col)
    left, top = origin[0] + 10 * x, origin[1] - 10 * y
    return left, top - 10 * h, left + 10 * w, top


def scene_key(tile, date):
    return f"{tile}/{date}"


def sample_id(tile, post, row, col):
    return f"{tile}_{post}_r{row:02d}_c{col:02d}"


def upsample2(array):
    """Nearest-neighbour 20 m to 10 m: every pixel becomes a 2 x 2 square."""
    return array.repeat(2, axis=-2).repeat(2, axis=-1)


def valid_mask(scl):
    """True where a 20 m scene classification pixel is usable."""
    return ~np.isin(scl, INVALID_SCL)


def features(pre, post):
    """Build the 27 input channels from two (7, H, W) reflectance stacks.

    Per date: seven reflectance bands, NDVI and NDMI. Then nine signed
    post-minus-pre channels. Reflectance is digital number / 10,000 and is
    clipped to [0, 1]. This is the input layout of the curated-pilot branch.
    """
    def one(stack):
        r = np.clip(stack.astype(np.float32) / 10000.0, 0.0, 1.0)
        red, nir, swir = r[2], r[3], r[5]
        ndvi = (nir - red) / (nir + red + 1e-6)
        ndmi = (nir - swir) / (nir + swir + 1e-6)
        return np.concatenate([r, ndvi[None], ndmi[None]], axis=0)

    a, b = one(pre), one(post)
    return np.concatenate([a, b, b - a], axis=0)


N_FEATURES = 27
LEVELS = 256           # model outputs are stored as 256 levels of the logit


def to_level(logit):
    """Store a logit in one byte: steps of 0.125 from -16 up. Thresholds are
    chosen and applied on these levels, so training and scoring agree exactly."""
    return np.clip(np.round((logit + 16.0) * 8.0), 0, LEVELS - 1).astype(np.uint8)


def level_probability(level):
    return float(1.0 / (1.0 + np.exp(-(level / 8.0 - 16.0))))

NDVI_PRE, NDVI_POST = 7, 16   # channel positions used by the threshold baseline


def confusion(pred, truth, valid):
    """Pixel counts (TP, FP, FN, TN) over the valid pixels."""
    pred, truth = pred[valid], truth[valid]
    tp = int(np.count_nonzero(pred & truth))
    fp = int(np.count_nonzero(pred & ~truth))
    fn = int(np.count_nonzero(~pred & truth))
    return tp, fp, fn, int(pred.size - tp - fp - fn)


def scores(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0
    iou = tp / (tp + fp + fn) if tp + fp + fn else 0.0
    return dict(precision=precision, recall=recall, f1=f1, iou=iou)
