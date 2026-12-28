# Cloud detection against AI annotations

The AI comparison covers all 64 [Cloud Review](../Guides/CloudReview.md)
observations from 16 Ukrainian locations and 32 Sentinel-2 products.
It measures agreement with AI judgements. Independent human review is
still pending. The human database checksum was unchanged, with zero
reviews, no lock and no human scores at this checkpoint.

## How the reference was made

The four original AI masks were reused pixel for pixel. For the remaining
60 observations, AI reviewers compared true colour, near infrared and
shortwave infrared across dates without seeing model predictions. The
final AI pass used scene-specific regions and spectral thresholds to
trace boundaries, including cirrus-band context for faint cloud. This
was assisted interpretation. Thresholds chosen for these particular
scenes should stay with the annotation record.

The AI masks were frozen before reading the 192 cached model outputs.
The SHA-256 digest of the ordered observation identifiers and pixel hashes
is `2403702e9441c5de3591a9d305abaf925746b3854583f84a161c193c432dc004`.
The [original packet](../Reviews/CloudReviewV1/packet.json) fixed the
imagery and model identities. All three models used 3,957,959 pixels
from the 10 m grids. The scorer excluded 236,345 uncertain pixels
(5.63%). No pixels were left unlabelled. Each 20 m prediction covered
four reference pixels. This repetition adds no spatial detail.

## Pooled agreement

The positive class combines thick and thin cloud. Clear sky and shadow
form the negative class. The s2cloudless threshold stayed at 0.4.

| Model | Precision | Recall | Cloud F1 | Cloud IoU |
| --- | ---: | ---: | ---: | ---: |
| V1 | 93.18% | 97.47% | 95.27% | 90.97% |
| V2 | 93.96% | 98.65% | 96.25% | 92.77% |
| s2cloudless | 89.95% | 96.35% | 93.04% | 86.98% |

V2 retained the highest cloud F1 when omitting each location in turn
and when omitting each satellite product in turn. These checks measure
sensitivity to this roster. Nearby pixels and repeat observations are
correlated. The AI and detectors used the same imagery and may share
errors, particularly at ambiguous cloud and shadow boundaries.

| Class | Model | Precision | Recall | F1 |
| --- | --- | ---: | ---: | ---: |
| Thin cloud | V1 | 89.91% | 54.15% | 67.59% |
| Thin cloud | V2 | 88.95% | 56.48% | 69.09% |
| Shadow | V1 | 77.10% | 79.03% | 78.06% |
| Shadow | V2 | 70.89% | 92.22% | 80.16% |

V2 detected 97.73% of the AI-labelled thin cloud as cloud, assigning
41.25% of those reference pixels to thick cloud. When excluding both
cloud and shadow, V2 removed 3.29% of AI-labelled clear pixels, compared
with 2.95% for V1. The binary detector has no separate shadow or
cloud-thickness output. No models were tuned. Forest evaluation,
production screening and the previous CloudSEN12+ results remain separate.

## Local verification and next step

Keep `Datasets/CloudSEN12/segmentation-v2/ua-ai-reference-v1/` local.
Its `report/Cloud-benchmark.html` opens on aggregate results and offers
the full sample and the new 60 separately. Keep the AI annotation
viewer and detailed exports closed during independent human review.
The local `report/README.txt` gives the replay commands. Preserve
`reference/`, `benchmark/`, `audit/` and the original four drafts.

An independent recount used GeoTIFFs and four interleaved subgrids.
All 192 comparisons, 114 result groups, 48 omission checks and 1,254
CSV records matched. A fresh replay reproduced every geospatial file,
the CSV and the JSON exactly. Offline browser checks covered 192
previews, all 64 overlays and both sample options.

The next independent check is the [human review](2026-12-23-cloud-review.md).
Preserve its database and wait for the reviewer's explicit decision on
locking. Do not import the AI annotations or treat them as human evidence.
