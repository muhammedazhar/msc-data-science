# East Anglia acquisition and replay

Follow the [acquisition guide](../Guides/LandAcquisition.md) and preserve the
[original quality handoff](2026-12-29-field-quality.md). This is a separate
product experiment. All research references, human labels, model weights
and historical quality rules remain fixed. No live field pilot has been run.

## Implementation checkpoint

The guarded command has eleven selectable sources in addition to the required
classification input. The [design](../../Research/LandMonitoring/acquisition/protocol.md)
was written before the new satellite measurements. Keep catalogues, per-point
readings, masks, exports and predicted geometries local. Online acquisition
requires the explicit download flag. Do not put transient URLs in the cache.

All 536 tests passed under the guard, including 41 new synthetic tests.
Live public retrieval followed by offline replay completed with no source
errors. The first integration attempts exposed a duplicate EPSG field and a
Mac temporary path alias. Both were corrected and the stored ranges reused.
The one-box discovery run independently retrieved four masks and all four
digests matched the April inventory. Offline Chrome loaded the local fonts,
tables and links in the two reports at 320, 390, 810 and 1,190 px widths.
The next checkpoint records the full comparison and verifies the snapshot.
