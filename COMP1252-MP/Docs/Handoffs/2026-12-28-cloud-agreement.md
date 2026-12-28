# Human and AI cloud label agreement

The [dashboard and commands](../Guides/CloudReview.md#compare-human-and-ai-annotations)
are ready. The [human review](2026-12-23-cloud-review.md) remains at
0 of 64 reviewed at this checkpoint. There is no real agreement score.
Keep the [AI reference](2026-12-28-ai-cloud-reference.md) separate.
The next task is independent human annotation with Cloud Review.

## Operation

Use the synthetic demo until the reviewer completes and locks all
observations. The demo opens neither real packet. Its eight fictional
examples include an exact match and a pair with no shared definite pixels.

After the lock, the [Mac launcher](../../Solutions/CloudAgreement.command)
runs the [report generator](../../Solutions/compare_cloud_labels.py).
It reads the existing database in a read-only transaction and verifies
the packet, review flags, mask counts, observation order and human lock.
Only then can it load the frozen AI reference. It checks the prepared
input hashes, AI receipt, archive, manifest, observation grids, palette
indices and pixel hashes. It never reads model predictions or writes to
the original packets. The Cloud Review scoring code is unchanged.

Each run uses one guarded worker and writes a fresh local directory under
`Datasets/CloudSEN12/segmentation-v2/ua-agreement-v1/`. Keep the HTML,
CSV, JSON and metadata there. Do not publish them. The HTML embeds the
masks and, on a real run, all three spectral previews per observation.
Keep both sets of labels out of training and threshold selection.

Interpret the matrix with human classes down the rows. Uncertainty on
either side excludes a pixel from both the four-class and binary rates.
Check the coverage and number of observations behind each disagreement.
Repeated dates and neighbouring pixels are correlated. Human labels
provide a comparison reference and may also contain errors.

## Verification

All [472 tests](../Reviews/CloudReviewV1/agreement-tests.json) passed
with no skips, including 19 new input, metric and dashboard tests.
The unlocked database refused the comparison and produced no report.
Its checksum and review status were identical before and after the work.

Offline Chromium checks used the synthetic demo and disposable locked
packets of four and 64 observations. Checks covered location and date
selection, all 19 highlight filters, linked zoom and keyboard controls,
overlays and downloads. Highlight counts matched the rendered pixels.
The full-size fixture exercised 192 generated image previews, used
100.09 MiB peak worker memory and required no network requests.
Desktop and narrow layouts were checked down to 320 pixels.

## Cloud Review colours

Cloud Review and new agreement reports use the Turf palette. The background
is `#0C230F` and the accent is `#5DB441` (6.39:1 contrast). Class colours,
uncertainty and disagreement highlights are unchanged.

The earlier `demo-turf/index.html` retains the system fonts. The forest
green and pale green preview remains in `demo-green/index.html`.

All 472 tests passed again. Offline browser checks covered the annotation
tools, benchmark view and dashboard on desktop and narrow screens using
disposable data. The Turf demo's JSON and CSV matched the forest green demo
byte for byte. The human database checksum and review status were unchanged.

## Offline typography

Open `demo-turf-type/index.html` under the local agreement directory for
the current synthetic preview. The [shared fonts](../../Solutions/cloud_fonts/README.md)
use Prata for headings, DM Sans for text and controls, and DM Mono for
technical labels, code, keys and table headings. Numeric cells use a
ten-digit subset of Prata with equal spacing. The app serves the files
locally. New standalone reports embed the fonts and their licence.

All 474 tests passed with no skips. A repeat build of the digits matched
byte for byte. All ten outlines matched the original after centring.
Offline Chrome checks on disposable data confirmed equal figure widths,
the review and benchmark views, linked masks, all 19 filters, exports
and layouts down to 320 pixels. The temporary local server served all
four fonts. The new demo's CSV and JSON matched `demo-turf` byte for byte.
The human database checksum and review state were unchanged. Independent
human annotation is still pending.
