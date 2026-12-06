MATCH (a:User {username: $username_a}), (b:User {username: $username_b}),
path = shortestPath((a)-[:FOLLOWS*..4]->(b)) 
RETURN [n IN nodes(path) | n.username] AS paths, length(path) as degrees