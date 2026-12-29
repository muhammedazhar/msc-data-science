# East Anglia radar timing and review coverage

**29 December 2026** · [Protocol](protocol.md) · [Processing guide](../../../Docs/Guides/LandAcquisition.md#process-sentinel-1-locally) · [Previous comparison](../delivery/README.md)

**Direct processing made five additional reviews possible by day-end. At 08:00 the same eight checks had usable evidence as before.** Run the direct route first, retain both archive fallbacks and keep the normal planning process for the four unresolved checks.

## Matched results

Each column below uses the same 12 checks. Every option includes the two original optical comparisons. The other supported action is to inspect radar. A review never authorises an inspection automatically.

| Sources or delay | Day-end | Next morning |
| --- | ---: | ---: |
| Optical alone | 2 | 2 |
| Microsoft and CEDA, previous approach | 2 | 8 |
| Direct GRD alone added to optical | 7 | 7 |
| Direct with both fallbacks | **7** | **8** |
| Direct with Microsoft only | 7 | 8 |
| Direct with CEDA only | 7 | 7 |
| Previous approach with two hours of radar delay | 2 | 5 |
| New approach with two hours of radar delay | 7 | 8 |
| Previous approach with 24 hours of radar delay | 2 | 2 |
| New approach with 24 hours of radar delay | 6 | 6 |

Day-end coverage increased from 16.7% to 58.3%, a gain of **41.7 percentage points** before rounding. Morning coverage stayed at 66.7%. The delay tests add the same extra time to all radar routes while holding sensing windows and optical availability fixed. They are scenarios, with no estimate of how frequently delays occur.

The denominator is three artificial 200 m × 100 m test areas at four 2025 cut-offs. Day-end is 23:59:59 UTC. Morning is 08:00 Europe/London the next day. This repeats dates and shares acquisitions across areas. It cannot establish the probability of an improvement on a new farm.

## Which decisions changed?

* **7 April.** EA1 and EA2 supported optical comparison. EA3 stayed open.
* **14 April.** EA1 and EA3 gained direct radar by day-end. For EA2, both direct Sentinel-1A observations had noise exclusions. Its Microsoft pair became eligible at 03:43 UK time on 15 April. No route mixed products in one pair.
* **21 July.** All three stayed open. Neither first-week window had a repeat on the required spacecraft and track.
* **28 July.** Direct processing supported all three by day-end. In a separate offline outage test, withholding both Copernicus discovery and Microsoft access caused the operational pipeline to use the UK files for all three by 08:00 on 29 July.

### When the first qualifying radar pair could have been ready

Times are UK local, derived from archive records. A complete pair needs both dates and both polarisations. The earlier of the eligible alternatives can differ from the newest pair selected at the deadline.

| Check | Previous | With direct processing | Earlier by |
| --- | --- | --- | ---: |
| April EA1 | 15 Apr 03:43 | 13 Apr 20:15 | 31 h 28 min |
| April EA2 | 15 Apr 03:43 | 15 Apr 03:43 | No change |
| April EA3 | 15 Apr 03:43 | 14 Apr 19:49 | 7 h 54 min |
| July EA1, EA2 and EA3 | 29 Jul 06:00 | 27 Jul 08:16 | 45 h 44 min |

In July the earlier pair used Sentinel-1C on 15 and 27 July. The newest pair used Sentinel-1A on 16 and 28 July. Even on that **same Sentinel-1A pair**, the direct estimate was 28 July at 08:42 UK time, about **21 h 19 min earlier** than direct CEDA. The 45 h 44 min figure also benefits from an earlier repeat. These times indicate when the inputs could have supported review. They do not confirm adviser receipt.

## What we measured

The [Copernicus catalogue](https://documentation.dataspace.copernicus.eu/APIs/OData.html) independently recovered the same eight acquisitions across 20 area and scene combinations. We used standard product IDs to request the [AWS imagery](https://registry.opendata.aws/sentinel-1/), annotations and lookup tables directly. Two packages from one pass count once. No second radar index or precomputed Microsoft image was needed for the primary measurement.

* **Fresh acquisition.** The guarded worker took 103.58 seconds for all 12 checks with a new local cache. It used 170 HTTP calls and 128.26 MiB of data, including optical bands, catalogues, elevation and fallback checks. The 32 original classification masks were local. Repeating from cache took 2.83 seconds at day-end and 2.58 seconds for morning. These are timings on this machine.
* **Historical estimate.** Allow five minutes after the latest required input version, including Copernicus publication, both AWS bands and their XML files, terrain and the geoid. Across eight acquisitions this gives 60.4 to 94.9 minutes after sensing, median **80.8 minutes**. Real archive access, polling, processing queues and adviser delivery in 2025 are unknown. The comparison keeps the previous archive estimates unchanged.
* **Quality.** 17 of 20 direct observations passed. Nine resampled VH values were non-positive across three April observations. Each failure excluded the entire observation, with no substitutions or relaxed thresholds. The maximum discrepancy against the products' own tie points was 0.3011 pixels per axis. Those points are an internal check. We have no independent positional or radiometric ground truth. The [method and limitations](../../../Docs/Guides/LandAcquisition.md#process-sentinel-1-locally) explain the sigma nought and gamma nought distinction.

The [paper exercise](../rehearsal/README.md) still has four separate fictional choices. The ordinary workflow matched two and the existing quality tool matched four. There is no mapping from those choices to the public boxes. The evidence supports earlier review and improved coverage under delay. It cannot establish better inspection decisions, field accuracy, crop condition or cost savings.

## Replay and verification

From `COMP1252-MP`, run the [two acquisition commands](../../../Docs/Guides/LandAcquisition.md#process-sentinel-1-locally) first. Keep the same shell variables and the verified local acquisition and delivery snapshots. Then run the offline comparison in a fresh directory.

```sh
python -B Research/LandMonitoring/grd/benchmark_grd.py \
  --original "$base/acquisition-v1/verified" \
  --prior "$base/delivery-v1/verified" \
  --masks "$base/east-anglia-v1/inputs" \
  --direct "$trial/check-day" --morning "$trial/check-morning" \
  --output "$trial/check-report"
```

Open `$trial/check-report/index.html`. The paired CSV contains one row per check at each deadline. `first` is the earliest qualifying time even for a late pair. `chosen_ready` is the selected direct pair's time. Use `evidence.json` to inspect the complete route comparison. The script verifies the original acquisition, previous decision evidence and matched direct measurements, reconstructs timing from receipts and checks the operational choices. A revised archive needs its own assessment.

Two independent collections gave identical measurements and decisions. Both offline comparisons agreed byte for byte apart from run metadata. SHA-256 of `decisions.csv` is `2a0d013a1d96863d6042a562158a9dcef44cd3caa2c678e64f5c3c4971cec7aa`. For `evidence.json` it is `d58e2e17fecb96ff4147444991fa0db8f741d074067b08612c1bdbe70b25b816`.

The next trial should record first successful downloads, completed checks, adviser receipt and missed deadlines on new passes. Record the ordinary plan before showing the assisted plan, then obtain independent outcomes for selected, displaced and unflagged fields with consent.

Contains modified Copernicus Sentinel data 2025. See [provider credits](../../../Docs/Guides/LandAcquisition.md#process-sentinel-1-locally) for AWS, Microsoft, Defra, JNCC, CEDA, NGA and Copernicus DEM.
