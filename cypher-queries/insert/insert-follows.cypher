UNWIND $rows AS row
MATCH (a:User {username: row.src})
MATCH (b:User {username: row.dst})
CREATE (a)-[:FOLLOWS]->(b)
