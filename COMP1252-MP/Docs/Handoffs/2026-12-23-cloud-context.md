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

The full validation run and independent mask audit are pending at this
checkpoint. Keep V1, s2cloudless and the held-out test split unchanged.
