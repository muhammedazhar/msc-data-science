# MSc Data Science

Coursework, lab exercises and the master's project from the MSc Data Science at the University of Greenwich.

Each folder is one module. The table says what the coursework was about and how much of it is in this repository.

## Modules

| Module | Coursework | Tools | In this repository |
| --- | --- | --- | --- |
| [COMP1252 Master's Project](COMP1252-MP) | Detecting forest clear-cuts in Ukraine from pairs of Sentinel-2 satellite images with a U-Net | Python, PyTorch, rasterio | Work in progress, with a [baseline scored on unseen locations](COMP1252-MP/Baseline) |
| [COMP1680 Clouds, Grids and Virtualisation](COMP1680-CGV) | A Jacobi heat solver in C, parallelised with OpenMP and timed on an HPC cluster, with a cost comparison of cloud and on-site HPC | C, OpenMP, SLURM | Code, report and weekly labs |
| [COMP1702 Big Data](COMP1702-BD) | A Hive data warehouse with ten queries, a MapReduce job for a bibliography file, and an analysis of a big data platform for a bank | Hive, Java, Hadoop MapReduce | Code, report and saved output |
| [COMP1800 Data Visualisation](COMP1800-DV) | A visual exploration of four years of visitor data for a cinema chain, with interactive dashboards | Python, pandas, Plotly, HoloViews | Notebook, findings page and all weekly labs |
| [COMP1801 Machine Learning](COMP1801-ML) | Predicting the lifespan of metal parts and classifying their quality | Python, scikit-learn, Keras | Code, report and weekly labs |
| [COMP1804 Applied Machine Learning](COMP1804-AML) | Classifying paragraphs of text by topic and by clarity | Python, scikit-learn, Keras | Notebook, report and a re-test of the clarity task |
| [COMP1832 Programming Fundamentals](COMP1832-PF) | A model of the London Underground built from the TfL API in Python, and an analysis of fraud statistics in R | Python, NetworkX, R | Code and report |
| [COMP1835 Graph and Modern Databases](COMP1835-GMD) | Five small NoSQL systems with their queries: events in Redis, a blog in Cassandra, a library document with a JSON Schema, a bookstore in MongoDB and a social network in Neo4j | Redis, Cassandra, MongoDB, Neo4j, Docker | Data, queries and saved output |
| [STAT1050 Statistical Methods for Time Series Analysis](STAT1050-SM) | ARIMA modelling of the S&P 500 from 2000 to 2023 | R | Notebook, report and weekly labs |

## Layout

Most modules follow the same layout.

```text
COMP1801-ML/
├── Coursework/
│   ├── Datasets/    data used by the coursework
│   ├── Docs/        brief, setup notes and requirements
│   ├── Reports/     LaTeX source and PDF of the report
│   ├── Solutions/   the submitted code or notebook
│   └── Testing/     experiments made along the way
├── Week01/          lab exercises, one folder per week
└── README.md
```

## Getting the files

The PDF files are stored with Git LFS. Install it before cloning, or the PDFs arrive as small pointer files.

```bash
git lfs install
git clone https://github.com/muhammedazhar/msc-data-science
```

[Docs/GUIDE.md](Docs/GUIDE.md) covers common Git LFS problems.

Each module lists its own packages. Most Python modules keep a `requirements.txt` in `Coursework/Docs`, and the module README or its `Docs/GUIDE.md` gives the setup steps.

## Corrections after submission

Two reports were corrected in December 2026, after they were submitted. Each report says what changed.

- **COMP1680**: the OpenMP code had a data race, so results depended on the thread count. The code is fixed and the report explains the fault.
- **COMP1801**: the conclusions named the neural network as the best regression model, while the results table showed Random Forest ahead. The text now matches the table.
