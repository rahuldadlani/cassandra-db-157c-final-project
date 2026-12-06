MATCH (a:User {username: $follower})-[r:FOLLOWS]->(b:User {username: $followee})
DELETE r
