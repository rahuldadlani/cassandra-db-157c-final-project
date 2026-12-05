// Edit profile: write the query that updates the logged-in user's name, email and bio.
// Params passed in from cli.py (already merged with the current values, so just set them):
//   $username (who to update), $name, $email, $bio (may be null)
MATCH (u:User {username: $username})
SET u.name = $name, u.email = $email, u.bio = $bio
