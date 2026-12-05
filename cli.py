"""Simple interactive CLI for the gplus Neo4j database.

Run:  python cli.py
"""
from getpass import getpass

from db import QUERIES_DIR, connect, run_cypher_file, verify_password


class Logout(Exception):
    pass


class Quit(Exception):
    pass


# ---------- auth ----------

def login(session):
    """Prompt until a valid username/password is entered. Returns the username."""
    print("Log in (enter 'q' as the username to quit)")
    while True:
        username = input('Username: ').strip()
        if username.lower() == 'q':
            raise Quit
        password = getpass('Password: ')

        rows = run_cypher_file(session, QUERIES_DIR / 'auth' / 'get-user-login.cypher',
                               username=username)
        if rows and verify_password(password, rows[0]['password']):
            print(f'\nWelcome, {username}!')
            return username
        print('Invalid username or password.\n')


# ---------- menu actions ----------
# Each action takes (session, username). To add one:
#   1. write a query in cypher-queries/<folder>/<name>.cypher (use $username etc. as params)
#   2. write a function like the example below
#   3. add ('Label', function) to MENU
#
# def my_feature(session, username):
#     rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'my-feature.cypher',
#                            username=username)
#     for row in rows:
#         print(row['some_field'])

def view_profile(session, username):
    rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'view-profile.cypher', username=username) 
    for row in rows:
        print()
        print(f'name: {row.get('name')}')
        print(f'username: {row.get('username')}')
        print(f'email: {row.get('email')}')
        if row.get('bio'):
            print(f'bio: {row.get('bio')}')


def logout(session, username):
    raise Logout


def quit_app(session, username):
    raise Quit


MENU = [
    # ('My feature', my_feature),
    ('View Profile', view_profile),
    ('Log out', logout),
    ('Quit', quit_app),
]


def main_menu(session, username):
    while True:
        print(f'\n--- Logged in as {username} ---')
        for i, (label, _) in enumerate(MENU, start=1):
            print(f'{i}. {label}')
        choice = input('> ').strip()
        if not choice.isdigit() or not 1 <= int(choice) <= len(MENU):
            print('Pick a number from the menu.')
            continue
        _, action = MENU[int(choice) - 1]
        action(session, username)


def main():
    driver = connect()
    try:
        with driver.session() as session:
            while True:
                username = login(session)
                try:
                    main_menu(session, username)
                except Logout:
                    print('Logged out.\n')
    except (Quit, KeyboardInterrupt, EOFError):
        print('\nBye!')
    finally:
        driver.close()


if __name__ == '__main__':
    main()
