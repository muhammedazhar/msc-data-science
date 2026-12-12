#!/usr/bin/env bash
# Loads the coursework data into the four databases from compose.yaml, runs
# every query in order, and saves each query with its output in Results/.
#
#   docker compose up -d --wait
#   ./run-all.sh
#
# The script first empties the databases inside those containers, so it can be
# run again. It does not touch any database outside this compose project.

set -euo pipefail
cd "$(dirname "$0")"

out=Results
mkdir -p "$out"
failed=0

# Run a command inside one of the compose services.
in_service() { docker compose exec -T "$@"; }

redis_shell() { in_service redis redis-cli --no-raw; }
cassandra_shell() { in_service cassandra cqlsh --request-timeout=60 -k blog_platform; }
# mongosh prints its prompt before every line it reads from a pipe, and gives
# every document a new _id on each load. Both are left out of the saved output.
mongodb_shell() { in_service mongodb mongosh --quiet BookstoreDB | sed -e 's/^BookstoreDB> //' -e '/^$/d' -e '/^ *_id: ObjectId(/d'; }
# cypher-shell ends each table with a timing line that changes on every run.
neo4j_shell() { in_service neo4j cypher-shell --format verbose | sed -e '/^ready to start consuming/d' -e '/^$/d'; }

# Print one block of a query file, then what the database returned for it.
# Blocks are separated by one blank line in the saved output.
run_block() {
    local block=$1 shell=$2
    if [ "$first_block" -eq 0 ]; then
        echo
    fi
    first_block=0
    printf '%s' "$block"
    # A block made only of comments is a heading, not a query.
    if printf '%s' "$block" | grep -qvE '^(--|//)'; then
        if ! printf '%s' "$block" | "$shell" 2>&1; then
            failed=1
            echo "The database shell reported a failure for this block."
        fi
    fi
}

# Send a query file to a database one blank-line-separated block at a time.
transcript() {
    local file=$1 shell=$2 block="" line
    first_block=1
    while IFS= read -r line || [ -n "$line" ]; do
        if [ -n "$line" ]; then
            block+="$line"$'\n'
        elif [ -n "$block" ]; then
            run_block "$block" "$shell"
            block=""
        fi
    done < "Solutions/$file"
    if [ -n "$block" ]; then
        run_block "$block" "$shell"
    fi
}

echo "Redis: loading the data and running the queries"
version=$(in_service redis redis-cli --raw INFO server < /dev/null | tr -d '\r' | sed -n 's/^redis_version://p')
in_service redis redis-cli FLUSHALL < /dev/null > /dev/null
in_service redis sh -c 'redis-cli < /coursework/Redis.redis' < /dev/null > /dev/null
{
    printf 'Redis %s. Each command from Solutions/Redis-Queries.redis, then its reply.\n\n' "$version"
    transcript Redis-Queries.redis redis_shell
} > "$out/Redis.txt"

echo "Cassandra: loading the data and running the queries"
version=$(in_service cassandra nodetool version < /dev/null | sed -n 's/^ReleaseVersion: //p')
in_service cassandra cqlsh --request-timeout=60 -e "DROP KEYSPACE IF EXISTS blog_platform;" < /dev/null
in_service cassandra cqlsh --request-timeout=60 -f /coursework/Cassandra.cql < /dev/null > /dev/null
{
    printf 'Apache Cassandra %s. Each query from Solutions/Cassandra-Queries.cql, then its output.\n\n' "$version"
    transcript Cassandra-Queries.cql cassandra_shell
} > "$out/Cassandra.txt"

echo "MongoDB: loading the data and running the queries"
version=$(in_service mongodb mongosh --quiet --eval 'db.version()' < /dev/null)
in_service mongodb mongosh --quiet BookstoreDB --eval 'db.dropDatabase()' < /dev/null > /dev/null
in_service mongodb mongosh --quiet BookstoreDB /coursework/MongoDB.js < /dev/null
{
    printf 'MongoDB %s. Each query from Solutions/MongoDB-Queries.js, then its output.\n' "$version"
    printf 'The shell prints the first 20 documents of a longer result. The _id line of each document\n'
    printf 'is left out because it changes on every load.\n\n'
    transcript MongoDB-Queries.js mongodb_shell
} > "$out/MongoDB.txt"

echo "Neo4j: loading the data and running the queries"
version=$(in_service neo4j neo4j --version < /dev/null | tail -n 1)
echo 'MATCH (n) DETACH DELETE n;' | in_service neo4j cypher-shell
in_service neo4j cypher-shell -f /coursework/Neo4J.cypher < /dev/null
{
    printf 'Neo4j %s. Each query from Solutions/Neo4J-Queries.cypher, then its output.\n\n' "$version"
    transcript Neo4J-Queries.cypher neo4j_shell
} > "$out/Neo4J.txt"

# The shells do not all stop on a failed query, so look for error text as well.
if grep -nE 'Error|Exception|^\(error\)|ERR ' "$out"/*.txt; then
    failed=1
fi
if [ "$failed" -ne 0 ]; then
    echo "At least one query failed. Look in $out/ for the message." >&2
    exit 1
fi

echo "Done. The output of every query is in $out/."
