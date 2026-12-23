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

## Fit the network

```bash
python -B Solutions/train_cloudsen12.py
```

The encoder uses two pointwise convolutions for the ten input bands,
then three spatial stages with pooling and 3 × 3 convolutions. The decoder
combines the upsampled context and finer features at each stage. The head
returns four logits per 20 m cell. Labels are the original 10 m votes.
Minimise weighted cross entropy with weights 1 for clear and thick cloud
and 1.5 for thin cloud and shadow. The two less common classes receive
more weight. This can also increase false alarms.

The fixed run uses seed 1252, four shuffled passes, joint rotations and
reflections of features and labels, batches of eight, and AdamW with weight
decay 0.0001. The learning rate warms up for 100 steps to 0.003 then
follows a cosine curve to 0.0001. Clip the gradient norm at 5.
Each worker runs up to 400 updates, preserving the network, batch
normalisation state and optimiser in the next numbered checkpoint
under `model-b8/`. The final checkpoint is fixed by the training schedule.
Validation scores do not select weights, parameters or thresholds.

Use the project environment and the code revision recorded for the run.
`--cache PATH` and `--output PATH` change the sample and checkpoint roots.
Rerunning verifies the crop files, chain of checkpoint hashes and cumulative
label counts and resumes any missing steps. Never load untrusted checkpoints.

## Evaluate on the same validation patches

```bash
python -B Solutions/benchmark_cloudseg.py
```

This needs the [original validation download](CloudSEN12.md#download).
Use `--dataset PATH`, `--model PATH` and `--output PATH` for custom roots.
The benchmark writes compressed georeferenced prediction masks under
`validation/00` through `validation/10`. Each 20 m decision is repeated on
the 10 m grid to compare against each original label. Invalid locations are
255. The prediction is the class with the highest logit. Each patch contributes
a four-by-four confusion matrix to `validation/summary/patches.csv`. Its
rows are expert labels and columns are model predictions, both in class ID
order. The companion `metadata.json` contains all reported metrics.

The binary comparison groups thick and thin predictions as cloud. It uses
the original s2cloudless results at 0.4 after matching the source file
digests, patch IDs and valid pixel counts by class. It cannot compare
four-way accuracy with a binary classifier. Both models are evaluated
without product polygons, buffering, haze checks or projected shadows.

Precision, recall, F1 and IoU pool the eligible pixels. Mean absolute cover
error and bias give every patch equal weight. For the paired differences,
resample 107 whole regions with replacement, retaining all five dates per
region and both predictions. Report 2.5th and 97.5th percentiles over 5,000
draws with seed 1252. These intervals describe sensitivity to the mix of
regions in this validation set. They do not account for training randomness,
spatial dependence between regions or transfer to Ukrainian forests.

## Inspect examples

```bash
python -B Solutions/plot_cloudseg.py
```

This regenerates four s2cloudless masks and checks every class count
against the earlier results before drawing the comparison. The examples
are the first validation patch with more than 5% of each class and the
three examples from the original report. They were selected before CNN
inference. The chart and fractions are under `examples/`. Pass a fresh
`--output PATH` for each run.

## Check the published result without imagery

The [published comparison](../Reviews/CloudSegmentationV1/README.md) includes
per-patch counts and hashes. To recompute both sets of scores from these counts
run the following from `COMP1252-MP` with a new output path.

```bash
python -B Solutions/run_pilot_checks.py --mode tests --pattern 'test_cloudseg.py' --output Datasets/CloudSEN12/segmentation-v1/checks/review
```
