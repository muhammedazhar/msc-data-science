# V40 site-09 independent reading

Continue on `codex/curated-deforestation-pilot` from the
[V39 packet](2026-12-15-site09-stage3.md). The [second AI reading](../Reviews/ValidationSite09V40/second-review.md)
confirmed a visible change and persistence. It abstained on prior forest
and stable-forest classes. Eight board hashes matched. The fresh reviewer
saw the Sentinel-2 boards first and reported before viewing Landsat.
No labels or inference. The [fixed follow-up](../Reviews/ValidationSite09V40/protocol.json)
retains the local timeline and the full reference search area. Next
check finer dated coverage and all local timeline dates. Keep the
original control, both failed May observations and frozen model.

## Reference search

The [reference queries](../Reviews/ValidationSite09V40/references/references.json)
and [offline replay](../Reviews/ValidationSite09V40/reference_replay/replay.json)
match for all seven requests. All three selected Wayback releases used
13 September 2012 imagery. The Airbus Pléiades and SPOT metadata
endpoints returned HTTP 403, leaving coverage unknown. The Landsat query
returned 12 coarser observations. No new in-window finer image has been
verified. See [Esri's capture-date guidance](https://www.esri.com/arcgis-blog/products/arcgis-living-atlas/imagery/wayback-with-world-imagery-metadata).

Three metadata-only batches freeze one lead in each remaining V36 group
before further searches. They use the five V36 Tier 1 leads and retain
two mixed-tier records separately. Do not promote mixed-tier records
as Tier 1. No new group is visually exposed by metadata.

The first Git snapshot normalised the Wayback configuration line endings.
The follow-up restores the original bytes using a narrow Git attribute.
All staged reference files match the original replay checksums.

## Seven remaining groups

[Comparison](../Reviews/ValidationSite09V40/comparison/comparison.json)
and [offline replay](../Reviews/ValidationSite09V40/comparison_replay/verification.json)
cover one fixed candidate per remaining V36 group. The three Sentinel
batches replayed 182 site-item records and 65 compatible pair options.
All seven contemporary map checks replayed. Four controls needed
alternates. Map coverage and catalogue cloud do not establish class.
Site-26 has 0% reported scene cloud at both ends, with a Tier 2 before
reference. Sites 05 and 12 have the lowest maximum Sentinel scene cloud
among leads with two Tier 1 Landsat records. No site has been promoted.
Next check the 13 site-09 dates (7 May to 5 August inclusive). Reuse
five matching QA archives and allow at most eight additional cloud calls
and 88 band requests on the same grid. The 2 May control remains
supplementary outside this window. Keep the predeclared seven dated
reference pairs for separate bounded checks.

## Source audit before opening the timeline

The [source inventory](../Reviews/ValidationSite09V40/sources/sources.json)
verified all 464 QA assets for the eight additional observations against
original SAFE MD5 entries or the earlier SHA-256 receipts. Five existing
observations bind to V37 and V38. Keep cloud caches local. Source
preparation peaked at 152.61 MiB. Full timeline inspection is pending.

## Full local timeline decision

The [13 observations](../Reviews/ValidationSite09V40/timeline/case.json)
cover the predeclared local window. Eight new cloud calls used 88 band
windows and peaked at 291.91 MiB. The [offline replay](../Reviews/ValidationSite09V40/timeline_replay/verification.json)
matched the six boards and case byte for byte without further source
reads or predictions. The V38 geometry warning recurred during replay.
Preserve the eight local snapshots and [capture receipt](../Reviews/ValidationSite09V40/capture_metadata.json).

The [bound review decision](../Reviews/ValidationSite09V40/decision.json)
records every date. Seven dates passed both full context checks. Only
the control passed on 16 July. Neither context passed on 17 or 22 May,
4 June, 21 July or 26 July. On 4 June the target alone had zero flags,
but its required margin included two cloud-buffer pixels. Do not move
the lower bound. The opening seen on 21 June persists on 31 July and
5 August. Its southern edge extends eastwards.

The frozen validator rejected the case for evaluation. Both earlier
forest and the full stable-forest control remain unresolved. No stable
pair, confirmed loss interval, labels or lock. The observed optical
contrast remains (1 June, 21 June] 2018. Keep 2 May supplementary.
Next check the remaining dated reference leads, verify the training
diagnostic and update the dissertation results. Never score this rejection.

## Dated source checks

The [access check](../Reviews/ValidationSite09V40/access/access.json)
verified all 14 site and scene combinations using 21 distinct requests.
Each USGS record matched the catalogue identity, tier, cloud and time
within one second. Each footprint covered the full crop. All Esri
scene-locked exports confirmed the 43 × 43 size and exact projected
extent. Temporary image links were neither followed nor saved.

The [new V40 protocols](../Reviews/ValidationStage1SearchV35/v40_protocols/)
use the existing V35 renderer's required protocol directory. Historical
protocols are unchanged. Read sites 29, 11 and 05, then 08 and 12,
two images each, plain before outline. Retain the map-selected control
and both reference dates. Record every new exposure, including cloud
failures. Sites 26 and 04 remain metadata only. No Stage 2 decision
can rely on scene cloud or annual forest classification alone.

Sample the first configured Wayback release in each half of 2019–2026
for the same site-09 grid and actual capture window. Keep the original
2018 queries and distinguish partial archive sampling from full coverage.

## Remaining group dispositions

The [exposure register](../Reviews/ValidationSite09V40/exposure.json)
retains all 17 earlier groups and adds five. Each pair has a packet,
resource receipt, byte-identical offline verification and direct AI
inspection, plain then outlined. The previews remain local. No pair
established the three required classes together.

| Site | Landsat dates in 2018 | Reason for holding before Stage 2 |
| --- | --- | --- |
| [29](../Reviews/ValidationSite09V40/candidates/site-29/review.json) | 20 February and 24 March | Small tip beside the prior annotation and a dark edge. Earlier control washed out. |
| [11](../Reviews/ValidationSite09V40/candidates/site-11/review.json) | 26 January and 20 February | Tonal boundaries cross the thin target. No clear new opening. |
| [05](../Reviews/ValidationSite09V40/candidates/site-05/review.json) | 20 February and 9 April | Little earlier texture. Bright feature obscures the later target. |
| [08](../Reviews/ValidationSite09V40/candidates/site-08/review.json) | 26 January and 20 February | Bright patch already covers the earlier target. Later control veiled. |
| [12](../Reviews/ValidationSite09V40/candidates/site-12/review.json) | 20 February and 9 April | Diffuse earlier cover and a later pale patch extending across prior loss. Mixed control. |

Keep all 22 exposed group IDs when planning further work. Two groups
remain unexposed in this search, represented by sites 26 and 04. Each
has a Tier 2 earlier reference. This comparison does not exhaust the
91 validation groups. No test group or model output was inspected.

## Guard and independent assessment materials

All [400 tests](../Reviews/ValidationSite09V40/tests.json) passed at
372.56 MiB peak worker RSS and at least 4.83 GiB sampled available
memory. Four new checks cover the assessment bindings, the rejection,
invalid inputs and full-context visibility. No test used live satellite
requests. The local folder `Datasets/ValidationPilot/v40/independent-review`
contains the [blank assessment](../Reviews/ValidationSite09V40/class-review.md)
and eight hash-checked boards, numbered in the V39 viewing order.
Keep earlier conclusions separate from anyone providing an independent
reading. No reviewer was contacted. The existing rejection stays in force.

## Supplementary site-09 map search

The [first sample](../Reviews/ValidationSite09V40/later_releases/releases.json)
returned six records and ten timeouts. One [bounded retry](../Reviews/ValidationSite09V40/later_retry/releases.json)
recovered eight more. Of 16 later releases, two use September 2012
imagery and twelve use July 2015 imagery. The two sampled 2021 requests
timed out again. Both response sets replayed offline. No verified
capture falls in the May–August 2018 window. The missing releases and
the denied Airbus requests leave coverage unknown. This search cannot
exclude the existence of other dated evidence.

## V40 complete

The [training replay](../Reviews/ValidationSite09V40/results.json)
matched the archived verification except for the new worker resource
readings. All five checkpoints and the report matched. The final
1,664-update checkpoint retained its weights and threshold of 0.5.
Precision, recall, F1 and IoU were each 1.0 on 2,791 reviewed training
pixels only. No held-out scores or timing error can be calculated.

The [final integrity record](../Reviews/ValidationSite09V40/final_integrity.json)
covers 148 files, including the [dissertation results and conclusions](../DissertationResults.md)
and [project report](../ProjectResults.md). All 400 tests passed again.
Across 30 checked worker reports, peak RSS was 372.56 MiB and minimum
sampled available memory was 3.68 GiB. One low-priority CPU worker,
one native thread, no GPU, 512 MiB RSS limit and 1.5 GiB reserve.
The original imagery and large caches remain local.

Continue with genuinely new dated class evidence for the earlier
target and full control, or a separate qualified interpretation. Keep
the rejection and existing exposures in the record. Independent groups
and approved, committed, locked labels must precede prediction.
Leave test groups untouched. No label export, threshold selection,
model training or validation prediction was performed in V40.

## Publication link verification

The [integrity record](../Reviews/ValidationSite09V40/final_integrity.json)
refers to checkpoint `b094b91`. The [publication receipt](../Reviews/ValidationSite09V40/publication.json)
updates only the two report checksums for a citation correction. The
generated annotation audit is local. Both reports now cite the tracked
guide with the same verified findings and split table. Every repository
citation in both reports resolves to a tracked file. The archived
observations and numerical results are unchanged.
