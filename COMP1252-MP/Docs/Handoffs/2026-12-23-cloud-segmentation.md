# Four-class CloudSEN12+ segmentation

Follow the [guide](../Guides/CloudSegmentation.md) from `COMP1252-MP`
on `codex/curated-deforestation-pilot` in the activated project environment.
This extends the [binary benchmark](2026-12-22-cloudsen12.md). Preserve
the original validation labels and counts, all test pixels, the site-09
decisions and the forest model.

## Training data

The local root is `Datasets/CloudSEN12/segmentation-v1`. Keep the downloaded
training pairs, Parquet indexes and subsequent outputs there. No model
weights, crop arrays or downloaded files belong in Git. Only the fully
labelled training subset is used. The split check uses region and product IDs
plus conservative geographic separation. It excludes all dates in a region
when an overlap is possible. Keep the per-record reasons and the fixed
selection digest in the local preparation plan.

All 129 download batches completed and verified 18,350 GeoTIFFs from
9,175 dense pairs. The transfer covered 28,155,048,882 record bytes.
There were 9,014 eligible images at 2,250 locations and 20,131 usable
crops after dropping 133 empty windows. Every eligible image contributed.
All 17 preparation batches completed. The replay verified the split and
cached samples. Nine acquisition and preparation tests passed, as did
`pip check`. See [the data receipt](../Reviews/CloudSegmentationV1/data.json).
The original validation benchmark remains fixed. Training data checkpoint
`5bf989b` is on the same branch.

## Training and comparison complete

The first attempt with batches of 16 reached 200 steps. The next worker
exceeded the 512 MiB limit. Preserve `model/000` locally as incomplete.
No predictions were evaluated from it. A new run from seed 1252 used eight
crops per batch and the single-tensor AdamW implementation. Keep all 26
checkpoints and the final `model-b8/025/weights.pt` under the local root.
The model completed four passes, 10,068 updates and all label-count checks.
Replaying the command verified the crop hashes and checkpoint chain.
Training peak RSS was 419.44 MiB. Inference peaked at 495.16 MiB.

The [comparison](../Reviews/CloudSegmentationV1/README.md) covers the same
535 patches as the V1 benchmark. Binary F1 rose from 0.8122 to 0.8373.
Mean absolute cover error fell from 11.55 to 9.64 percentage points.
Four-class mean IoU was 0.5593. Shadow recall was only 45.64%.
Keep `validation/`, `examples/` and `checks/` locally. The offline replay
verified all output hashes. A separate guarded check re-read the rasters,
compared support and rebuilt the confusion counts. All 431 tests passed
with zero skips. The fixed examples and per-patch counts are in Git.

No test imagery, Ukrainian site assessment, forest inference or production
policy change was part of this experiment. For future work investigate
missed thin cloud and shadow on separate development locations. Preserve
the present comparison and keep the final test split unseen.
