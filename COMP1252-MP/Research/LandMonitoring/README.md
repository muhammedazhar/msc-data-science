# Satellite land monitoring · product research

**[Direct Sentinel-1 processing and benchmark](grd/README.md)** · Day-end coverage rose from 2 to 7 of 12. Next morning stayed at 8 of 12, including one Microsoft fallback. Two hours of added radar delay left 8 supported reviews against 5 previously.

**[Morning radar results and delivery measurements](delivery/README.md)** · At 08:00 UK time, Microsoft and the direct UK archive together supported six extra radar reviews across two passes with suitable references. Historical file times give an estimate. The proposed field trial needs actual receipts.

**[Free data acquisition and replay](acquisition/README.md)** · [Run the pipeline](../../Docs/Guides/LandAcquisition.md). Two of twelve comparisons were supported on time. Radar pairs for six other assessments missed the archive cut-offs.

**[Read the final recommendation](decision.md)** · [Print the field sheet](field-card.md) · [12 verified loops](overnight.md) · [Interactive exercise](field-round.html) · [45-minute rehearsal](09-rehearsal.md)

**[Automated field checks · benchmark](quality/README.md)** · [Run the tool](../../Docs/Guides/FieldQuality.md). It reproduced four recorded slot decisions. Two of twelve public box assessments supported a current comparison. Human effort remains unmeasured.

**[East Anglia paper rehearsal · results](rehearsal/README.md)** · The extra evidence moved one inspection from a narrow strip to a cloud-obscured low spot. Manual review of the same information produced identical allocations. No field outcome was observed. Try the four quality checks in the existing workflow before building a separate service.

**Decision at the end of [loop 12](rounds/12.md).** All 12 loops are complete. Rehearse one optional field check in East Anglia, using a dated comparison that can be withdrawn. Keep the ordinary route if it cannot be revalidated. Hold commercial release and new model work until an independent trial shows the improvement justifies the cost.

## What I would build

**Help someone decide where their next two hours in the field will do the most good.** Start with a single paper comparison for one optional check on a scheduled visit. Show the alternative it would displace, the part of the change that work records do not explain, any gaps and the deadline. Confirm the version before changing plans. Keep the original visit if there is no useful choice.

A farmer might recognise a planned cut in seconds. A steward might use the same style of comparison to request an independent inspection of a woodland opening. A lawmaker needs a separate, representative estimate to decide where extra support would help. Keep those three decisions connected by the quality of the evidence and separated by permission.

**Start discovery in East Anglia and challenge that choice in Maharashtra.** Test unexpected changes in broad vegetation cover against routine harvest first. No commercial launch recommendation yet. No partner, customer interview, contract, live product accuracy or willingness to pay has been established. The suggested service, scores, prices and demonstrations are design hypotheses.

### Try it in two minutes

Open [field-round.html](field-round.html) from the local checkout in a browser. It works without a server, account or network. The local fonts come from [Cloud Review](../../Solutions/cloud_fonts/README.md). All scenarios are fictional.

1. In **Farmer**, mark work as planned. Then hide the comparison area. The service can accept context while holding back a satellite conclusion.
2. In **Landowner**, dispute the boundary. A real system should pause the recommendation and protect the operator's information.
3. In **Lawmaker**, remove the independent checks of cloud-obscured land. The apparent precision of a single number disappears. Try different thresholds for extra support.

## Findings that changed the proposal

| Earlier idea | What challenged it | Revised decision |
| --- | --- | --- |
| Build a better vegetation map | [Cropwise](https://help.eu.cropwise.com/hc/en-gb/articles/53629674988051-Frequently-Asked-Questions-Cropwise-Protector) already prioritises fields by vegetation trends. Other tools offer diaries, scouting and offline reports. | Compete on better decisions within a fixed time budget. Test an add-on and a diary-only rival first. |
| Promise a new answer every week | [5,075 Sentinel-2 catalogue matches](05-observation-audit.md) at 12 locations in 2024–25. Nearly all 14-day windows had two acquisition dates. Only 26–49% had two dates passing a 20% tile-cloud filter across the four regions. | Promise a dated review, including unassessed areas. Test local clear pixels before discarding a cloudy tile. These rates are metadata, not field visibility. |
| Put V2 directly into a live imagery feed | [V2](../../Docs/Reviews/CloudSegmentationV2/README.md) improved shadow recall but lost precision. The trained path expects Level-1C including B10, absent from [Level-2A](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S2L2A.html). | Keep V2 experimental. Compare lost useful observation days and false visits. Validate a modern input reader before deployment. |
| Use the Ukrainian study as proof of a forest detector | [Site-09](../../Docs/Reviews/UkraineCloudsV1/README.md) shows a persistent opening within a date interval. Earlier forest and the control remain uncertain. | Show the observation, competing explanations and evidence gap. Never call this confirmed deforestation. |
| Start in the market with the clearest imagery | [Ranking sensitivity](01-region-choice.md) favours Maharashtra under equal weights. East Anglia leads when the priority is testing mistakes against available references. | Test both finalists before a build. Keep Brazil as a separate case resolution opportunity and Ukraine in governed historical research. |
| Assume that published survey coverage means local references exist | [Count-only queries](05-observation-audit.md#experiment-c--are-there-any-local-management-observations) found 1,560 observations across a broad English rectangle, 487 with a harvest field marked Y and only 15 marked for mowing. | Start with harvest as a possible false alarm. Confirm codes, dates, overlap and independence with a partner before using records. |
| Visit only flagged places | In the [fictional policy exercise](04-policy-and-trust.md), apparently quiet land accounts for 680 ha of low cover versus 600 ha in flagged land. | Reserve time for unexpected misses and survey gaps. Public estimates require a separate probability sample. |
| Sell more alerts to grow revenue | [At 1% prevalence](07-trial-and-economics.md), even an illustrative 80% sensitive, 95% specific detector would send over six false alerts per useful one. | Test a fixed group fee, cap workload and measure missed cases as well as successful checks. |

## What to improve first

| Priority | Deliverable | What would justify going further |
| --- | --- | --- |
| 1 · Independent evidence | Permissioned management records, comparison areas and separate adjudication of unexpected events | Enough correctly dated cases across independent farms and a later season |
| 2 · Trustworthy observations | Per-parcel history of what was visible, common usable area, gaps, source versions and expiry | Correct modern data conversion and evidence arriving before real decisions |
| 3 · Useful work | Shortlist with an optional private reply, time trade-off, printable evidence and correction route | More independently verified useful decisions per ten total hours than the best existing workflow, with no unacceptable increase in misses |
| 4 · Reach and cost | Human alternative for small or cloudy plots, accessible delivery, fixed review budget | A group can pay for another cycle without excluding hard-to-see members |
| 5 · Public accountability | A separately commissioned survey and briefing with uncertainty and disclosure controls | The evidence can support a specific funding decision and survive an independent review |

**Spend the first week on the decision.** Rehearse 12 cases, verify whether a group has discretionary visits and ordinary work records, and price a manual brief. If asking about planned work solves the problem, keep the call script. No imagery purchase or new training is justified yet.

The revised [eight-week illustration](decision.md#what-it-would-cost) tests one decision per round and funds 72 assessments. It costs **£6,030 or £10,782** under different verification assumptions before development and other exclusions. The [earlier full-list examples](07-trial-and-economics.md) use different workloads. The buyer and seller arithmetic does not yet justify charging for the service.

## Reading guide

| Question | Research |
| --- | --- |
| Where could this work first? | [01 · Four regions and 375 weight combinations](01-region-choice.md) |
| Who has this problem, and what already exists? | [02 · Users, competitors, market routes and objections](02-users-and-market.md) |
| What can we actually see and reuse? | [03 · Sensors, modern data, algorithms, licences and capacity](03-sensors-and-science.md) |
| What could a lawmaker responsibly do? | [04 · Public evidence, worked estimate, privacy and appeals](04-policy-and-trust.md) |
| What did we measure here? | [05 · Catalogue study, cloud-screen recount and English reference queries](05-observation-audit.md) |
| What should the product do? | [06 · Decisions, service rules and alternatives](06-product.md) |
| Can the service work economically and fairly? | [07 · Discovery, sampling, thresholds and cost model](07-trial-and-economics.md) |
| What should change in this repository? | [08 · Reuse, architecture, delivery stages and rollback](08-release-plan.md) |
| How can we challenge it in a rehearsal? | [09 · No-data rehearsal and blank decision record](09-rehearsal.md) |
| What changed across the 12 loops? | [Decision sequence and verified completion log](overnight.md) |

## Evidence standard and limits

This is a decision-oriented desk review, not a systematic literature review. Sources were consulted on 29 December 2026. Follow the links next to each claim. We searched for official programme rules and data dictionaries, product help and pricing, independent impact evaluations, local agricultural statistics, field-scale sensor studies and evidence against each proposed use. Product pages support advertised features and terms. They do not demonstrate customer outcomes. Studies have specific geography, crops, seasons and reference quality. Recheck current terms before use.

The three new analyses use public catalogue metadata, already published aggregate research counts and public survey counts only. [Calculation instructions](05-observation-audit.md#reproduce-or-audit) · [Catalogue summary](catalogue-summary.csv) · [Catalogue method](catalogue.py) · [Decision and cost calculations](assess.py). The public policy example uses invented counts. The interactive exercise stores no responses. No live farm access, private imagery, human annotation data, training, satellite orders, interviews or external outreach formed part of this study.

Keep this product proposal separate from the dissertation's frozen methods and results. A useful visit, a reliable classification and an estimate of area are different outcomes. Each has to earn its own claim.
