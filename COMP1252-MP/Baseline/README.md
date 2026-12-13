# Held-out baseline: new clear-cuts at locations the model has not seen

This folder answers one question the project had no number for: if a model is trained on some places, how well does it find new forest clear-cuts at other places?

It is a baseline, built to be checked. It uses every published label as it is, a small U-Net trained on a CPU, and five rounds of training in which each location is held out exactly once. Everything is downloaded from public sources by the scripts here, so the result can be reproduced without any local data.

## Result

On locations it never saw in training, the U-Net flags about a third of the labelled clear-cuts and raises roughly one false alarm per 100 km². About one in three pixels it flags is labelled. It beats a tuned NDVI rule by a wide margin, but it is not yet a usable detector: it misses two thirds of the labelled clear-cuts and it fails in winter.

| Score on held-out locations | U-Net | NDVI rule |
| --- | ---: | ---: |
| Pixel F1 | **0.24** (0.19 to 0.29) | 0.001 (0.000 to 0.002) |
| Pixel precision | 0.32 (0.25 to 0.40) | 0.0004 (0.0002 to 0.0008) |
| Pixel recall | 0.19 (0.14 to 0.23) | 0.02 (0.01 to 0.04) |
| Pixel IoU | 0.13 (0.11 to 0.17) | 0.0004 (0.0002 to 0.0008) |
| Labelled clear-cuts flagged (at least one pixel) | 289 of 901 (32%) | 55 of 901 (6%) |
| Labelled clear-cuts outlined (at least half their pixels) | 183 of 901 (20%) | 16 of 901 (2%) |
| False-alarm regions per 100 km² | 0.9 | 33.2 |

The scores are pooled over 442 image pairs from 76 location groups, each predicted by a model that was trained without that group. Brackets give the 95% interval from resampling whole location groups. Whole 10.24 km blocks are scored, in which about one usable pixel in 21,000 is labelled.

![Precision against recall on held-out locations](Results/precision_recall.png)

The curves pool the five test folds. The dots are the operating points at the thresholds chosen on the validation folds. Past about 37% recall the model's precision falls to almost nothing, whatever the threshold.

### Where it works and where it does not

**Season decides most of it.** Pairs that end between May and September score a pixel F1 of 0.30, and 36% of their clear-cuts are flagged. Pairs that end between October and April score 0.03, and 7% are flagged.

| Pairs ending in | Samples | Precision | Recall | F1 | Clear-cuts flagged |
| --- | ---: | ---: | ---: | ---: | ---: |
| May to September | 364 | 0.39 | 0.25 | 0.30 | 280 of 774 (36%) |
| October to April | 78 | 0.06 | 0.02 | 0.03 | 9 of 127 (7%) |

**Size matters too.** Clear-cuts of 0.1 to 0.5 hectares are flagged most often, 47% of the time. Those under 0.1 hectares, fewer than ten pixels, are flagged 18% of the time. The larger ones do badly, 19 of 103 flagged, and 42 of those 103 fall in the winter pairs.

![Share of labelled clear-cuts flagged, by size](Results/recall_by_size.png)

**Rounds and tiles differ.** Four of the five rounds score an F1 between 0.21 and 0.30. Round 4, which has the smallest test fold, scores 0.14. Tile 36UXA scores 0.26 over 305 samples and tile 36UYA scores 0.16 over 137.

| Round and test fold | Samples | Precision | Recall | F1 | IoU |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 135 | 0.31 | 0.16 | 0.21 | 0.12 |
| 1 | 81 | 0.43 | 0.20 | 0.27 | 0.16 |
| 2 | 81 | 0.42 | 0.23 | 0.30 | 0.18 |
| 3 | 88 | 0.50 | 0.19 | 0.28 | 0.16 |
| 4 | 57 | 0.12 | 0.17 | 0.14 | 0.07 |

**Scoring whole blocks is strict.** Scored only inside 1.28 km windows around the labelled clear-cuts, which is closer to how studies that work on image crops score, precision is 0.61 and F1 is 0.29 at the same thresholds.

### Examples

The examples are picked by fixed rules in `evaluate.py`, among clear-cut parts of at least 20 pixels: the detected part with the median overlap, the detected part with the least, the missed part with the median overlap, the largest missed part, and the largest false alarm overall and in summer.

![Six examples from the held-out folds](Results/examples.png)

The two missed examples are snow scenes. In the larger one the clearings are already white on the first date, so the label marks a change these two images do not show. The largest false alarm is a strip of ground beside a river, in a pair where the snow melts between the two dates. The largest summer false alarm is a patch inside the forest that turned from green to bare ground between the two dates and has no polygon for that pair. The labels cannot say whether that is a missed clear-cut or something else.

## How the experiment is built

### Labels

The labels are the time-dependent clear-cut polygons published by Isaienkov et al. (2021) for two Sentinel-2 tiles in the Kharkiv region of Ukraine: 36UXA in 2017 and 2018 (1,404 polygons) and 36UYA in spring and summer 2019 (401 polygons). The files are copied unchanged into [`../Datasets/AnnotationSources`](../Datasets/AnnotationSources), with their checksums.

Each polygon carries the date of the image on which it was drawn. Polygons of different dates almost never overlap, so a polygon marks forest that was first seen cleared on its date. That gives the label for a pair of dates: **the polygons dated after the first image and on or before the second**.

The polygons were drawn by the dataset's authors and are used here without review. They are treated as noisy labels, and the check below measures how noisy.

### Imagery

The images are Sentinel-2 Level-2A scenes from the [public archive of Cloud-Optimised GeoTIFFs on AWS](https://registry.opendata.aws/sentinel-2-l2a-cogs/). Seven bands are used: B02, B03, B04 and B08 at 10 m, and B8A, B11 and B12 at 20 m, repeated onto the 10 m grid. `manifest.json` lists every scene with its product name and processing baseline.

A **pair** is two consecutive annotated dates of one tile that the archive holds, at most 70 days apart. There are 64 pairs, 35 for 36UXA and 29 for 36UYA, and half of them are 5 days apart or less. Eight annotated dates of 36UXA are missing from the archive, so their polygons are carried to the next date that exists.

A **sample** is one 10.24 km block (1,024 by 1,024 pixels, the block grid of the archive files) of one pair that contains at least one labelled pixel. There are 698.

### Usable pixels

A pixel is usable when the scene classification of both dates is not one of: no data, saturated, cloud shadow, medium or high cloud probability, thin cirrus. Snow counts as usable. Unusable pixels are left out of training and scoring.

A sample is kept when at least half its block is usable and at least one labelled pixel is. That leaves **442 samples** from 53 pairs. They hold 941 clear-cut parts, 901 of which have at least one usable pixel, and 193 hectares of usable labelled pixels. [`samples.csv`](samples.csv) lists all 698 with the reason for each one dropped: 240 had under half the block usable and 16 had every labelled pixel masked.

Polygons that are not used at all: 245 from the 36UXA file that lie outside the tile's footprint, 116 whose interval is longer than 70 days, and 16 dated on the first image of a series, which has no earlier image.

### Do the labels match the imagery?

`check_labels.py` measures the fall in NDVI between the two dates inside each labelled clear-cut and in a ring 30 to 120 m around it. It repeats this for clear-cuts of the same block that were labelled before the first date or after the second, which should show nothing.

| Clear-cuts | Number | Median NDVI fall inside | Median in the ring | Inside exceeds ring by over 0.05 |
| --- | ---: | ---: | ---: | ---: |
| Labelled for the pair | 845 | 0.118 | 0.000 | 80% |
| Labelled earlier | 6,873 | 0.005 | -0.004 | 19% |
| Labelled later | 4,276 | 0.001 | -0.003 | 16% |

The labels line up with the imagery in place and in time. About one labelled clear-cut in five shows no clear loss of vegetation between its two dates, which sets a ceiling on what any model can score against these labels.

### Location folds

A location group is one block. Blocks of the two tiles that cover the same ground are merged into one group, because the tiles overlap by 10 km. Each group is assigned to one of five folds by a seeded hash of its name. The hash is the one the curated-pilot branch uses for its split, cut into five equal bands. `build_samples.py` asserts that no ground is shared between two folds.

| Fold | Location groups | Samples | Clear-cut parts | Labelled hectares |
| --- | ---: | ---: | ---: | ---: |
| 0 | 21 | 135 | 324 | 70.4 |
| 1 | 13 | 81 | 185 | 34.2 |
| 2 | 17 | 81 | 146 | 37.2 |
| 3 | 15 | 88 | 182 | 32.6 |
| 4 | 10 | 57 | 104 | 18.6 |

In round k, fold k is the test fold, fold k + 1 is the validation fold and the other three are the training folds.

### Model and training

The model is a U-Net with four resolutions and 16 to 128 channels (486,247 parameters). Its input is the 27 channels of the curated-pilot branch: seven reflectance bands, NDVI and NDMI for each date, and the nine differences.

Training takes 3,000 steps of 16 crops of 128 by 128 pixels, with flips and quarter turns. The loss is binary cross-entropy plus Dice over the usable pixels, with AdamW and a one-cycle learning rate up to 0.002. Every 500 steps the current model scans 64 training blocks and the pixels it wrongly flags become crop centres. From then on a third of the crops are centred on a labelled clear-cut, a third on such a false alarm and a third anywhere. Before the first scan, half are on a clear-cut and half anywhere.

The checkpoint is the one with the best pixel F1 on 24 validation blocks. The threshold is then the one with the best pixel F1 on all validation blocks. The test fold is predicted once, after both choices are made. One round takes about 14 minutes on four CPU cores.

### Scoring

Every test block is scored whole, all 10.24 km of it, and not only the neighbourhood of its clear-cuts. That is the hard version of the task: about one usable pixel in 21,000 is labelled.

- **Pixels.** Precision, recall, F1 and IoU are pooled over all usable pixels of the 442 samples. The 95% interval comes from resampling the 76 location groups 2,000 times.
- **Clear-cuts.** A clear-cut part is flagged when at least one of its pixels is predicted, and outlined when at least half are.
- **False alarms.** A false alarm is a connected predicted region of five pixels or more that touches no labelled pixel.
- **NDVI rule.** The comparison is a two-threshold rule: a pixel is flagged when its NDVI was at least *a* on the first date and fell by at least *b*. Both thresholds are chosen on the validation fold, as for the model.

## Limits

- **The labels are unreviewed.** A model is marked wrong where the label is wrong, in both directions. The examples above show a label with no visible change and a visible change with no label, so neither precision nor recall is exact.
- **Unseen blocks, not an unseen region.** All data come from two neighbouring tiles and three years. The result says nothing yet about other forests, sensors or seasons.
- **Only blocks with a labelled clear-cut are scored.** Blocks with none for a pair were not downloaded, so the false-alarm rate over a whole tile is not measured.
- **Level-2A imagery.** The main pipeline of this project works from Level-1C scenes. This baseline uses Level-2A because the public archive can be read block by block.
- **The cloud mask is the standard scene classification.** Checked samples showed cloud that it had not masked. It also removes most winter data: 54 of the 59 samples ending in February 2018 were dropped as unusable.
- **One run per fold.** Seeds are fixed, but training was not repeated, so run-to-run variation is not measured.
- **A small model on a CPU.** Nothing here was tuned beyond what the next section lists.

## What would help next

1. **A reviewed test set.** The curated pilot's reviewed pixels, once it has held-out ones, would separate model error from label error.
2. **Winter handled on its own.** Snow pairs need their own cloud and snow masking, and probably their own model or a leaf-on-only scope.
3. **A forest mask.** Restricting predictions to forest would remove false alarms on fields and river banks before the model has to learn them.
4. **More capacity and data.** A larger model on a GPU, trained on blocks without clear-cuts as well, and scored on those blocks.

## What was tried

Two settings changed during the work, both before any test fold was scored.

1. The first training version had no false-alarm mining and chose the checkpoint on crops. On the validation fold of round 0 it reached a pixel F1 of 0.22 over whole blocks, with the best threshold at the very top of the probability scale. Mining was added, the checkpoint choice was moved to whole blocks, and thresholds were moved to the logit scale. All five rounds were then run once with the settings in `train.py`.
2. The scoring script was tested on the first two finished rounds. After that test it gained three extra outputs: the flagged share of clear-cuts, the score near clear-cuts and the split by season. The pixel score, its threshold rule and the training settings did not change.

## How this relates to the curated pilot

The branch `codex/curated-deforestation-pilot` takes the opposite route: few labels, each one reviewed pixel by pixel, with strict quality gates. It reports a training fit and has no approved held-out labels yet. This baseline takes all published labels unreviewed, which is why it can put a first number on unseen locations and why that number carries the label noise described above. The two share the input channels and the seeded location hash, so a reviewed test set from the pilot could later replace the labels used here.

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python build_samples.py     # rewrites manifest.json; needs the network for the archive listing
python fetch_blocks.py      # downloads about 11 GB into ./cache and rewrites samples.csv
python check_labels.py      # the label check above
for k in 0 1 2 3 4; do python train.py --fold $k; done
python evaluate.py          # metrics, per-sample scores and figures
```

The download took under two minutes in the cloud container used here. `train.py` computes in bfloat16, which is fast on CPUs with AVX-512 BF16 or AMX and slow on older ones.

## Files

| File | What it is |
| --- | --- |
| `common.py` | Grid, bands, validity rule, input channels and metrics shared by all scripts |
| `build_samples.py` | Annotations and archive listing to `manifest.json`: scenes, pairs, samples, groups and folds |
| `fetch_blocks.py` | Downloads the blocks, draws the label rasters and writes `samples.csv` |
| `check_labels.py` | The label check, saved as `Results/label_check.json` |
| `train.py` | Trains one round and predicts its test fold |
| `evaluate.py` | Scores all five test folds and draws the figures |
| `manifest.json` | Every scene, pair and sample, with the counts of what was excluded |
| `samples.csv` | The 698 samples with their usable share and whether they were used |
| `Results/metrics.json` | All scores on this page |
| `Results/per_sample.csv` | Pixel counts for each sample, for both the model and the NDVI rule |
| `Results/fold0.json` to `fold4.json` | Training log, chosen checkpoint and threshold of each round |
| `Results/model_fold0.pt` to `model_fold4.pt` | The five trained models (2 MB each) |

## Reference

Isaienkov, K., Yushchuk, M., Khramtsov, V. and Seliverstov, O. (2021) 'Deep learning for regular change detection in Ukrainian forest ecosystem with Sentinel-2', *IEEE Journal of Selected Topics in Applied Earth Observations and Remote Sensing*, 14, pp. 364–376. doi: [10.1109/JSTARS.2020.3034186](https://doi.org/10.1109/JSTARS.2020.3034186).
