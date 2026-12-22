# CloudSEN12+ validation

This external dataset lets us check whether the existing cloud detector agrees
with human annotations. It is separate from the Ukrainian forest annotations.
Keep the forest checkpoint, quality policy, site-09 decision and both projects'
test splits unchanged. See the [validation results](../Reviews/CloudSEN12V1/README.md)
for the scores and per-patch counts.

## Download

Run from `COMP1252-MP` in the [project environment](EnvironmentSetup.md).
The range reader requires PyArrow 22.0.0. For an existing environment install
it with `python -m pip install --only-binary=:all: pyarrow==22.0.0`.

```bash
python -B Solutions/download_cloudsen12.py --batches 1
python -B Solutions/download_cloudsen12.py
```

The first command fetches the first 50 patches. The second verifies that
batch and completes all 11. Each batch contains up to 50 image and label
pairs. The last contains 35. Use `--output PATH` to change the default
`Datasets/CloudSEN12/v1/data`. Never put these files in Git.

The public Hugging Face resolve API accepts HTTP byte ranges without a
token. The downloader reads a checksum-pinned Parquet index and consecutive
records from part 4 of the [CloudSEN12+ Level-1C release](https://huggingface.co/datasets/tacofoundation/cloudsen12/tree/f9490f7de11b4f387f72ef800e73ccbb754711de).
This is a reader for that specific [TACO](https://tacofoundation.github.io/specification.html)
layout. Each nested record contains a 13-band image and a human target
GeoTIFF. It checks the byte ranges, member boundaries, band descriptions,
dimensions and grid. A server returning the entire archive is refused.
Transfer failures have at most two retries. A failed batch is discarded.
Rerun the same command to verify previous file hashes and resume. Use a fresh
directory if verification fails. Allow about 0.82 GB plus 2 GiB free space.

## Selection

The [dataset card](https://huggingface.co/datasets/tacofoundation/cloudsen12/blob/f9490f7de11b4f387f72ef800e73ccbb754711de/README.md)
describes this release as CloudSEN12+ 1.1.0 under CC0. The revision and
index digest identify the exact files. The fixed selection takes all
`validation` rows with `label_type=high`, `real_proj_shape=509` and a
512 × 512 stored grid. In archive order that gives five dates each for
107 regions. No filtering by cloud fraction, class or predictions.
The larger 2,000-pixel examples, scribbles, unlabelled patches, training and
test imagery are excluded. Only the index describes other splits.

Both acquisition and scoring use sequential low-priority CPU batches with
one native thread, no GPU, a 512 MiB worker limit, a 1.5 GiB available-memory
reserve and at most 300 seconds per worker. Each completed batch has its
own `metadata.json`. The data hashes record what was downloaded. They do
not replace publisher-supplied checksums for individual images.

## Run the frozen cloud detector offline

```bash
python -B Solutions/benchmark_cloudsen12.py --batches 1
python -B Solutions/benchmark_cloudsen12.py
```

The first command is a smoke run. The second includes all batches. Use
`--dataset PATH` for a different download root and `--output PATH` for a
fresh scoring directory. A matching completed batch is verified and reused.
A different source roster, input digest, worker implementation or model
fingerprint prevents reuse. The final full report lives under
`Datasets/CloudSEN12/v1/benchmark/summary-11/`. It includes a CSV of per-patch
counts and a JSON report. Smaller runs have their own summary number.
A fresh scoring directory reruns inference from the same local data.

### What is measured

* The classifier comes from the existing [screen](../../Solutions/assess_pixel_quality.py).
  It uses the same s2cloudless weights and ten bands in the same order,
  with no smoothing or dilation. The CloudSEN12+ input is already aligned
  at 10 m. Average each 2 × 2 cell and divide by 10,000 to obtain Level-1C
  reflectance at 20 m, following the [detector's input specification](https://github.com/sentinel-hub/sentinel2-cloud-detector#input-sentinel-2-scenes).
  Only pre-04 baselines are accepted. A probability
  of at least 0.4 counts as cloud.
* Return each 20 m decision to its four 10 m locations. Score the original
  labels. Thick (1) and thin (2) cloud are positives. Clear (0) and shadow
  (3) are negatives. Count shadow false alarms separately. A cut-off of 0.4
  was fixed before this dataset was examined.
* Ignore missing labels (99 or 255). Exclude an entire model cell if any
  input DN is zero or 65535 or the probability is invalid. Blank margins
  can carry a clear label. These must not earn credit. This follows the
  project's conservative validity rule on the delivered grid.
* Pool confusion counts across valid labelled pixels. A zero metric
  denominator gives JSON null. Compute cover error as predicted minus
  expert cloud fraction on the same valid pixels, in percentage points.
  Mean absolute error and bias give each scored patch equal weight.

This evaluates the cloud classifier alone. These patches do not supply the
original SAFE quality polygons or the project's acquisition and resampling
steps. No product cloud flags, safety buffers, haze checks or shadow
projection are included. The ground truth comes from the human target,
never the automated masks in the extra collection. The benchmark cannot
establish forest accuracy. Pixels in one scene and repeat dates at a
location are correlated.

### Verify the results

Run the two commands without `--batches` again to check the local files,
batch identities, per-patch counts and final report. Complete batches need
no network requests or further model predictions. Use these commands from
`COMP1252-MP` to compare with the published counts or test the scoring code
without a local copy of the imagery. Only the first command needs local data.

```bash
cmp Datasets/CloudSEN12/v1/benchmark/summary-11/patches.csv Docs/Reviews/CloudSEN12V1/patches.csv
python -B Solutions/run_pilot_checks.py --mode tests --pattern 'test_*cloudsen12.py' --output Datasets/CloudSEN12/v1/checks/review
```

Use a new output directory for each test run. The tests include rebuilding
the summary from the published counts.
