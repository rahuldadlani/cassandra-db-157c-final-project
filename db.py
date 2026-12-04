"""Shared backend: Neo4j connection, cypher file helpers, and password hashing."""
import hashlib
import hmac
import os
import secrets
import time
from pathlib import Path

from neo4j import GraphDatabase
from neo4j.exceptions import ServiceUnavailable

BASE_DIR = Path(__file__).resolve().parent
QUERIES_DIR = BASE_DIR / 'cypher-queries'

NEO4J_URI = os.environ.get('NEO4J_URI', 'bolt://localhost:7687')
NEO4J_USER = os.environ.get('NEO4J_USER', 'neo4j')
NEO4J_PASSWORD = os.environ.get('NEO4J_PASSWORD', 'password123')


# ---------- connection ----------

def connect(retries=10, delay=5):
    # notifications off: otherwise a fresh DB warns that the FOLLOWS type doesn't exist yet
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD),
                                  notifications_min_severity='OFF')
    for attempt in range(1, retries + 1):
        try:
            driver.verify_connectivity()
            return driver
        except ServiceUnavailable:
            if attempt == retries:
                driver.close()
                raise
            print(f'Waiting for Neo4j at {NEO4J_URI} (attempt {attempt}/{retries})...')
            time.sleep(delay)


# ---------- cypher file helpers ----------

def read_cypher_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read().strip().rstrip(';')


def run_cypher_file(session, filepath, **params):
    """Run the query in a .cypher file and return its records as a list."""
    return list(session.run(read_cypher_file(filepath), **params))


def write_batch(session, filepath, rows):
    """Run an `UNWIND $rows ...` write query from a .cypher file in one transaction."""
    query = read_cypher_file(filepath)
    session.execute_write(lambda tx: tx.run(query, rows=rows).consume())


# ---------- passwords ----------
# Stored as 'pbkdf2_sha256$<iterations>$<salt hex>$<hash hex>'.

def hash_password(plain, iterations=1_000):
    # Low iteration count keeps seeding ~107k users fast; it's stored in the string,
    # so new passwords can use a higher count without breaking old ones.
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', plain.encode(), salt, iterations)
    return f'pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}'


def verify_password(plain, stored):
    try:
        algorithm, iterations, salt_hex, hash_hex = stored.split('$')
        if algorithm != 'pbkdf2_sha256':
            return False
        digest = hashlib.pbkdf2_hmac('sha256', plain.encode(),
                                     bytes.fromhex(salt_hex), int(iterations))
    except (AttributeError, ValueError):
        return False
    return hmac.compare_digest(digest.hex(), hash_hex)
