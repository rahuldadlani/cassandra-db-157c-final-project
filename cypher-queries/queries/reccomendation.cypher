MATCH (curr:User{username: $username})-[:FOLLOWS]-> (:User) -[:FOLLOWS]-> (suggestion:User) // If a logged in user (curr) following is following another user (suggestion)
WHERE suggestion <> curr // where the logged in user is NOT the suggestion 
    AND NOT (curr) -[:FOLLOWS]-> (suggestion) // and the current user is not already following suggested user 
RETURN DISTINCT(suggestion.username) AS friend_suggestion  // return the suggested user 
