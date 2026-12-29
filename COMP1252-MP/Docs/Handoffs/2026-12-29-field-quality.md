# Field quality and East Anglia comparison

Follow the [tool guide](../Guides/FieldQuality.md). Keep the [previous handoff](2026-12-29-land-monitoring-research.md), [paper responses](../../Research/LandMonitoring/rehearsal/README.md) and frozen MSc evidence intact. The current development is separate from all training, annotation, reference and evaluation pipelines.

## Offline tool

From `COMP1252-MP` with the project environment active run `python -B Solutions/field_round.py --demo --output Datasets/LandMonitoring/my-demo`, using a fresh private path. The same guarded command accepts a JSON manifest with local native-grid SCL GeoTIFFs. The HTML, evidence, CSV and worker metadata stay local. The tool issues no alerts. An optional proposed visit change requires human review.

Verified 21 new synthetic checks and all 495 guarded project tests with no skips. Rejected an existing output. Checked provisional public inputs and the synthetic demonstration, including a native-grid overlap and the manual comparison question. Headless offline Chrome rendered the demo and a real-mask example at 320, 390, 810 and 1,190 pixels without external requests or horizontal overflow. No human timings or field outcomes exist.

## Comparison checkpoint

The benchmark is a separate logical change. The tool checkpoint alone does not establish agreement. Public scene files and masked worksheets must stay under the ignored `Datasets/LandMonitoring/` directory. The comparison uses an existing scripted rehearsal and separate AI readings of public classification masks.
