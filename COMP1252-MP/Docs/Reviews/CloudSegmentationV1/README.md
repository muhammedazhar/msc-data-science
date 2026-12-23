# Four-class CloudSEN12+ validation results

The new convolutional neural network (CNN) detected more cloud and raised
fewer false alarms than the existing s2cloudless classifier on the same 535
validation patches. **Cloud F1 rose from 81.22% to 83.73%.** Mean absolute
cloud-cover error fell from 11.55 to 9.64 percentage points, a 16.6%
relative reduction. The CNN missed more than half of the shadow pixels.
Keep the current forest screening policy while investigating these misses.

## Comparing cloud detection

The [existing classifier](../CloudSEN12V1/README.md) flags cloud at a
probability of 0.4. For the new model, take the most likely of the four
classes. Count either cloud type as cloud and group clear and shadow as
non-cloud. A shadow can still obscure the forest. The two detectors use
the same ten bands, 20 m grid, image files, pixel exclusions and original
10 m labels. These scores cover 137,918,784 labelled pixels.

| Measure | s2cloudless | New CNN | Change in percentage points |
| --- | ---: | ---: | ---: |
| Precision | 84.55% | 87.12% | +2.58 |
| Recall | 78.15% | 80.60% | +2.45 |
| F1 | 81.22% | 83.73% | +2.51 |
| Intersection over union | 68.38% | 72.02% | +3.64 |
| Accuracy | 86.37% | 88.19% | +1.82 |
| Mean absolute cover error | 11.55 points | 9.64 points | −1.92 |
| Mean signed cover error | −2.86 points | −2.83 points | +0.03 |

Changes use the unrounded values. Cloud-cover error is predicted cover minus
expert cover, with each patch weighted equally. The CNN was within five
percentage points on 300 patches, up from 251. The number of underestimates
of at least ten points fell from 120 to 100. Overestimates of that size fell
from 67 to 59.

Mean absolute error fell in **70 of 107 locations** and rose in 37. A paired
bootstrap that kept all five dates together per location gave 95% intervals
of +1.30 to +3.75 percentage points for the F1 difference and −3.04 to
−0.85 points for the change in mean absolute cover error. This checks
sensitivity to the mix of validation locations across 5,000 draws. It does
not measure variation across training runs or performance in Ukraine.

## Distinguishing the four classes

The CNN achieved **80.01% four-class accuracy**, 70.08% macro F1 and
55.93% mean intersection over union. The existing detector has a single
cloud score and cannot distinguish these four labels.

| Expert class | Precision | Recall | F1 | Intersection over union |
| --- | ---: | ---: | ---: | ---: |
| Clear | 83.42% | 92.49% | 87.72% | 78.13% |
| Thick cloud | 90.20% | 74.00% | 81.30% | 68.49% |
| Thin cloud | 52.11% | 61.75% | 56.52% | 39.39% |
| Cloud shadow | 68.45% | 45.64% | 54.76% | 37.70% |

The CNN flagged 68.61% of thin-cloud pixels as some form of cloud, up from
66.29% for s2cloudless. It correctly identified 61.75% as thin cloud. It
mistook 4,779,675 shadow pixels for clear sky. This matters when selecting
observations for change detection.

## What the errors look like

![Expert, binary and four-class masks for four validation patches](examples.png)

The first row is the first patch in archive order with more than 5% of each
class. The other rows are the [three baseline examples](../CloudSEN12V1/README.md#examples-worth-inspecting).
The cases were specified before the new predictions were inspected. They
illustrate particular errors and do not represent average performance.

* On ROI_00009, the CNN estimated 67.6% cloud against 64.8% labelled.
  It still confused much of the thick cloud with thin cloud.
* On ROI_07047, the experts marked the whole patch as thin cloud.
  The new model found only 4.3% cloud. On ROI_00626 both models reported
  zero where experts marked 78.8% thin cloud.
* On ROI_00225, the CNN reduced the estimate from 96.0% to 32.6%.
  The expert estimate was 11.7%.

Region IDs are specific to CloudSEN12+. ROI_00009 has no relationship to
the project's Ukrainian site-09.

## How to reproduce the comparison

Follow the [download, training and evaluation guide](../../Guides/CloudSegmentation.md).
The downloader fetched all 9,175 densely labelled training pairs in the
[pinned Level-1C release](https://huggingface.co/datasets/tacofoundation/cloudsen12/tree/f9490f7de11b4f387f72ef800e73ccbb754711de).
The separation checks removed 137 images and the processing-baseline check
removed another 24. The model trained from scratch on 20,131 crops sampled
from 9,014 images at 2,250 locations. Each crop is a 960 m square. The
69,652-parameter network trained for four passes with eight crops per update.
A first attempt with 16 crops was stopped by the Mac memory guard. Training
restarted from scratch in a new directory with the same memory limit.

Only the final checkpoint was evaluated. The comparison uses the original
509-pixel validation group, with five dates per location. It excludes the
larger validation group. No test imagery was downloaded or scored. Results
are for the classifiers alone. The forest model and full screening pipeline
with source masks, buffers and shadow projection remain unchanged.

The [data receipt](data.json) and [training record](training.json) identify
the inputs and final checkpoint. The [per-patch counts](patches.csv) reproduce
the [comparison and confusion matrix](metadata.json). The [evaluation record](evaluation.json)
covers the 535 masks. An [independent check](audit.json) read each saved
mask, verified the grid and exclusions and rebuilt all 16 counts per patch.
See the [example fractions](examples.json) and [test receipt](tests.json).
