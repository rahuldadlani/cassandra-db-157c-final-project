MATCH (u:User {username: $username})-[:FOLLOWS]->(f:User)
RETURN f.username AS username, f.name AS name
ORDER BY f.username
