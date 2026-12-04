UNWIND $rows AS row
MERGE (u:User {username: row.username})
SET u.name = row.name, u.email = row.email, u.password = row.password, u.bio = row.bio
