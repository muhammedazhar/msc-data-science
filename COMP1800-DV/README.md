# COMP1800 - Data Visualisation

Lab notebooks and coursework for the Data Visualisation module of the MSc Data Science at the University of Greenwich. The work is in Python with pandas, Matplotlib, seaborn, Plotly and HoloViews.

## Coursework

The coursework is a visual exploration of data from ChrisCo, a fictional chain of UK cinemas. The data covers weekly visitors over four years, plus the age, seating capacity, marketing spend, overheads and average customer spend of each cinema. The full brief is in [Coursework/Docs/README.md](Coursework/Docs/README.md).

The solution is one notebook, [Coursework/Solutions/Notebook.ipynb](Coursework/Solutions/Notebook.ipynb). It explains each chart for a reader who is new to data visualisation.

| Part of the notebook | What it shows |
| --- | --- |
| Data collection and merging | Six CSV files combined into one table per date and one summary table per cinema |
| Correlation and distribution | Scatter plots with regression lines, a bubble chart, a correlation heatmap and outlier checks on marketing spend |
| Seasonality | Monthly visitor lines and a time series decomposition of weekly visitors |
| Segmentation | Cinemas grouped into high, medium and low volume by total visits, with a chart set for each group |
| Interactive dashboards | A weekly visitor dashboard for high volume cinemas and a performance dashboard for a single cinema |
| Anomalies and lifecycle | Anomaly detection for low volume cinemas, and timelines of cinemas that opened or closed during the period |

Eight of the charts are saved as images in [Coursework/Plots](Coursework/Plots).

The conclusions are collected in [Coursework/Reports/Findings.md](Coursework/Reports/Findings.md). That page was written in December 2026. Its numbers and three of its charts come from [Coursework/Solutions/findings.py](Coursework/Solutions/findings.py), which works from the data files alone, and it lists four places where it differs from the notebook.

| Finding | Detail |
| --- | --- |
| Ten cinemas bring in 71% of the visits | The top four alone account for 43% |
| Size and marketing go with volume | Seating capacity and marketing spend both correlate with total visits at about 0.9, and with each other at 0.7 |
| The seasonal pattern is small | December is 2.6% above the annual average. The large swings in the monthly chart come from months having four or five weekly counts |
| Six cinemas opened and two closed | Five of the six new cinemas now draw as many visitors a week as the established medium volume cinemas |

### Running it

```bash
pip install -r Coursework/Docs/requirements.txt
jupyter notebook Coursework/Solutions/Notebook.ipynb
```

The findings script needs only pandas, NumPy and Matplotlib:

```bash
cd Coursework/Solutions
python findings.py
```

The datasets are already in [Coursework/Datasets](Coursework/Datasets). The interactive charts need a running notebook, so they do not appear in the GitHub preview.

## Weekly labs

| Week | Topic |
| --- | --- |
| 0 | Example notebook, lab datasets and the module handbook |
| 1 | Introduction |
| 2 | Proportion |
| 3 | Time |
| 4 | Correlation |
| 5 | Distribution |
| 6 | Dimension |
| 7 | Interaction |
| 8 | Dashboards |
| 9 | Clustering |
| 10 | Reduction |
