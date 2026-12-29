# Field quality and visit planning

Use the local command to ask whether Sentinel-2 can support a **comparison**, and whether a gap might justify a human check. The tool reads existing Level-2A scene classification (SCL) tiles. It makes no model calls, sends no messages and needs no connection. It does not find vegetation change or infer why a field changed.

## Try the paper cases

From `COMP1252-MP` in the project Python environment, pick a fresh output directory each time.

```sh
python -B Solutions/field_round.py --demo --output Datasets/LandMonitoring/my-demo
```

Open `index.html` in that directory. Print it locally or review `checks.csv` for one row per case and `evidence.json` for pass histories and reasons. `metadata.json` records the input manifest digest for a local run, worker timing and resource limits. The report embeds local fonts. The whole directory is private and may include case labels. Never commit inputs or outputs. The [fictional rehearsal](../../Research/LandMonitoring/rehearsal/README.md) supplies the ordinary visit plan. The demo uses invented SCL grids and leaves public spending outside the visit planner.

## Try the East Anglia benchmark

The [benchmark and replay commands](../../Research/LandMonitoring/quality/README.md) use 32 pinned public masks from two fortnights. Review the dashboard and the individual deadlines separately. The benchmark compares existing AI decisions and a second desk reading. Field benefit and manual timing remain unmeasured.

## Run on local observations

From `COMP1252-MP`, put a UTF-8 JSON manifest and the corresponding local TIFFs in a private folder. Use aliases and one authorised audience per report. Example command with a new destination follows.

```sh
python -B Solutions/field_round.py --input Datasets/LandMonitoring/private/plan.json \
  --output Datasets/LandMonitoring/round-01
```

The following illustrates the structure. Replace the fictional polygons, dates and paths with the authorised data. A single observation can show a gap but cannot pass the repeat check.

```json
{
  "title": "Field team",
  "as_of": "2025-07-28T18:00:00Z",
  "source": "Contains modified Copernicus Sentinel data 2025",
  "allow_swap": false,
  "cases": [{
    "id": "A1",
    "label": "West block",
    "group": "Thursday",
    "slot": 1,
    "flexible": false,
    "on_route": true,
    "field": {"type": "Polygon", "coordinates": [[[0.30,52.60],[0.31,52.60],[0.31,52.61],[0.30,52.61],[0.30,52.60]]]},
    "target": {"type": "Polygon", "coordinates": [[[0.302,52.602],[0.304,52.602],[0.304,52.605],[0.302,52.605],[0.302,52.602]]]},
    "reference": {"type": "Polygon", "coordinates": [[[0.306,52.602],[0.308,52.602],[0.308,52.605],[0.306,52.605],[0.306,52.602]]]},
    "scenes": [{
      "path": "tiles/first.tif",
      "pass_id": "GS2A_20250728T105701_052744",
      "sensed": "2025-07-28T11:06:50Z",
      "received": "2025-07-28T17:58:18Z"
    }]
  }]
}
```

Use WGS84 longitude, latitude polygons with closed rings. Choose a target and a separate, comparable reference within the field. A projected, north-up, aligned 20 m grid is required. Supply one unsigned byte band labelled 0–11 with nodata 0 or no nodata. Files must be standalone local GeoTIFFs beneath the manifest directory. Use the same grid and CRS for each field. Misalignment requires a separate input review. Do not interpolate classes. The project environment needs NumPy, rasterio, Shapely, affine and psutil. Limits include 64 cases, 64 files per case, 512 × 512 padded windows, a 1 MiB manifest and a 128 MiB limit per TIFF.

Use UTC timestamps with Z. Record actual receipt by the workflow where known. For each [datatake](https://sentiwiki.copernicus.eu/web/s2-products) use a stable spacecraft, acquisition and orbit identity without the processing suffix. Keep tile and revision separate. Use one approved revision per tile. The tool rejects repeated local files and inconsistent identities. It relies on truthful metadata and cannot recognise every renamed copy. Keep input versions and [required attribution](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) with the output.

## How to read the checks

1. **Usable area.** Rasterise by cell centre, remove one edge cell around boundaries and holes, and require a complete 3 × 3 block in both target and reference. At 20 m this is 0.36 ha per block. This is a proposed screening threshold. A usable field total alone cannot establish that either block fits.
2. **Last clear target.** Only [SCL 4 and 5](https://sentiwiki.copernicus.eu/web/s2-processing) are candidates for this terrestrial check. Other classes include uncertainty, water and snow as well as cloud. The most recent clear target can be older than the most recent image. Unknown means no qualifying look in the supplied history. Reported ages are elapsed whole days. Cut-offs use exact times.
3. **Distinct observations.** Ignore files received after the deadline. Within a pass, nonzero coverage can fill missing cells. Treat conflicting classes as unknown. Separate passes on one UTC date count as one date towards persistence. Require the latest available pass plus two earlier distinct dates within 14 days, with the most recent pass at most seven days old. Both regions must retain their own fixed block across all three views. The most recent qualifying earlier dates take precedence. A later obscured view prevents a fresh recommendation even when an older triple was usable.
4. **Cloud shadow.** Show SCL class 3 separately in each interior region, including disputed shadow flags. An affected cell cannot contribute to a clear block. Class 2 also fails the land check. Zero shadow is compatible with a completely cloudy view. A classification mask can miss fog or misclassify ground. The service does not establish cloud truth.

## What can change a plan

An open case runs all four checks. Optional non-image states are `reported` for scoped operator context, `manual` for a separate review, `disputed` for a hold and `withdrawn` for a superseded finding. They skip imagery. Disputed and withdrawn cases retain the historical slot only. These flags do not enforce real access controls or send withdrawals.

Do not include compulsory work or the rotating check in the discretionary list. A swap is disabled by default. With `allow_swap` true, identify both optional choices as `flexible`, use the same `group` and assign a positive `slot` to the existing choice. The alternative must have no slot and be marked `on_route`. Only propose an exchange when exactly one scheduled comparison is unsupported by its geometry and exactly one on-route alternative has a previously clear target older than seven days with cloud or cirrus over the latest target. Ties, missing history and an unsupported alternative cause no swap. A proposal cannot authorise travel. Check boundaries, access, current version, timing and urgency first. Reconsider the displaced field at the next review.

The previous [two-hour exercise](../../Research/LandMonitoring/rounds/11.md) leaves five minutes for the added comparison. Measure real capacity separately. Keep the usual plan if confirmation costs a check. A report has an as-of time, not live knowledge of subsequent corrections.
