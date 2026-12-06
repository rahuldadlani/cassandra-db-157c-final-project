MATCH (u:User {username: $username})
RETURN count(u) > 0 AS exists
