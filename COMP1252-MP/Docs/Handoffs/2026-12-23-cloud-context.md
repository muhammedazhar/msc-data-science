# Thin cloud and shadow experiment

Continue on `codex/curated-deforestation-pilot` in `COMP1252-MP` with the
activated project environment. Read the [V1 handoff](2026-12-23-cloud-segmentation.md)
and the [V2 protocol](../Guides/CloudSegmentationV2.md). Preserve all V1
files, test imagery separation, forest decisions and frozen quality policy.
Use the same CPU and memory guards.

## Context preparation complete

The new local root is `Datasets/CloudSEN12/segmentation-v2/`. Keep `context/`
there. All 17 batches verified the original input hashes. Every one of the
9,014 training images contributed a wider view. The 20,194 additional views
include 10,086 at stride two and 10,108 at stride four. Verification replayed
the crop hashes. Peak worker RSS was 281.33 MiB. The first six guarded checks
included sampling alignment, vote masking and paired group checks. See
[the preparation record](../Reviews/CloudSegmentationV2/views.json).

## Fine-tuning complete

Context checkpoint `e3adb26` fixed the protocol. The [new training record](../Reviews/CloudSegmentationV2/training.json)
covers all four epochs of 40,325 views and 20,164 updates. All 26 checkpoints
under `model/` replayed. The final model is `model/025/weights.pt`. Worker
RSS reached 500.75 MiB. The native-only and combined inference decisions are
fixed before scoring. All 13 relevant guarded tests passed. A synthetic
256 × 256 decision grid gave identical class probabilities with and without
tiling at all three scales for the final checkpoint.

## Validation complete

Training checkpoint `bbb7448` preceded evaluation. The
[three-model report](../Reviews/CloudSegmentationV2/README.md) covers
535 validation patches at 107 locations. V2 thin-cloud F1 reached 60.33%
and shadow F1 63.49%. Shadow recall rose to 64.88% while precision fell
to 62.16%. Cloud F1 reached 86.78% against 83.73% for V1 and 81.22%
for s2cloudless. No thresholds were selected from this comparison.

Keep the `validation/`, `examples/` and `checks/` directories locally.
All 11 evaluation batches completed and replayed. Peak inference RSS
was 453.11 MiB. An independent read of the source pixels, labels and both
versions of the prediction masks matched all confusion counts and grid
exclusions. All 438 project tests passed with no skips. Use a fresh output
path for new work. V1, s2cloudless and the test split are unchanged.

The next question for a separate development study is whether the gain in
shadow recall warrants excluding more genuinely clear pixels in forest
scenes. Preserve the production screen and site-09 decision.
