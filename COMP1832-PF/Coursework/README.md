# COMP1832 - Programming Fundamentals Coursework

The coursework is a portfolio of two tasks, one in Python and one in R. Both are written up in [Reports/Report.pdf](Reports/Report.pdf). The PDF is about 217 MB and is stored with Git LFS.

## Part 1: London Underground network in Python

[Solutions/T1-Notebook.ipynb](Solutions/T1-Notebook.ipynb) builds a model of the London Underground from the Transport for London (TfL) API.

- It downloads the tube lines, stations and route sequences from the API.
- It stores stations as nodes and connections as edges in a NetworkX graph, with real coordinates and line names.
- It draws the network and writes an interactive map to [Solutions/TfL-Map.html](Solutions/TfL-Map.html) with folium.
- It works out the distance between stations from their coordinates with geopy.

## Part 2: Fraud statistics in R

[Solutions/T2-Notebook.ipynb](Solutions/T2-Notebook.ipynb) analyses fraud and computer misuse figures from the Office for National Statistics. The data is in [Datasets/cw_r.xlsx](Datasets/cw_r.xlsx).

- Question 1 reads Table 3d, compares two categories of fraud and describes how they changed over time.
- Question 2 reads Table 5 and compares regions and counties of England by number of offences and by rate per head of population.

The charts are drawn with ggplot2.

## Setup

Python, for Part 1:

```bash
conda create --name COMP1832-PF python=3.10.10
conda activate COMP1832-PF
pip install -r Docs/requirements.txt
pip install requests geopy folium
```

The last line installs three packages the notebook imports that are not in `requirements.txt`.

Part 1 needs a TfL API key. Register for a free key on the [TfL API portal](https://api-portal.tfl.gov.uk/), then create the file `Docs/.env` with this line:

```text
app_key=your-key-here
```

The `.env` file is ignored by git, so the key stays on your machine.

R, for Part 2:

```r
install.packages(c("tidyverse", "readxl", "scales", "viridis", "knitr", "IRkernel"))
IRkernel::installspec()
```

`IRkernel` lets Jupyter run the R notebook.
