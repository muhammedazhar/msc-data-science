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
