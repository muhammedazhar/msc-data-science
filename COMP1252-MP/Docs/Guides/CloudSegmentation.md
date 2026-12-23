# Four-class cloud segmentation

The aim is to label clear sky (0), thick cloud (1), thin cloud (2) and
cloud shadow (3). Code 255 is reserved for ignored pixels. Keep the existing
[s2cloudless benchmark](../Reviews/CloudSEN12V1/README.md) unchanged.

## Download the training pairs

Run the commands from `COMP1252-MP` in the
[project environment](EnvironmentSetup.md). The downloader also needs
`aiohttp==3.14.5` and `pyarrow==22.0.0`, both in `Docs/requirements.txt`.
Allow at least 36 GB free for imagery, intermediate arrays, predictions,
checkpoints and working space.

```bash
python -B Solutions/download_cloudsen12_train.py
```

This selects **all 9,175 fully labelled Level-1C training pairs** from the
[pinned release](https://huggingface.co/datasets/tacofoundation/cloudsen12/tree/f9490f7de11b4f387f72ef800e73ccbb754711de).
There are 8,490 patches of 509 × 509 pixels and 685 of 2,000 × 2,000
before padding. Sparse scribbles and unlabelled records are unsuitable for
this dense supervision protocol. No validation or test imagery is fetched.

All outputs are local under `Datasets/CloudSEN12/segmentation-v1/`.
The `train/` directory holds checked Parquet indexes for archive parts 0,
3 and 4 and 129 numbered batches. Each low-priority worker uses one event
loop to stream up to six HTTP ranges into temporary files. Records are
unpacked sequentially. A complete batch stores the GeoTIFF pair for
each patch and checksums. Rerun to verify hashes and resume. These local
hashes detect later changes. Only the index hashes were pinned in advance.
Use `--batches 1` for the first 120 pairs only. The full run is required
for preparation. No token is needed.

## Prepare training samples

```bash
python -B Solutions/prepare_cloudsen12.py
```

The separation check uses only archive metadata. The part 4 index includes
all validation and test regions. A different region ID alone cannot ensure
geographic separation. Exclude a whole training region if any date shares
a Sentinel-2 product or region ID with a held-out record. Also exclude
regions whose enclosing circles come within 1 km of one another across
the split. The radii are 4 and 15 km for the two image sizes. Centres
come from the UTM grid transformed to WGS84. Great-circle distance also
works across grid zone boundaries.

This removes 137 records from 109 regions. Exclude another 24 records
from processing baseline 04.00 to keep the existing reflectance scaling.
That leaves **9,014 images at 2,250 locations**. No cloud fractions,
predictions or reference pixel values influence the split. The pinned
selection digest and reasons for each exclusion are in the local
`crops/plan/metadata.json`.

Read two deterministic windows per small image and six per large image,
one in each spatial subdivision. Each 96 × 96 window stays inside the
unpadded image, aligned with the upper-left 2 × 2 grid. Apply the
[baseline's checks and ten-band averaging](CloudSEN12.md#what-is-measured).
Each 48 × 48 sample has ten log-transformed reflectance channels and
four label counts per cell. The transformation is `log1p(50 R) - 2`
except for the weaker B10 signal, which uses `log1p(1000 R) - 1`.
Invalid cells have zero features and zero loss weight. Targets 99 and
255 contribute no votes. Discard any completely empty sample.

The 17 guarded preparation batches write little-endian float32 samples
to `crops/`. The recorded sample order and hashes support deterministic
shuffling with bounded reads. Preserve all completed batches. To start a
fresh run set `--output PATH` and pass the matching training download
root with `--dataset PATH`. Never overwrite a mismatch.
