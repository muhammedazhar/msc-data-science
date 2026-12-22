# CloudSEN12+ validation

This external dataset lets us check whether the existing cloud detector agrees
with human annotations. It is separate from the Ukrainian forest annotations.
Keep the forest checkpoint, quality policy, site-09 decision and both projects'
test splits unchanged.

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
