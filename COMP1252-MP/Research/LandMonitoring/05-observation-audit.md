# How often could a satellite check arrive?

**New desk experiment · 29 December 2026.** The choice of cloud filter can change which region looks most attractive. A calendar of satellite passes alone is a poor basis for promising a weekly service. Run a review every week if useful, show the actual age and evidence on every item, and leave gaps explicit.

## Experiment A · 12 regional probes, two years

I queried [Element 84 Earth Search](https://element84.com/earth-search) for Sentinel-2 Level-2A STAC metadata. The 24 complete point-year queries returned **5,075 item matches**. These include overlapping tiles and possible repeated products. The unit of analysis below is a distinct UTC acquisition day at a probe. No satellite pixels, operational farm records or private points were obtained. Contains modified Copernicus Sentinel data 2024 and 2025. See [Copernicus terms](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice).

Three deliberately spread, coarse locations per region, fixed in [the code](catalogue.py) before the comparative run. A preliminary English format check at 0.1° E, 52.5° N was excluded. These are convenience samples of the local catalogue, not a representative sample of farms. No attempt was made to pick favourable cropland, match crop calendars or control tile overlaps. Western Ukraine is geographically separate from the Ukrainian research observations. The coordinates are regional probes and identify no participants.

For each location and year, slide a 14-day window one day at a time from 1 January to 31 December, excluding windows crossing a year boundary. This gives 353 windows in 2024 and 352 in 2025, or **2,115** per region. Count a pair when two or more distinct dates qualify. Thresholds of 20% and 50% are sensitivity examples. Overlapping windows are highly dependent. Do not treat these as independent trials, forecast probabilities or local service levels.

| Region | Items | Distinct probe-days | Days passing 20% | Pair with no cloud cut | Pair at ≤50% | Pair at ≤20% | Pair if all matching items ≤20% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| East Anglia, England | 2,556 | 960 | 165 | 100.0% | 62.6% | 26.0% | 17.0% |
| Maharashtra, India | 483 | 474 | 226 | 99.8% | 59.3% | 49.3% | 49.3% |
| Mato Grosso, Brazil | 531 | 521 | 212 | 99.9% | 55.2% | 42.8% | 42.8% |
| Western Ukraine | 1,505 | 779 | 205 | 100.0% | 61.6% | 37.4% | 27.5% |

**How stable is that ranking?** Percentages round to one decimal. Western Ukraine had 2,114 of 2,115 windows with a pair before the cloud cut. At 20%, the regional pair shares in 2024 and 2025 were respectively 16.2% and 35.7% in East Anglia, 49.8% and 48.9% in Maharashtra, 40.6% and 45.0% in Mato Grosso, and 33.4% and 41.5% in western Ukraine. Within western Ukraine the three individual two-year shares range from 16.0% to 51.5%. Two English probes yield the same low-cloud day and pair totals in both years. Shared scenes can make nearby probes redundant. These are sensitivity checks, not regional estimates.

The main rule accepts a day if **any** item intersecting the probe passes the threshold. The final column requires every matching item on that day to pass. Both are deliberately crude. English probes have many more items per day. The difference between 26% and 17% is a warning about overlap and picking the clearest tile. Each extra product is not an extra visit.

| Region | Fortnights with zero days at ≤20% | Longest within-year run of days without such a candidate |
| --- | ---: | ---: |
| East Anglia | 35.4% | 62 days |
| Maharashtra | 37.4% | 154 days |
| Mato Grosso | 40.0% | 106 days |
| Western Ukraine | 32.2% | 97 days |

**A surprising result.** Maharashtra had the most two-date windows under the 20% rule and the longest gap. East Anglia led on the looser rule. Annual averages conceal clustering. A product can win on annual coverage and fail in the only fortnight that matters. These gap runs are maxima across six probe-years per region, including leading and trailing runs. They do not establish how long a farm was cloudy or whether data was delivered promptly.

[Copernicus describes the tile-wide estimate](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S2L2A.html#maxcloudcoverage). A low-cloud tile can obscure a field and a very cloudy tile can contain a clear field. The catalogue contains no guarantee of pixel validity at these points. Provider coverage, footprint conventions, snow, shadow, duplicate baselines, publication delays, field geometry and registration can all change the answer.

**Product change.** Remove a hard scene-cloud exclusion from the proposed product. Sort candidates for a capped, low-cost local quality check. Log the discarded tail and sample it to estimate the clear opportunities lost to cost limits. Compare a loose filter, cloud-ranked retrieval and all affordable windows on the same authorised parcels. Measure days to two comparable looks, the percentage arriving before the decision and the fraction of all parcels still unassessed. Do not change any frozen research screen.

## Experiment B · what does a change of cloud screen do here?

A separate offline recount used [the existing 2018–19 public aggregate rows](../../Docs/Reviews/UkraineCloudsV1/observations.csv) only. For a deliberately strict sensitivity check, call a whole crop free of flags when the original `qa_flagged` count is zero, and compare it with `v2_clear == pixels`. These tests measure different things. The former includes buffers and risk tests. The latter is a class prediction. This is neither the operational acceptance rule nor a confusion matrix against truth.

| All 149 crop observations | V2 all clear | V2 has at least one non-clear pixel |
| --- | ---: | ---: |
| No original QA flag | 90 | 11 |
| At least one original QA flag | 1 | 47 |

Twelve whole-crop decisions differ. For just the 13 site-09 dates, requiring **both** target and control contexts to have no flag or non-clear pixel gives the same seven passes and six exclusions under each rule. That match hides a reversal on 16 July. Original QA flagged 15 pixels in the target context and zero in the control context. V2 called the whole target context clear and all 256 control-context pixels non-clear. The same final verdict can have completely different reasons. [Original regional evidence](../../Docs/Reviews/UkraineCloudsV1/README.md).

**Product change.** Keep per-region rejection reasons and the area actually compared. When the target looks fine and the comparison fails, show “reference area obscured” and suppress the change inference. Preserve disagreements for independent checks. Historical dates and neighbouring pixels are correlated, the roster is selective and there is no local truth in this table.

## Experiment C · are there any local management observations?

**Follow-up after challenging the market ranking, 29 December 2026.** We queried the [Rural Payments Agency's 2025 Ground Observation Points service](https://environment.data.gov.uk/dataset/5ab8d86d-1e14-4630-9fd0-e1a459420409) using its published WFS 2.0 count-only operation. Two illustrative rectangles in the British National Grid, EPSG:27700, test broad regional availability. They are not statistical region or catchment boundaries. The smaller rectangle lies inside the larger one. Do not add the rows.

| Extent in metres, west / south / east / north | Total records | Harvest Y | Mowing Y | Tilling Y | At least one Y | Dated and none Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [540000 / 230000 / 660000 / 340000](https://environment.data.gov.uk/spatialdata/rpa-ground-observation-points-2025/wfs?service=WFS&version=2.0.0&typeNames=dataset-5ab8d86d-1e14-4630-9fd0-e1a459420409:RPA_Ground_Observation_Points_2025&request=GetFeature&resultType=hits&bbox=540000,230000,660000,340000,EPSG:27700) | 1,560 | 487 | 15 | 117 | [547](https://environment.data.gov.uk/spatialdata/rpa-ground-observation-points-2025/wfs?service=WFS&version=2.0.0&typeNames=dataset-5ab8d86d-1e14-4630-9fd0-e1a459420409:RPA_Ground_Observation_Points_2025&request=GetFeature&resultType=hits&CQL_FILTER=BBOX%28shape%2C540000%2C230000%2C660000%2C340000%2C%27EPSG%3A27700%27%29%20AND%20%28harvest_event%20ILIKE%20%27Y%27%20OR%20mowing_event%20ILIKE%20%27Y%27%20OR%20tilling_event%20ILIKE%20%27Y%27%29) | 1,013 |
| [580000 / 305000 / 620000 / 335000](https://environment.data.gov.uk/spatialdata/rpa-ground-observation-points-2025/wfs?service=WFS&version=2.0.0&typeNames=dataset-5ab8d86d-1e14-4630-9fd0-e1a459420409:RPA_Ground_Observation_Points_2025&request=GetFeature&resultType=hits&bbox=580000,305000,620000,335000,EPSG:27700) | 358 | 176 | 8 | 51 | [205](https://environment.data.gov.uk/spatialdata/rpa-ground-observation-points-2025/wfs?service=WFS&version=2.0.0&typeNames=dataset-5ab8d86d-1e14-4630-9fd0-e1a459420409:RPA_Ground_Observation_Points_2025&request=GetFeature&resultType=hits&CQL_FILTER=BBOX%28shape%2C580000%2C305000%2C620000%2C335000%2C%27EPSG%3A27700%27%29%20AND%20%28harvest_event%20ILIKE%20%27Y%27%20OR%20mowing_event%20ILIKE%20%27Y%27%20OR%20tilling_event%20ILIKE%20%27Y%27%29) | 153 |

The links request live counts and may change. The national result was 12,603. We requested only schema, service capabilities and aggregate counts. The service reported zero features returned for each count. No parcel identifiers, photos or individual records were requested. The larger rectangle matched both a standard bounding box and a spatial filter. A deliberately false condition returned zero. The [schema](https://environment.data.gov.uk/spatialdata/rpa-ground-observation-points-2025/wfs?service=WFS&version=2.0.0&typeNames=dataset-5ab8d86d-1e14-4630-9fd0-e1a459420409:RPA_Ground_Observation_Points_2025&request=DescribeFeatureType) types the three event fields as strings. An initial test for the literal word “yes” gave zero. We therefore report literal single-letter matches, case-insensitive, pending confirmation of code definitions. In particular, do not treat other values as verified absence.

To check a count, use `resultType=hits` with the linked service and the following CQL filter, replacing the event field or extent as required.

```text
BBOX(shape,540000,230000,660000,340000,'EPSG:27700') AND (harvest_event ILIKE 'Y')
```

The union uses OR across the three event conditions. For the last column use a non-null date and negate the union. Counts reconcile in both rectangles. An observation may have several event fields marked. They are neither independent farm counts nor rates for the region. The dates are survey dates. [Winter data](https://environment.data.gov.uk/dataset/f6ec490c-d80d-4eaf-b8ee-4719f250d3d7) include repeat visits. Avoid splitting repeats and check overlap with CROME and other models that already used these records.

**Product change.** Start the English feasibility test with **harvest as a potential false alarm**. Mowing has too few marked records here to carry the same evidential weight. This check reduces the risk that the broad region has no references, but local partner coverage, event timing, code meanings and independent evidence of genuinely unexpected episodes are still unresolved. Confirm the dictionary and suitability before using any records. Do not use a harvest mark to certify the rest of a parcel as healthy.

Source attribution as specified by the 2025 catalogue entry, including its stated copyright year. © Rural Payments Agency copyright and/or database right 2024. All rights reserved. [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). The calculations and proposal are ours.

## Reproduce or audit

From `COMP1252-MP` with its Python environment active, run these sequentially. They need only the standard library. Both default to offline and write nothing.

```sh
nice -n 10 python -B Research/LandMonitoring/catalogue.py
nice -n 10 python -B Research/LandMonitoring/assess.py
```

[The summary](catalogue-summary.csv) stores only counts and the SHA-256 of each sorted list of item ID, UTC timestamp and floating-point cloud estimate. Columns use `any` for no cloud cut, `loose` for any ≤50%, `low` for any ≤20%, and `strict` for all ≤20%. Within each rule, `days` counts dates, `empty` and `pairs` count windows, and `gap` counts days. The offline check verifies coverage and monotonicity and recomputes the table from these summaries. Raw results were not archived, so the digests allow comparison but cannot reconstruct a changed catalogue.

For a future deliberate refresh only, `catalogue.py --collect NEW.csv` takes a **fresh local output path** and performs 24 sequential metadata queries with a delay and a one MB cap per response. It stops on an incomplete result, missing cloud value or network failure. Never replace this dated summary. A changed result needs investigation. No validation packet, historic acquisition worker or credential is involved.

## Test a patch at the decision deadline · [loop 05](rounds/05.md)

The aggregated catalogue can test a proposed filter but cannot give the harvest-specific success rate. For a rehearsal, require a baseline and two confirmations within 14 days, the latest at most seven days old. Start with a shared 3 × 3 block at the native feature resolution, then perturb alignment. These cut-offs are proposals. Publish reasons for abstention and charge any manual alternative.
