# COMP1702 - Big Data

Coursework for the Big Data module of the MSc Data Science at the University of Greenwich. It has three tasks: a Hive data warehouse, a MapReduce job and an analysis of a big data project for an investment bank.

## Coursework

| Task | Question | Result |
| --- | --- | --- |
| A. Hive data warehouse | Design a warehouse of at least three tables and run ten varied queries on it | Three tables of 50 rows each and ten queries, run on Hive 1.2.2 with their output saved |
| B. MapReduce programming | Find the average number of authors per paper for each year in a bibliography file | Two jobs that give the same averages. On one million records the submitted job shuffles 11 MB and the second version 1,508 bytes |
| C. Big data project analysis | Advise a bank on storage, near real-time processing and hosting for hundreds of petabytes | A data lake that feeds the existing warehouse, stream processing in place of MapReduce, and hybrid hosting across three regions |

The write-up is [Coursework/Reports/Report.md](Coursework/Reports/Report.md). It was submitted in April 2024 and revised in December 2026. The revision replaces the screenshots with output from a new run, adds the second MapReduce job and expands the Task C analysis. Its last section lists the changes.

| File | Contents |
| --- | --- |
| `Coursework/Datasets` | The three CSV files for Task A and `generator.py`, which produced them |
| `Coursework/Solutions/Solution-A.sql` | The Hive tables and the ten queries |
| `Coursework/Solutions/AuthorAverageCalculator.java` | The MapReduce job as submitted |
| `Coursework/Solutions/AuthorAverage.java` | The December 2026 version, which aggregates before the shuffle |
| `Coursework/Solutions/Solution-B.txt` | A sample bibliography of 27 lines |
| `Coursework/Solutions/bibliography.py` | Generates a large test bibliography and checks a job's output against a direct count |
| `Coursework/Solutions/run-all.sh` | Runs both tasks and writes `Results` |
| `Coursework/Solutions/Results` | The saved output of that script |
| `Coursework/Docs` | Notes on the three briefs |

### Task A: Hive data warehouse

The warehouse models a small retail business. `Sales` is the fact table, and `Customers` and `Products` describe who bought and what was bought. The data is synthetic.

The ten queries cover filters, aggregates, joins over two and three tables, a subquery for products that never sold, date functions and a top-five ranking. [Results/Task-A.txt](Coursework/Solutions/Results/Task-A.txt) holds each statement with its output.

### Task B: MapReduce programming

Each line of the input has the form `authors|title|conference|year`. The submitted job emits one record per paper and averages in the reducer. It is correct, but every record crosses the network.

The second version carries a pair of sums, authors and papers, and adds pairs inside each map task before anything is sent. The table compares the two on one million generated records in two map tasks. A third design with a Hadoop combiner is in the [full results](Coursework/Solutions/Results/Task-B-large.txt).

| Counter | Submitted | Second version |
| --- | ---: | ---: |
| Map output records | 1,000,000 | 68 |
| Reduce shuffle bytes | 11,000,012 | 1,508 |
| Reduce input records | 1,000,000 | 68 |

The counts come from Hadoop's own job report. The run was in standalone mode on one machine, so no timings are given.

### Task C: Big data project analysis

The brief describes a bank that wants trading decisions from social media, news and market data. The analysis is the last part of the [report](Coursework/Reports/Report.md#task-c-big-data-project-analysis). It explains why a data warehouse alone does not fit, why MapReduce cannot give a response within seconds, and how to host the system for five offices on three continents.

## Running it

`run-all.sh` needs Java 8, Hadoop and Hive. The saved results came from Hadoop 2.4.1 and Hive 1.2.2, both from the [Apache archive](https://archive.apache.org/dist/), with no cluster configured.

```bash
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=/path/to/hadoop-2.4.1
export HIVE_HOME=/path/to/apache-hive-1.2.2-bin
Coursework/Solutions/run-all.sh
```

With no cluster configured, Hadoop uses the local disk as its file system. The script then copies the CSV files to `/user/<your name>` on that disk, which is where Hive looks for them. Run it in a container or a virtual machine.

On a cluster, the two tasks can also be run by hand. For Task A:

```bash
cd Coursework/Datasets
hdfs dfs -put Customers.csv Products.csv Sales.csv
hive -f ../Solutions/Solution-A.sql
```

For Task B:

```bash
cd Coursework/Solutions
mkdir classes
javac -classpath "$(hadoop classpath)" -d classes AuthorAverage.java
jar -cf AuthorAverage.jar -C classes .
hdfs dfs -put Solution-B.txt
hadoop jar AuthorAverage.jar AuthorAverage Solution-B.txt output
hdfs dfs -cat output/part-r-00000
```

`generator.py` needs Python with the packages in [Coursework/Docs/requirements.txt](Coursework/Docs/requirements.txt). `bibliography.py` uses the standard library only.
