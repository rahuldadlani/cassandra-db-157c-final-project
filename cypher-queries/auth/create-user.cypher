INSERT (u: User {username: $username})
SET u.name = $username, u.email = $email, u.password = $password, u.bio = $bio
