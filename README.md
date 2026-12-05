# Overview
Neo4j runs in a Docker container and the Python file runs locally.

Docker forwards localhost ports 7687 (Bolt, used by the Python driver) and 7474 (Neo4j Browser UI) to the container.

# Instructions
Write all of your queries in .cypher files in the ./cypher-queries directory

One cypher query per function. One query per cypher file

You can run files using the `run_cypher_file()` function (or `write_batch()` for `UNWIND $rows` inserts)

# Setup
## Neo4j setup
### Pull the Neo4j image
```docker pull neo4j:5.26```

### Run a new container
```docker run -d --name neo4j-final-proj -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password123 -e NEO4J_server_memory_heap_max__size=2G -e NEO4J_server_memory_pagecache_size=1G neo4j:5.26```

### Wait until it's up (look for `Started.`, then Ctrl-C)
```docker logs -f neo4j-final-proj```

The browser UI is at http://localhost:7474 (user `neo4j`, password `password123`).

After a reboot / Docker restart, just run `docker start neo4j-final-proj`. The data is kept in the container.

## Python setup

### Set up the virtual env
```python3 -m venv venv```
```source venv/bin/activate```

###  Install dependencies
```pip install -r requirements.txt```

## Data setup
The Python loader reads the dataset from your local disk and sends it to Neo4j over port 7687, so the data does **not** need to be copied into the container. `archive/` and `archive.zip` are gitignored (they're ~860MB), so each teammate downloads them separately.

### Download data from here (save `archive.zip` in the repo root)
https://www.kaggle.com/datasets/pypiahmad/social-circles?resource=download

### Unzip into ./archive
```python3 -m zipfile -e archive.zip archive/```

You should now have `archive/gplus/gplus/*.feat`, `*.featnames`, etc. and `archive/gplus_combined.txt`. You can delete `archive/facebook*` and `archive/twitter*` if you want.

## Load the data
```python main.py```

This creates a uniqueness constraint on `User.username`, then loads:
- One `:User` node per gplus node (~107k), with properties:
  - `name`: the node id
  - `username`: `User_<node id>`
  - `email`: `<node id>@example.com`
  - `password`: a random sha256 hex string
  - `bio`: built from the user's institution, university and place, or null if none are set
- `(:User)-[:FOLLOWS]->(:User)` relationships from `gplus_combined.txt`, deduplicated (~13.7M). **This takes several minutes.**

Rerunning is safe. Users are merged by username (their passwords get regenerated), and FOLLOWS are skipped if any already exist. To wipe the graph and load everything from scratch:

```python main.py --reload```

### Check it
```docker exec -it neo4j-final-proj cypher-shell -u neo4j -p password123 "MATCH (u:User)-[:FOLLOWS]->(v) RETURN u.username, u.bio, v.username LIMIT 5;"```

## Using the CLI
```python cli.py```

You start at a menu with **Log in**, **Register** and **Quit**. Logging out brings you back to it.

**Register** asks for name, username, email, password (entered twice) and an optional bio. It hashes the password and runs `cypher-queries/auth/create-user.cypher` with `$name`, `$username`, `$email`, `$password`, `$bio`. That query is yours to write; until then, Register just says the file is empty. A username that's already taken is rejected by the uniqueness constraint.

Log in with a registered user or any seeded user. Every seeded user's password is `password123`, for example:
- Username: `User_114985346359714431656`
- Password: `password123`

Passwords are stored as salted PBKDF2 hashes (`pbkdf2_sha256$<iterations>$<salt>$<hash>`), never plaintext. Use `hash_password()` / `verify_password()` in `db.py`.

After logging in you get a numbered menu. To add a menu item:
1. Write the query in a `.cypher` file under `cypher-queries/`, using params like `$username`
2. Write a function `def my_feature(session, username):` in `cli.py` that calls `run_cypher_file(session, path, username=username)` and prints the rows (there's a commented example in `cli.py`)
3. Add `('My feature', my_feature)` to the `MENU` list

## Code layout
- `db.py`: Neo4j connection, `.cypher` file helpers, password hashing (shared)
- `main.py`: loads the gplus dataset into Neo4j
- `cli.py`: interactive login + menu

### Optional overrides (environment variables)
- `NEO4J_URI` (default `bolt://localhost:7687`)
- `NEO4J_USER` (default `neo4j`)
- `NEO4J_PASSWORD` (default `password123`)
- `GPLUS_DIR` (default `./archive/gplus/gplus`)
- `GPLUS_EDGES` (default `./archive/gplus_combined.txt`)
