# COMP1835 - Graph and Modern Databases

Coursework files for the Graph and Modern Databases module of the MSc Data Science at the University of Greenwich. The coursework uses three kinds of NoSQL database: wide-column, document and graph.

## Coursework

The folder [Coursework/Solutions](Coursework/Solutions) holds the sample data for three databases. It does not hold the table definitions, the queries or the report yet.

| File | Database | Contents |
| --- | --- | --- |
| `Cassandra.cql` | Apache Cassandra | 40 blog posts inserted into a `posts` table in the `blog_platform` keyspace, with tags, views and likes |
| `MongoDB.js` | MongoDB | 30 documents inserted into a `Books` collection, with nested reviews and availability by store |
| `Neo4J.cypher` | Neo4j | A small social graph of 26 users and 10 interests, with `FRIEND_OF`, `FOLLOWS` and `INTERESTED_IN` relationships |

### Loading the data

`Cassandra.cql` expects the `blog_platform` keyspace and the `posts` table to exist. Create them first, then run:

```bash
cqlsh -f Coursework/Solutions/Cassandra.cql
```

For MongoDB, run the script against a database of your choice:

```bash
mongosh <database> Coursework/Solutions/MongoDB.js
```

For Neo4j, paste the node statements from `Neo4J.cypher` into the Neo4j Browser, then run the relationship statements one at a time. They are not separated by semicolons, so the file does not run as a single script.

## Weekly labs

| Week | Contents |
| --- | --- |
| 5 | Two product documents in JSON |
