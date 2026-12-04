# Overview
Cassandra runs on a docker container and the python file runs locally

Docker is port forwarding 9042 to the container's port 9042 on localhost

# Instructions
Write all of your queries in .cql files in the ./cassandra-queries directory

One cql query per function. One query per cql file

You can execute files using the `execute_cql_file()` function

# Setup
## Cassandra setup
### Install Cassandra docker container (skip if you did assignment 4)
```docker pull cassandra:5.0```

### Run a new container (NOTE: use a diff name for the container than in the assignment to get a fresh container. I changed cnode to cass-final-proj)
```docker run -d -p 9042:9042 --name cass-final-proj cassandra:5.0```

### Connect to cassandra server

## Python setup

### Set up the virtual env
```python3 -m venv venv```
```source venv/bin/activate```

###  Install dependencies
```pip install -r requirements.txt```

## Data setup
The Python loader reads the dataset from your local disk and sends inserts to Cassandra over port 9042, so the data does **not** need to be copied into the container. `archive/` and `archive.zip` are gitignored (they're ~860MB), so each teammate downloads them separately.

### Download data from here (save `archive.zip` in the repo root)
https://www.kaggle.com/datasets/pypiahmad/social-circles?resource=download

### Unzip into ./archive
```python3 -m zipfile -e archive.zip archive/```

You should now have `archive/gplus/gplus/*.feat`, `*.featnames`, etc. You can delete `archive/facebook*` and `archive/twitter*` if you want.

## Load the data
### Start Cassandra and wait until it's up (status shows `UN`)
```docker start cass-final-proj```

```docker exec cass-final-proj nodetool status```

### Create the keyspace/table and load the gplus users
```python main.py```

This creates keyspace `users` and table `users`, then inserts one row per gplus node:
- `name`: the node id
- `username`: `User_<node id>`
- `email`: `<node id>@example.com`
- `password`: a random sha256 hex string
- `bio`: built from the user's institution, university and place, or null if none are set

Rerunning is safe because inserts overwrite rows with the same username, but passwords are regenerated.

### Check it
```docker exec -it cass-final-proj cqlsh -e "SELECT * FROM users.users LIMIT 5;"```

### Optional overrides (environment variables)
- `CASSANDRA_HOST` (default `127.0.0.1`)
- `CASSANDRA_PORT` (default `9042`)
- `GPLUS_DIR` (default `./archive/gplus/gplus`)



