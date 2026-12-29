# Field quality and East Anglia comparison

Follow the [tool guide](../Guides/FieldQuality.md). Keep the [previous handoff](2026-12-29-land-monitoring-research.md), [paper responses](../../Research/LandMonitoring/rehearsal/README.md) and frozen MSc evidence intact. The current development is separate from all training, annotation, reference and evaluation pipelines.

## Offline tool

From `COMP1252-MP` with the project environment active run `python -B Solutions/field_round.py --demo --output Datasets/LandMonitoring/my-demo`, using a fresh private path. The same guarded command accepts a JSON manifest with local native-grid SCL GeoTIFFs. The HTML, evidence, CSV and worker metadata stay local. The tool issues no alerts. An optional proposed visit change requires human review.

Verified 21 new synthetic checks and all 495 guarded project tests with no skips. Rejected an existing output. Checked provisional public inputs and the synthetic demonstration, including a native-grid overlap and the manual comparison question. Headless offline Chrome rendered the demo and a real-mask example at 320, 390, 810 and 1,190 pixels without external requests or horizontal overflow. No human timings or field outcomes exist.

## Comparison checkpoint

The [East Anglia benchmark](../../Research/LandMonitoring/quality/README.md) used the tool from `ebd0029`. It matched the manual slot status on four scripted cases. The ordinary plan matched two. One optional farm slot changed from F2 to F3. Eight other decisions were outside the satellite score. Keep private decisions separate from public population estimates.

The [desk worksheet results](../../Research/LandMonitoring/quality/desk.csv) were read by a separate AI session using the same public SCL values. All twelve box-deadlines matched on geometry, visibility, acquisition counts, shadow checks, usable paired dates and eligibility. Two comparisons passed. Allowing older usable dates despite a later obscured pass would allow five. Preserve both outcomes. They describe three simulated polygons across two overlapping deadlines per period. Do not turn agreement into ground accuracy.

The complete local run is under `Datasets/LandMonitoring/east-anglia-v1/benchmark/`. Use the benchmark guide for a fresh offline replay. Keep the 32 verified tiles, input manifests, manual packets, timings, reports and other generated outputs local. Before publication both worksheet extracts repeated byte-for-byte. The benchmark passed all agreement checks, with five repeat batches identical apart from elapsed time. Median computation was 0.24556 seconds per 12 assessments. Verified the local index and all five linked sheets at four widths, checked print rendering and confirmed that six altered comparisons were detected. Keep source inventories and reviewed values fixed for this run.

The next proposed study is a timed paired comparison with human advisers on unseen cases, subject to permission, including independent verification of both the selected and displaced checks. No account access, live advice, model changes or deployment were involved.
