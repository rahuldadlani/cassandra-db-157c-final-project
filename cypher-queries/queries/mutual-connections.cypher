MATCH (a:User {username: $user_a})-[:FOLLOWS]->(common:User)<-[:FOLLOWS]-(b:User {username: $user_b})
RETURN common.username AS username, common.name AS name
ORDER BY common.username
