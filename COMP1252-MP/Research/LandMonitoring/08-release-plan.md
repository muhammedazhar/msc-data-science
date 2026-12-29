# From the MSc project to a field trial

**Release decision on 29 December 2026.** The evidence supports a research demonstration and supervised discovery. It does not yet support charging for reliable change alerts, making compliance decisions or reporting confirmed forest loss. Keep the original study reproducible. Give a new product experiment its own permissions, inputs, identifiers, splits, models and version history.

## What to keep, what to change

| Current asset | Verified strength | Decision before release |
| --- | --- | --- |
| [Annotation and split audit](../../Docs/ProjectResults.md) | 5,696 source rows consolidated into 3,911 events and 601 geographic groups. Conflicting dates were retained. | Reuse the idea of stable episode identities and non-overlapping groups. No transfer of labels to new customers. |
| [Forest pilot](../../Docs/ProjectResults.md#held-out-validation-evidence) | The frozen model fitted 2,791 reviewed **training** pixels across 13 training regions. [V40](../../Docs/Handoffs/2026-12-22-independent-review.md) did not qualify independent forest labels. | Keep checkpoint 1664 and threshold 0.5 frozen. Do not expose it as a production detector. Commission new independent, task-specific references and controls. |
| [Site-09](../../Docs/Reviews/UkraineCloudsV1/README.md) | A visible change after 1 June and by 21 June 2018 persists. The 4 June target looked clear while the comparison area was risky. | Use the documented reasoning as a product acceptance example. The permitted output is a bounded visible change with earlier land class and cause unresolved. Never turn this exposed case into a new validation result. |
| [CloudSEN12+ V2](../../Docs/Reviews/CloudSegmentationV2/README.md) | Across 535 patches at 107 locations, binary cloud F1 was 86.78% against V1 83.73% and s2cloudless 81.22%. V2 shadow recall rose to 64.88% from 45.64% while precision fell to 62.16% from 68.45%. Clear pixels incorrectly removed by all non-clear classes rose from 7.51% to 10.02%. | Run V2 as a challenger. Measure useful observations lost, time to next look and downstream false visits, alongside cloud metrics. Do not select a land model by cloud F1. |
| [Human workspace](../../Docs/Guides/CloudReview.md) and [independent comparisons](../../Docs/Handoffs/2026-12-28-cloud-agreement.md) | Blind review, uncertainty, linked views, exports and locking are useful design patterns. The 64-observation pilot has a separate [AI comparison](../../Docs/Handoffs/2026-12-28-ai-cloud-reference.md). | Keep human labels, AI labels and predictions separate. This research used public reports only. It neither inspected current annotations nor inferred a new human score. Build a separate adjudication queue. |
| [Bounding-box downloader](../../Datasets/README.md), checksums and [guarded runs](../../Docs/Handoffs/2026-11-19-earlier-pair-qa.md) | Provenance, explicit failures and resource limits | Keep archive readers immutable. Add a separate, bounded, modern input adapter with per-parcel windows, budgets, retry control and reproducible evidence. |
| [Turf and local fonts](../../Solutions/cloud_fonts/README.md) | Consistent English offline interface | Keep the visual language and test bright outdoors, keyboard, mobile, high contrast and plain print. The bundled Latin fonts need a separately licensed, tested Devanagari companion before Marathi delivery. |

## Build the smallest reliable chain

1. **Authorise the question.** An organisation registers a purpose, roles, allowed geometry, review date and expiry. A parcel is a versioned observation boundary, never proof of title. Validate coordinate order, CRS, area, overlaps and disputed edges. Give the operator a preview. Keep identity separate from the pseudonymous observation key.
2. **Plan observations.** Use [STAC](https://stacspec.org/en/) to discover intersecting scenes. Preserve UTC sensing time, publication time, spacecraft, tile, orbit, level, baseline, original product ID and provider revision. Deduplicate the same sensing event across tiles. Use coarse public search areas where possible and crop locally so provider queries do not unnecessarily disclose individual boundaries. Record empty, failed, delayed and denied queries separately.
3. **Read small areas.** Compare cloud-optimised window reads with provider processing on test fixtures. Cache only permitted outputs. Separate unmodified measurement, calibration, quality flags and display stretch. Retain native support and georeferencing. Verify offsets, masks and nodata before computing any index. Never present interpolated 20 m values as extra 10 m evidence.
4. **Check whether comparison is possible.** Intersect valid interiors across all required dates, target and control. Track fractions, pixel counts, usable area and repeated failure reasons. Look for co-registration shifts, snow, flood, shadow, mixed harvest, seasonal stage and geometry changes. Show a gap if comparison fails. No silent zero filling or carrying forward an old clear view.
5. **Describe a candidate.** Start with the [seasonal and patch baselines](03-sensors-and-science.md) and a work diary. Require a second usable observation or permitted independent evidence before escalation. Preserve contrary observations, plausible alternatives and an interval for first visibility. Never infer a root cause from NDVI alone.
6. **Choose a useful next question.** Merge repeat detections. Suppress expired or duplicate notices. Only the authorised adviser can approve a proposed inspection. Track original planned stop, time spent and final outcome. Record unresolved, declined and wrong-boundary reports without training on them.
7. **Publish narrowly.** Deliver a private, expiring brief with correction history and an offline print option. Maintain a separate public process with a defined sampling frame, disclosure review and no access to private case histories. Give every analytic export an as-of date, methodology version and denominator.

### Minimum evidence record for a new implementation

| Record | Required fields | Invariant |
| --- | --- | --- |
| Authority | organisation, purpose, operator role, boundary version, permitted viewers, expiry | Revocation blocks future use and export. Ownership alone grants no access to private replies. |
| Observation | input ID, sensed and received times, footprint, units, baseline, cloud and shadow versions, original digest | An updated product creates a new revision. A repeated ingest is harmless. |
| Comparison | two or more observation IDs, common support, exclusions by cause, comparison method, interval, footprint uncertainty | An empty intersection returns unknown. No duplicate dates count as persistence. |
| Case | episode ID, version, alternative causes, evidence links, proposed action, expiry, decision maker | A decision can be traced back to the evidence available at the time. |
| Reply and outcome | consent scope, role, reported cause, independent verification status, timestamps, actual burden, superseded version | A report is distinct from a verified label. A correction invalidates dependent briefs. |
| Survey release | independent frame and sampling version, inclusion weights, missingness, interval, review sign-off, replacement notice | No parcel IDs or operator replies cross into public statistics. |

Use a run key combining input revision, parcel version, observation date, algorithm build and configuration. Retry temporary failures with a bounded schedule and idempotent writes. Cancel invalid jobs. Publish only complete, versioned outputs. Quarantine inconsistent inputs. Track service interruptions by region so a provider outage cannot appear as an improvement in field condition.

### Technology choices by stage

**One developer, one partner.** Use a separate Python command, a private file store, SQLite for a single-user pilot, a static report and CSV import/export. Create deterministic fictional fixtures first. Keep the original user database out of this environment. Do not expose the present local review server on the internet. Test print, a delayed reply, no connectivity, revocation and two people editing the same case.

**Only after a second organisation.** Consider PostgreSQL with [PostGIS](https://postgis.net/documentation/), separate object storage, an organisation-scoped API, durable jobs, short-lived access, minimal structured logs and a review queue. Require established identity management, least privilege, tested cross-organisation isolation, backups and restoration, deletion verification and incident ownership. Decide regional hosting and retention after the legal review. Add a managed mobile client only if paper and browser delivery fail.

**Scale by observation area and decision value.** Group nearby requests only when permissions allow. Measure bytes read, cache hits, CPU-seconds, failed reads, delivery delay and human minutes per resolved case. Cap each pilot's spend. If load exceeds budget, reduce geographic scope or refresh frequency visibly. Avoid allocating all capacity to easy or wealthy holdings. The current Mac limit remains one low-priority CPU worker, one native thread, 512 MiB RSS, at least 1.5 GiB available and the existing guarded timeouts. No training or large raster processing is part of this research.

## A release blocker to resolve first

The [preparation code](../../Solutions/prepare_cloudsen12.py) rejects newer processing baselines for the reference study. The [cloud benchmark](../../Docs/Guides/CloudSEN12.md) requires ten Level-1C bands. [Level-2A omits B10](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S2L2A.html). A modern surface-reflectance stack and the current model are not interchangeable.

Build a new reader in isolation. Compare unsigned digital counts, valid zero, nodata, saturated values, documented per-band offsets, solar geometry and provider harmonisation against hand-calculated fixtures. Test both a provider that already applies offsets and one that does not. Fail closed on unknown combinations. For land features use Level-2A with its own quality screen. For V2 require a matched, verified Level-1C acquisition plus explicit alignment of masks to the land grid. Never invent B10, apply offsets twice or infer a new threshold from existing validation labels. If no compatible acquisition exists, record V2 unavailable.

## Rollout with exit criteria

The weeks are planning estimates conditional on access, tooling and the crop calendar. An unmet gate stops the next stage. A calendar date is never a release criterion.

| When | Deliverable and owner | Proof before progressing |
| --- | --- | --- |
| Days 1–2 | Product lead prepares one neutral decision sheet, verifies reference terms and local coverage, identifies possible advisers in both finalist regions | A recurring discretionary choice, an audience, and a viable route to independent references. No data sharing yet. |
| Days 3–5 | Engineer and adviser build a paper replay of the existing route and alternative, with the acceptance cases below | A partner can explain gaps, change a proposed stop and reverse a mistake. If nobody can, revise or stop. |
| Weeks 2–3 | Engineer builds a private, synthetic boundary-to-brief path. Data steward agrees a purpose, roles, retention and revocation. | Deterministic replay, isolation, deletion, print and correction checks. No pilot data until approval and rights. |
| Weeks 4–6 | Earth observation lead tests modern inputs in a separate authorised pilot and compares cloud and simple change rules | Correct radiometry, traceable assets, adequate common support and no unbounded processing. |
| Weeks 7–14 | Adviser records ordinary rounds. Independent assessor samples flagged, unflagged and unobserved cases. | [Silent feasibility measures](07-trial-and-economics.md), adverse outcomes, coverage, review cost and reason for every exclusion. |
| Next suitable season | Independent evaluator and budget holder commission a comparative trial and price a renewal | Predefined value and harm gates met with credible uncertainty, second location and later season. Otherwise limit or withdraw claims. |
| Separate commissioning decision | Survey statistician and disclosure lead test a policy brief | Representative evidence, safe publication, methodology and correction path approved. Private trials confer no public authority. |

### Acceptance cases for the first implementation

| Given | Required output |
| --- | --- |
| Two files, same orbit and sensing instant | One look, never two confirmations |
| 60% of the field clear on each of two dates, only 20% in common | Show 20% common support. Withhold a whole-field claim. |
| Target visible, comparison area shadowed | Explain the missing comparison. This is the site-09 lesson. |
| A 20 m wide strip loses its whole interior to edge exclusions | Unsupported shape. Offer the non-satellite route. |
| Reported cutting exactly matches the area and window | Record as reported, suppress duplicates, agree a recheck. Do not label damage. |
| A new patch extends beyond the reported work | Reopen only the unexplained portion with a new version. |
| Old image arrives after the decision closes | Archive with its actual dates. Do not send a fresh urgent message. |
| Tenant disputes geometry while another device is offline | Pause sharing. Reject stale writes and reconcile with an authorised person. |
| Survey lacks independent checks in obscured areas | Withhold the full-area point estimate, show sensitivity bounds and recommend sampling. |
| Input service goes down or the model version is withdrawn | Display stale or unknown, withdraw affected cases, fall back to the prior authorised manual process. |

**Rollback.** A named operator can switch off recommendations while leaving read-only case history and corrections available to authorised people. Quarantine the affected build, identify dependent reports, issue required withdrawal notices without disclosing new material, offer corrections to authorised people and require a safe replay before re-enabling. Rehearse this before charging anyone.

## Operate through missing and corrected inputs · [loop 08](rounds/08.md)

Set a provisional ceiling of 8,000 general-tier requests and 8,000 processing units per month including retries. Check entitlements and minute limits first. Retain the planned sample during outages, freeze the decision on time and never treat a missing source as a clear field. Measure the cost of manual recovery independently.
