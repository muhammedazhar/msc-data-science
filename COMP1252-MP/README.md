# COMP1252 - Master's Project

For continuation with Codex, Gemini Antigravity or another coding agent, start
with [CONTINUE.md](./CONTINUE.md) on `codex/curated-deforestation-pilot`.

Use [direct Sentinel-1 processing](Docs/Guides/LandAcquisition.md#process-sentinel-1-locally)
to discover passes through Copernicus, read the required AWS pixels and
calibrate and geocode them locally. Microsoft and CEDA provide fallback pairs.
The acquisition command accepts `--direct-radar` and optionally `--morning`.
The [matched benchmark](Research/LandMonitoring/grd/README.md) gained five
day-end reviews. Morning coverage held at eight of twelve.

The [08:00 East Anglia replay](Research/LandMonitoring/delivery/README.md)
compares five free Sentinel-1 sources. With two radar archives, potential
review coverage increased from 2 to 8 of 12 checks. Field outcomes remain
unknown. [Replay the timing experiment](Docs/Guides/LandAcquisition.md#morning-radar-replay).

The [East Anglia data pipeline](Docs/Guides/LandAcquisition.md) acquires
free imagery and local context, records provenance and replays the
original decision deadlines offline. Run `python -B Solutions/acquire_land.py --help`
from `COMP1252-MP` for options. New downloads require `--download`.
Read the [comparison and verification](Research/LandMonitoring/acquisition/README.md)
for the difference between archived and timely evidence.

The [field quality tool](Docs/Guides/FieldQuality.md) checks local Sentinel-2 scene
classifications for usable area, observation age, repeat passes and shadow.
From `COMP1252-MP` try `python -B Solutions/field_round.py --demo --output Datasets/LandMonitoring/my-demo`
with a new output path and open `index.html` there. The [East Anglia benchmark](Research/LandMonitoring/quality/README.md)
compares the tool with the paper decisions and a separate reading of public SCL masks.

The [land monitoring research](Research/LandMonitoring/README.md) compares
four possible pilot regions and the needs of farmers, landowners and
lawmakers. Read the [East Anglia rehearsal results](Research/LandMonitoring/rehearsal/README.md),
see the [product recommendation](Research/LandMonitoring/decision.md) or
try the [fictional decision exercise](Research/LandMonitoring/field-round.html)
in a local browser. The proposed service remains at the discovery stage.

The [project results report](./Docs/ProjectResults.md) summarises training fit,
held-out screening and the site-09 and Area B observations. See the
[dissertation results and conclusions](Docs/DissertationResults.md)
for the scope of the findings and the limits on validation.

Read thee [Contribution Guidelines](./Docs/Guides/Contributions.md) to know how to contribute to the project. To run this project onto your local machine, go to the [Environment Setup](./Docs/Guides/EnvironmentSetup.md) page to setup the environment for the project.

The [single-sample validation guide](./Docs/Guides/SingleSampleValidation.md)
documents the corrected, resource-limited image-pair example and its inspection.
The [annotation audit guide](./Docs/Guides/AnnotationAudit.md) describes verified
source provenance, duplicate handling, geographic splits and candidate manifests.
The [pixel-quality guide](./Docs/Guides/PixelQuality.md) documents bounded cloud,
shadow-risk and invalid-pixel checks, resumable batches and review requirements.
The [CloudSEN12+ guide](Docs/Guides/CloudSEN12.md) covers the public API
downloader and offline s2cloudless benchmark on expert-labelled Sentinel-2 patches.
The [results](Docs/Reviews/CloudSEN12V1/README.md) cover 535 validation patches
and show where the existing detector missed cloud or raised false alarms.
The [four-class segmentation guide](Docs/Guides/CloudSegmentation.md) covers
the dense training split, location checks, training and comparison with the
existing cloud detector. See the [segmentation results](Docs/Reviews/CloudSegmentationV1/README.md).
The [V2 guide](Docs/Guides/CloudSegmentationV2.md) explains how wider
training views and class weights target thin cloud and shadow. See the
[three-model benchmark](Docs/Reviews/CloudSegmentationV2/README.md) and
[fine-tuning record](Docs/Reviews/CloudSegmentationV2/training.json).
The [Ukrainian cloud comparison](Docs/Reviews/UkraineCloudsV1/README.md)
shows how the three detectors screen site-09 and 13 other forest locations.
See the [offline guide](Docs/Guides/UkraineClouds.md) for commands and grid alignment.
Open [Cloud Review](http://127.0.0.1:8765/) locally or double-click
[the Mac launcher](Solutions/CloudReview.command). The
[annotation guide](Docs/Guides/CloudReview.md) covers the 64 images at
16 locations, saving labels and benchmarking V1, V2 and s2cloudless.
The [AI reference comparison](Docs/Handoffs/2026-12-28-ai-cloud-reference.md)
measures agreement with separate AI annotations on the same images.
Human review remains independent and pending.
The [agreement dashboard](Docs/Guides/CloudReview.md#compare-human-and-ai-annotations)
offers a synthetic demo now. Once the reviewer locks all 64 human labels,
the [Mac launcher](Solutions/CloudAgreement.command) opens a separate
offline report with linked masks and disagreement maps.
Cloud Review and new reports share the Turf palette and
[local fonts](Solutions/cloud_fonts/README.md). Prata headings and table
figures sit alongside DM Sans controls and DM Mono technical labels.

The [reviewed pilot guide](./Docs/Guides/CuratedPilot.md) describes the 13 accepted
training pairs, stable-forest control regions, observed date intervals and
partial labels that require an ignore-aware loader and loss.
The [pilot training guide](./Docs/Guides/PilotBaseline.md) covers the implemented
loader, masked objectives and bounded CPU smoke run, including the short run's
all-positive predictions.
The [overfit diagnostic](./Docs/Guides/OverfitDiagnostic.md) confirms that the
same training path can fit one reviewed crop, with controlled weight/optimizer
comparisons and independent reconstruction of the saved results.
The [reviewed-pixel training guide](./Docs/Guides/ReviewedPixelPilot.md) documents
the corrected dataset-wide loss weighting and completed bounded fit of all 13
reviewed training examples. The [validation review guide](./Docs/Guides/ValidationPilot.md)
records the first bounded held-out review: all five candidates were rejected,
with independent evidence checks and a geometry-support audit. No validation
accuracy has been measured; usable reviewed validation labels remain needed.
The [broader validation support audit](./Docs/Guides/ValidationSupportPool.md)
accounts for all 540 screened validation pairs and explains why the current
rules yield no fresh review shortlist. Its independent check and all exclusion
records are saved without opening new imagery or measuring model accuracy.
The [local context quality audit](./Docs/Guides/ValidationContext.md) checks the
one fixed fresh candidate's actual model inputs. Its target contexts pass, but
the automatic forest-control proxy finds no complete qualifying square; visual
control/temporal evidence and approved validation labels are still needed.
The separate [manual timeline review](./Docs/Guides/ValidationManual.md) is now
complete: all 12 dates and three fixed controls were inspected, but the target
transition and forest-control classes remain uncertain. The rejected case
supplies no validation labels or first-visible interval; all 299 tests pass.
The [unscreened-pair inventory](./Docs/Guides/ValidationUnscreened.md) accounts
for the remaining 606 pairs/630 anchors. All retain original coverage or
provenance blocks; zero passes all metadata gates. All 305 tests pass.
The [coverage feasibility check](./Docs/Guides/ValidationCoverage.md) found that
neither event intersected the original 50 local scenes. Catalogue/acquisition
work then located and registered two covering 36UXB scenes. The subsequent
[source review and repair](./Docs/Guides/ValidationSourceReview.md) corrected
missing cloud-QA inputs, source-integrity checks and unsafe partial publication.
Both scenes now meet actual QA prerequisites, but the two explicitly derived
pairs are excluded by cloud flags in their 26 July pre-image. Original pairs
and frozen sources remain intact. No labels or accuracy were produced;
all 341 tests pass.

## Structure of the repository

```bash
.
├── Datasets
│   ├── GoogleEarthEngine
│   ├── NASA-Earthdata
│   │   ├── PLOT1
│   │   └── PLOT2
│   ├── README.md
│   ├── USGS-EarthExplorer
│   └── bbox.geojson
├── Docs
│   ├── Diagrams
│   │   └── xarray-boxes-2.png
│   ├── Guides
│   │   ├── Contributions.md
│   │   ├── EnvironmentSetup.md
│   │   └── GPG-KeyDiagnosing.md
│   ├── References
│   │   └── Links.md
│   ├── Templates
│   │   └── .env
│   └── requirements.txt
├── Keys
│   └── service_account.json
├── LICENSE.md
├── README.md
├── Solutions
│   ├── .env
│   ├── download.py
│   ├── env_check.py
│   └── kernel_check.py
└── Testing
    ├── Notebook.ipynb
    ├── Tasks.md
    ├── Testing.ipynb
    ├── gee.py
    └── usgs-m2m.py

15 directories, 21 files
```

## `earthaccess` package docs

>[earthaccess](https://earthaccess.readthedocs.io/en/latest/)

### Understanding the `count` Parameter

In the `earthaccess.search_data()` function, the count parameter specifies the maximum number of results to return from the search query. Here’s a quick rundown of how it works:

`count` Parameter: This determines the number of files or data products that are retrieved by the search. Setting `count=10` means you requested up to 10 files matching your search criteria.

### Implications of Different `count` Values

**Low Values**: Retrieve fewer files. Useful if you only need a small sample or if you want to limit the amount of data processed.

**High Values**: Retrieve more files. Useful for getting a comprehensive dataset but might lead to larger downloads and more data to process.

## Resuming after migration

From `COMP1252-MP` in the activated project environment, use
`python Solutions/verify_site09_migration.py --output Datasets/ValidationPilot/new-migration-check`
with an unused output directory. This streams the V37 archive checksums
and validates local product paths against the original receipts.
See the [V38 handoff](Docs/Handoffs/2026-12-15-site09-control.md) for coverage.

The V38 search uses `Solutions/search_site09_control.py` and the existing
downloader's preflight command. From the module root replay the saved
catalogue and native reports offline with
`python Solutions/verify_site09_control_search.py --output Datasets/ValidationPilot/new-control-replay`.

`Solutions/run_site09_controls.py` uses the prepared May sources and
verified V37 June archives. The modes are `prepare`, `screen`, `features`
and `verify`. Keep completed outputs. For a separate offline replay from
the module root after feature extraction use
`python Solutions/run_site09_controls.py --mode verify --output Datasets/ValidationPilot/new-baseline-replay`.

For macOS cloud screening see the [OpenMP setup](Docs/Guides/EnvironmentSetup.md#macos-cloud-qa-runtime).

## Site-09 Stage 3

The [V39 handoff](Docs/Handoffs/2026-12-15-site09-stage3.md) records
the model-blind review. To verify the archived boards from `COMP1252-MP`
with a fresh output directory, run

```bash
python Solutions/prepare_site09_visual_review.py --mode verify \
  --packet Docs/Reviews/ValidationSite09ReviewV39/packet \
  --output Datasets/ValidationPilot/new-site09-visual-replay
```

From `COMP1252-MP`, replay the V40 reference metadata with
`python Solutions/site09_references.py --mode verify --source Docs/Reviews/ValidationSite09V40/references --output Datasets/ValidationPilot/new-reference-replay`.

To recheck the seven remaining group leads and map controls offline from
`COMP1252-MP`, run `python Solutions/compare_remaining_groups.py --mode verify --source Docs/Reviews/ValidationSite09V40/comparison --output Datasets/ValidationPilot/new-comparison-replay`.

For the V40 timeline the `sources`, `capture` and `packet` phases bind
the 13 local dates to the original grid. Keep raw caches local. From
`COMP1252-MP` with the V40 snapshots present, replay with
`python Solutions/site09_timeline.py --mode verify --source Docs/Reviews/ValidationSite09V40/timeline --output Datasets/ValidationPilot/new-timeline-verification`.

For the V40 [dated source checks](Docs/Handoffs/2026-12-22-independent-review.md),
`Solutions/check_dated_references.py` checks Landsat access in `landsat`
mode and samples later releases in `wayback` mode. The V35 renderer
accepts the new fixed site protocols in
`Docs/Reviews/ValidationStage1SearchV35/v40_protocols/`. Keep the local
source previews and verify without re-downloading them.

From `COMP1252-MP` replay the supplementary site-09 map metadata offline
with `python Solutions/check_dated_references.py --mode verify --source Docs/Reviews/ValidationSite09V40/later_retry --output Datasets/ValidationPilot/new-release-replay`.
The one-off transport retry is complete. Retain both archives.
