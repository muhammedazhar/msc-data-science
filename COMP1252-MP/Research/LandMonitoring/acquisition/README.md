# What did the free data change in East Anglia?

**29 December 2026** · [Run the pipeline](../../../Docs/Guides/LandAcquisition.md) · [Design](protocol.md) · [Original benchmark](../quality/README.md)

**Zero of 12 review decisions changed.** The original optical rule supported two comparisons. The new pipeline measured both. Six further assessments had usable radar pairs in the archive, but none could be credited by the decision deadline using the file timestamps. Keep the usual visit process. Test actual data delivery before extending the service.

## Same decisions, same deadlines

The denominator is three artificial test boxes at four deadlines. The dates overlap and the boxes share scenes. These are repeated engineering checks, with no field outcome labels. All deadlines are 23:59:59 UTC.

| 2025 deadline | Original optical comparisons | With radar option | Earliest qualifying radar pair in archive |
| --- | ---: | ---: | --- |
| 7 April | 2/3 | 2/3 | No repeat on the same track and spacecraft |
| 14 April | 0/3 | 0/3 | 15 April, 02:43:13 UTC for all three |
| 21 July | 0/3 | 0/3 | No repeat on the same track and spacecraft |
| 28 July | 0/3 | 0/3 | 2 August, 02:47:06 UTC for all three |
| **Total** | **2/12 (16.7%)** | **2/12 (16.7%)** | **0 percentage points gained** |

The optical baseline asks whether comparison is supported. The extension offers a separate radar review for otherwise unresolved cases. Neither authorises a visit. The additional one-day radar delivery delay in the design also gave zero on-time pairs. Allowing older clear optical sets after a later obscured pass would still give 5/12 under the previous sensitivity test. That rule was kept out of the comparison.

**Timing diagnostic, added after acquisition.** Holding the sensing windows fixed and ignoring when files appeared would give two optical and six radar opportunities (8/12). That would overstate timely coverage by 50 percentage points. In April the earliest pair would become reviewable about 2 hours 43 minutes after the cut-off. In July it took about four days and three hours. Both figures use the later modification time of the two required bands, together with catalogue creation when known. Archive replacement or reprocessing can move these timestamps. They show neither actual delivery to an adviser nor the earliest possible availability from a different distributor.

## What the extra sources contributed

* **Optical measurements.** On 7 April, the two eligible boxes yielded three-date vegetation index series from Sentinel-2. Each target and reference comprised 36 native 10 m pixel centres. The EA1 target median increased from 0.20115 to 0.26290 between 2 and 7 April. The reference increased from 0.22940 to 0.27740. For EA2 the corresponding values were 0.05120 to 0.05460 and 0.05545 to 0.06970. This is a red and near-infrared reflectance difference. It cannot diagnose a crop problem.
* **Radar.** Six catalogue searches returned 49 box and scene matches. Only scenes that could form a same-platform, same-track pair were sampled. Eight distinct Sentinel-1 RTC products gave 20 block comparisons across boxes and dates, each with both VV and VH. Only positive, finite measurements in both regions counted. April's earliest pair used relative orbit 59, July's used orbit 8. Radar samples can differ slightly in pixel count because the native projection can differ.
* **Weather and water.** The gauges supplied 84/84 complete rain days and 64/84 river days. Twenty incomplete or estimated days at the nearest supported river gauge for EA2 stayed unknown. Historical release times are missing. These gauges cannot confirm water on a particular parcel.
* **Land context.** Fields of the World returned a unique predicted outline at two points. CROME and LiDAR returned three point samples each. The RPA count queries returned 0, 17 and 0 observations within the three 10 km squares. No point intersected a mapped National Forest Inventory polygon. None of these results establishes ownership, individual management activity or absence of trees.
* **Additional imagery discovery.** USGS returned 36 Landsat records and NASA HLS returned 142 granules across the six searches. Their union contained 24 Landsat and 33 Sentinel-2 box and date combinations after grouping by parent mission. These are catalogue matches only. Pixels, local quality and historical arrival were not checked for those products.

See [source definitions, rights and limitations](../../../Docs/Guides/LandAcquisition.md#read-the-output). No paid imagery, private farm records, model training or human review labels were used.

## How the old and new checks relate

The original benchmark was rerun before acquisition. The original and integrated runs reproduced all six worksheet checks at all twelve deadlines. The scripted ordinary plan matched two of the four manual slot choices. The existing quality tool matched all four. Those four fictional cases have no mapping to the three public test boxes. The remaining eight fictional scenarios are still outside satellite scoring. No extra manual agreement, real-world accuracy or adviser time saving can be estimated from the new data.

A useful next experiment is a small live log of public acquisition times, processing times and first successful file retrievals at these same probes. Compare the usual planning cut-off with the next morning using an agreed operational deadline. Hold the fields, decision rule and manual comparison fixed. To measure field benefit later, obtain consent for independent checks of the selected, displaced and unflagged fields.

## Verification

The tool at `1bc602b` used 32 pinned masks and 171 additional cached responses totalling 73.42 MiB. Two offline replays produced identical files except run metadata. The verified replay took 1.55 seconds and 249.64 MiB peak worker RSS. This measures local computation with an existing cache. All 536 guarded project tests passed.

From `COMP1252-MP`, after the [offline guide command](../../../Docs/Guides/LandAcquisition.md#run-the-public-benchmark), check the report against [the snapshot](snapshot.json).

```sh
python -B Research/LandMonitoring/acquisition/check.py Datasets/LandMonitoring/review-01
```

The checker separately reconstructs pair times from the source receipts and matches seven output digests. It does not rerun the decision code or contact providers. A different catalogue version can fail exact replay even when the count is unchanged. Keep the original snapshot and investigate differences before comparing.

Contains modified Copernicus Sentinel data 2025. Sentinel-1 RTC processed by Catalyst via Microsoft Planetary Computer, CC BY 4.0. [All credits](../../../Docs/Guides/LandAcquisition.md#credits-and-reuse).
