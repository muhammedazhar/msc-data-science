# COMP1702 Big Data: Coursework Report

Submitted April 2024. Revised December 2026.

> **About this revision.** The report was submitted as a PDF with screenshots from the university's Hadoop virtual machine. This version replaces the screenshots with output from a new run of the same code on Hadoop 2.4.1 and Hive 1.2.2, the Hadoop version the virtual machine had. Task B gains a second, more efficient job and measurements that compare it with the submitted one. Task C keeps the submitted recommendations and expands the reasoning behind them. The [revision note](#revision-note-december-2026) at the end lists what changed.

## Contents

- [Task A: Hive data warehouse design](#task-a-hive-data-warehouse-design)
- [Task B: MapReduce programming](#task-b-mapreduce-programming)
- [Task C: Big data project analysis](#task-c-big-data-project-analysis)
- [Conclusion](#conclusion)
- [References](#references)

## Task A: Hive data warehouse design

For Task A, I created a data warehouse in Hive from my own dataset of 150 records in three tables, and ran ten queries against it. The queries cover filters, aggregates, two-table and three-table joins, a subquery, date functions and a ranking.

### Creating the CSV files

The data is synthetic and describes a small retail business. [generator.py](../Datasets/generator.py) writes three files, `Customers.csv`, `Products.csv` and `Sales.csv`, with 50 records each. I uploaded them to Hadoop with one command, where the wildcard matches all three files:

```bash
hdfs dfs -put *.csv
```

### Data warehouse design

The warehouse has one fact table and two dimension tables. `Sales` records each transaction and points at a customer and a product. `Customers` and `Products` describe them.

| Table | Role | Columns |
| --- | --- | --- |
| `Customers` | Dimension | `CustomerID`, `FirstName`, `LastName`, `Age`, `Email`, `JoinDate` |
| `Products` | Dimension | `ProductID`, `ProductName`, `Price`, `Category`, `SupplierID` |
| `Sales` | Fact | `SaleID`, `ProductID`, `CustomerID`, `Quantity`, `SaleDate` |

Each table is created as a comma-delimited text file and then loaded from HDFS. The full script is [Solution-A.sql](../Solutions/Solution-A.sql).

```sql
CREATE DATABASE IF NOT EXISTS `Task_A`;
USE `Task_A`;

CREATE TABLE Customers (
    CustomerID INT,
    FirstName STRING,
    LastName STRING,
    Age INT,
    Email STRING,
    JoinDate DATE
) ROW FORMAT DELIMITED FIELDS TERMINATED BY ',' STORED AS TEXTFILE
TBLPROPERTIES ("skip.header.line.count"="1");

LOAD DATA INPATH 'Customers.csv' OVERWRITE INTO TABLE Customers;
```

`Products` and `Sales` are created and loaded in the same way. `Price` is a `DECIMAL(10,2)` so that revenue sums are exact, and the two date columns use Hive's `DATE` type.

The `TBLPROPERTIES` line was added in this revision. Each CSV file starts with a header row, and without that line Hive loads the column names as a row of data. In a test run without it, the header appeared as a category called "Category" in Query 2, a customer `NULL` in Query 4, a product `NULL` in Query 6 and a month `NULL` in Query 7.

### Queries and explanations

The results below are from Hive 1.2.2. Long results show their first five rows, and [Task-A.txt](../Solutions/Results/Task-A.txt) holds every statement with its full output. Queries 1 and 5 to 10 were also checked against a direct count from the CSV files, and they agree.

#### Query 1: List all customers over 30 years old

```sql
SELECT * FROM Customers WHERE Age > 30;
```

This query filters the customer base to find customers older than 30. It returns 32 of the 50 customers.

```text
customerid  firstname  lastname  age  email                         joindate
1           Vijay      Singh     41   vijay.singh@greenwich.info    2013-06-16
2           Neha       Sharma    66   neha.sharma@yahoo.com         2020-05-08
5           Deepika    Mehta     39   deepika.mehta@greenwich.info  2020-06-30
7           Amit       Joshi     67   amit.joshi@sky.net            2015-03-25
8           Deepika    Gupta     32   deepika.gupta@greenwich.info  2018-03-11
```

#### Query 2: Find the average price of products in each category

```sql
SELECT Category, AVG(Price) as AvgPrice FROM Products GROUP BY Category;
```

Calculates the average price of the products within each category, which is useful for understanding pricing.

```text
category     avgprice
Books        298.6425
Clothing     302.71
Electronics  286.686667
Garden       193.93
Home         280.79
Toys         211.731111
```

#### Query 3: Show total sales by product name

```sql
SELECT P.ProductName, SUM(S.Quantity) as TotalUnitsSold
FROM Sales S
JOIN Products P ON S.ProductID = P.ProductID
GROUP BY P.ProductName;
```

This join combines sales and product information to total the units sold under each product name. It returns 18 rows. Several products share a name, so a row can cover more than one product ID.

```text
productname   totalunitssold
ActionFigure  16
AdvancedBook  10
Book          20
Doll          14
Game          3
```

#### Query 4: Identify each customer's most recent purchase

```sql
SELECT CustomerID, MAX(SaleDate) as MostRecentPurchase
FROM Sales
GROUP BY CustomerID;
```

Helps marketing analysis by showing the date of each customer's latest purchase. It returns 32 rows, one for each customer who bought something.

```text
customerid  mostrecentpurchase
1           2021-09-03
2           2020-05-18
3           2020-07-23
4           2020-09-15
8           2021-12-12
```

#### Query 5: Calculate the total revenue per category

```sql
SELECT P.Category, SUM(P.Price * S.Quantity) as TotalRevenue
FROM Sales S
JOIN Products P ON S.ProductID = P.ProductID
GROUP BY P.Category;
```

Combines sales and product data to find the revenue generated by each product category.

```text
category     totalrevenue
Books        19626.74
Clothing     20019.86
Electronics  15075.59
Garden       805.38
Home         14053.75
Toys         2740.44
```

#### Query 6: List products that have never been sold

```sql
SELECT p.*
FROM Products p
LEFT JOIN (SELECT DISTINCT ProductID FROM Sales) s ON p.ProductID = s.ProductID
WHERE s.ProductID IS NULL;
```

Useful for inventory analysis. A left join against the distinct product IDs in `Sales` keeps the products with no match. It returns 15 of the 50 products.

```text
productid  productname  price   category     supplierid
109        Jacket       16.84   Clothing     115
114        Rug          28.21   Home         156
117        WaterGun     178.42  Toys         183
119        Doll         78.75   Toys         160
124        Camera       247.43  Electronics  173
```

#### Query 7: Determine the number of customers who joined each month

```sql
SELECT MONTH(JoinDate) as JoinMonth, COUNT(*) as CustomerCount
FROM Customers
GROUP BY MONTH(JoinDate);
```

Counts customers by the calendar month in which they joined. The years 2010 to 2021 are combined, so this shows the time of year and not growth over time.

```text
joinmonth  customercount
1          3
2          3
3          4
4          4
5          6
6          6
7          3
8          5
9          3
10         6
11         2
12         5
```

#### Query 8: Show the top 5 customers by total spend

```sql
SELECT C.CustomerID, SUM(P.Price * S.Quantity) as TotalSpend
FROM Sales S
JOIN Products P ON S.ProductID = P.ProductID
JOIN Customers C ON S.CustomerID = C.CustomerID
GROUP BY C.CustomerID
ORDER BY TotalSpend DESC
LIMIT 5;
```

This three-table join identifies the five customers with the highest total spend.

```text
customerid  totalspend
19          6567.17
44          5583.06
49          5019
23          4771.27
27          4579.26
```

#### Query 9: Count the number of products in each category with a price above $50

```sql
SELECT Category, COUNT(*) as ProductCount
FROM Products
WHERE Price > 50
GROUP BY Category;
```

Assists in determining the number of higher-priced products in each category.

```text
category     productcount
Books        8
Clothing     11
Electronics  11
Garden       2
Home         6
Toys         7
```

#### Query 10: Show the monthly sales trend for a specific product

```sql
SELECT MONTH(SaleDate) as SaleMonth, COUNT(*) as NumberOfSales
FROM Sales
WHERE ProductID = 101
GROUP BY MONTH(SaleDate);
```

This query counts the sales of one product in each month, which helps sales and inventory planning.

```text
salemonth  numberofsales
9          2
```

The result is a single row. Product 101 was sold twice, in September 2020 and September 2021, and the query merges the two years. With 50 sales spread over 35 products, no product has enough sales to show a trend. The query would be more useful on a larger `Sales` table and with the year added to the grouping.

### Conclusion

These queries gather basic information, aggregate it and join the tables in ways that can support business decisions. They describe customer demographics, sales performance, product popularity and revenue. Their variety shows how a data warehouse and Hive queries can derive insight from stored data (Pedamkar, 2023; Tutorialspoint, no date).

## Task B: MapReduce programming

My task is b.4, which the brief assigns by the last digit of the student ID: output the average number of authors per paper for each year.

The input is a computer science bibliography stored on Hadoop. Each line describes one paper. The fields are separated by `|` and the authors by commas:

```text
authors|title|conference|year
D Zhang, Daniel H, D Cai, J Lu|Self-Taught Hashing for Fast Similarity Search|SIGIR|2010
```

### The submitted algorithm

The mapper reads one line, counts the names in the first field and emits the year as the key and the count as the value. The reducer receives every count for a year, adds them up and divides by the number of counts (Macharia, 2021).

```text
class MAPPER
    method MAP(key, value)
        Split value into fields using "|" as the delimiter
        if fields length is more than 3 then
            Split fields[0] into authors using "," as the delimiter
            year ← fields[3]
            authorCount ← length of authors array
            EMIT(year, authorCount)

class REDUCER
    method REDUCE(key, values)
        totalAuthors ← 0
        totalPapers ← 0
        for each val in values do
            totalAuthors ← totalAuthors + val
            totalPapers ← totalPapers + 1
        if totalPapers > 0 then
            average ← totalAuthors / totalPapers
            EMIT(key, average)
```

| Stage | Input (key, value) | Output (key, value) |
| --- | --- | --- |
| Map | (position of the line in the file, the line) | (year, number of authors of that paper) |
| Reduce | (year, list of author counts, one per paper) | (year, average authors per paper) |

The Java version of this pseudo-code is [AuthorAverageCalculator.java](../Solutions/AuthorAverageCalculator.java). The mapper is `AuthorMapper` and the reducer is `AverageReducer` (Apache, 2016; GeeksforGeeks, 2023). The `main` method sets the input and output formats and paths, and starts the job.

### Running it on Hadoop

The virtual machine has Hadoop 2.4.1. The steps were:

```bash
# 1. Start Hadoop
start-all.sh

# 2. Compile against the Hadoop libraries and package the classes
javac -classpath $HADOOP_HOME/share/hadoop/common/hadoop-common-2.4.1.jar:$HADOOP_HOME/share/hadoop/mapreduce/hadoop-mapreduce-client-core-2.4.1.jar:$HADOOP_HOME/share/hadoop/common/lib/hadoop-annotations-2.4.1.jar -d ./Classes AuthorAverageCalculator.java
jar -cvf AuthorAverageCalculator.jar -C Classes/ .

# 3. Upload the input and run the job
hdfs dfs -put Solution-B.txt
hadoop jar AuthorAverageCalculator.jar AuthorAverageCalculator Solution-B.txt /Output

# 4. Read the result
hdfs dfs -cat /Output/part-r-00000
```

[Solution-B.txt](../Solutions/Solution-B.txt) is a sample input of 27 lines in the brief's format, written for testing. The job's output on it starts as follows, and [Task-B-sample.txt](../Solutions/Results/Task-B-sample.txt) has all 22 years.

```text
1936    1.0
1945    1.0
1948    1.0
1949    1.0
1951    2.0
1955    4.0
```

### Efficiency

The submitted job gives the right answer, but it is not as efficient as the brief asks. Every paper becomes one (year, count) record, and every one of those records is sorted, written to disk and sent across the network to the reducer. The cost of the shuffle grows with the number of papers.

The submitted report said that averaging in the reduce phase moved less data across the network. That was wrong. Doing all the work in the reducer is what moves the most data.

The usual fix is a combiner, which aggregates the map output on each node before the shuffle. The reducer of the submitted job cannot be reused as a combiner, for two reasons (Lin and Dyer, 2010, section 3.1.2):

- **An average of averages is not the average.** Three papers with 1, 1 and 4 authors average 2. If a combiner averages the first two and the reducer averages that result with the third, the answer is 2.5.
- **The types do not match.** A combiner must emit what the mapper emits. The submitted reducer takes integers and emits a float.

The submitted code has its `setCombinerClass` line commented out for this reason. With the line switched on, the job stops with the error `wrong value class: FloatWritable is not IntWritable`.

### The second version

A sum and a count can be combined in any order, and the average follows from them. In the second version every value is a pair (authors, papers). Pairs are added wherever they meet, and the division happens once at the end.

The job uses in-mapper combining (Lin and Dyer, 2010, section 3.1.1). Each map task keeps one pair per year in memory and emits them only when it has read its whole input split.

```text
class MAPPER
    method INITIALIZE
        H ← new associative array                  ▷ year → (authors, papers)
    method MAP(offset, line)
        (year, n) ← PARSE(line)                    ▷ n is the number of names in the first field
        H{year} ← H{year} + (n, 1)
    method CLOSE
        for each year in H do
            EMIT(year, H{year})

class REDUCER
    method REDUCE(year, pairs [(a1, p1), (a2, p2), ...])
        authors ← 0
        papers ← 0
        for each (a, p) in pairs do
            authors ← authors + a
            papers ← papers + p
        EMIT(year, authors / papers)
```

| Stage | Input (key, value) | Output (key, value) |
| --- | --- | --- |
| Map | (position of the line in the file, the line) | Nothing per line. At the end of the task: (year, (authors, papers)) once for each year seen |
| Reduce | (year, list of pairs, at most one per map task) | (year, average authors per paper) |

The code is [AuthorAverage.java](../Solutions/AuthorAverage.java). Its design choices are:

- **Bounded memory.** In-mapper combining is only safe when the table in memory stays small. Here it has one entry per distinct year, so a few dozen entries however large the input is.
- **A compact key.** The year is an `IntWritable`, which takes four bytes and sorts numerically.
- **One division.** The reducer adds exact integer sums and divides once, so no rounding error accumulates.
- **Bad lines are counted, not hidden.** A line without four fields, a numeric year or an author is skipped and added to a `MALFORMED` counter in the job report.
- **A combiner mode for comparison.** Run with `combiner` as a third argument, the job emits one pair per paper and lets Hadoop's combiner add them.

### Measured difference

The three designs were run on the same input, and the table compares the counters that Hadoop reports for each. The input is one million generated records, 64 MB, covering the years 1990 to 2023. Hadoop split it into two map tasks.

| Counter | Submitted | Combiner | In-mapper combining |
| --- | ---: | ---: | ---: |
| Map input records | 1,000,000 | 1,000,000 | 1,000,000 |
| Map output records | 1,000,000 | 1,000,000 | 68 |
| Combine input records | 0 | 1,000,000 | 0 |
| Combine output records | 0 | 68 | 0 |
| Reduce shuffle bytes | 11,000,012 | 1,508 | 1,508 |
| Reduce input records | 1,000,000 | 68 | 68 |
| Reduce output records | 34 | 34 | 34 |

Both new designs send 68 records to the reducer, which is 34 years from each of two map tasks. The shuffle drops from 11 MB to 1,508 bytes, about 7,300 times less. In general the shuffle no longer grows with the number of papers. It grows with the number of years multiplied by the number of map tasks.

In-mapper combining also saves work that the combiner design still does. With a combiner the map tasks serialise and sort all one million records before the combiner sees them. With in-mapper combining those records are never created.

All three jobs give 34 averages that agree with a direct count of the file in Python. The full output is in [Task-B-large.txt](../Solutions/Results/Task-B-large.txt).

Two limits apply to these numbers. The papers are generated, so the averages themselves mean nothing. The run used Hadoop's standalone mode on one machine, so the comparison uses record and byte counts and no timings. Those counts depend on the input and the number of map tasks, and not on the hardware.

## Task C: Big data project analysis

ABC Investment Bank wants to turn social media, news, market data, broker notes and corporate data into buy, sell or hold decisions. The data is expected to reach hundreds of petabytes. The solution must be highly available, scalable and usable from London, New York, Tokyo, Hong Kong and Sydney, and its output is confidential.

### Task C.1: A data lake instead of a data warehouse alone

The Business Head's suggestion fits one part of the problem. A data warehouse holds data that has been cleaned and shaped into a fixed relational schema before it is loaded (Inmon, 2005). That suits the bank's corporate data, market data and broker notes, which already sit in Oracle and SQL Server. It does not suit the rest of the brief, for three reasons.

- **Variety.** The sources include posts, news text, pictures and video. A warehouse has no natural place for them, and forcing them into tables discards the content the models need. A data lake stores each source in its original format and applies a structure only when the data is read (Dixon, 2010; Microsoft Azure, no date a).
- **Volume.** A lake keeps its data in a distributed file system or an object store that grows by adding commodity machines (Shvachko et al., 2010). Storage is separate from processing, so the bank does not pay for database capacity on data that it mostly needs to keep (Armbrust et al., 2021). This matters at hundreds of petabytes.
- **Questions nobody has asked yet.** Trading signals are found by experiment. Analysts and models need the raw history to test new ideas, and a warehouse keeps only what its schema anticipated.

So I would build a data lake and keep the warehouse as one of its consumers. The cleaned and structured part of the lake still feeds relational tables for reporting, and the Business Head keeps the tools he knows.

The approach to implementing it has six parts.

1. **Ingestion.** Batch loads bring in call detail records and regular extracts from the Oracle and SQL Server systems. Streaming sources, which are social media, news and price feeds, arrive through a distributed log such as Apache Kafka (Kreps, Narkhede and Rao, 2011). The same events then serve the lake and the real-time path in Task C.2.
2. **Storage in zones.** A raw zone keeps everything exactly as received and is never changed. A cleansed zone holds validated and deduplicated data in a columnar format. A curated zone holds the datasets that analysts and models use, such as mentions joined to instruments and prices (Sawadogo and Darmont, 2021).
3. **Catalogue.** Every dataset is registered with its schema, owner, source and lineage. Without a catalogue a lake becomes a data swamp, where nobody can find or trust anything (Cloudera, no date).
4. **Security and governance.** Data is encrypted at rest and in transit, access is granted by role and by zone, and every access is logged. The curated signals and the trading decisions get the tightest controls, because they are the bank's competitive advantage.
5. **Processing.** Batch engines work over the history for model training and backtesting. A stream processor handles fresh events.
6. **Consumption.** Analysts query the curated zone with SQL engines such as Hive or Spark SQL, the research team uses notebooks, and the decision service and the warehouse receive feeds.

I would start with one use case, such as social media mentions joined to market data for a single market, and add sources once that works. Loading everything first is how swamps begin.

### Task C.2: Is MapReduce suitable for near real-time processing?

MapReduce is not the best choice for this requirement. It was designed for batch jobs over a complete, stored input (Dean and Ghemawat, 2008), and four properties of that design work against a timely response.

- **The input must be finite.** A job reads files that already exist, and then it ends. Social media is a stream with no end. To use MapReduce the stream has to be cut into files with a job run on each, so the delay can never be shorter than the file interval plus the running time of the job.
- **Every job pays a fixed cost.** A job has to be scheduled, start a JVM for each task and read its input from disk before any result appears. That cost is paid on every run, however little new data there is.
- **Data goes through disk between stages.** Map output is sorted and written to disk, moved across the network and written again by the reducers. An analysis with several steps chains jobs together through files (Zaharia et al., 2012).
- **Nothing is remembered between runs.** A question such as "is this share being mentioned three times more than in the last hour?" needs a running window. MapReduce has no windows and no state, so each run recomputes from the files.

The best approach is stream processing, in three layers.

1. **A log for ingestion.** Kafka keeps the incoming events in order, replicated and replayable, and partitions them so that many consumers can read in parallel (Kreps, Narkhede and Rao, 2011).
2. **A stream processor with state.** Apache Flink processes each event as it arrives. It supports windows based on the time an event happened, which matters because posts arrive late and out of order, and it checkpoints its state so that results stay correct after a failure (Carbone et al., 2015; Apache Flink, no date). Spark Structured Streaming is the alternative. It processes small batches, its documentation gives end-to-end latencies as low as 100 milliseconds, and it shares code with batch Spark jobs (Armbrust et al., 2018; Apache Spark, 2026).
3. **A batch layer over the lake.** Models, baselines and backtests still need years of history. Spark does this work in memory and is faster than MapReduce for jobs with several steps (Zaharia et al., 2012; GeeksforGeeks, no date).

The real-time path would work as follows. Each post is cleaned and linked to the financial instruments it mentions. A sentiment score is attached. Mentions are counted per instrument in sliding windows of about a minute and compared with that instrument's normal level. A spike is then joined with market data, because the brief says social media must not be used in isolation. The result goes to the decision service within seconds.

I recommend Flink for this path and Spark for batch work on the lake. If the bank wants one engine and one team, Spark for both is a reasonable simplification. Either way the batch and streaming sides read the same events, which is the split between a batch layer and a speed layer that Marz and Warren (2015) describe. Because Kafka and the raw zone retain the stream, the streaming code can also be replayed over history when the logic changes (Kreps, 2014).

MapReduce could still run overnight batch jobs. I would not add it, since Spark covers the same work.

### Task C.3: Hosting strategy

Three hosting models are relevant here (Mell and Grance, 2011).

| Option | For | Against |
| --- | --- | --- |
| Private: the bank's own data centres | Full control, which suits confidential output | Storage for hundreds of petabytes in several regions has to be bought and built years ahead |
| Public cloud | Capacity on demand, and regions in or near all five office locations | The data sits with a third party, so the controls must satisfy the bank and its regulators |
| Hybrid: both, connected | Each system runs where it fits best | Two environments to secure and operate |

I recommend a hybrid strategy. The public cloud carries the data lake and the processing, and the bank's data centres keep the existing systems of record.

| Component | Where it runs | Reason |
| --- | --- | --- |
| Data lake storage | Cloud object storage in three hub regions: Europe, North America and Asia-Pacific | Grows without advance purchase. Storage of this kind is built for durability: Amazon S3, for example, is designed for 99.999999999% durability and keeps each object in at least three availability zones (Amazon Web Services, no date b) |
| Batch and stream processing | Cloud clusters in the same regions, scaled automatically | Capacity follows the load, and batch clusters stop when idle |
| Oracle and SQL Server systems | The bank's data centres, as now | No migration risk to core systems. Changes are copied to the lake over dedicated private links |
| Decision service | The cloud, in private networks in all three hub regions | Close to every office, with no route from the public internet |

**Scalability.** Storage and processing scale separately. The object store grows as data arrives, clusters grow and shrink with the workload, and the ingestion log scales by adding partitions. Older raw data moves to cheaper archive tiers.

**High availability.** Each hub region spans at least three availability zones, and the log and the stream processor replicate across them. Stream jobs restart from their checkpoints. The decision service is active in all three regions, so an office that loses its nearest region is served by another. Curated data and decisions are small and are replicated to every hub. Raw data stays in its home region with one copy in a second region for disaster recovery, because three full copies of hundreds of petabytes would triple the largest cost. Failover is tested on a schedule, against agreed targets for recovery time and data loss.

**Global access.** London uses the European hub, New York the North American hub, and Tokyo, Hong Kong and Sydney the Asia-Pacific hub. Because markets open in sequence around the world, load moves between the hubs through the day.

**Confidentiality.** Everything is encrypted with keys that the bank holds. No component has a public endpoint, access follows least privilege, and all access is audited. Client data stays in the region its rules require. The cloud services used must meet financial industry compliance standards (Amazon Web Services, no date a; Microsoft Learn, no date).

**Regulation and lock-in.** The London office puts the bank under UK rules, which expect a firm that outsources something this important to manage concentration risk and to keep a tested exit plan (Prudential Regulation Authority, 2021). I would therefore build on open formats and engines, so that the workload can move to another provider. That gives the main benefit of a multi-cloud strategy (Microsoft Azure, no date b) without running two clouds from the first day.

## Conclusion

Task A built a three-table Hive warehouse and ran ten queries on it, and the results in this report come from a run that anyone can repeat. Task B computes the average number of authors per paper for each year. The submitted job is correct, and the second version sends about 7,300 times less data through the shuffle on a million records. Task C recommends a data lake that feeds the existing warehouse, stream processing in place of MapReduce for the near real-time requirement, and hybrid hosting across three regions.

## References

Amazon Web Services (no date a) *Financial Services on AWS: security and compliance*. Available at: https://aws.amazon.com/financial-services/security-compliance/ (Accessed: 5 April 2024).

Amazon Web Services (no date b) *Data protection in Amazon S3*. Available at: https://docs.aws.amazon.com/AmazonS3/latest/userguide/DataDurability.html (Accessed: 13 December 2026).

Apache (2016) *Reducer (Apache Hadoop Main 2.7.2 API)*. Available at: https://hadoop.apache.org/docs/r2.7.2/api/org/apache/hadoop/mapreduce/Reducer.html (Accessed: 5 April 2024).

Apache Flink (no date) *Apache Flink Documentation*. Available at: https://nightlies.apache.org/flink/flink-docs-stable/ (Accessed: 6 April 2024).

Apache Spark (2026) *Structured Streaming Programming Guide*. Spark 4.3.0. Available at: https://spark.apache.org/docs/latest/streaming/index.html (Accessed: 13 December 2026).

Armbrust, M. et al. (2018) 'Structured Streaming: a declarative API for real-time applications in Apache Spark', *Proceedings of the 2018 International Conference on Management of Data (SIGMOD '18)*, pp. 601-613.

Armbrust, M. et al. (2021) 'Lakehouse: a new generation of open platforms that unify data warehousing and advanced analytics', *11th Conference on Innovative Data Systems Research (CIDR '21)*.

Carbone, P. et al. (2015) 'Apache Flink: stream and batch processing in a single engine', *Bulletin of the IEEE Computer Society Technical Committee on Data Engineering*, 38(4), pp. 28-38.

Cloudera (no date) *Data Lake*. Available at: https://docs.cloudera.com/management-console/cloud/data-lakes/topics/mc-data-lake.html (Accessed: 7 April 2024).

Dean, J. and Ghemawat, S. (2008) 'MapReduce: simplified data processing on large clusters', *Communications of the ACM*, 51(1), pp. 107-113.

Dixon, J. (2010) 'Pentaho, Hadoop, and data lakes', *James Dixon's Blog*, 14 October. Available at: https://jamesdixon.wordpress.com/2010/10/14/pentaho-hadoop-and-data-lakes/ (Accessed: 13 December 2026).

GeeksforGeeks (2023) *Hadoop Mapper in MapReduce*. Available at: https://www.geeksforgeeks.org/hadoop-mapper-in-mapreduce/ (Accessed: 7 April 2024).

GeeksforGeeks (no date) *Difference between MapReduce and Apache Spark*. Available at: https://www.geeksforgeeks.org/difference-between-mapreduce-and-apache-spark (Accessed: 5 April 2024).

Inmon, W. H. (2005) *Building the Data Warehouse*. 4th edn. Indianapolis: Wiley.

Kreps, J. (2014) 'Questioning the Lambda Architecture', *O'Reilly Radar*, 2 July. Available at: https://www.oreilly.com/radar/questioning-the-lambda-architecture/ (Accessed: 13 December 2026).

Kreps, J., Narkhede, N. and Rao, J. (2011) 'Kafka: a distributed messaging system for log processing', *Proceedings of the 6th International Workshop on Networking Meets Databases (NetDB)*.

Lin, J. and Dyer, C. (2010) *Data-Intensive Text Processing with MapReduce*. San Rafael: Morgan & Claypool. Available at: https://lintool.github.io/MapReduceAlgorithms/MapReduce-book-final.pdf (Accessed: 13 December 2026).

Macharia, N. (2021) 'How to write Pseudocode: A beginner's guide', *Medium*, 21 August. Available at: https://medium.com/@ngunyimacharia/how-to-write-pseudocode-a-beginners-guide-29956242698 (Accessed: 7 April 2024).

Marz, N. and Warren, J. (2015) *Big Data: Principles and Best Practices of Scalable Real-Time Data Systems*. Shelter Island: Manning.

Mell, P. and Grance, T. (2011) *The NIST Definition of Cloud Computing*. Special Publication 800-145. Gaithersburg: National Institute of Standards and Technology.

Microsoft Azure (no date a) *What is a Data Lake?* Available at: https://azure.microsoft.com/en-us/resources/cloud-computing-dictionary/what-is-a-data-lake (Accessed: 6 April 2024).

Microsoft Azure (no date b) *What is Multi-Cloud?* Available at: https://azure.microsoft.com/en-us/resources/cloud-computing-dictionary/what-is-multi-cloud (Accessed: 7 April 2024).

Microsoft Learn (no date) *Financial services industry compliance in Azure*. Available at: https://learn.microsoft.com/en-us/industry/financial-services/compliance-overview (Accessed: 5 April 2024).

Pedamkar, P. (2023) *HiveQL queries*. Available at: https://www.educba.com/hiveql-queries/ (Accessed: 6 April 2024).

Prudential Regulation Authority (2021) *Outsourcing and third party risk management*. Supervisory Statement SS2/21. London: Bank of England. Available at: https://www.bankofengland.co.uk/prudential-regulation/publication/2021/march/outsourcing-and-third-party-risk-management-ss (Accessed: 13 December 2026).

Sawadogo, P. and Darmont, J. (2021) 'On data lake architectures and metadata management', *Journal of Intelligent Information Systems*, 56(1), pp. 97-120.

Shvachko, K. et al. (2010) 'The Hadoop Distributed File System', *2010 IEEE 26th Symposium on Mass Storage Systems and Technologies (MSST)*, pp. 1-10.

Tutorialspoint (no date) *HiveQL - Select-Where*. Available at: https://www.tutorialspoint.com/hive/hiveql_select_where.htm (Accessed: 5 April 2024).

Zaharia, M. et al. (2012) 'Resilient distributed datasets: a fault-tolerant abstraction for in-memory cluster computing', *9th USENIX Symposium on Networked Systems Design and Implementation (NSDI '12)*, pp. 15-28.

The submitted report declared that Grammarly was used to improve its wording, with the prompts "Improve it", "Sound confident" and "Make it sound academic". The December 2026 revision was prepared with Claude.

## Revision note (December 2026)

The report was submitted in April 2024 as a PDF. This version was made from that PDF, and it differs in the following ways.

- **Screenshots replaced.** The submitted report showed each step as a screenshot from the university's virtual machine. The results here come from a new run on Hadoop 2.4.1 and Hive 1.2.2 in standalone mode, saved in `Solutions/Results`. `Solutions/run-all.sh` repeats the run.
- **Task A: header rows.** The tables now skip the first line of each CSV file. Without that, the column names load as a row and appear in four of the ten results of a test run.
- **Task A: descriptions.** The table of roles and columns is new. The notes under Queries 3, 7 and 10 on what each result does and does not show are new. The query text and the explanations are as submitted.
- **Task B: efficiency.** The submitted report said its design moved less data across the network. The opposite is true, and the section now says so. The second job, its pseudo-code and the measured comparison are new. The submitted job and its pseudo-code are unchanged.
- **Task C: expanded.** The submitted answers recommended a data lake, Spark or Flink in place of MapReduce, and a hybrid or multi-cloud strategy. The recommendations are the same. The reasons against a warehouse alone, the zones, the four properties of MapReduce, the real-time path, the comparison of hosting options, the component table and the paragraph on regulation were added. The submitted five-step lake approach and six-part hosting strategy are kept inside the new text.
- **Conclusion.** The submitted conclusion described the report in general terms. It was replaced by a summary of the three results.
- **References.** Seventeen sources were added for the new material. Six submitted references that the revised text does not cite were removed.
