# Detecting thin cloud and cloud shadow

**Retraining improved thin-cloud F1 from 56.52% to 60.33% and shadow F1
from 54.76% to 63.49%.** The largest change was in shadow recall. The new
model found nearly two thirds of shadow pixels. More clear pixels were
incorrectly marked as shadow, so the cost of rejecting useful imagery still
needs checking on the target forest sites.

## How well did each CNN identify the two classes?

All scores below use the same 137,918,784 valid expert-labelled pixels from
535 CloudSEN12+ validation patches at 107 locations. Each point of comparison
uses the same 20 m decision grid and original 10 m labels.

| Class and measure | Original CNN (V1) | Retrained CNN (V2) | Difference in points | 95% interval for difference |
| --- | ---: | ---: | ---: | ---: |
| Thin cloud precision | 52.11% | 54.57% | +2.46 | −0.04 to +5.01 |
| Thin cloud recall | 61.75% | 67.46% | +5.71 | +1.16 to +10.32 |
| Thin cloud F1 | 56.52% | 60.33% | +3.81 | +0.87 to +6.91 |
| Shadow precision | 68.45% | 62.16% | −6.29 | −8.88 to −3.87 |
| Shadow recall | 45.64% | 64.88% | +19.24 | +16.49 to +22.30 |
| Shadow F1 | 54.76% | 63.49% | +8.73 | +6.23 to +11.31 |

The paired intervals resample whole regions, keeping all five dates and
both models together. The thin-cloud precision interval includes zero.
Both F1 intervals are above zero. This describes variation across sampled
locations for one training run. It does not establish accuracy in Ukraine.

The main practical question for change detection is which pixels could
pass through the screen as clear sky. The share of true shadow pixels
called clear dropped from 38.86% to 20.47%. For thin cloud it dropped
from 29.85% to 18.58%. In the other direction, the share of genuinely
clear pixels labelled shadow rose from 1.69% to 3.59%. Across all
non-clear predictions, that false alarm rate rose from 7.51% to 10.02%.

The [paired mask audit](audit.json) found 1,627,415 newly correct thin-cloud
pixels and 775,450 that V1 had correct and V2 missed. For shadow the
corresponding counts were 2,543,175 and 176,469. Neighbouring labels are
correlated. They are not independent observations.

## How do the three models compare for cloud detection?

s2cloudless only flags cloud. It has no separate thin-cloud or shadow
prediction. For this comparison either CNN cloud class counts as cloud.
Clear and shadow count as non-cloud. The original s2cloudless cut-off of
0.4 remains fixed.

| Measure | s2cloudless | V1 | V2 |
| --- | ---: | ---: | ---: |
| Cloud F1 | 81.22% | 83.73% | **86.78%** |
| Precision | 84.55% | 87.12% | 87.28% |
| Recall | 78.15% | 80.60% | 86.29% |
| Intersection over union | 68.38% | 72.02% | 76.65% |
| Accuracy | 86.37% | 88.19% | 90.09% |
| Thin-cloud pixels flagged as any cloud | 66.29% | 68.61% | 78.94% |
| Thick-cloud pixels flagged as any cloud | 82.92% | 85.42% | 89.25% |
| Shadow pixels incorrectly flagged as cloud | 20.83% | 15.50% | 14.66% |
| Clear pixels incorrectly flagged as cloud | 6.61% | 5.83% | 6.44% |
| Mean absolute cloud-cover error | 11.55 pp | 9.64 pp | **8.03 pp** |
| Mean signed cloud-cover error | −2.86 pp | −2.83 pp | −0.43 pp |

Cover errors are in percentage points (pp), measured per patch. V2 reduced
mean absolute error by 16.7% against V1 and 30.5% against s2cloudless.
It improved this measure in 69 of 107 locations against V1 and 79 against
s2cloudless. Its mean absolute error was higher in the remaining locations.

## What changed?

The starting weights came from [V1](../CloudSegmentationV1/README.md).
We fine-tuned the network for four more epochs using 20,131 original
crops and 20,194 wider views of the same 9,014 training images. The new
loss puts more weight on thin cloud and shadow and rewards overlap with
the expert masks. At prediction time V2 combines three spacings and a
horizontal reflection. Training, primary inference and a diagnostic
single-view pass were fixed before evaluation.

| Measure | V1 | Retrained, native view only | V2 combined views |
| --- | ---: | ---: | ---: |
| Thin cloud F1 | 56.52% | 58.77% | 60.33% |
| Shadow F1 | 54.76% | 60.01% | 63.49% |
| Four-class accuracy | 80.01% | 81.96% | 82.67% |
| Macro F1 | 70.08% | 73.19% | 74.67% |
| Mean intersection over union | 55.93% | 59.66% | 61.31% |
| Mean absolute cloud-cover error | 9.64 pp | 7.97 pp | 8.03 pp |

The single-view comparison shows a gain from retraining alone. Combining
views improved both target F1 scores further, with a small increase in
cover error. These results do not isolate the individual effects of the
new training views, extra epochs or loss weights.

## Where does V2 still fail?

![Expert masks, s2cloudless, V1 and V2 on five validation patches](examples.png)

These cases deliberately include difficult scenes. Four were fixed in
the [earlier comparison](../CloudSegmentationV1/README.md#what-the-errors-look-like).
ROI_03846 is the patch with the highest labelled shadow fraction. The
[exact fractions](examples.json) are available alongside the figure.

* On ROI_07047 the expert labelled every valid pixel thin cloud. V2
  detected 26.4% cloud compared with V1's 4.3%. Most of it still went
  undetected. On ROI_00626 all three models missed 78.8% cloud cover.
* On ROI_03846 the experts marked 69.1% shadow. V2 marked just 3.1%
  shadow and misclassified much of the rest as cloud.
* On ROI_00225 the cloud estimate rose from V1's 32.6% to 78.9% against
  an expert value of only 11.7%. Higher recall can cost useful observations.

## Reproduce and inspect

See the [run guide](../../Guides/CloudSegmentationV2.md), [view counts](views.json),
[training record](training.json), [evaluation record](evaluation.json) and
[full comparison](metadata.json). The [per-patch counts](patches.csv) reproduce
the comparison without imagery. The [tiling check](tiling.json) used a synthetic
input. The [test receipt](tests.json) covers the complete project suite.

The existing validation set informed the research question. It was reused
for comparison without tuning the model on these labels. No final test
imagery was loaded. The cloud classifiers were scored separately from the
full forest screen, product masks, buffering and shadow projection. The
production policy and the site-09 decision are unchanged.
