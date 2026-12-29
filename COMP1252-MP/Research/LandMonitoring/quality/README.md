# East Anglia · automated versus manual quality checks

**29 December 2026 · [Tool guide](../../../Docs/Guides/FieldQuality.md) · [Original paper rehearsal](../rehearsal/README.md)**

The tool matched the manual visit allocation in **4 of 4** paper cases with new quality evidence. The ordinary plan before that review matched **2 of 4**. The difference was a single exchange of the second farm slot. On real Sentinel-2 classification data the tool and a separate desk reading agreed on **12 of 12** box and deadline combinations. Only **2** combinations supported a current three-date comparison.

**Keep these checks inside the existing planning process.** The prototype can prefill the evidence behind a decision. The manual comparison was performed by AI on a worksheet. No adviser was timed, no ground visits occurred and the better destination remains unknown.

## 1 · Did the tool reach the same visit choices?

The benchmark loads the [recorded ordinary and manual choices for reader C](../rehearsal/allocations.csv) for scoring. The planner receives the ordinary slot assignments, permissions and [synthetic SCL grids](../../../Solutions/field_quality_demo.py). It receives no manual verdict. The rule was designed with knowledge of the rehearsal. This is a regression check on known examples.

| Case | Quality evidence from the tool | Ordinary | After manual review | Automated proposal |
| --- | --- | --- | --- | --- |
| F2 · Narrow strip | 50 nominal cells. None remains after excluding the edges. | Second | No slot | No slot |
| F3 · Low spot | Last eligible target 7 July, 21 days old. The latest target is cloud-covered. | No slot | Second | Second |
| F4 · Patch | Two files give one pass and one observation date. | First | First | First |
| L3 · Western extension | Nine shadow cells in the reference. No reliable repeat comparison. | First | First | First |

F4 and L3 are in different teams. A voluntary check can proceed for an independent reason while an image inference is held. Carry F2 forward for human follow-up. The ordinary harvest reply, historic class review, tenant dispute and correction remain contextual decisions. The four committee scenarios remain outside this private tool. None of those eight cases earns a satellite score.

## 2 · Does automation reproduce a separate reading of actual masks?

I selected the [three existing coarse probes](../05-observation-audit.md) for a limited engineering test. Each test box is 200 × 100 m, aligned to a native 20 m grid, near one probe. These are artificial boundaries, unrelated to identified holdings. Each box contains 50 cells, 24 after trimming, with distinct 3 × 3 target and reference blocks. This common geometry is one simple test repeated across deadlines. Narrow, holed, partially observed and shifting examples are tested separately in software.

- **Sources.** The [Earth Search catalogue](https://earth-search.aws.element84.com/v1) provided Level-2A asset links and datatake metadata. The [public COG archive](https://registry.opendata.aws/sentinel-2-l2a-cogs/) supplied 32 SCL files, about 68 MiB. The [July](july.csv) and [April](april.csv) inventories record identifiers, time stamps and SHA-256 digests. I kept the common UTM 31N grid, using tile 31UCU and its overlapping 31UCT neighbour for EA2. Cross-zone duplicates were excluded without resampling.
- **Selection.** Start with 15–28 July 2025. All six box assessments lacked usable triples. I then added one fixed spring window, 1–14 April 2025, to challenge the tool under other conditions. Both windows are reported in full. Deadlines are the end of day seven and day fourteen UTC. Catalogue creation approximates availability. Earlier dates outside each window are unknown. Nearby boxes share scenes and the two deadlines overlap.
- **Reference.** A separate AI session received [worksheets](manual_packet.py) containing only the target and reference cell codes, dates, tile IDs and pass identities. It applied the published rules without seeing the tool output or running an analysis script. I transcribed the [desk results](desk.csv). The worksheet extractor addresses fixed raster windows directly. It does not call the tool's polygon reader or quality calculation. Both methods use the same underlying SCL labels. Neither can independently verify clouds on the ground.
- **Decision.** Use the latest eligible pass, with three distinct UTC days in 14 days, latest no older than seven days and both blocks clear on the same three looks. Only SCL 4 and 5 qualify here. Report class 3 shadow separately. See [Copernicus classification](https://sentiwiki.copernicus.eu/web/s2-processing) and [tile limitations](https://sentiwiki.copernicus.eu/web/s2-products).

| 2025 deadline | EA1 last clear target | EA2 last clear target | EA3 last clear target | Default eligible | Allow older clear set¹ |
| --- | --- | --- | --- | --- | --- |
| 7 April | 7 Apr | 7 Apr | 5 Apr | EA1 and EA2 | EA1 and EA2 |
| 14 April | 10 Apr | 10 Apr | 10 Apr | None | All three |
| 21 July | Unknown | Unknown | 18 Jul | None | None |
| 28 July | Unknown | 28 Jul | 28 Jul | None | None |

¹ In these fixed blocks, accept the last three paired days if the newest usable one is within seven days, even when a later pass was obscured. This raises coverage from **2/12 to 5/12**. On 14 April, 10 April provided the last usable evidence. The later cirrus view could hide a new change. Retain the stricter rule and show older evidence as history.

| Agreement check | Result | Important limitation |
| --- | ---: | --- |
| Geometry and room for both blocks | 12/12 | Same shape each time |
| Clear target dates including last clear | 12/12 | Unknown means no clear look in this window |
| Files, passes and distinct days | 12/12 | At EA2 on 28 July, 16 files gave eight passes and seven dates |
| Latest and historical shadow, disputed flags and conflicting dates | 12/12 | All latest shadow counts were zero. One earlier confirmed SCL flag and 18 disputed cells tested the history. |
| Paired clear dates and final eligibility | 12/12 each | Two eligible and ten unavailable. No measure of crop change accuracy. |

Two instructive failures occurred. At EA2 on 21 July one overlapping tile classified both blocks as shadow and the second disagreed on all 18 cells. They remained unknown. At EA3 on 28 July the target was clear but the reference was obscured. A clear target alone cannot settle that comparison.

## 3 · Effort and reproducibility

Five warm local runs over all twelve assessments took **0.273, 0.237, 0.246, 0.264 and 0.243 seconds**. Median **0.246 seconds** for the whole batch. This includes loading the local manifests, reading raster windows and computing recommendations. It excludes network transfer, source verification, warm-up, report rendering and human review. The complete guarded benchmark took 2.31 seconds including warm-up, five timed batches and output, with 101.09 MiB worker high-water memory on one CPU worker. These are local measurements. No manual speed-up ratio can be calculated.

The saved local benchmark is in `Datasets/LandMonitoring/east-anglia-v1/benchmark/index.html`. It links to four deadline reports, the paper exercise and `comparison.json`. From `COMP1252-MP` in the project environment, the following commands reproduce the checks with a new output path. Preparation uses pyproj. Only the first command needs the internet on a new checkout. Omit `--download` when the inputs are already present. Each of 32 files is capped at 8 MiB and verified against its saved digest.

```sh
nice -n 10 python -B Research/LandMonitoring/quality/prepare.py --folder Datasets/LandMonitoring/east-anglia-v1/inputs --download
python -B Research/LandMonitoring/quality/benchmark.py --folder Datasets/LandMonitoring/east-anglia-v1/inputs --output Datasets/LandMonitoring/replay-01
```

To generate an unscored local worksheet for a reviewer, run the following from the same folder. Repeat with `--period july` and a new output path. Each nine-character string contains row-major SCL values, with a and b for 10 and 11. Keep the reviewer separate from the scored outputs. The archived desk CSV uses day numbers within each period, blanks for no dates and sums disputed shadow cells once per pass.

```sh
python -B Research/LandMonitoring/quality/manual_packet.py --period april --folder Datasets/LandMonitoring/east-anglia-v1/inputs --output Datasets/LandMonitoring/review-april-01
```

For a real workflow comparison, use unseen examples, alternate manual and prefilled order, give both reviewers the same source and deadline, and time every lookup, correction and follow-up. Check both the chosen and displaced sites independently. Preserve the protected checks and record whether the extra comparison fits the available minutes. This is the missing evidence for a labour-saving or field-benefit claim.

Contains modified Copernicus Sentinel data 2025. [Source notice](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice).
