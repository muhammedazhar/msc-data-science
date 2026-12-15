"""Test data and an independent check for the Task B MapReduce jobs.

    python bibliography.py generate 1000000 big.txt   write a synthetic bibliography
    python bibliography.py check big.txt part-r-00000 compare a job's output with a direct count

The generated file has the coursework's line format, authors|title|conference|year.
The papers are invented. Only the number of authors on each line and the year
matter to the job, so names and titles are drawn from short word lists.
"""

import random
import sys
from collections import defaultdict

SEED = 1702
YEARS = range(1990, 2024)
FIRST = ["A", "B", "C", "D", "E", "F", "G", "H", "J", "K", "L", "M", "N", "P", "R", "S", "T", "W", "Y", "Z"]
LAST = ["Zhang", "Cai", "Lu", "Smith", "Kumar", "Garcia", "Nguyen", "Okafor", "Rossi", "Tanaka",
        "Ivanov", "Haddad", "Silva", "Kim", "Mensah", "Novak", "Dubois", "Murphy", "Sato", "Ali"]
TOPIC = ["Hashing", "Indexing", "Ranking", "Clustering", "Sampling", "Caching", "Scheduling",
         "Compression", "Replication", "Partitioning"]
USE = ["Similarity Search", "Stream Processing", "Graph Analytics", "Query Optimisation",
       "Text Retrieval", "Recommendation", "Log Analysis", "Web Crawling"]
VENUE = ["SIGIR", "SIGMOD", "VLDB", "KDD", "WWW", "ICDE", "CIKM", "WSDM", "NeurIPS", "ICML"]


def generate(lines, path):
    """Write `lines` records. The same arguments always give the same file."""
    rng = random.Random(SEED)
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        for _ in range(lines):
            year = rng.choice(YEARS)
            # Later years get more authors per paper, so the averages differ
            # from year to year: about 1.6 for 1990 and about 4.0 for 2023.
            mean = 2.0 + 2.5 * (year - YEARS[0]) / (len(YEARS) - 1)
            authors = 1 + min(int(rng.expovariate(1.0 / (mean - 1.0))), 14)
            names = ", ".join(f"{rng.choice(FIRST)} {rng.choice(LAST)}" for _ in range(authors))
            title = f"{rng.choice(TOPIC)} for {rng.choice(USE)}"
            out.write(f"{names}|{title}|{rng.choice(VENUE)}|{year}\n")


def direct_averages(path):
    """Average authors per paper for each year, computed without MapReduce."""
    authors = defaultdict(int)
    papers = defaultdict(int)
    with open(path, encoding="utf-8") as lines:
        for line in lines:
            fields = line.rstrip("\n").split("|")
            if len(fields) < 4:
                continue
            year = fields[-1].strip()
            authors[year] += len([name for name in fields[0].split(",") if name.strip()])
            papers[year] += 1
    return {year: authors[year] / papers[year] for year in papers}


def check(input_path, output_path):
    """Compare a job's part file with the direct count. Returns 0 when they agree."""
    expected = direct_averages(input_path)
    found = {}
    with open(output_path, encoding="utf-8") as lines:
        for line in lines:
            year, value = line.split("\t")
            found[year.strip()] = float(value)
    wrong = [year for year in expected
             if year not in found or abs(found[year] - expected[year]) > 1e-6 * expected[year]]
    extra = [year for year in found if year not in expected]
    if wrong or extra:
        print(f"MISMATCH: {len(wrong)} years differ, {len(extra)} unexpected years")
        return 1
    print(f"OK: {len(expected)} years agree with a direct count of {input_path.split('/')[-1]}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "generate":
        generate(int(sys.argv[2]), sys.argv[3])
    elif len(sys.argv) == 4 and sys.argv[1] == "check":
        sys.exit(check(sys.argv[2], sys.argv[3]))
    else:
        sys.exit(__doc__)
