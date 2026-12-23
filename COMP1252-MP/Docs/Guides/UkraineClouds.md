# Comparing cloud masks on Ukrainian forest imagery

Use the activated [project environment](EnvironmentSetup.md) in
`COMP1252-MP`. Check the macOS OpenMP dependency first. The comparison
works offline with the original local Level-1C products, the V37–V40
site-09 inputs and QA caches, the 13 reviewed pilot training cases and
their QA caches, and both final [V1](CloudSegmentation.md) and
[V2](CloudSegmentationV2.md) checkpoints. No forest model is involved.

Run one command at a time from `COMP1252-MP`.

```bash
python -B Solutions/prepare_ukraine_clouds.py
python -B Solutions/compare_ukraine_clouds.py
python -B Solutions/audit_ukraine_clouds.py
python -B Solutions/plot_ukraine_clouds.py
```

These use one low-priority CPU worker with a 512 MiB memory limit,
a 1.5 GiB system reserve and a five-minute limit per worker. Keep
`Datasets/CloudSEN12/segmentation-v2/ukraine-v1/` local. Allow about
500 MiB of disk space. For a new run, pass the same fresh `--output PATH`
to all four commands. Preparation accepts `--batches 1` for a short
check. Rerun without it to complete the selection. Preparation and
comparison check existing batch records and hashes before resuming.
Auditing and plotting require fresh `audit/` and `figure/` directories. Retain earlier runs.

## Which observations are included?

The [fixed timeline](../Reviews/ValidationSite09V40/timeline/case.json)
defines 13 site-09 observations in tile 36UXA. The other 136 come from
the [reviewed training cases](CuratedPilot.md) on tiles 36UXA and 36UYA.
Keep the 26 selected endpoints as a subset of the latter. Their original
selection included quality screening, so they cannot represent typical
cloud cover. The forest test split stays closed. No dates are selected
using the new cloud predictions.

## How do the outputs line up?

1. Preparation checks the two selection hashes, the archived scene and
   grid identities, and the historical target and control masks. It
   resolves relocated V37 products using `local_product`. Each input uses
   ten Level-1C bands, bilinear alignment to 10 m, an aligned 2 × 2 mean
   and division by 10,000. Invalid native samples and product quality
   masks exclude cells. All core cells must be valid. The 256 × 256
   grid gives the CNNs real surroundings out to 2,240 m on every side.
2. The pixelwise s2cloudless run uses the central 32 × 32 cells, with
   no smoothing or dilation. Every probability must match the original
   cached observation exactly. The cloud cut-off is 0.4. The comparison
   checks both final checkpoints against the published benchmarks and
   runs their unchanged inference functions on the wider grid.
3. The central 32 × 32 decisions at 20 m each cover four 10 m pixels.
   Expansion aligns each mask with the 64 × 64 reference grid. It adds
   no spatial detail. Count the entire crop, then the site-09 target,
   control and both contexts separately. Contexts include their centres.
   The project QA columns preserve the product mask, buffer and risk
   checks as a separate record. Regional QA counts must match V40.
4. Read `comparison/observations.csv` and `comparison/results.json`.
   The counts in each row use the same denominator. Cloud means thick
   plus thin. Compare either cloud mask with s2cloudless using the
   columns ending in `same_cloud`. Only V1 and V2 have a shadow class.
   Multiple QA masks can overlap. The `qa_flagged` column counts each
   flagged pixel once. Plotting checks the local files against the
   comparison before drawing the June and July examples.

The audit independently recounts classes and agreements from the
saved decision grids and earlier QA archives. On the 13 training pairs
it takes the union of flags on either date. It intersects that union
with the existing binary training footprint (`valid_mask.tif`). For V1
and V2 a flag includes shadow. For s2cloudless it means cloud alone.
This measures the potential impact of excluding pixels during pairing.
It does not change training supervision or use the forest classes as
cloud labels.

For interpretation see the [site-09 report](../Reviews/UkraineCloudsV1/README.md).
The Ukrainian observations have no independent pixel-level cloud or
shadow labels. Keep model agreement separate from performance on
[expert-labelled data](../Reviews/CloudSegmentationV2/README.md).
