MATCH (u:User {username: $username})
RETURN u.name AS name, u.username AS username, u.email AS email, u.bio AS bio
