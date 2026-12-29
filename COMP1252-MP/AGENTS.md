# Project continuation

- Continue work on the user's branch `codex/curated-deforestation-pilot`.
- After each completed, verified logical change, commit the change on this
  branch and update the handoff with current state, validation and remaining
  work. Keep incomplete work explicitly identified in any interruption checkpoint.
- Push completed checkpoints to GitHub on this same branch, as requested by
  the user. Keep the local and remote branch names identical.
- Read `CONTINUE.md` and `Docs/Handoffs/2026-11-19-earlier-pair-qa.md` before
  continuing, then the linked prior handoffs for provenance and frozen QA constraints.
- Preserve the user's Mac capacity limits documented in that handoff. Use one
  low-priority worker for pixel/model processing and bounded smoke checks.
- For V38 onwards read the latest handoff in CONTINUE.md first. Use the
  current checkout and activated project Python. Resolve historical V37
  product paths with `verify_site09_migration.local_product` in new work.
  Leave archived paths and hash-pinned workers unchanged.
- Use the V38 offline control search replay to check the fixed May inventory.
- Retain local V38 publication reports and the portable prepare archive. Use a fresh directory for verification.
- On macOS check the OpenMP dependency in the environment guide before live cloud QA.
- For V39 use the model-blind packet and viewing order in the visual protocol. Keep class approval and evaluation separate.
- Keep V40 review and reference receipts fixed. Replay metadata in a new directory and retain denied requests as unknown coverage.
- Preserve V40 waves 04–06 and their map snapshots. Distinguish mixed-tier reference leads from pairs with two Tier 1 sources.
- V40 uses the complete 45-day window on either side of 21 June. Retain Datasets/ValidationPilot/v40/observations and use a fresh directory for offline replay.
- V40 restricts new Landsat previews to sites 29, 11, 05, 08 and 12 under the V35 renderer. Keep 26 and 04 metadata only. Retain the exposure history.
- Replay both V40 release archives offline. The supplementary search and single transport retry are complete. Keep both 2021 timeouts as unknown coverage.
- Keep CloudSEN12+ separate from forest evaluation. Use the pinned Level-1C
  validation selection in `Docs/Guides/CloudSEN12.md`. Retain local data under
  `Datasets/CloudSEN12/` and run sequential guarded batches. Never tune on these labels.
- Run `Solutions/benchmark_cloudsen12.py` offline with the existing detector
  and its 0.4 threshold. Report this as cloud classification only. Keep
  unknown pixels, shadows and buffers distinct and never overwrite a run.
- For four-class CloudSEN12+ training read `Docs/Guides/CloudSegmentation.md`.
  Keep `Datasets/CloudSEN12/segmentation-v1` local. Preserve the separated
  roster, the V1 comparison and all test pixels. Never stage imagery, crop
  caches, weights or predicted rasters. Use the same guarded CPU limits.
- Use `Solutions/train_cloudsen12.py` with eight crops per batch and keep
  the partial 16-crop attempt separate. Compare only the final checkpoint
  with `Solutions/benchmark_cloudseg.py`. Keep shadow distinct from cloud.
  `Solutions/plot_cloudseg.py` uses the fixed comparison examples.
- For thin cloud and shadow work use `Docs/Guides/CloudSegmentationV2.md`.
  Preserve V1 and both training caches. Use `Datasets/CloudSEN12/segmentation-v2/`
  for all new local results. Keep the evaluation roster, combination of
  scales and native-only diagnostic fixed. Never tune on validation scores.
- V2 fine-tunes the published V1 checkpoint with `Solutions/train_cloudseg_v2.py`.
  Run `Solutions/benchmark_cloudseg_v2.py` only on the last V2 checkpoint.
  Retain the control counts alongside the combined predictions.
- V2 results are in `Docs/Reviews/CloudSegmentationV2/`. For the five fixed
  comparisons run `Solutions/plot_cloudseg_v2.py` with a fresh output path.
  Report shadow precision alongside recall. Keep test imagery untouched.
- For the Ukrainian cloud comparison follow `Docs/Guides/UkraineClouds.md`.
  Run `prepare_ukraine_clouds.py`, `compare_ukraine_clouds.py`,
  `audit_ukraine_clouds.py` and `plot_ukraine_clouds.py` in `Solutions/`
  sequentially from the project root. Keep the reviewed roster and masks
  fixed. Retain local inputs and predictions under
  `Datasets/CloudSEN12/segmentation-v2/ukraine-v1/`.
  Treat agreement as descriptive only. Preserve V40 and the forest test split.
- For the 64-observation cloud annotation pilot follow `Docs/Guides/CloudReview.md`.
  Use `Solutions/prepare_cloud_review.py` then `Solutions/predict_cloud_review.py`.
  Keep `segmentation-v2/ua-annotations-v1/` local. Do not expose predictions
  during annotation or use these labels for tuning. Retain the separate
  sensor-quality preflight and avoid all forest evaluation footprints.
- Start the local workspace from `COMP1252-MP` with
  `python -B Solutions/cloud_review_app.py --open`. Keep
  `annotations.sqlite3`, masks, exports and private predictions local.
  Never add test strokes to the real set, mark images reviewed for the
  user or trigger the irreversible lock without their explicit request.
  Only score locked human labels with `Solutions/score_cloud_review.py`.
  Use disposable fixtures for software checks. Keep uncertain pixels
  separate from unlabelled ones and report the scored denominator.
- The [AI comparison](Docs/Handoffs/2026-12-28-ai-cloud-reference.md) uses
  the separate local `segmentation-v2/ua-ai-reference-v1/` directory.
  Preserve its frozen labels and the original `ua-01-ai-drafts-v1/` packet.
  Keep AI masks, individual decisions and scores out of the human app.
  Use the separate local AI scorer for replays. Never tune on either set.
- For [human and AI agreement](Docs/Guides/CloudReview.md#compare-human-and-ai-annotations)
  use `Solutions/compare_cloud_labels.py --demo` during review. The real
  comparison requires the completed human lock. Preserve its read-only
  checks and the frozen AI receipt. Keep `segmentation-v2/ua-agreement-v1/`
  and all exported reports local. Test only with disposable fixtures.
- Keep [Cloud Review fonts](Solutions/cloud_fonts/README.md) and their
  licence in `Solutions/cloud_fonts/`. Serve the listed assets locally
  and embed them in new standalone reports. Check table alignment offline.
- Keep [land monitoring product research](Research/LandMonitoring/README.md)
  separate from the frozen study. Use public summaries or fictional cases
  for checks. The catalogue and assessment scripts default to offline.
  The [twelve-loop decision](Research/LandMonitoring/decision.md) is a proposal.
  The [paper rehearsal](Research/LandMonitoring/rehearsal/README.md) records
  fictional AI choices. Recount them with its offline check.py script.
  Keep them separate from any future human responses and field outcomes.
  Keep private farm records, interviews and raw service responses out of Git.
- For the [field quality tool](Docs/Guides/FieldQuality.md) run
  `Solutions/field_round.py` from this folder with the project environment.
  Use a fresh output under `Datasets/LandMonitoring/` and the existing CPU
  guard. Keep local polygons, tiles, worksheets and generated reports out of
  Git. Separate fictional decisions, public probe checks and field truth.
  Follow the [East Anglia benchmark](Research/LandMonitoring/quality/README.md)
  for offline replays. Its `prepare.py --download` retrieves missing public
  tiles. Retain the source digests and keep the manual readings fixed.
- For [East Anglia acquisition](Docs/Guides/LandAcquisition.md) run
  `Solutions/acquire_land.py` from this folder under its existing guard.
  Use the fixed public masks and a new output for replay. Only `--download`
  may contact providers. Keep locations, receipts, caches and reports local
  under `Datasets/LandMonitoring/`. Preserve the benchmark roster, timings
  and optical rules. Keep annual or undated evidence separate from decisions.
  Verify complete replays with [the offline check](Research/LandMonitoring/acquisition/README.md#verification).
- For the [morning radar replay](Docs/Guides/LandAcquisition.md#morning-radar-replay)
  run `Research/LandMonitoring/delivery/collect.py` then `compare.py` sequentially
  from this folder. Keep the original roster, sensing windows and archive
  receipts fixed. Use new outputs and a fresh cache for new measurements.
  Keep publication, file version, actual retrieval and field outcome separate.
  Never mix processing chains in a pair or count a catalogue match as a review.
- For [direct radar processing](Docs/Guides/LandAcquisition.md#process-sentinel-1-locally)
  use `Solutions/acquire_land.py --direct-radar` with the existing guard.
  Use `--morning` for next-day review only. Preserve the sensing cut-off,
  36 centres per block, whole-observation noise exclusions and five-minute
  processing assumption. Keep sigma nought and gamma nought separate.
  Keep `Datasets/LandMonitoring/grd-v1/` and all new caches and reports local.
  Run the [matched comparison](Research/LandMonitoring/grd/README.md#replay-and-verification)
  offline with both verified operational runs and the original snapshots.
