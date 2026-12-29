# East Anglia data acquisition

Run from `COMP1252-MP` with the [project environment](EnvironmentSetup.md) active. This is a local research tool. It starts one guarded worker, uses no paid provider and sends no alerts. Use the public example first. Keep private boundaries, cached requests, reports and raw data out of Git.

## Run the public benchmark

On this checkout, the previous [field quality study](FieldQuality.md) supplied the 32 original classification masks. The additional sources were cached in `Datasets/LandMonitoring/acquisition-v1/cache`. Use a new output every time.

```sh
python -B Solutions/acquire_land.py --east-anglia \
  --masks Datasets/LandMonitoring/east-anglia-v1/inputs \
  --cache Datasets/LandMonitoring/acquisition-v1/cache \
  --output Datasets/LandMonitoring/review-01
```

On a new checkout use the following command to acquire everything. The 32 classification files must match the original SHA-256 digests. Later public catalogues and archive versions can change. Use a new cache for a deliberately new snapshot. A stopped run can resume with the same cache and a fresh output. Existing entries are immutable.

```sh
python -B Solutions/acquire_land.py --east-anglia --download \
  --cache Datasets/LandMonitoring/public-cache-01 \
  --output Datasets/LandMonitoring/public-run-01
```

Remove `--download` for offline use. Specify `--sources radar optical` for a small run. Otherwise all eleven adapters run. The four optical quality checks always run. A partial selection has different coverage from the full experiment.

## Discover a new observation window

Run this artificial example from `COMP1252-MP`. It finds its own scenes using the public probe and does not use the frozen CSVs.

```sh
python -B Research/LandMonitoring/acquisition/experiment.py \
  --example Datasets/LandMonitoring/ea1.json
python -B Solutions/acquire_land.py --discover --start 2025-04-01 \
  --input Datasets/LandMonitoring/ea1.json --sources optical \
  --cache Datasets/LandMonitoring/acquisition-v1/cache --download \
  --output Datasets/LandMonitoring/ea1-discovery-01
```

For another authorised area, use the generated example and the [field manifest format](FieldQuality.md#run-on-local-observations). Give each open case a `probe` of [longitude, latitude] inside that field, within the East Anglia search area. Use a representative point and a separate, comparable reference. Search results cover the point and may omit partial coverage elsewhere. The 2025 map layers stay fixed for other dates. Select suitable sources for the period.

* Use a 1–14 day interval ending at the UTC `as_of` timestamp. With `--discover`, omit `scenes`. Earth Search returns candidates without a cloud cut. The adapter selects the local UTM zone, rejects duplicate revisions and fetches masks created by the deadline. Empty, ambiguous or truncated searches stop the run.
* Alternatively omit `--discover` and supply local `scenes` with honest receipt times. For the optional spectral measurements use the matching Earth Search item ID as each classification filename, followed by `.tif`. A renamed or unrelated classification could break this association. The fixed public replay additionally verifies every mask against the archived hash.
* The spectral option expects two complete, fixed 3 × 3 interior blocks on the 20 m grid. Use 60 × 60 m squares aligned to that grid. Each must cover 36 corresponding 10 m centres. Keep arbitrary larger regions for the original quality application until a valid subset has been chosen.
* Downloading sends search points or nearby grid coordinates to the selected public services and identifies the requested scenes and byte windows. The entire polygon and local labels stay local. Obtain permission for locations first. Store caches separately for different audiences. Use `--input` without `--download` for cached or local work.

## Read the output

Open `index.html` in the fresh output folder. Compare `original` with `assisted` in `decisions.csv`. The local copy includes the exact times, catalogue references and sample values in the JSON files. Review `errors.json`, `metadata.json` and `summary.json` before comparing totals. A required mask failure, conflicting file versions, corrupt cached data or failed resource guard stops publication. An unavailable optional source produces an incomplete report and exit status 2. Do not score a partial replay as complete.

| Source option | Data acquired | Use |
| --- | --- | --- |
| `optical` | [Sentinel-2 Level-2A](https://registry.opendata.aws/sentinel-2-l2a-cogs/) B04 and B08 windows on eligible dates | Median per-pixel difference vegetation index (B08 minus B04) / 10,000 in each block. A common additive correction cancels. This avoids [offset ambiguity](https://github.com/Element84/earth-search/issues/71) in a normalised ratio. |
| `radar` | [Sentinel-1 RTC](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-rtc) C-band VV and VH gamma naught | Matched pass pairs. Median positive intensity converted to decibels, on the native 10 m sampling grid. |
| `rainfall`, `river` | [Environment Agency Hydrology](https://environment.data.gov.uk/hydrology/doc/reference) | Nearest supported gauge within 15 km. Good complete 09:00-stamped rain totals and good river days with 96 quarter-hour readings. Gauge water levels use local datums. |
| `landsat`, `hls` | [USGS Collection 2](https://landsatlook.usgs.gov/stac-server/collections/landsat-c2l2-sr) and [NASA HLS](https://hls.gsfc.nasa.gov/data-products/) item metadata | Search coverage only. HLS shares parent missions. Never add the archive counts together as visits. |
| `fields` | [Fields of the World, second edition](https://source.coop/ftw/global-data-2e), 2025 GeoParquet | A unique predicted outline at a point if available. It cannot establish ownership. |
| `crops`, `ground` | [CROME](https://environment.data.gov.uk/dataset/04dc895b-e25d-485d-9b0c-d912a0259da8) and [RPA observations](https://environment.data.gov.uk/dataset/5ab8d86d-1e14-4630-9fd0-e1a459420409) for 2025 | A crop hexagon code and source probability in Norfolk, Suffolk, Cambridgeshire or Essex. Only aggregate observation counts in a 10 km square. |
| `terrain`, `woodland` | [Environment Agency terrain model](https://environment.data.gov.uk/dataset/13787b9a-26a4-4775-8523-806d13af58fc) and [National Forest Inventory](https://environment.data.gov.uk/dataset/bc768a0a-61ac-4e88-88e4-669629cd9b26) | One 1 m elevation sample from the 2022 composite and a count of 2025 woodland polygons covering the point. A zero count cannot rule out trees. |

Only the first two options supply decision measurements. The [protocol](../../Research/LandMonitoring/acquisition/protocol.md) explains the gates. `compare` retains the original optical threshold. `review_radar` only offers an extra desk check when `review` was the previous action. It never clears a cloud flag or reallocates a visit. Preserve human checks, disputes and withdrawals. Times on historical files approximate availability. Actual first delivery, harvest dates and field truth remain unknown.

## Process Sentinel-1 locally

Run from `COMP1252-MP` in the project environment. The original mode stays
available for reproducing the earlier experiment. Use `--direct-radar` for
the new route. The two commands below use only the retained local caches.
They write fresh day-end and morning assessments.

```sh
base=Datasets/LandMonitoring
trial="$base/grd-v1"
python -B Solutions/acquire_land.py --east-anglia --direct-radar \
  --sources optical radar --masks "$base/east-anglia-v1/inputs" \
  --cache "$trial/cold-cache" --output "$trial/check-day"
python -B Solutions/acquire_land.py --east-anglia --direct-radar --morning \
  --sources optical radar --masks "$base/east-anglia-v1/inputs" \
  --cache "$trial/cold-cache" --output "$trial/check-morning"
```

For a first collection use `--download`, a fresh cache and fresh output
paths. Omit `--masks` to retrieve the pinned optical masks when necessary.
Run sequentially. Use the same cache for both deadlines. An online run only
fetches missing entries. Old entries remain fixed, including search responses.
Use another cache for a new survey. The [single-field commands](#discover-a-new-observation-window)
also accept `--direct-radar` when `radar` is included in the sources.

* **Deadline.** The manifest's `as_of` stops sensing. With `--morning` we
  re-evaluate at 08:00 Europe/London the following day and admit deliveries
  from the original window. See `sensing_cutoff` and `review_time` in
  `decisions.csv`. The paper comparison stays fixed at its original deadlines.
* **Acquisition.** The [Copernicus catalogue](https://documentation.dataspace.copernicus.eu/APIs/OData.html)
  provides the standard product ID, pass, direction and publication time.
  The processor constructs [AWS GRD](https://registry.opendata.aws/sentinel-1/)
  addresses without waiting for a second index. Both bands, their annotations,
  calibration and noise tables must match. The client downloads small ranges
  and XML files. It never needs an authenticated Copernicus bulk download.
* **Terrain.** Use two interior squares of 60 m on the EPSG:32631 grid,
  36 output centres each. Both must fit inside a single GLO-30 tile, including
  neighbours used for interpolation. We add [EGM2008 undulation](https://github.com/OSGeo/PROJ-data/blob/master/us_nga/us_nga_README.txt)
  to [Copernicus surface heights](https://registry.opendata.aws/copernicus-dem/).
  The range-Doppler calculation uses the product orbit and ground-range
  polynomials. All annotated tie points must agree within half a pixel per
  axis. This checks internal geometry. Trees and buildings can affect heights.
* **Calibration.** Follow the [Sentinel-1 product specification](https://sentiwiki.copernicus.eu/web/s1-documents)
  and [thermal noise procedure](https://sentiwiki.copernicus.eu/__attachments/a_fa435fb98125453ff46e9c43aa9e8cf71209788b681b2179a0d13af49655d1b9/DI-MPC-TN-0392-Thermal%20Denoising%20of%20Products%20Generated%20by%20S1IPF-v2.4.pdf).
  Square the digital number in floating point. Unless already corrected,
  subtract the interpolated range noise multiplied by the azimuth noise.
  Divide by the squared sigma nought calibration factor. Bilinearly
  resample the signed linear power, then convert each block median to dB.
  A non-positive output centre excludes the entire observation. Inspect
  `nonpositive` in `measurements.json` for counts. The 10 m grid is sample
  spacing. Geometric correction does not flatten radiometric slope effects.
* **Fallbacks.** Only a complete pair can pass. The [selection code](../../Solutions/land_sources/radar_chain.py)
  tries local sigma nought, then Microsoft and finally direct CEDA via
  Earth Search. Compare only like-processed measurements. Gamma nought
  products and local sigma nought can have different values. All routes
  keep the same track, direction, spacecraft, recency and field checks.
  A dated input alone cannot trigger a radar review.
* **Audit.** A file version or publication time is a proxy for availability.
  The direct estimate includes five minutes after the latest required input.
  Read `radar_issues.json` for service failures, including recovered failures.
  Unresolved source errors mark the acquisition incomplete. Corrupt caches
  stop the run. A successfully measured noise exclusion is a quality result.
  The local acquisition report shows timing within the chosen chain. The
  matched comparison separately considers every route under added delays.

Sentinel-1 data accessed on 29 December 2026 via AWS. Defra and JNCC (2020).
Sentinel-1 analysis-ready data processed by JNCC and supplied under the Open
Government Licence v3 via the [CEDA Archive](https://catalogue.ceda.ac.uk/uuid/05cea0662aa54aa2b7e2c5811e09431f/).
NGA EGM2008 via PROJ. Produced using [Copernicus WorldDEM-30](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)
© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided
under COPERNICUS by the European Union and ESA. All rights reserved.
See [credits and reuse](#credits-and-reuse) for the optical and Microsoft inputs.

## Morning radar replay

Read the [timing results](../../Research/LandMonitoring/delivery/README.md)
and [protocol](../../Research/LandMonitoring/delivery/protocol.md). Run the
following in order from `COMP1252-MP` with the project environment active.
The original acquisition must pass its snapshot check. The paths below
use the retained local copy and the original 32 optical masks. A fresh
checkout needs those inputs restored first.

```sh
base=Datasets/LandMonitoring
trial="$base/delivery-v1"
python -B Research/LandMonitoring/delivery/collect.py \
  --original "$base/acquisition-v1/verified" \
  --cache "$trial/cache-direct" --output "$trial/recheck"
python -B Research/LandMonitoring/delivery/compare.py \
  --original "$base/acquisition-v1/verified" \
  --masks "$base/east-anglia-v1/inputs" \
  --delivery "$trial/recheck" --output "$trial/review"
```

Both commands default to offline operation. Always choose new output directories.
Open `$trial/review/index.html` locally. `decisions.csv` shows both deadlines
in UTC, `timings.csv` has one row per acquisition, and `evidence.json` records
the eligible pairs. Network times in an offline replay come from the original
receipts. The replay itself makes no requests.

For fresh timings use a new cache path and add `--download` to the first
command. Optionally set `--recent-until` to a UTC time in ISO 8601 format
ending in Z. This anchors a separate seven-day AWS search, defaulting to
`2026-12-29T22:49:00Z`. Its latest pass stays outside the score. The collector
has a five-minute limit and the comparison has a two-minute limit. Both
use the same single-worker resource guard. Changed upstream files or an
incomplete inventory can stop verification. Preserve the previous run and
investigate any mismatch before comparing results.

## How to extend it

The design applies [Hunt and Thomas's programming principles](https://books.pragprog.com/tips/) in a small working pipeline.

* **DRY.** The field reader and benchmark scorer remain the source of truth for the existing checks. [One cache](../../Solutions/land_sources/cache.py) handles bounded requests, retries, atomic writes, versions, checksums and offline replay.
* **Orthogonality.** Source adapters translate a provider into ordinary Python values. [Review rules](../../Solutions/land_sources/review.py) have no network or file access. Rendering reads decisions. Context adapters cannot change the action.
* **Design by contract.** Reject wrong grids, malformed catalogues, unsupported revisions, incomplete ranges and impossible times. A missing reading remains unknown. Tests use small synthetic responses and a native tiled TIFF.
* **Reversibility.** Keep inputs and receipts, choose sources at runtime and replay without redownloading. Use the single-box example to test a new adapter end to end before scaling.
* **Add one source.** Register a point lookup in `CONTEXT` or a dated lookup in `PERIOD` in [pipeline.py](../../Solutions/land_sources/pipeline.py). Allowlist its public host, document units, rights and availability, and add offline contract tests. New evidence needs an explicit decision rule and independent comparison before it can affect the plan.

One nice +10 CPU worker, one native thread, no GPU, 512 MiB RSS, 1.5 GiB system reserve and 300 seconds per run. At most 900 HTTP calls per invocation, 8 MiB per data response and a 512 MiB data budget. TIFF windows use sparse local files. FTW has a further 16 MiB per-point cap. Run sequentially. A large queue, automatic refresh and service-level guarantees are outside this pilot.

## Credits and reuse

Contains modified Copernicus Sentinel data 2025. [Sentinel terms](https://dataspace.copernicus.eu/terms-and-conditions). Sentinel-1 terrain correction by Catalyst via Microsoft Planetary Computer. Microsoft [confirmed anonymous access](https://github.com/microsoft/PlanetaryComputer/discussions/351). The transport obtains public temporary links in memory. Never print them or save them in receipts. Sentinel-1 RTC and Global Fields of the World, second edition (Taylor Geospatial and Fields of the World), use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Local outputs contain extracts and derived statistics. Landsat data courtesy of USGS. HLS metadata from NASA Earthdata.

Contains Environment Agency data licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). © Environment Agency copyright and/or database right 2022. All rights reserved. © Rural Payments Agency copyright and/or database right 2024. All rights reserved. © Forestry Commission copyright. Contains Ordnance Survey data © Crown copyright and database right 2026. Recheck provider terms and attribution before distributing derived products.
