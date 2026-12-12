# ChrisCo cinemas: findings

This page states what the ChrisCo data show. The coursework notebook, [Solutions/Notebook.ipynb](../Solutions/Notebook.ipynb), builds the charts and explains how to read each one. This page collects the conclusions in one place.

It was written in December 2026. Every number on it is recomputed from the six data files by [Solutions/findings.py](../Solutions/findings.py), and the output of that script is saved in [Solutions/findings_output.txt](../Solutions/findings_output.txt). Three of the charts are drawn by the script and two come from the notebook. Each caption says which.

## The data

ChrisCo's data covers 30 cinemas and 209 weekly visitor counts, from 1 January 2019 to 27 December 2022. The counts add up to 1,839,537 visits. For each cinema there is also the average age of its customers, its seating capacity, its marketing spend, its overheads and the average spend per customer.

## 1. Ten cinemas bring in 71% of the visits

The notebook splits the cinemas into three equal groups by total visits over the four years.

| Group | Total visits | Cinemas | Share of all visits | Average seats | Average marketing (£000s) | Average overheads (£000s) | Average spend (£) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| High volume | More than 61,590 | 10 | 70.8% | 232 | 13.2 | 69.8 | 15.6 |
| Medium volume | 28,923 to 61,590 | 10 | 21.1% | 81 | 4.3 | 74.2 | 14.7 |
| Low volume | Up to 28,922 | 10 | 8.1% | 36 | 2.4 | 47.2 | 18.7 |

The top four cinemas, YBS, WVA, VJV and VPG, have between 188,000 and 222,000 visits each and account for 43.1% of all visits on their own. There is a clear gap below them: the fifth cinema, WBK, has 103,000.

![Total visits per cinema, coloured by whether the cinema was open for all four years](Images/Findings-1.png)

*Total visits per cinema. Drawn by findings.py.*

The low volume group needs care. Eight of its ten cinemas were open for only part of the period, so their totals are low because they traded for fewer weeks. BWF drew 188 visitors a week until it closed, which is more than eight of the ten medium volume cinemas. Only YCI and WKL are low volume cinemas that were open throughout. Ranking by weekly visitors while open, or treating the new cinemas as a group of their own, would describe them better than the total does.

The notebook's interactive dashboard shows the weekly counts for each group. This is the high volume view.

![The notebook's dashboard of weekly visitors for the high volume cinemas](../Plots/Figure%208.png)

*Weekly visitors for the high volume cinemas. Figure 8 from the notebook.*

## 2. Size and marketing go with volume, and with each other

| Pair | Correlation |
| --- | --- |
| Seating capacity and total visits | 0.89 |
| Marketing spend and total visits | 0.86 |
| Seating capacity and marketing spend | 0.70 |
| Customer age and average spend | 0.60 |
| Overheads and total visits | 0.26 |
| Average spend and total visits | -0.11 |

Bigger cinemas get more visitors and spend more on marketing. Because size and marketing rise together, this data cannot say how much of the extra volume is caused by marketing.

Overheads have little to do with volume, and what customers spend per visit has nothing to do with it. Spend per visit follows the age of the audience instead: cinemas with older customers take more per head.

![Average customer age against average spend, with a regression line](../Plots/Figure%204.png)

*Average customer age against average spend. Figure 4 from the notebook.*

Two cinemas stand out on marketing. YBS spends £35,000, the most in the chain and more than three standard deviations above the mean. WVA spends £24,000. WVA also works its seats hardest of the high volume cinemas, with 918 visitors a week from 181 seats.

## 3. The seasonal pattern is small

The notebook's monthly chart shows visitor totals swinging between about 34,000 and 44,000. That swing is a calendar effect. The counts are weekly, so a month holds either four or five of them. Months with five counts average 43,980 visits and months with four average 35,222. The number of counts in the month explains most of the movement, with a correlation of 0.95.

The real seasonal pattern appears when each calendar month is measured by its average week. For the 22 cinemas open throughout, December is 2.6% above the annual average, January and February are 1 to 2% above it, and April to September are about 1 to 2% below it.

![Monthly totals coloured by the number of weekly counts, and the calendar month index](Images/Findings-2.png)

*Monthly totals, and the seasonal pattern measured by the average week. Drawn by findings.py.*

The established cinemas did not grow. The 22 that were open throughout drew 8,318 visitors a week in 2019 and 8,397 in 2022, a rise of 1%. The whole chain went from 8,625 to 9,223 a week, a rise of 7%, and nearly all of that growth came from the new cinemas.

## 4. Six cinemas opened and two closed

Two cinemas opened in each of January 2020, 2021 and 2022. Two closed: BWF and ZQL had their last visitors in the final week of 2020.

| Cinema | Opened | Visitors a week, first 13 weeks | Visitors a week, last 13 weeks | Weeks with no visitors |
| --- | --- | --- | --- | --- |
| AKA | January 2020 | 77 | 90 | 29 of 156 |
| BQV | January 2020 | 39 | 152 | 27 of 156 |
| BKK | January 2021 | 22 | 218 | 0 of 104 |
| CCX | January 2021 | 38 | 236 | 12 of 104 |
| SDT | January 2022 | 41 | 238 | 2 of 51 |
| CWN | January 2022 | 43 | 197 | 5 of 51 |

Five of the six new cinemas now draw as many visitors a week as the established medium volume cinemas, which range from 142 to 292. The two that opened in 2022 got there within a year.

![Thirteen-week average of weekly visitors for the six new cinemas, by weeks since opening](Images/Findings-3.png)

*Growth of the six new cinemas. Drawn by findings.py.*

AKA is the exception. It ends the period at 90 visitors a week, little above the 77 it opened with, and it recorded no visitors in 29 of its 156 weeks. Weeks with no visitors are common in a new cinema's first year and fade afterwards, but AKA still had three in 2022, including the final week of the data. The notebook's rule marks AKA as closed because of that final week. With its history, one empty week is not enough to say so.

The two closures were not preceded by falling attendance. BWF averaged 189 visitors a week in its last 13 weeks against 188 before, and ZQL averaged 128 against 122. ZQL carried overheads of £93,000 for 30 seats, among the highest in the chain, which may explain its closure better than its visitor numbers do. Nothing in the data explains BWF's.

## 5. No sustained anomalies in the established cinemas

Week to week, the 22 established cinemas move around a stable level. 4.2% of their weekly counts are more than two standard deviations from the cinema's own mean, which is about what chance alone gives, and 16 of 4,598 are more than three. The largest is RPQ in the week of 18 February 2020, with 478 visitors against a mean of 292. None of these cinemas shows a lasting shift up or down. The anomalies worth the company's attention are in the low volume group: the empty weeks at AKA, BQV and CCX, and the two closures.

## Where this page differs from the notebook

- **Seasonality.** The notebook reads the monthly totals and their decomposition (Figures 2 and 3 in [Plots](../Plots)) as seasonal behaviour. Most of that pattern is the count of weeks in each month, as section 3 shows.
- **The pair plot of high volume cinemas.** That cell attaches the group labels by row position to a table sorted in a different order, so only 11 of the 30 cinemas get the right label and the plot shows seven cinemas that are not high volume. The other charts join on the cinema ID and use the right groups.
- **The anomaly chart.** It covers one cinema, CCX, and measures each week against a mean that includes the 105 weeks before CCX opened. The 12 weeks it flags are simply CCX's busiest recent weeks.
- **AKA.** The notebook lists it as closed. Section 4 explains why that is doubtful.

## Reproducing the numbers

```bash
cd Coursework/Solutions
pip install pandas numpy matplotlib
python findings.py
```

The script reads the six CSV files in [Datasets](../Datasets), prints every number used above and writes the three charts to [Images](Images).
