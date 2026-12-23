# Site-09 and the Ukrainian forest pilot

**The June comparison survives all three cloud checks.** Across the full
640 m square on both **1 June and 21 June 2018**, s2cloudless, V1 and V2
flagged zero cloud. V1 and V2 also predicted zero shadow. The pink opening
visible on 21 June remains visible after applying any of the three masks.

Keep **4 June** out of the before-and-after pair. The models agree on the
target itself, but the nearby control falls in a dark area that V2 labels
entirely as shadow. The date also fails the original quality checks.

![Site-09 RGB and three model masks alongside original quality flags. The June endpoints have clear masks. The north-east control is in predicted shadow on 4 June.](site-09.png)

## What happened on 4 June?

The target covers 120 pixels and the comparison area in the north-east
covers 144. Each context includes its central area and the required margin.
Counts use the original 10 m grid. A 20 m model decision covers four of
these pixels. Only the portion inside each boundary counts.

| Area | Pixels | s2cloudless cloud | V1 cloud | V1 shadow | V2 cloud | V2 shadow | Original QA flags |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Whole crop | 4,096 | 356 | 444 | 1,060 | 484 | 1,204 | 1,652 |
| Target | 120 | 0 | 0 | 0 | 0 | 0 | 0 |
| Target with margin | 289 | 0 | 0 | 1 | 0 | 4 | 2 |
| Control | 144 | 0 | 0 | 92 | 0 | 144 | 32 |
| Control with margin | 256 | 0 | 0 | 196 | 0 | 256 | 108 |

All cloud predicted by the CNNs on 4 June was thick. The original screen
caught two cloud-buffer pixels in the target margin. It flagged 108
pixels at risk of shadow in the control context. Those risk flags are
a separate heuristic. The s2cloudless classifier alone has no shadow class.

The [original review](../ValidationSite09V40/decision.json) places the
observed optical change **after 1 June and by 21 June**. The earlier land
cover and stability of the control remain unresolved. These cloud checks
cannot establish deforestation or supply forest validation labels.

## Where do the models disagree?

* **16 July** is useful for checking shadows. V2 put all 144 control
  pixels in shadow and V1 put 88 in shadow. The original screen passed
  the control. In contrast, it flagged 15 pixels in the target context
  through its cloud buffer, where V2 predicted clear throughout.
* **26 July** is useful for checking thin cloud. In the target, V2 called
  120 of 120 pixels thin cloud and V1 called 23. s2cloudless flagged no
  target pixels. The original review described a faint opening through
  a veil. Its full quality screen flagged the whole crop, including
  the Sentinel-2 product cloud mask.
* **17 May** shows why the cloud total and the class split both matter.
  All models marked the full crop as cloud. V1 called 12.2% thin and
  V2 classified the entire crop as thick.

## All 13 site-09 observations

Percentages use all 4,096 pixels in each crop. The final column is the
union of the original cloud, 60 m buffer, shadow-risk and haze-risk flags.
The orange cloud in the QA panel includes the product mask. The separate
s2cloudless column uses only its raw probability at the 0.4 threshold.

| Date in 2018 | s2cloudless cloud | V1 thick | V1 thin | V1 shadow | V2 thick | V2 thin | V2 shadow | Original QA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 7 May | 0.4% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 6.3% |
| 10 May | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| 17 May | 100.0% | 87.8% | 12.2% | 0.0% | 100.0% | 0.0% | 0.0% | 100.0% |
| 22 May | 83.0% | 65.3% | 0.0% | 0.0% | 61.9% | 0.0% | 0.0% | 96.0% |
| 30 May | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| 1 Jun | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| 4 Jun | 8.7% | 10.8% | 0.0% | 25.9% | 11.8% | 0.0% | 29.4% | 40.3% |
| 21 Jun | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| 16 Jul | 19.7% | 23.2% | 0.0% | 27.5% | 19.2% | 0.0% | 31.5% | 38.1% |
| 21 Jul | 63.9% | 42.6% | 0.0% | 0.0% | 41.4% | 0.0% | 0.0% | 88.2% |
| 26 Jul | 22.8% | 0.0% | 91.2% | 0.0% | 0.0% | 100.0% | 0.0% | 100.0% |
| 31 Jul | 0.0% | 0.0% | 0.0% | 1.3% | 0.0% | 0.0% | 1.5% | 0.0% |
| 5 Aug | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

## Wider Ukrainian comparison

This covers **149 observations at 14 locations** from 38 Sentinel-2
products in 2018 and 2019. The other locations are the 13 reviewed
training sites. Their 26 selected before-and-after observations are
a subset of their 136 observations. The selection already favoured
clear dates. Repeated dates and neighbouring pixels are correlated.

| Selection | s2cloudless cloud | V1 cloud | V2 cloud | V1 shadow | V2 shadow | All three agree on cloud or non-cloud |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Site-09, 13 dates | 22.96% | 25.63% | 25.72% | 4.21% | 4.80% | 89.81% |
| Other sites, all 136 observations | 18.28% | 19.62% | 20.96% | 3.48% | 4.63% | 93.52% |
| Other sites, 26 selected endpoints | 0% | 0% | 0% | 0.08% | 0.11% | 100% |

Cloud combines thick and thin. Shadow counts as non-cloud for binary
agreement. At the other sites, V2 classified 2.49 percentage points less
area as clear than V1. Of the pixels V1 considered clear, V2 assigned
5,904 to thin cloud and 6,152 to shadow. Across those 136 observations,
V1 and V2 agreed on the exact four-class prediction 95.49% of the time.

For the 13 selected training pairs, excluding any pixel flagged on
either date would remove 112 pixels with V2 and 88 with V1. **All were
outside the 2,791 reviewed training pixels.** This checks direct overlap.
Nearby masked pixels could still affect a model that uses spatial context.

## Interpretation and verification

Use V2 to highlight areas for review alongside the existing screen.
The Ukrainian crops lack independent cloud and shadow labels, so these
numbers measure cover and agreement. They cannot tell us whether V2 is
more accurate. On [expert-labelled CloudSEN12+ validation data](../CloudSegmentationV2/README.md),
V2 gained shadow recall but lost precision. A useful next check would be
independent, model-blind cloud and shadow annotation of a separate sample
including dark forest, cloud edges and clear dates.

The [offline guide](../../Guides/UkraineClouds.md) describes the inputs
and commands. All raw s2cloudless probabilities matched the archived
observations. The [audit](audit.json) independently checked the counts
on 610,304 crop pixels and all 201 region rows, including the extra
site-09 regions. See the [per-observation counts](observations.csv),
[model identities and totals](results.json), [figure record](figure.json)
and [test results](tests.json).
