MATCH (a:User {username: $follower}), (b:User {username: $followee})
CREATE (a)-[:FOLLOWS]->(b)
