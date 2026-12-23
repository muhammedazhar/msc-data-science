# Fine-tuning for thin cloud and shadow

The first [four-class model](../Reviews/CloudSegmentationV1/README.md)
often called thin cloud or shadow clear sky. This experiment gives the
network a wider view of each scene and increases the training loss for
those two errors. Its main measures are F1, precision and recall for each
of the two classes. Track cloud-cover error and clear-pixel false alarms
as well. Do not choose weights or thresholds using validation results.

Run commands from `COMP1252-MP` with the [project environment](EnvironmentSetup.md).
Keep the [V1 downloads, crop cache and final checkpoint](CloudSegmentation.md).
The new output root is `Datasets/CloudSEN12/segmentation-v2/`. No new data
download is required. Keep several GB free. Run one command at a time.

## Prepare and train

```bash
python -B Solutions/prepare_cloudseg_context.py
python -B Solutions/train_cloudseg_v2.py
```

Preparation verifies all source file digests against the original training
run. The same 9,014 eligible images and 2,250 locations are used. Each
additional view takes 48 × 48 cells from a window of 1.90 or 3.78 km,
leaving one or three intervening cells between samples. Each sampled cell
still contains the same four 10 m pixels used in the native 20 m grid.
The original validity rules, ten bands, transformations and human label
counts apply. This changes the area in view without increasing resolution.

One additional window at each spacing is sampled for a small image and
three at each spacing for a large image. Sampling is deterministic and
independent of labels. Discard only windows with no valid votes. Mix the
new views with the entire original cache, shuffling once per epoch and
rotating or reflecting each input and label together.

Start with the final V1 network, including batch normalisation statistics,
and a new AdamW optimiser. There are four further epochs, eight crops per
update, seed 1253, weight decay 0.0001 and a gradient norm limit of 5.
The learning rate warms up for 100 updates to 0.0015 then follows a
cosine schedule to 0.00005. The loss combines two terms.

* Weighted cross entropy uses weights 1 for clear and thick cloud, 1.8 for
  thin cloud and 2.25 for shadow. V1 used 1, 1, 1.5 and 1.5 respectively.
* Add half of one minus the mean soft Dice score over the classes present
  in the batch. This rewards accurate overlap while penalising predictions
  outside a class. The calculation weights each original label equally.
  A missing vote contributes to neither term.

Each checkpoint records up to 800 updates. The last one is the only
checkpoint for evaluation. Rerunning verifies prior outputs and resumes
missing batches. Use a fresh `--output PATH` if a verification fails.
The new crop root is `context/` and the model root is `model/`. Use
`--context PATH` to train from a different context directory.

## Compare the three detectors

```bash
python -B Solutions/benchmark_cloudseg_v2.py
```

Use the published 535-patch comparison, with the same image hashes and
valid labels. At prediction time the network sees every possible offset
of the grid at spacings of 20, 40 and 80 m. Each score returns to its
own 20 m cell. The three probabilities for each class receive weights of
40%, 30% and 30% respectively. Average the original and horizontally
reflected estimates after undoing the reflection. Choose the class with
the largest combined probability. The scoring worker divides the native
grid into four tiles with 40 cells of context on internal edges. It saves
the decisions as georeferenced rasters in `validation/`, repeating each
decision over the original four labels. Code 255 marks exclusions.

Keep a separate diagnostic from the first forward pass at native spacing,
without reflection. Its confusion counts use the `local_` prefix in the CSV.
This distinguishes the effect of retraining from the extra inference views.
Always report the combined prediction as V2, regardless of these results.

The comparison verifies the frozen V1 and s2cloudless reference counts.
Both CNNs identify four classes. For cloud detection combine thin and
thick cloud and count clear and shadow as non-cloud. s2cloudless uses
the original 0.4 threshold. A shadow flagged by s2cloudless counts as a
cloud false alarm. Its output cannot identify shadow as a separate class.

The report under `validation/summary/` contains per-patch confusion counts,
pooled scores and average cover errors. Compute paired 95% percentile
intervals for changes by resampling 107 regions with replacement 5,000
times, keeping all five dates and both predictions together. The seed is
1252, as in the first benchmark. These intervals describe sensitivity to
which locations enter the comparison. They do not cover variation between
training runs. The training and inference changes are evaluated together.

## Inspect the results

The [three-model report](../Reviews/CloudSegmentationV2/README.md) contains
metrics, counts and a visual comparison. Rebuild the five examples from
the local images and masks with the first command. The second command
checks the saved metrics from counts alone, without downloading imagery.
Run both from `COMP1252-MP` using fresh output directories.

```bash
python -B Solutions/plot_cloudseg_v2.py --output Datasets/CloudSEN12/segmentation-v2/review-examples
python -B Solutions/run_pilot_checks.py --mode tests --pattern 'test_cloudseg_v2.py' --output Datasets/CloudSEN12/segmentation-v2/checks/review
```

The example set contains the original four cases and the patch with the
highest human-labelled shadow fraction. The script checks the two CNN mask
hashes and reproduces the binary reference counts for each displayed image.
