# Ukrainian cloud annotation pilot

Use the [guide](../Guides/CloudReview.md) and the
[previous comparison](2026-12-23-ukraine-clouds.md). Preserve the original
forest decisions and the frozen V1, V2 and s2cloudless benchmarks.

## Packet complete

The initial local `cloud-review-v1/` preflight stopped on a sensor
defect. Retain that attempt separately. Under
`Datasets/CloudSEN12/segmentation-v2/ua-annotations-v1/` the final selection
screened all four dates at each candidate location before accepting it.
Three candidates were skipped. The eight batches contain 64 observations,
192 previews and 192 private predictions. Peak inference RSS was 449.67
MiB. Both preparation and prediction verified on replay. Two guarded
selection and model identity tests passed.

## Local app complete, human review pending

Packet checkpoint `cf01db8` preceded the workspace. Open
[the local app](http://127.0.0.1:8765/) or use the
[Mac launcher](../../Solutions/CloudReview.command) from Finder.
The working annotations live in `annotations.sqlite3` under the final
packet. At delivery the live database had no labels, no lock and no
scores. Check its current state before continuing. Never reset this
file. The reviewer must complete all 64 images and choose when to lock.
The queue can be revisited and corrected until then.

All [453 tests](../Reviews/CloudReviewV1/tests.json) passed with no skips.
Chromium checks covered the desktop, short-window and mobile layouts.
A separate disposable database exercised painting, polygon filling,
undo and redo, linked dates, reload, review and reopening, lock
cancellation, scoring, prediction access and rejection of post-lock edits.
Test ZIPs verified 64 masks and, after scoring, common support across
all three models. Synthetic test annotations, scores and exports were
discarded. No actual annotation accuracy has been measured.

After human review, read the pooled and per-observation results. Check
shadow precision and recall, the share of clear pixels excluded and
the number of uncertain pixels. Keep these findings separate from
forest evaluation and preserve the review labels for evaluation only.
