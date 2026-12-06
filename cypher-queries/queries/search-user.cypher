
MATCH (u:User)
WHERE toLower(u.username) CONTAINS toLower($term)
RETURN u.username AS user 
ORDER by user ASC 
LIMIT 10 