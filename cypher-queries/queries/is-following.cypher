MATCH (a:User {username: $follower})-[:FOLLOWS]->(b:User {username: $followee})
RETURN count(b) > 0 AS following
