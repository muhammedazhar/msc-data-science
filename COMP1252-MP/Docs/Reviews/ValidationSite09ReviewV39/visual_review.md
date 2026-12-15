# Site-09 | Model-blind Stage 3 review

**Retain for independent class review.** A hooked opening appears between
the two June observations and remains visible in late July. The same
control looks continuously vegetated across four dates. This is one
assistant assessment of one previously exposed validation group. No
forest-model output was used. The earlier V36 assessments were available.

## Plain observations

![June target in its full 640 m crop](packet/target-rgb-plain.png)

On 1 June the central strip is dark and joins the larger dark block to
the north-east. A small greener patch lies on the inside of the bend.
On 21 June a pink-brown band curves across the top, down the east side
and back towards the lower left. The western notch remains vegetated.
The diagonal road and adjacent field boundaries align on both dates.
A narrow bright area farther east is separate from the nominated change.

![Same north-eastern window on four dates](packet/control-rgb-plain.png)

On 2 May the upper block is mottled green. The entire window looks
brighter and less distinct on 7 May. Both June views are darker and
similar to each other. The lighter field at the bottom remains outside
the upper block. No localised opening appears within it.

## Fixed outlines

![Target and eroded interior](packet/target-rgb-outlined.png)

The change follows the yellow 120-pixel target, including both white
components of the 49-pixel eroded interior. Neither component has an
equivalent pale opening on 1 June. The southern tip is less distinct
and the field-facing edges are mixed. The cyan context is for checking
surroundings. The separate 141-pixel cumulative reference is unchanged.

![Whole control and context](packet/control-rgb-outlined.png)

The entire yellow square at zero-based row 2, column 46 stays within
one forest-like block. The lighter southern field remains outside the
cyan 16 × 16 context. Neither the slight mottling in the north-west
nor the broad 7 May brightening forms a persistent break across the
12 × 12 square. The 17 and 22 May cloud exclusions remain in force.

## Vegetation response

![June target index and change](packet/target-ndvi.png)
![Control index across May and June](packet/control-ndvi.png)

The packet uses RGB reflectance 0 to 0.30 and NDVI −0.1 to 0.9.
The change panel shows 21 June minus 1 June on a scale of −0.5 to +0.5.
These ranges also clarify the missing dash glyphs in the archived titles.

| Region | Pixels | 1 June median | 21 June median | Median pixel change | Pixels decreasing |
| --- | ---: | ---: | ---: | ---: | ---: |
| Target | 120 | 0.820 | 0.376 | −0.431 | 120 |
| Eroded interior | 49 | 0.816 | 0.330 | −0.483 | 49 |
| Control | 144 | 0.817 | 0.802 | −0.016 | 141 |
| Control context | 256 | 0.822 | 0.807 | −0.015 | 251 |

Control medians were 0.739 on 2 May and 0.658 on 7 May. The May change
extends beyond the square and reverses by June. In June even the control
shows many small declines. The much larger, spatially concentrated
decline along the hook supports the visible opening. The counts alone
cannot distinguish land-cover classes. No NDVI threshold was applied.

## Persistence and uncertainty

After the Sentinel-2 views I inspected both [V36 Landsat boards](../ValidationStage1SearchV35/candidates/site-09/alternate-optical-v36/review.json)
in plain then outlined order. The 27 May image shows a dark strip with
a pale patch by the western notch. The 30 July view shows a broad pale
bend in the same place, 39 days after 21 June. This supports persistence
at the scale of the opening. Pan-sharpened 15 m sampling and 30 m
multispectral data cannot settle the exact 10 m boundary. The control
remains in a dark block, with tonal variation towards its lower edge.
The [annual radar evidence](../ValidationStage1SearchV35/candidates/site-09/radar-alternate-v36.json)
also supports forest across the alternate context in 2017–2019.

Illumination or seasonal change alone would poorly explain the sharp
bend, the interior response and the later opening. Management of a
vegetated strip beside fields remains possible. Earlier canopy type,
individual mixed pixels and the cause of change remain uncertain.

**Provisional optical bracket (1 June, 21 June] 2018** applies to the
newly visible opening in these observations. The May Sentinel-2 views
were restricted to the control. No exact felling date, first-visible
deforestation label, permanence or accuracy follows. Keep the whole
square and target pending independent class review. No labels were
exported or locked. Both May baselines refer to this same location.
