# COMP1835 - Graph and Modern Databases

Coursework for the Graph and Modern Databases module of the MSc Data Science at the University of Greenwich. It uses four kinds of NoSQL database: key-value, wide-column, document and graph.

## Coursework

The coursework had two parts: a peer review of a research paper that compares SQL and NoSQL databases, and five implementation assignments. This folder holds the implementation. The written report, with the peer review and the discussion of each design, is not in this repository.

Each assignment models a small system. Four of them load sample data into a database and run at least ten queries on it. The third validates a JSON document against a schema.

| Assignment | Database | What it models | Data | Queries |
| --- | --- | --- | --- | --- |
| 1 | Redis | Event management: two events with their attendees, ticket prices and schedules, held in hashes, sets, sorted sets, lists and strings | `Redis.redis` | `Redis-Queries.redis` (10) |
| 2 | Apache Cassandra | A blog platform: a `posts` table of 40 posts, each with a set of tags | `Cassandra.cql` | `Cassandra-Queries.cql` (11) |
| 3 | JSON | A library system: a nested document and the JSON Schema (draft 4) that validates it | `Library.json` | `Library.schema.json` |
| 4 | MongoDB | A bookstore: a `Books` collection of 30 documents with different fields, nested reviews and availability by store | `MongoDB.js` | `MongoDB-Queries.js` (10) |
| 5 | Neo4j | A social network: 26 users and 10 interests joined by `FRIEND_OF`, `FOLLOWS` and `INTERESTED_IN` relationships | `Neo4J.cypher` | `Neo4J-Queries.cypher` (10) |

The files are in [Coursework/Solutions](Coursework/Solutions). The folder [Coursework/Results](Coursework/Results) holds every query with its output, saved from a run on Redis 7.4, Cassandra 5.0, MongoDB 8.0 and Neo4j 5.26.

### Running it

You need Docker with Compose. Nothing else has to be installed, because the script uses the shells inside the containers.

```bash
cd Coursework
docker compose up -d --wait
./run-all.sh
docker compose down
```

`docker compose up` starts the four databases and waits until they answer, which takes about a minute. `run-all.sh` empties them, loads the data, runs the 41 queries in order and writes each query with its output to `Results/`. It ends with an error if a query fails.

Some queries change the data, so a query file gives the saved results only when it runs once, in order, on freshly loaded data. `run-all.sh` takes care of that.

To run one file by hand, use the shell inside its container. The `Solutions` folder is mounted at `/coursework`.

```bash
docker compose exec redis sh -c 'redis-cli < /coursework/Redis-Queries.redis'
docker compose exec cassandra cqlsh -f /coursework/Cassandra-Queries.cql
docker compose exec -T mongodb mongosh --quiet BookstoreDB < Solutions/MongoDB-Queries.js
docker compose exec neo4j cypher-shell --format verbose -f /coursework/Neo4J-Queries.cypher
```

While the containers run, the Neo4j Browser is at <http://localhost:7474>. The database has no password.

The JSON document is checked against its schema with a validator, for example:

```bash
pip install check-jsonschema
check-jsonschema --schemafile Solutions/Library.schema.json Solutions/Library.json
```

### The Redis queries

`redis-cli` does not accept comments in a file it reads, so the Redis queries are described here. The other query files carry a comment above each query.

| Query | Command | What it does |
| --- | --- | --- |
| 1 | `HGETALL event:1` | Reads every field of an event |
| 2 | `SMEMBERS attendees:1` | Lists the attendees of an event |
| 3 | `ZRANGE ticket_prices:1 0 -1 WITHSCORES` | Lists the ticket types of an event from cheapest to dearest, with prices |
| 4 | `SADD attendees:1 "Charlie"` | Adds an attendee to an event |
| 5 | `SREM attendees:2 "Chris"` | Removes an attendee from an event |
| 6 | `INCRBY tickets_sold:1 1` | Adds one to the ticket sales counter of an event |
| 7 | `SISMEMBER attendees:1 "John"` | Checks whether a person is registered for an event |
| 8 | `LRANGE schedule:2 0 -1` | Reads the schedule of an event |
| 9 | `HSET event:1 date "2024-05-05"` | Changes the date of an event |
| 10 | `GET attendee_event:John` | Finds the event a person is registered for |

### Notes on the results

- Redis query 8 returns the schedule with the last activity first. The data file builds each schedule with `LPUSH`, which adds every new item at the head of the list.
- Redis query 6 changes the separate counter `tickets_sold:1`. The `tickets_sold` field inside the `event:1` hash keeps its first value.
- Cassandra queries 2, 4 and 7 filter on columns outside the primary key, so they need `ALLOW FILTERING` and scan the whole table. That is fine for 40 rows.
- Neo4j query 1 returns Daisy twice, because each friendship is stored as two relationships, one in each direction, and the query matches both.

### Changes since submission

The data and the queries are the ones submitted in April 2024. In December 2026 they were put into files that run as scripts:

- The Redis commands, the JSON document and schema, the Cassandra keyspace and table definitions and all the queries were in the report only. They are now files in `Solutions`.
- Every statement in `Neo4J.cypher` now ends with a semicolon, so the file runs in one go. Its first relationship statement repeated the friendship of Alice and Bob. It now creates the friendship of Liam and Mia, as in the report, which query 10 depends on.
- `compose.yaml`, `run-all.sh` and the `Results` folder are new.

## Weekly labs

| Week | Contents |
| --- | --- |
| 5 | Two product documents in JSON |
