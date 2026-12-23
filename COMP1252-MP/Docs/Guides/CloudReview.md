# Ukrainian cloud annotation pilot

The [fixed roster](../Reviews/CloudReviewV1/selection.json) covers 16
locations with four dates each. Eight are on tile 36UXA in 2018 and eight
on 36UYA in 2019. The 64 observations use 32 Sentinel-2 Level-1C products.
These sites sample a mix of land covers in the Ukrainian study region.
They are separate from the [previous comparison](../Reviews/UkraineCloudsV1/README.md).
The same satellite product can cover many locations.

## Rebuild the local packet

The prepared copy is under
`Datasets/CloudSEN12/segmentation-v2/ua-annotations-v1/`.
Keep the whole directory local. Run from `COMP1252-MP` with the
[project environment](EnvironmentSetup.md) active. Check macOS OpenMP.
Use the original SAFE products and QA archives, forest catalogue, training
and held-out CloudSEN12+ catalogue metadata and final V1 and V2 checkpoints.

```bash
python -B Solutions/prepare_cloud_review.py
python -B Solutions/predict_cloud_review.py
```

Completed jobs verify hashes when repeated. For an independent rebuild
supply the same fresh `--output PATH` to both. One low-priority CPU worker
runs at a time, with a 512 MiB limit and 1.5 GiB reserve.

## Sampling and alignment

The script orders a fixed 2 km lattice by a deterministic hash. Centres
are at least 8 km apart along at least one axis. The full 5.12 km input
avoids all 3,911 forest event envelopes plus a margin and avoids previous
comparison windows. Product IDs and conservative location circles are
checked against the 9,175 dense training and 2,887 held-out catalogue
entries. Only metadata is used for separation. Four date windows rotate
across locations. We replace a location if any of its four contexts
intersects no-data, saturation, defect or technical quality flags. Three
locations failed this test. Selection uses no cloud scores or predictions.

The central 256 × 256 image covers 2.56 km each way at 10 m spacing.
True colour uses red, green and blue. Near infrared uses B08, B04 and B03.
Shortwave infrared uses B12, B8A and B04, repeating the two coarser bands
on the display grid. A fixed tone curve preserves comparisons across dates.

The [packet record](../Reviews/CloudReviewV1/packet.json) identifies the
inputs and frozen models. Both CNNs use the same ten bands and original
20 m inference settings. s2cloudless uses a 0.4 cut-off without buffers.
Each 128 × 128 prediction covers the same central area. Expansion repeats
each decision across four 10 m reference pixels. It adds no detail.
