// Return top 10 most followed users 
MATCH () -[r:FOLLOWS] -> (u:User)
RETURN count(r) as followers, u.username as user 
ORDER BY followers DESC
LIMIT 10