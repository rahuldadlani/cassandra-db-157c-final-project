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

###  Install the cassandra driver
```pip install requirements.txt```


