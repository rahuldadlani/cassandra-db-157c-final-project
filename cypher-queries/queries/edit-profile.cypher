MATCH (u:User {username: $username})
SET u.name = $name, u.email = $email, u.bio = $bio
