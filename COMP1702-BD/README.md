# COMP1702 - Big Data

Coursework for the Big Data module of the MSc Data Science at the University of Greenwich. It has three tasks. The Hive task is in this repository, and the other two are not finished here.

## Coursework

| Task | Brief | Work | State |
| --- | --- | --- | --- |
| A. Hive data warehouse | [Task-A.md](Coursework/Docs/Task-A.md) | [Solution-A.sql](Coursework/Solutions/Solution-A.sql), [Solution-A.md](Coursework/Solutions/Solution-A.md) | Three tables and ten queries written |
| B. MapReduce programming | [Task-B.md](Coursework/Docs/Task-B.md) | [Solution-B.scala](Coursework/Solutions/Solution-B.scala) | Not implemented yet |
| C. Big data project analysis | [Task-C.md](Coursework/Docs/Task-C.md) | None | Outline of the brief only |

### Task A: Hive data warehouse

The warehouse models a small retail business with three tables: `Customers`, `Products` and `Sales`. Each table has 50 rows. The data is synthetic and was produced by [generator.py](Coursework/Datasets/generator.py).

`Solution-A.sql` creates the database, loads the three CSV files and runs ten queries. They cover filters, joins, aggregates, a top-five ranking, products that never sold and a monthly sales trend.

To run it on a machine with Hadoop and Hive:

```bash
cd Coursework/Datasets
hdfs dfs -put Customers.csv Products.csv Sales.csv
hive -f ../Solutions/Solution-A.sql
```

The CSV files start with a header row, and the table definitions do not skip it. Remove the first line of each file before loading, or add `TBLPROPERTIES ("skip.header.line.count"="1")` to each table.

`Solution-A.md` describes the setup on the university's Hadoop virtual machine.

### Task B: MapReduce programming

The task is to find the average number of authors per paper for each year in a bibliography file. Each line has the form `authors|title|conference|year`.

`Solution-B.txt` holds sample input in that format. `Solution-B.scala` is a placeholder and does not contain the job yet.

### Task C: Big data project analysis

The task is a written analysis for a fictional investment bank. It covers the choice of a data lake over a data warehouse, whether MapReduce suits near real-time processing, and a hosting strategy. `Task-C.md` outlines the brief. The analysis itself is not in this repository.

## Setup

`generator.py` needs Python with the packages in [Coursework/Docs/requirements.txt](Coursework/Docs/requirements.txt).

```bash
pip install -r Coursework/Docs/requirements.txt
```
