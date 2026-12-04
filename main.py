import hashlib
import os
import secrets
import sys
import time
from pathlib import Path

import sqlparse
from cassandra.cluster import Cluster, NoHostAvailable
from cassandra.concurrent import execute_concurrent_with_args

BASE_DIR = Path(__file__).resolve().parent
QUERIES_DIR = BASE_DIR / 'cassandra-queries'
GPLUS_DIR = Path(os.environ.get('GPLUS_DIR', BASE_DIR / 'archive' / 'gplus' / 'gplus'))

CASSANDRA_HOST = os.environ.get('CASSANDRA_HOST', '127.0.0.1')
CASSANDRA_PORT = int(os.environ.get('CASSANDRA_PORT', '9042'))

# Feature categories used for the bio, with the sentence template for each.
# (job_title is excluded: gplus stores it as individual word tokens, not whole titles.
#  gender is anonymized as 1/2/3, and last_name isn't bio material.)
BIO_FIELDS = [
    ('institution', 'Works at {}.'),
    ('university', 'Studied at {}.'),
    ('place', 'Lives in {}.'),
]


def test_query(session):
    rows = session.execute('DESCRIBE KEYSPACES')

    for row in rows:
        print(row.name)


def read_cql_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return [s.strip() for s in sqlparse.split(f.read()) if s.strip()]


def execute_cql_file(session, filepath):
    for stmt in read_cql_file(filepath):
        session.execute(stmt)


def set_up_db(session):
    # All cql commands check if not exists before creating
    base = QUERIES_DIR / 'db-setup'

    execute_cql_file(session, base / 'create-keyspace.cql')
    execute_cql_file(session, base / 'use-keyspace.cql')

    # schema defined here
    execute_cql_file(session, base / 'create-table.cql')


# ---------- gplus data loading ----------

def parse_featnames(path):
    """Map feature index -> (category, value). Lines look like '4 institution:AMC Theatres'."""
    featnames = {}
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n')
            if not line:
                continue
            idx, _, feat = line.partition(' ')
            category, _, value = feat.partition(':')
            featnames[int(idx)] = (category, value.strip())
    return featnames


def add_features(features, node_id, bits, featnames):
    node = features.setdefault(node_id, {})
    for i, bit in enumerate(bits):
        if bit != '1':
            continue
        category, value = featnames.get(i, (None, ''))
        # skip empty values and the dataset's anonymized placeholders like 'non-ascii_971'
        if not value or value.startswith('non-ascii_'):
            continue
        values = node.setdefault(category, [])
        if value not in values:
            values.append(value)


def load_gplus_features(data_dir):
    """Return {node_id: {category: [values]}} merged across all ego networks."""
    features = {}
    for featnames_path in sorted(data_dir.glob('*.featnames')):
        ego_id = featnames_path.stem
        featnames = parse_featnames(featnames_path)

        feat_path = data_dir / f'{ego_id}.feat'
        if feat_path.exists():
            with open(feat_path, 'r', encoding='utf-8') as f:
                for line in f:
                    parts = line.split()
                    if parts:
                        add_features(features, parts[0], parts[1:], featnames)

        egofeat_path = data_dir / f'{ego_id}.egofeat'
        if egofeat_path.exists():
            with open(egofeat_path, 'r', encoding='utf-8') as f:
                add_features(features, ego_id, f.read().split(), featnames)
    return features


def build_bio(node_features):
    parts = [template.format(node_features[cat][0])
             for cat, template in BIO_FIELDS if node_features.get(cat)]
    return ' '.join(parts) or None


def make_user_row(node_id, node_features):
    # Column order matches insert-user.cql: name, username, email, password, bio
    password = hashlib.sha256(secrets.token_bytes(16)).hexdigest()
    return (
        node_id,
        f'User_{node_id}',
        f'{node_id}@example.com',
        password,
        build_bio(node_features),
    )


def populate_db(session):
    set_up_db(session)

    if not GPLUS_DIR.is_dir():
        sys.exit(f'gplus data not found at {GPLUS_DIR}. '
                 'See the "Data setup" section of the README (or set GPLUS_DIR).')

    print(f'Reading gplus features from {GPLUS_DIR} ...')
    features = load_gplus_features(GPLUS_DIR)
    rows = [make_user_row(node_id, feats) for node_id, feats in features.items()]
    print(f'Found {len(rows)} unique users. Inserting...')

    [insert_cql] = read_cql_file(QUERIES_DIR / 'insert' / 'insert-user.cql')
    insert_stmt = session.prepare(insert_cql)
    results = execute_concurrent_with_args(session, insert_stmt, rows,
                                           concurrency=100, raise_on_first_error=False)
    failures = [r for ok, r in results if not ok]
    print(f'Inserted {len(rows) - len(failures)} users ({len(failures)} failed).')
    if failures:
        print(f'First error: {failures[0]}')


def connect(retries=10, delay=5):
    cluster = Cluster([CASSANDRA_HOST], port=CASSANDRA_PORT)
    for attempt in range(1, retries + 1):
        try:
            return cluster, cluster.connect()
        except NoHostAvailable:
            if attempt == retries:
                raise
            print(f'Waiting for Cassandra at {CASSANDRA_HOST}:{CASSANDRA_PORT} '
                  f'(attempt {attempt}/{retries})...')
            time.sleep(delay)


def main():
    cluster, session = connect()
    try:
        test_query(session)
        populate_db(session)
    finally:
        cluster.shutdown()


if __name__ == '__main__':
    main()
