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

## Matched comparison checkpoint

[Results and commands](../../Research/LandMonitoring/grd/README.md) cover
the direct processor at `e5db11b` and the earlier protocol at `ad8a3d8`.
Keep `grd-v1/verified/index.html`, the CSV and evidence locally. Day-end
coverage rose from 2 to 7 of 12. At 08:00 both methods gave 8. With two
hours of extra radar delay the respective morning counts were 5 and 8.
EA2 needed Microsoft in April. Real benefits and arrival times still
require prospective field work.

The independent receipt recount agreed at both deadlines with zero, two
and 24 hours of additional delay. The archived acquisition and delivery
replays in `legacy01` and `prior01` matched all files except run metadata.
`review02` and `repeat03` matched the new verified report except metadata.
The checker rejected altered sample values, a late calibration receipt
and a changed operational decision in disposable copies. Offline Chrome
loaded all three dashboards, fonts and local links at widths of 320, 390,
810 and 1190 pixels without overflow. No live monitoring was scheduled.
