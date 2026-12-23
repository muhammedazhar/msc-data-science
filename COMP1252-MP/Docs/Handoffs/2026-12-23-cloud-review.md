# Ukrainian cloud annotation pilot

Use the [guide](../Guides/CloudReview.md) and the
[previous comparison](2026-12-23-ukraine-clouds.md). Preserve the original
forest decisions and the frozen V1, V2 and s2cloudless benchmarks.

## Packet complete

The initial local `cloud-review-v1/` preflight stopped on a sensor
defect. Retain that attempt separately. Under
`Datasets/CloudSEN12/segmentation-v2/ua-annotations-v1/` the final selection
screened all four dates at each candidate location before accepting it.
Three candidates were skipped. The eight batches contain 64 observations,
192 previews and 192 private predictions. Peak inference RSS was 449.67
MiB. Both preparation and prediction verified on replay. Two guarded
selection and model identity tests passed.

The annotation interface and scoring workflow are in progress.
No human labels or local accuracy claims exist.
