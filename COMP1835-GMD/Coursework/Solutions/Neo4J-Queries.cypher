// COMP1835 coursework, Assignment 5: queries on the social network.
// Run after Neo4J.cypher. None of these queries changes the graph.
//   cypher-shell -f Neo4J-Queries.cypher

// 1. Find friends of a specific user
MATCH (u:User {name: "Charlie"})-[:FRIEND_OF]-(friend) RETURN friend.name;

// 2. Find users interested in a specific topic
MATCH (u:User)-[:INTERESTED_IN]->(i:Interest {name: "Cycling"}) RETURN u.name;

// 3. Find common interests between two users
MATCH (a:User {name: "Alice"})-[:INTERESTED_IN]->(i:Interest)<-[:INTERESTED_IN]-(m:User {name: "Mia"}) RETURN i.name;

// 4. Recommend friends to a user based on common interests
MATCH (u:User {name: "Alice"})-[:INTERESTED_IN]->(i:Interest)<-[:INTERESTED_IN]-(other:User) WHERE NOT (u)-[:FRIEND_OF]-(other) RETURN DISTINCT other.name;

// 5. Find users with the most interests in common with another user
MATCH (u:User {name: "Alice"})-[:INTERESTED_IN]->(i:Interest)<-[:INTERESTED_IN]-(other:User) RETURN other.name, COUNT(*) AS commonInterests ORDER BY commonInterests DESC;

// 6. Count the number of friends for each user
MATCH (u:User)-[:FRIEND_OF]->(friend) RETURN u.name, COUNT(friend) AS numberOfFriends;

// 7. Find isolated users (users without friends)
MATCH (u:User) WHERE NOT EXISTS ((u)-[:FRIEND_OF]-()) RETURN u.name;

// 8. Find users who follow but are not friends with another user
MATCH (u:User)-[:FOLLOWS]->(other:User) WHERE NOT EXISTS ((u)-[:FRIEND_OF]-(other)) RETURN u.name, other.name;

// 9. Find users with no interests
MATCH (u:User) WHERE NOT EXISTS ((u)-[:INTERESTED_IN]->(:Interest)) RETURN u.name;

// 10. Recommend new interests to users based on their friends' interests
MATCH (u:User {name: "Mia"})-[:FRIEND_OF]->(:User)-[:INTERESTED_IN]->(i:Interest) WHERE NOT EXISTS ((u)-[:INTERESTED_IN]->(i)) RETURN DISTINCT i.name;
