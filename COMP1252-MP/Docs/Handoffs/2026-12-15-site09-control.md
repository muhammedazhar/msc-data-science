# V38 site-09 migration and earlier control

Continue on `codex/curated-deforestation-pilot`. Keep the
[V37 handoff](2026-12-04-site09-stage2.md) and its frozen inputs.

## Migration verified

The [guarded check](../Reviews/ValidationSite09V38/migration/metadata.json)
streamed 47,583,263,152 bytes. All 4,753 MD5 entries in 50 original SAFE
manifests and 1,218 SHA-256 receipts across 21 later products matched.
The 50 manifests themselves and 250 unlisted schema and presentation
files have no comparison in these lists. Four annotation sources, 26
referenced caches, the V37 input pins, 2,494 earlier fingerprints and
all five phase archives passed. Native metadata and geometry reproduced
the archived lineage despite a Shapely distance warning.

Use the repository-relative product identity verified by
`Solutions/verify_site09_migration.py`. Only the old checkout prefix is
discarded. The original V37 publication worker still expects the old root.
No historical receipt or pinned code changed. The centred crop and
control remain fixed. From the module root, guarded `run_pilot_checks.py`
audit and tests under `Datasets/ValidationPilot/v38/` passed for all 13
training examples and 396 tests including two relocation and corruption
checks. All PixelPilotV1 run artifact hashes matched including 1664.
The largest sampled RSS was 410.6 MiB. Minimum available was 3.34 GiB.

## Next bounded search

Use the V28 compatible baseline rule, 5–30 days before 1 June 2018,
hence 2–27 May inclusive. Search once using the V28 catalogue limits
and replay offline. Retain all variants, including the 22 May cloud
rejection. Require 36UXA, R064, N0206 and full original crop and 1,200 m
margin. Preflight up to five other matching dates in descending date
order with the existing downloader. Stop at the metadata inventory
before fixing any acquisition roster. No adaptive screening. Keep the
V36 alternate square at row 2, column 46 and both June dates unchanged.
Use the existing one-worker guard and disk reserve throughout.

## Metadata search and replay complete

The [search](../Reviews/ValidationSite09V38/search/plan.json) retained
nine items. Besides the rejected 22 May, matches are 17 May (75.5614%
catalogue cloud), 7 May (13.1948%) and 2 May (0%). The
[offline replay](../Reviews/ValidationSite09V38/replay/inventory.json)
reproduced the catalogue and all 12 native requests. Each date has 58
assets, exact alignment and full coverage. The 5,539,729,772-byte
staging budget including the 2 GiB reserve fits.

For the next acquisition take all three verified rows in inventory order,
1,629,014,198 bytes total. Keep every outcome. Use one guarded downloader
at a time. For each new source check the same 256-pixel context on the
unchanged V37 grid, then check 27 channels against 1 June only for
clear baselines. Reuse the verified June observations. No model scoring,
class approval or timing inference. Stop after this finite set.

## Three sources published and verified

All 174 native files were transferred serially and rechecked against
provider MD5, size and archived SHA-256. The
[portable receipts and baseline identities](../Reviews/ValidationSite09V38/prepare/prepare.json)
pin each source, the exact June comparison and unchanged control before
pixel work. The original download reports with absolute paths remain
local in `ValidationSite09V38/publication`. The guarded preparation peaked
at 170.27 MiB. Next run screen, features and verify in sequence. Use
the frozen V37 QA policy, 33 maximum new QA band windows and 14 feature
windows per clear baseline. Stage 3 remains pending.

## V38 complete. Two earlier observations pass

The [screen](../Reviews/ValidationSite09V38/screen/screen.json)
used three new cache observations and 33 band windows. All 256 control
context pixels were cloud flagged on 17 May and 204 also had suspected
haze. Both 7 and 2 May had zero unusable context pixels. The V37
22 May exclusion remains in force.

Both the 25-day and 30-day [control baselines](../Reviews/ValidationSite09V38/features/features.json)
ending 1 June have 27 finite channels at all 4,096 pixels. All shared
1 June inputs match the frozen June tensor. The [offline replay](../Reviews/ValidationSite09V38/verify/verify.json)
verified all three observations, both tensors and the omission of 17 May
without reading original pixels. These are two views of one control
in one exposed group. They supply no independent validation labels.

On this Mac the first cloud reader import stopped before pixel work
because LightGBM lacked OpenMP. Homebrew libomp 23.1.7 resolved it
without changing the pinned QA policy or Python packages. The Shapely
distance warning recurred. A guarded cross-check found all 4,001
distances finite, minimum 118.97 m. The full control context buffered by
20 m was disjoint from every projected geometry. The
[final checks](../Reviews/ValidationSite09V38/result.json) include 396
passing tests. QA peaked at 284.55 MiB. Checkpoint 1664, threshold 0.5,
the split, masks and training sources are unchanged.

Next prepare a model-blind Stage 3 review of the fixed June target
and the same alternate control on both clear May dates and the two
June dates. Retain all failed baselines and the V36 independent views.
Check earlier forest, later opening, persistence and control stability.
Class approval and a label lock must precede scoring. Zero labels are
approved and no first-visible interval or accuracy is established.
