# Could radar be ready for the morning round?

**29 December 2026** · [Protocol](protocol.md) · [Replay instructions](../../../Docs/Guides/LandAcquisition.md#morning-radar-replay) · [Previous experiment](../acquisition/README.md)

**Eight of twelve checks had evidence for review by 08:00 UK time, up from two at day-end.** Two remained optical comparisons. Six gained a radar pair to inspect. Four still needed the usual follow-up. This is a retrospective estimate of coverage. We have no timestamped 2025 receipts from advisers and no field outcomes.

## What changed the result?

All options use the same optical test. Each column contains the same twelve checks. Day-end means 23:59:59 UTC. Morning means 08:00 in Europe/London the next day, or 07:00 UTC on these dates. No later satellite passes were admitted.

| Radar source added to optical | Day-end | Morning | Gain out of 12 |
| --- | ---: | ---: | ---: |
| None | 2 | 2 | 0 |
| Microsoft Planetary Computer | 2 | 5 | 3 |
| UK files discovered via CEDA catalogue | 2 | 2 | 0 |
| UK files located directly using Earth Search | 2 | 5 | 3 |
| Microsoft and direct UK files | 2 (16.7%) | 8 (66.7%) | 6 (+50 percentage points) |

Moving the deadline with the existing Microsoft route added three opportunities. Adding the direct UK route at the new deadline added the other three. Adding sources at the old deadline had no effect.

| Morning in 2025 | Evidence for the three boxes | Time of last required record or file, UK local |
| --- | --- | --- |
| 8 April | Optical for EA1 and EA2. EA3 unresolved | No matching radar repeat |
| 15 April | Microsoft for all three, 2 and 14 April, orbit 59 | 03:43:13. UK files followed at 10:01:35 |
| 22 July | All unresolved | No matching radar repeat |
| 29 July | Direct UK for all three, 16 and 28 July, orbit 8 | 06:00:45. Microsoft followed on 2 August at 03:47:06 |

Both pairs came from Sentinel-1A. Three artificial 200 m × 100 m boxes shared each pair. The six gains therefore depend on **two deliveries**. The July margin was only 1 h 59 min 15 s. Adding one hour of radar delay retained 8/12. Two or four hours gave 5/12. Five hours or the planned 24-hour stress test gave 2/12. The shorter delays were additional diagnostics.

The [paper rehearsal](../rehearsal/README.md) has four separate fictional slot decisions. The ordinary plan matched two and the existing quality tool matched four. Those scenarios have no field-by-field mapping to the public boxes. The radar results cannot change these scores or establish whether a visit would have helped.

## What was actually measured?

On 29 December 2026 we fetched public image ranges twice with separate empty local caches. The medians below are per acquisition over the same eight acquisitions. Each measurement sums elapsed network time for the unique image ranges needed by all covered boxes, including headers and Microsoft link requests where needed. Catalogue queries and local decoding are separate.

| Archive | First run | Second run | Second run image requests and volume |
| --- | ---: | ---: | --- |
| [Microsoft terrain-corrected radar](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-rtc) | 1.45 s | 1.70 s | 56 ranges, 33.42 MiB |
| [Defra and JNCC radar via CEDA](https://catalogue.ceda.ac.uk/uuid/05cea0662aa54aa2b7e2c5811e09431f/) | 2.53 s | 1.45 s | 28 ranges, 35.01 MiB |

These are transfers of different file layouts and byte counts. They do not measure full scenes or guarantee future speed. The second collection took 49.45 s including all catalogues, validation and sampling.

**A separate live check** used a Sentinel-1D pass on 29 December 2026. Sensing ended at 17:49:44 UTC. Earth Search indexed it at 19:21:22. We completed two 64 KiB AWS header reads at 22:51:34 in 0.570 s and repeated them at 22:53:23 in 0.638 s. This confirms readability by the first probe, about five hours after sensing. We did not observe the first moment of availability or process that pass into a terrain-corrected pair.

## How long after sensing did the records appear?

The historical clocks below start at the end of each pass. Archive file times can reflect later replacement or backfill. A catalogue can also lag the files. No clock here measures end-to-end delivery to a farm.

| Source and event | Median elapsed | Use in this replay |
| --- | ---: | --- |
| [Copernicus Data Space](https://documentation.dataspace.copernicus.eu/APIs/OData.html) publication | 56.2 min standard GRD, 61.2 min cloud-optimised GRD | Eight of each packaging. Standard range 41.9–68.3 min. The two packages share a pass |
| [AWS Sentinel-1 GRD](https://registry.opendata.aws/sentinel-1/) | 75.8 min later band modification, 81.0 min Earth Search index | Discovery for the UK route. Median two-header transfer 0.433 s |
| [NASA ASF via CMR](https://cmr.earthdata.nasa.gov/search/site/docs/search/api.html) | 244.2 min provider insertion | Seven matches. One missing remains unknown. Insertion alone does not establish public access |
| Microsoft | 11.68 days | Later of both [Azure creation times](https://learn.microsoft.com/en-us/rest/api/storageservices/get-blob-properties), equal to the later modification time on all eight |
| Defra and JNCC via CEDA | 5.54 days for files, 26.85 days for catalogue | Later of image and lineage XML. Also require discovery metadata |

The fast ground-range detected (GRD) sources would require calibration and terrain correction for this comparison. Neither the raw files nor metadata alone qualified. A separate Copernicus terrain-corrected product search found zero matches in the two regional windows. A worldwide control found ten. This only describes the queries we ran.

The direct route constructs the public UK file paths from Earth Search acquisition times, spacecraft, orbit and direction. It checks the source identifier in the XML. For each acquisition we read the UK files before consulting CEDA's catalogue, then checked the catalogue identity, projection, shape and transform. Requiring the CEDA index would have delayed the pairs until 25 April and 13 August. The historical estimate assumes the same public path convention worked in 2025.

## Checks and limits

* Replayed the original snapshot and 32 optical masks, with observation windows 1–14 April and 15–28 July. Rechecked freshness at both deadlines. Kept the original radar inventory fixed. Alternative providers could have other acquisitions outside that inventory.
* Matched spacecraft, acquisition interval, absolute orbit and datatake across packages while retaining product suffixes. Required two dates on the same relative orbit, spacecraft and direction, with valid VV and VH throughout target and reference. Checked 20 box and scene combinations per processing chain. UK data used native 10 m OSGB pixels. No pixels or values from different processing chains were combined.
* Both independent collections gave identical UK measurements, decisions and supporting evidence. Two offline replays of the second collection were byte-identical apart from run metadata. SHA-256 of `decisions.csv` is `0a63b3c4a096e51943c40abad7c1104ba733d291490f310f002953adad179b48`. For `evidence.json` it is `f44562f10a7380e55398f66daaa6782a01da65ddd175787df46ac46e6f07f990`.

**Next trial.** Keep the usual plan. Log the last failed check, first successful read of both bands, finished quality checks and time shown to the adviser for each new pass. Count missed deadlines too. Record the ordinary and assisted choices separately before collecting independent field outcomes for selected, displaced and unflagged locations. Until then, present radar as an optional review.

Contains modified Copernicus Sentinel data 2025. Defra and JNCC (2020). Sentinel-1 analysis-ready data processed by JNCC and supplied under the [Open Government Licence v3](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) via the CEDA Archive [archive.ceda.ac.uk]. Microsoft Planetary Computer terrain correction by Catalyst, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Sentinel-1 accessed on 29 December 2026 via the AWS Registry of Open Data. Metadata from Earth Search, Copernicus Data Space and NASA CMR. See [credits and reuse](../../../Docs/Guides/LandAcquisition.md#credits-and-reuse).
