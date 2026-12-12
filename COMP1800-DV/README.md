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

### Running it

```bash
pip install -r Coursework/Docs/requirements.txt
jupyter notebook Coursework/Solutions/Notebook.ipynb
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
