# Ukrainian cloud annotation pilot

The [fixed roster](../Reviews/CloudReviewV1/selection.json) covers 16
locations with four dates each. Eight are on tile 36UXA in 2018 and eight
on 36UYA in 2019. The 64 observations use 32 Sentinel-2 Level-1C products.
These sites sample a mix of land covers in the Ukrainian study region.
They are separate from the [previous comparison](../Reviews/UkraineCloudsV1/README.md).
The same satellite product can cover many locations.

## Open the workspace

On the project Mac double-click [CloudReview.command](../../Solutions/CloudReview.command).
If the server is running, open [Cloud Review](http://127.0.0.1:8765/).
For a terminal launch, run this from `COMP1252-MP` with the project
environment active.

```bash
python -B Solutions/cloud_review_app.py --open
```

The app binds to this computer only. It needs the prepared local packet
and original model checkpoints for verification. No account, internet
connection or web framework is required. Keep the terminal running while
annotating. Stop it with Ctrl+C after the saved indicator appears.
A different local packet directory can be opened with `--root PATH`.

The app serves its [fonts](../../Solutions/cloud_fonts/README.md) locally.
If you have a server running from before the font update, wait for the saved
indicator, stop the server and relaunch it once. New agreement reports
include the fonts in the HTML file. Earlier reports retain their own styles.

## Annotate an observation

1. Pick an image in the queue. Use **Compare** to check another date at
   the same location. Only the left image is editable. Zoom and pan are
   linked. Switch between true colour and infrared, or use the sliders
   beside Compare to change brightness and contrast.
2. Choose a class. Paint with the brush or trace a polygon, then press
   Enter. The bucket changes the connected region that has the same
   existing label. It does not detect image edges.
3. Mark ambiguous areas **Uncertain**. If one class covers most of the
   image, draw the exceptions first. Then select the dominant class and
   use **Fill unlabelled**. That button changes every untouched pixel.
   Check the edges before marking the observation reviewed.
4. **Mark reviewed & next** becomes available once every pixel has a
   class or is explicitly uncertain. Reopen a reviewed observation to
   correct it before locking. Unfinished edits are saved after each
   action. The first unreviewed observation opens on restart.

| Key | Meaning | Stored value |
| --- | --- | ---: |
| 1 | Clear sky, including visible dark forest, open water and soil | 0 |
| 2 | Thick cloud obscures the surface | 1 |
| 3 | Thin cloud with surface detail visible through it | 2 |
| 4 | Ground darkened by a cloud shadow | 3 |
| 5 | Uncertain, excluded from all scores | 99 |
| E | Erase to unlabelled, blocks completion | 255 |

Use B for brush, P for polygon, F for connected fill and H for pan.
Use the wheel or + and − to zoom, 0 to fit, V to toggle the overlay
and Esc to cancel a polygon. Undo with Cmd/Ctrl Z and redo with
Cmd/Ctrl Shift Z. Undo history resets on changing observations.
The question mark button opens a short guide.

## Save and export

The single-reviewer app stores the latest masks and review states in
`annotations.sqlite3` inside the packet. It rejects stale writes from
other tabs. Use one editing tab. Keep the database with the packet.
Back it up with the app stopped. The ZIP is for analysis and exchange.
It does not replace the working database.

**Export labels** works during review. It downloads 64 indexed PNG masks,
world files and a JSON manifest. Read PNG palette indices to recover the
codes above. Each world file places the first pixel centre in EPSG:32636,
5 m east and 5 m south of the upper left corner. Pixel spacing is 10 m.
Unlabelled pixels display as transparent.

## Freeze and benchmark

Open **Benchmark** to check progress. Once all 64 observations are
reviewed, export a copy and inspect any drafts or uncertain boundaries.
**Lock labels & benchmark** requires confirmation. Locking is permanent
for this review. It binds the labels to the packet before scoring and
blocks further edits. Predictions remain inaccessible through the app
until locking and successful scoring. The local private files must be
kept out of view throughout annotation.

Compare V1, V2 and s2cloudless using thick plus thin cloud as positive
and clear plus shadow as negative. Only the CNNs produce four-class
results. Read precision and recall together, especially for shadow.
The tables also give F1, intersection over union and reference counts.
A dash means an undefined denominator. Uncertain pixels contribute to
no model's score. Entirely uncertain crops contribute no scored pixels.

After scoring, use Compare to inspect each mask. Export now includes
`scores.csv` and `scores.json` with per-observation results, pooled
counts and confusion matrices. Rows represent human classes. Columns
follow the class order, or non-cloud and cloud for s2cloudless. If
scoring stops, the labels remain locked. Retry on the Benchmark page.

The sample spans 16 repeated locations and 32 products. Interpret pooled
scores as performance against this reviewer's annotations on this pilot.
Adjacent pixels and repeated views are correlated. Do not tune models on
the review labels or use these results to validate forest loss.

## Compare human and AI annotations

The agreement dashboard compares two sets of annotations. It runs
separately from Cloud Review and the three-model benchmark. During blind
review, use the synthetic demo. From `COMP1252-MP` with the project
environment active, run

```bash
python -B Solutions/compare_cloud_labels.py --demo --open
```

The demo generates eight fictional mask pairs without opening either
real label set. One pair agrees exactly and another has no pixels with
two definite labels. Its numbers are examples only.

After all 64 observations have been reviewed and the reviewer has
chosen to lock them, double-click [CloudAgreement.command](../../Solutions/CloudAgreement.command)
on the Mac. Alternatively, from the same folder and environment run

```bash
python -B Solutions/compare_cloud_labels.py --open
```

The launcher checks the existing human database in read-only mode.
Until the review is complete and locked, it prints progress and stops
before reading the AI files. It cannot lock, save or mark anything
reviewed. The comparison verifies the original roster and inputs, both
label fingerprints and the shared 10 m grid. It needs the prepared
human packet and the [frozen AI reference](../Handoffs/2026-12-28-ai-cloud-reference.md).
It does not need model predictions or a running server.

1. **Overview** pools counts from all observations or a selected location.
   Read the confusion matrix by human row and AI column. Switch to
   **Row %** to see where each human class went. Select a populated cell
   or one of the frequent differences to inspect the affected observations.
2. **Inspect masks** shows human labels, AI labels and highlights on
   linked maps. Use the imagery selector for true colour, near infrared
   or shortwave infrared. Adjust opacity to expose the underlying image.
   Select a point to zoom, or move with the arrow keys and zoom with Enter.
   The readout gives column and row from the upper left, starting at zero.
3. Coral indicates the selected match or difference. Amber marks uncertainty.
   Select **Uncertain on either side** to focus on excluded pixels. The
   observation list can be ordered by count, disagreement rate or date.
4. **Save data** downloads the complete CSV or JSON regardless of filters.
   Each run already saves both files, a self-contained `index.html` and
   verification metadata in a new subdirectory of
   `Datasets/CloudSEN12/segmentation-v2/ua-agreement-v1/`.
   Optionally pass `--output PATH` for a fresh directory outside the
   source packets. Keep these files local. The real HTML includes both
   sets of masks and the satellite previews.

The denominator contains only pixels where both sides assigned a definite
class. Coverage lists uncertainty on each side alone and on both sides.
The four-class score measures exact matches. Cohen's kappa adjusts for
agreement expected from the class frequencies. Binary agreement groups
thick and thin cloud together and groups clear sky with shadow. Class
precision and recall use human labels as the reference. The CSV repeats
the group totals once per class. Avoid summing those repeated columns.
The JSON includes the matrices, source fingerprints and all observations.
Undefined rates appear as dashes in the dashboard, blanks in CSV and
`null` in JSON. A repeated difference may indicate a labelling issue.
Inspect the imagery before interpreting it as an error by either reviewer.

## Rebuild the local packet

The prepared copy is under
`Datasets/CloudSEN12/segmentation-v2/ua-annotations-v1/`.
Keep the whole directory local. Run from `COMP1252-MP` with the
[project environment](EnvironmentSetup.md) active. Check macOS OpenMP.
Use the original SAFE products and QA archives, forest catalogue, training
and held-out CloudSEN12+ catalogue metadata and final V1 and V2 checkpoints.

```bash
python -B Solutions/prepare_cloud_review.py
python -B Solutions/predict_cloud_review.py
```

Completed jobs verify hashes when repeated. For an independent rebuild
supply the same fresh `--output PATH` to both. One low-priority CPU worker
runs at a time, with a 512 MiB limit and 1.5 GiB reserve.

## Sampling and alignment

The script orders a fixed 2 km lattice by a deterministic hash. Centres
are at least 8 km apart along at least one axis. The full 5.12 km input
avoids all 3,911 forest event envelopes plus a margin and avoids previous
comparison windows. Product IDs and conservative location circles are
checked against the 9,175 dense training and 2,887 held-out catalogue
entries. Only metadata is used for separation. Four date windows rotate
across locations. We replace a location if any of its four contexts
intersects no-data, saturation, defect or technical quality flags. Three
locations failed this test. Selection uses no cloud scores or predictions.

The central 256 × 256 image covers 2.56 km each way at 10 m spacing.
True colour uses red, green and blue. Near infrared uses B08, B04 and B03.
Shortwave infrared uses B12, B8A and B04, repeating the two coarser bands
on the display grid. A fixed tone curve preserves comparisons across dates.

The [packet record](../Reviews/CloudReviewV1/packet.json) identifies the
inputs and frozen models. Both CNNs use the same ten bands and original
20 m inference settings. s2cloudless uses a 0.4 cut-off without buffers.
Each 128 × 128 prediction covers the same central area. Expansion repeats
each decision across four 10 m reference pixels. It adds no detail.
