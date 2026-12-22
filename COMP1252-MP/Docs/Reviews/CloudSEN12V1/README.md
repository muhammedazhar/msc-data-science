# How well does the existing detector measure cloud cover?

On 535 expert-labelled [CloudSEN12+](https://huggingface.co/datasets/tacofoundation/cloudsen12/blob/f9490f7de11b4f387f72ef800e73ccbb754711de/README.md)
validation patches, the existing s2cloudless classifier detected **78.15% of
cloud pixels**. The mean absolute error in cloud cover was **11.55 percentage
points per patch**. Thin cloud was easier to miss than thick cloud.

## Cloud cover per patch

The average expert estimate was 37.69% cloud and the detector averaged
34.83%. The mean difference of −2.86 percentage points hides errors in both
directions. The median absolute error was 5.62 points. The 90th percentile
was 31.17 points, with linear interpolation between adjacent ranks.

| Detector minus expert cover | Patches |
| --- | ---: |
| At least 10 percentage points too low | 120 |
| Less than 10 points apart | 348 |
| At least 10 percentage points too high | 67 |

These bands describe the errors. They do not change the project's image
acceptance rules. Each patch has equal weight and uses the same valid pixels
for both estimates.

### Examples worth inspecting

| CloudSEN12+ region and date | Expert cover | Detector cover | Reason for inclusion |
| --- | ---: | ---: | --- |
| ROI_07047, 20 June 2019 | 100.00% | 3.02% | Largest underestimate |
| ROI_00626, 14 April 2020 | 78.75% | 0.00% | Highest expert cover among estimates below 1% |
| ROI_00225, 26 March 2019 | 11.69% | 95.96% | Largest overestimate |

All cloud in these three examples was labelled thin. An image that looks
clear to the detector can still contain considerable thin cloud. The region
IDs belong to CloudSEN12+ and have no link to project site numbers.

## Pixel classification

At the project's existing probability threshold of 0.4, precision was
**84.55%**, recall **78.15%**, F1 **0.8122**, intersection over union
**0.6838** and accuracy **86.37%**. The scores pool 137,918,784 valid
10 m labels. Each 20 m prediction covers four label pixels.

| Expert label | Pixels scored | Flagged as cloud | Fraction flagged |
| --- | ---: | ---: | ---: |
| Thick cloud | 37,083,586 | 30,751,370 | 82.92% |
| Thin cloud | 14,929,262 | 9,896,743 | 66.29% |
| Clear | 73,606,400 | 4,867,812 | 6.61% |
| Cloud shadow | 12,299,536 | 2,561,535 | 20.83% |

Both cloud classes count as positives. Shadows are negatives for cloud
detection and can still make a forest observation unsuitable. The detector
found 40,648,113 cloud pixels, missed 11,364,735, correctly rejected
78,476,589 non-cloud pixels and raised 7,429,347 false alarms. Thin cloud
accounted for 44.28% of the misses. Thick cloud accounted for more misses
in absolute terms because it was more common.

## Scope and checks

* All 535 high-quality 509 × 509 validation patches were scored, with five
  dates at each of 107 locations. The 2,000-pixel group and the training
  and test sets were excluded. There are no Ukrainian locations here.
  Repeated dates and neighbouring pixels are correlated.
* The 512 × 512 files have three zero-filled rows at the bottom and three
  columns on the right. All 1,638,705 padded pixels carried clear labels.
  Requiring complete, valid 2 × 2 model cells excluded 2,328,256 labels in
  total, including padding and other invalid inputs. No labels were missing.
* Independent checks matched the valid label counts for every image. Using
  all 13 bands and letting s2cloudless select its ten inputs reproduced the
  flagged counts for the three examples. The compact report also reproduces
  from [per-patch counts](patches.csv) without downloading any imagery.
* The [run record](metadata.json) identifies the source, weights, software,
  threshold and metrics. See the [test receipt](tests.json), [resource
  record](resources.json) and [reproduction guide](../../Guides/CloudSEN12.md).

These results apply to the classifier on pre-aligned Level-1C patches.
They do not establish performance for site-09, forest change detection,
or the full screen with product masks, buffers, haze and projected shadows.
No model or threshold was fitted here. For a follow-up, use separate training
locations to improve thin-cloud detection, check false alarms on clear and
shadow pixels, and keep the test split for a final comparison.
