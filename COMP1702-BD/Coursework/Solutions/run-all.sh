#!/usr/bin/env bash
# Runs Task A (Hive) and Task B (MapReduce) and saves their output in Results/.
#
# Needs JAVA_HOME (Java 8), HADOOP_HOME, HIVE_HOME and python3. The saved
# results came from Hadoop 2.4.1 and Hive 1.2.2 with no cluster configured.
# Hadoop then runs in standalone mode: one JVM, with the local disk as its
# file system. In that mode "hadoop fs -put" below writes to /user/<you> on
# the local disk, so run it in a container or a virtual machine.

set -euo pipefail

: "${JAVA_HOME:?set JAVA_HOME to a Java 8 installation}"
: "${HADOOP_HOME:?set HADOOP_HOME}"
: "${HIVE_HOME:?set HIVE_HOME}"
export PATH="$JAVA_HOME/bin:$HADOOP_HOME/bin:$HIVE_HOME/bin:$PATH"
export HADOOP_USER_CLASSPATH_FIRST=true   # Hive 1.2 needs its own jline ahead of Hadoop's

here=$(cd "$(dirname "$0")" && pwd)
data="$here/../Datasets"
results="$here/Results"
work=$(mktemp -d)
mkdir -p "$results"

versions="$(hadoop version 2>/dev/null | head -1), $(hive --version 2>/dev/null | head -1)"

# ---------------------------------------------------------------- Task A
echo "Task A: Hive"
home="/user/$(whoami)"
hadoop fs -mkdir -p "$home" 2>/dev/null
hadoop fs -put -f "$data/Customers.csv" "$data/Products.csv" "$data/Sales.csv" "$home/" 2>/dev/null
{
    echo "Task A: output of Solution-A.sql ($versions)"
    echo "Each statement is echoed and followed by its result."
    (cd "$work" && hive -v \
        --hiveconf hive.metastore.warehouse.dir="$work/warehouse" \
        --hiveconf hive.cli.print.header=true \
        -f "$here/Solution-A.sql" 2> "$work/hive.log")
} > "$results/Task-A.txt"

# ---------------------------------------------------------------- Task B
echo "Task B: MapReduce"
mkdir -p "$work/classes"
javac -nowarn -classpath "$(hadoop classpath)" -d "$work/classes" \
    "$here/AuthorAverageCalculator.java" "$here/AuthorAverage.java" 2> "$work/javac.log"
jar -cf "$work/task-b.jar" -C "$work/classes" .

# run <label> <class> <input> [mode]: runs one job, then checks its output
# against a direct count in Python.
run() {
    hadoop jar "$work/task-b.jar" "$2" "$3" "$work/out-$1" ${4:-} > "$work/log-$1.txt" 2>&1
    python3 "$here/bibliography.py" check "$3" "$work/out-$1/part-r-00000"
}
counter() { grep -m1 "$2=" "$work/log-$1.txt" | cut -d= -f2; }

sample="$here/Solution-B.txt"
{
    echo "Task B: both jobs on Solution-B.txt ($(hadoop version 2>/dev/null | head -1))"
    echo
    echo "AuthorAverageCalculator (as submitted): $(run sample-submitted AuthorAverageCalculator "$sample")"
    echo "AuthorAverage (in-mapper combining):    $(run sample-inmapper AuthorAverage "$sample" inmapper)"
    echo
    echo "year  submitted  second version"
    paste "$work/out-sample-submitted/part-r-00000" "$work/out-sample-inmapper/part-r-00000" \
        | awk '{printf "%-5s %-10s %s\n", $1, $2, $4}'
} > "$results/Task-B-sample.txt"

big="$work/big.txt"
python3 "$here/bibliography.py" generate 1000000 "$big"
{
    echo "Task B: three designs on 1,000,000 generated records ($(hadoop version 2>/dev/null | head -1))"
    echo "Input: bibliography.py generate 1000000, $(wc -c < "$big") bytes"
    echo
    echo "submitted  AuthorAverageCalculator:    $(run big-submitted AuthorAverageCalculator "$big")"
    echo "combiner   AuthorAverage combiner:     $(run big-combiner AuthorAverage "$big" combiner)"
    echo "in-mapper  AuthorAverage inmapper:     $(run big-inmapper AuthorAverage "$big" inmapper)"
    echo
    echo "Input splits (map tasks): $(grep -m1 -o 'number of splits:[0-9]*' "$work/log-big-submitted.txt" | cut -d: -f2)"
    echo
    printf "%-30s %12s %12s %12s\n" "Counter" "submitted" "combiner" "in-mapper"
    for name in "Map input records" "Map output records" "Map output bytes" \
                "Combine input records" "Combine output records" \
                "Reduce shuffle bytes" "Reduce input records" "Reduce output records"; do
        printf "%-30s %12s %12s %12s\n" "$name" \
            "$(counter big-submitted "$name")" "$(counter big-combiner "$name")" "$(counter big-inmapper "$name")"
    done
    echo
    echo "Average authors per paper for each year (AuthorAverage, in-mapper combining)"
    cat "$work/out-big-inmapper/part-r-00000"
} > "$results/Task-B-large.txt"

echo "Results written to $results. Logs are in $work"
