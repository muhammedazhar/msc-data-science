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
The original validation benchmark remains fixed. At this checkpoint
training has started. No segmentation scores have been published yet.
