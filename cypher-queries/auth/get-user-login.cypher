MATCH (u:User {username: $username})
RETURN u.username AS username, u.password AS password
