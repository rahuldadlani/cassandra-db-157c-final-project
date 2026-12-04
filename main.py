import argparse
import hashlib
import os
import secrets
import sys
import time
from pathlib import Path

from neo4j import GraphDatabase
from neo4j.exceptions import ServiceUnavailable

BASE_DIR = Path(__file__).resolve().parent
QUERIES_DIR = BASE_DIR / 'cypher-queries'
GPLUS_DIR = Path(os.environ.get('GPLUS_DIR', BASE_DIR / 'archive' / 'gplus' / 'gplus'))
GPLUS_EDGES = Path(os.environ.get('GPLUS_EDGES', BASE_DIR / 'archive' / 'gplus_combined.txt'))

NEO4J_URI = os.environ.get('NEO4J_URI', 'bolt://localhost:7687')
NEO4J_USER = os.environ.get('NEO4J_USER', 'neo4j')
NEO4J_PASSWORD = os.environ.get('NEO4J_PASSWORD', 'password123')

USER_BATCH = 5_000
EDGE_BATCH = 10_000

# Feature categories used for the bio, with the sentence template for each.
# (job_title is excluded: gplus stores it as individual word tokens, not whole titles.
#  gender is anonymized as 1/2/3, and last_name isn't bio material.)
BIO_FIELDS = [
    ('institution', 'Works at {}.'),
    ('university', 'Studied at {}.'),
    ('place', 'Lives in {}.'),
]


# ---------- cypher file helpers ----------

def read_cypher_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read().strip().rstrip(';')


def run_cypher_file(session, filepath, **params):
    return list(session.run(read_cypher_file(filepath), **params))


def write_batch(session, filepath, rows):
    query = read_cypher_file(filepath)
    session.execute_write(lambda tx: tx.run(query, rows=rows).consume())


def test_query(session):
    for record in session.run('CALL dbms.components() YIELD name, versions, edition'):
        print(f"{record['name']} {record['versions'][0]} ({record['edition']})")


def set_up_db(session):
    run_cypher_file(session, QUERIES_DIR / 'db-setup' / 'create-user-constraint.cypher')


def clear_graph(session):
    print('Clearing the graph (--reload)...')
    run_cypher_file(session, QUERIES_DIR / 'db-setup' / 'clear-graph.cypher')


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


def username_for(node_id):
    return f'User_{node_id}'


def make_user_row(node_id, node_features):
    return {
        'name': node_id,
        'username': username_for(node_id),
        'email': f'{node_id}@example.com',
        'password': hashlib.sha256(secrets.token_bytes(16)).hexdigest(),
        'bio': build_bio(node_features),
    }


def load_users(session, features):
    rows = [make_user_row(node_id, feats) for node_id, feats in features.items()]
    insert_file = QUERIES_DIR / 'insert' / 'insert-users.cypher'
    for i in range(0, len(rows), USER_BATCH):
        write_batch(session, insert_file, rows[i:i + USER_BATCH])
    print(f'Loaded {len(rows)} users.')


def iter_unique_edges(path, node_ids):
    """Yield (src, dst) node-id pairs from gplus_combined.txt, deduplicated.

    Pairs are stored as one int (src_idx * N + dst_idx) to keep the seen-set small.
    Edges with an endpoint that isn't a known user are skipped and counted.
    """
    idx = {node_id: i for i, node_id in enumerate(node_ids)}
    n = len(node_ids)
    seen = set()
    stats = {'lines': 0, 'duplicates': 0, 'unknown': 0}
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.split()
            if len(parts) != 2:
                continue
            stats['lines'] += 1
            a, b = idx.get(parts[0]), idx.get(parts[1])
            if a is None or b is None:
                stats['unknown'] += 1
                continue
            key = a * n + b
            if key in seen:
                stats['duplicates'] += 1
                continue
            seen.add(key)
            yield parts[0], parts[1]
    print(f"Read {stats['lines']} edge lines: {stats['duplicates']} duplicates, "
          f"{stats['unknown']} with unknown users skipped.")


def load_follows(session, node_ids):
    [existing] = run_cypher_file(session, QUERIES_DIR / 'queries' / 'count-follows.cypher')
    if existing['n'] > 0:
        print(f"{existing['n']} FOLLOWS already loaded, skipping (use --reload to redo).")
        return

    if not GPLUS_EDGES.is_file():
        sys.exit(f'gplus edge file not found at {GPLUS_EDGES}. '
                 'See the "Data setup" section of the README (or set GPLUS_EDGES).')

    print(f'Loading FOLLOWS from {GPLUS_EDGES} (this takes a while)...')
    insert_file = QUERIES_DIR / 'insert' / 'insert-follows.cypher'
    batch, total, start = [], 0, time.time()
    for src, dst in iter_unique_edges(GPLUS_EDGES, node_ids):
        batch.append({'src': username_for(src), 'dst': username_for(dst)})
        if len(batch) == EDGE_BATCH:
            write_batch(session, insert_file, batch)
            total += len(batch)
            batch = []
            if total % 1_000_000 == 0:
                print(f'  {total:,} follows loaded ({time.time() - start:.0f}s)')
    if batch:
        write_batch(session, insert_file, batch)
        total += len(batch)
    print(f'Loaded {total:,} FOLLOWS in {time.time() - start:.0f}s.')


def populate_db(session, reload=False):
    if reload:
        clear_graph(session)
    set_up_db(session)

    if not GPLUS_DIR.is_dir():
        sys.exit(f'gplus data not found at {GPLUS_DIR}. '
                 'See the "Data setup" section of the README (or set GPLUS_DIR).')

    print(f'Reading gplus features from {GPLUS_DIR} ...')
    features = load_gplus_features(GPLUS_DIR)
    print(f'Found {len(features)} unique users. Inserting...')
    load_users(session, features)
    load_follows(session, list(features))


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


def main():
    parser = argparse.ArgumentParser(description='Load the gplus dataset into Neo4j.')
    parser.add_argument('--reload', action='store_true',
                        help='delete everything in the graph first, then load from scratch')
    args = parser.parse_args()

    driver = connect()
    try:
        with driver.session() as session:
            test_query(session)
            populate_db(session, reload=args.reload)
    finally:
        driver.close()


if __name__ == '__main__':
    main()
