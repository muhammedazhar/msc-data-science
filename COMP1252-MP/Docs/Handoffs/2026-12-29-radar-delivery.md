# East Anglia morning radar replay

Read the [results](../../Research/LandMonitoring/delivery/README.md),
[protocol](../../Research/LandMonitoring/delivery/protocol.md) and
[replay commands](../Guides/LandAcquisition.md#morning-radar-replay).
The [acquisition handoff](2026-12-29-land-acquisition.md) covers the
unchanged baseline at `c606592`.

## Verified checkpoint

The same three public boxes and four deadlines gave two optical reviews
at day-end and two optical plus six radar reviews at 08:00 UK time next day.
Microsoft supplied April. The direct UK route supplied July. Waiting for
the CEDA catalogue missed both. One extra two-hour delay would lose July.
These are historical availability estimates from two shared radar pairs.
No real inspection choices or field outcomes were observed.

The collection and comparison scripts reuse the guarded acquisition cache,
native windows and review rule. Added adapters for Copernicus Data Space,
NASA ASF and CEDA. Earth Search supplies pass metadata for direct UK lookup.
No changes to the original field tool, optical criteria, training or forest
evaluation. No scheduled service or new automatic visit rule.

## Local evidence

From `COMP1252-MP` keep the following under `Datasets/LandMonitoring/`.

* `acquisition-v1/verified` and `east-anglia-v1/inputs` remain fixed.
  `acquisition-v1/delivery-check` reproduced the original snapshot.
* Under `delivery-v1/`, `fetch01` and `cache` hold the initial measurement.
  `direct01` and `cache-direct` hold the independent measurement that
  retrieved each UK image and XML before its UK index query. All eight
  acquisition orders were verified from request times. The second run
  used 203 calls, 147 stored responses, 73,244,055 bytes, 49.45 s and
  159.94 MiB peak worker RSS. Keep both caches local.
* `offline01` and `offline02` repeated the second collection without HTTP,
  including the grid checks. `verified/index.html` is the local dashboard.
  `repeat` matched the comparison except run metadata. `offline-check`
  and `cross-check` reproduced the measurements and decision evidence
  from the first cache. See the results for the file digests.
* The verified comparison used one low-priority CPU worker, 0.78 s and
  124.53 MiB peak RSS. Checked the report offline from 320 to 1190 px.
  All 562 guarded tests in `tests02` passed with no skips, including 26
  new tests. Peak worker RSS was 452.91 MiB.

## Remaining work

Measure first successful VV and VH retrieval, processing completion and
adviser receipt prospectively on new passes. Record unavailable days and
compare actual inspection choices and outcomes with consent. Keep the
independent paper exercise separate. Do not extrapolate these timings to
a regional guarantee or interpret improved coverage as increased accuracy.
