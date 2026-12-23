# Ukrainian cloud comparison complete

Continue on `codex/curated-deforestation-pilot` in `COMP1252-MP` with
the activated environment. Read the [V2 handoff](2026-12-23-cloud-context.md),
[forest review](2026-12-22-independent-review.md) and
[offline guide](../Guides/UkraineClouds.md).

The [new comparison](../Reviews/UkraineCloudsV1/README.md) covers the 13
site-09 timeline dates and 136 observations from all 13 reviewed training
groups. Both 1 and 21 June 2018 are free of predicted cloud and shadow.
On 4 June the target has no flags, yet V2 labels all 144 control pixels
as shadow. Preserve the original exclusions, observed optical interval,
unknown land-cover classes and rejection for forest evaluation. This
later inspection used model outputs and cannot serve as a blind review.
There was no retraining, tuning, forest scoring, new imagery acquisition
or change to the production QA screen.

Keep `Datasets/CloudSEN12/segmentation-v2/ukraine-v1/` locally. The
19 input batches and geometry replay passed. The known Shapely distance
warning recurred while rebuilding V37 geometry. All frozen mask hashes,
pixel counts and regional QA checks matched. See the earlier
[distance check](2026-12-15-site09-control.md). Every raw s2cloudless
probability matched its original observation.

The first combined CNN worker reached the memory guard and published no
predictions. Retain the first standalone baseline under `s2cloudless/`
separately. Use `models/{s2cloudless,v1,v2}/` for the completed run.
Sequential workers peaked at 214.42, 505.58 and 448.00 MiB respectively.
The earlier combined attempt is excluded from the results. Do not relax
the 512 MiB guard or run the CNNs concurrently.

Preparation and comparison hash verification replayed successfully.
The [independent audit](../Reviews/UkraineCloudsV1/audit.json) checked
201 region rows. No cloud or shadow flags touched any of the 2,791
reviewed training pixels in the 13 pairs. All
[444 tests](../Reviews/UkraineCloudsV1/tests.json) passed without skips.
Keep the inputs, models, comparison, figure, audit and checks locally.
For future accuracy estimates, obtain independent cloud and shadow
annotations on a separate sample. The current comparison measures
agreement and area only. Keep forest test imagery closed.
