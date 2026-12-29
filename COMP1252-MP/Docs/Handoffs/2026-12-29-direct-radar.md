# Direct Sentinel-1 processing

## Protocol checkpoint

The [matched comparison](../../Research/LandMonitoring/grd/protocol.md) uses
the [morning replay](2026-12-29-radar-delivery.md) as its baseline. Confirmed
public catalogue access, the product naming convention, AWS annotation and
noise metadata, and the existing 12-case roster. Implementation, pixel checks
and comparison are pending at this checkpoint. Preserve all earlier results.

## Processing checkpoint

The [processing guide](../Guides/LandAcquisition.md#process-sentinel-1-locally)
describes the two new command options. Run from `COMP1252-MP` on the project
branch. The baseline without either flag reproduced both archived reports
apart from run metadata. All 597 guarded tests passed with no skips, including
35 new tests. Peak test worker RSS was 495.75 MiB. Keep the guard unchanged.

Retain `Datasets/LandMonitoring/grd-v1/` locally. The first attempt exposed
an Earth Search next link even when all matches had returned. Check counts
and unique products before accepting an inventory. The first run also treated
non-positive corrected power as an acquisition error. The verified pipeline
keeps all three exclusions with per-block counts and discards their values.

The independent `cold01` collection used `cold-cache`, 170 requests, 162 cached
responses and 134,487,835 bytes. The guarded worker took 103.58 s and peaked
at 249.55 MiB. The offline `day` and `morning` runs exercised operational
selection. Their counterparts `day02` and `morning02` used the independent
`cache`. All outputs agreed apart from receipts and run metadata. In the
isolated `outage` fixture, only Earth Search and CEDA requests were available.
`fallback02` logged both missing primary sources and recovered three July
reviews. No earlier cache was changed. The matched report follows separately.
