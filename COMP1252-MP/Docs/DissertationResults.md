# Sentinel-2 forest clearing in Ukraine

## Results

Visual inspection of Sentinel-2 images placed a persistent change in vegetation at site-09 within a 20-day interval. The imagery left the earlier land cover uncertain. No held-out pair met the criteria for a confirmed forest-to-clearing transition and a stable forest control. Model performance at new locations remains unknown.

### Training fit

The audit of Ukrainian forest annotations identified 3,911 distinct events. Geographic allocation placed 416 groups in training, 91 in validation and 94 in testing. Of 28 training candidates examined, 13 pairs from distinct groups passed review. Each pair covered 640 × 640 m. Clearing interiors contributed 151 labelled pixels and stable forest contributed 2,640. Together these accounted for 5.24% of the 53,248 training pixels. The remaining 50,457 had no assigned class.[^1]

**Table 1. Pooled scores on reviewed training pixels at a fixed threshold of 0.5.** Intersection over union (IoU) refers to clearing within these regions.[^2]

| Training updates | Precision | Recall | F1 | IoU |
| --- | ---: | ---: | ---: | ---: |
| 0 | 0.054 | 1.000 | 0.103 | 0.054 |
| 26 | 0.054 | 1.000 | 0.103 | 0.054 |
| 416 | 1.000 | 1.000 | 1.000 | 1.000 |
| 832 | 1.000 | 1.000 | 1.000 | 1.000 |
| 1,664 | 1.000 | 1.000 | 1.000 | 1.000 |

At initialisation, the 2,545-parameter convolutional network classified every reviewed pixel as clearing. Recall was already 1.000 despite 2,640 false positives. At the final checkpoint all 151 clearing pixels and 2,640 stable pixels were classified correctly. Recalculating the results from saved outputs reproduced all five checkpoints. The small, selected sample and the exclusion of uncertain edges limit what the fit can establish about new sites or complete clearing boundaries.

### Held-out evidence

Four of the first five validation candidates had fewer than four interior pixels. Earlier forest was uncertain in the fifth. A subsequent search across seven further groups identified 65 possible Sentinel-2 pairs. Five groups had two Tier 1 Landsat references. Local inspection found obscured ground, mixed boundaries or insufficient evidence of prior forest in every pair. Two groups with a Tier 2 earlier reference remained at the metadata stage.[^3]

## Timing of visible change

At site-09 a pale, hooked opening appeared after 1 June and by 21 June 2018. Seven of the 13 local Sentinel-2 observations passed quality checks across both the target and control, including their margins. On 4 June the target itself was clear, but two pixels in its required margin lay within the cloud buffer. This prevented the intermediate observation from narrowing the interval.[^4]

![Two Sentinel-2 views of the same site. A pale hook appears near the centre of the right image.](Reviews/ValidationSite09ReviewV39/packet/target-rgb-plain.png)

*Figure 1. Site-09 on 1 and 21 June 2018. Both views use 10 m pixels and the same reflectance range of 0 to 0.30. The opening crosses both target interiors.*

The opening was visible in Landsat imagery on 30 July and in Sentinel-2 imagery on 31 July and 5 August. Two AI readings made without model predictions agreed on the visible change. The second reviewer had no access to the first interpretation. Neither reading established earlier forest or stable forest throughout the control. Harvest of a managed strip remains plausible. The readings share the same image evidence and provide no independent field confirmation.[^5]

At Area B the lower opening expanded after 6 July and by 31 July 2018 and persisted on 10 August. Pale ground was already present on 6 July. The 25-day interval therefore describes expansion of an existing opening. Neither case establishes the date of felling.[^6]

## Conclusion

The pilot demonstrated that repeated observations can bound a visible change even when its land-cover class remains uncertain. With no approved held-out labels, precision, recall, F1, IoU and timing error at unseen locations cannot be estimated. Evaluation requires dated evidence of prior forest and stable controls at independent locations, followed by a label lock before prediction. Until then, the evidence supports neither an estimate of forest area lost nor a claim of operational detection accuracy.

[^1]: K. Isaienkov et al., “Deep Learning for Regular Change Detection in Ukrainian Forest Ecosystem With Sentinel-2,” *IEEE JSTARS* 14 (2021), 364–376. [Original study](https://doi.org/10.1109/JSTARS.2020.3034186). [Project annotation audit](../Datasets/AnnotationAudit/v1/audit_report.md) and [training selection](Guides/CuratedPilot.md).
[^2]: [Training verification](Reviews/Validation2019ScreenV27/checks/training_verification/report.md) and [V40 reproduction](Reviews/ValidationSite09V40/results.json).
[^3]: [Initial validation review](Guides/ValidationPilot.md), [seven-group comparison](Reviews/ValidationSite09V40/comparison/comparison.json) and [review register](Reviews/ValidationSite09V40/exposure.json).
[^4]: [Site-09 observation record](Reviews/ValidationSite09V40/decision.json) and [quality checks](Reviews/ValidationSite09V40/timeline/case.json). Figure 1 uses the archived Sentinel-2 comparison.
[^5]: [First interpretation](Reviews/ValidationSite09ReviewV39/visual_review.md) and [second reading](Reviews/ValidationSite09V40/second-review.md).
[^6]: [Area B July review](Reviews/ValidationJulyVisualV19/visual_review.md) and [August follow-up](Reviews/ValidationPersistenceV20/visual_review.md).
