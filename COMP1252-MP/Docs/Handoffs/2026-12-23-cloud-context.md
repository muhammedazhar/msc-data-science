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

Training is running at this checkpoint. The protocol records the intended
training and evaluation. No new validation scores have been computed.
