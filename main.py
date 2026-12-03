from cassandra.cluster import Cluster

def test_query(session):
    rows = session.execute('DESCRIBE KEYSPACES')

    for row in rows:
        print(row.name)

def main():
    cluster = Cluster(['127.0.0.1'], port=9042)
    #session = cluster.connect('users')
    session = cluster.connect()

    test_query(session)
    
if __name__ == '__main__':
    main()
