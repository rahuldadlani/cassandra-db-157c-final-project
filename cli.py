"""Simple interactive CLI for the gplus Neo4j database.

Run:  python cli.py
"""
from getpass import getpass

from neo4j.exceptions import ConstraintError

from db import QUERIES_DIR, connect, hash_password, read_cypher_file, run_cypher_file, verify_password


class Logout(Exception):
    pass


class Quit(Exception):
    pass


def pick(menu, header):
    """Show a numbered menu of (label, function) pairs and return the chosen function."""
    while True:
        print(f'\n--- {header} ---')
        for i, (label, _) in enumerate(menu, start=1):
            print(f'{i}. {label}')
        choice = input('> ').strip()
        if choice.isdigit() and 1 <= int(choice) <= len(menu):
            return menu[int(choice) - 1][1]
        print('Pick a number from the menu.')


# ---------- auth (before login) ----------
# Each start-menu action takes (session) and returns a username to log in as, or None.

def login(session):
    username = input('Username: ').strip()
    password = getpass('Password: ')

    rows = run_cypher_file(session, QUERIES_DIR / 'auth' / 'get-user-login.cypher',
                           username=username)
    if rows and verify_password(password, rows[0]['password']):
        print(f'\nWelcome, {username}!')
        return username
    print('Invalid username or password.')
    return None


def ask(prompt, required=True):
    while True:
        value = input(prompt).strip()
        if value or not required:
            return value or None
        print('This field is required.')


def ask_new_password():
    while True:
        password = getpass('Password: ')
        if not password:
            print('Password cannot be empty.')
        elif password != getpass('Confirm password: '):
            print("Passwords don't match.")
        else:
            return password

def register(session):
    query_file = QUERIES_DIR / 'auth' / 'create-user.cypher'

    print('Create an account')
    name = ask('Name: ')
    username = ask('Username: ')
    email = ask('Email: ')
    password = ask_new_password()
    bio = ask('Bio (optional): ', required=False)

    try:
        run_cypher_file(session, query_file, name=name, username=username, email=email,
                        password=hash_password(password, iterations=600_000), bio=bio)
    except ConstraintError:
        print('That username is taken.')
        return None

    print(f'\nAccount created. Welcome, {username}!')
    return username


def quit_start(session):
    raise Quit


START_MENU = [
    ('Log in', login),
    ('Register', register),
    ('Quit', quit_start),
]


def start_menu(session):
    """Loop on the start menu until someone logs in or registers. Returns the username."""
    while True:
        action = pick(START_MENU, 'Welcome')
        username = action(session)
        if username:
            return username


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
        print(f"name: {row.get('name')}")
        print(f"username: {row.get('username')}")
        print(f"email: {row.get('email')}")
        if row.get('bio'):
            print(f"bio: {row.get('bio')}")


def edit_profile(session, username):
    rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'view-profile.cypher', username=username)
    if not rows:
        print('Profile not found.')
        return
    current = rows[0]

    print('\nEdit profile (press Enter to keep the current value)')
    name = input(f"Name [{current.get('name')}]: ").strip() or current.get('name')
    email = input(f"Email [{current.get('email')}]: ").strip() or current.get('email')
    bio = input(f"Bio [{current.get('bio') or ''}] (type - to clear): ").strip()
    if bio == '-':
        bio = None
    elif not bio:
        bio = current.get('bio')

    run_cypher_file(session, QUERIES_DIR / 'queries' / 'edit-profile.cypher',
                    username=username, name=name, email=email, bio=bio)
    print('Profile updated.')


def user_exists(session, username):
    [row] = run_cypher_file(session, QUERIES_DIR / 'queries' / 'user-exists.cypher',
                            username=username)
    return row['exists']


def is_following(session, follower, followee):
    [row] = run_cypher_file(session, QUERIES_DIR / 'queries' / 'is-following.cypher',
                            follower=follower, followee=followee)
    return row['following']


def follow_user(session, username):
    followee = ask('Username to follow: ')
    if followee == username:
        print('You cannot follow yourself.')
        return
    if not user_exists(session, followee):
        print(f'No user named {followee}.')
        return
    if is_following(session, username, followee):
        print(f'You already follow {followee}.')
        return

    run_cypher_file(session, QUERIES_DIR / 'queries' / 'follow-user.cypher',
                    follower=username, followee=followee)
    print(f'You are now following {followee}.')


def unfollow_user(session, username):
    followee = ask('Username to unfollow: ')
    if not user_exists(session, followee):
        print(f'No user named {followee}.')
        return
    if not is_following(session, username, followee):
        print(f'You do not follow {followee}.')
        return

    run_cypher_file(session, QUERIES_DIR / 'queries' / 'unfollow-user.cypher',
                    follower=username, followee=followee)
    print(f'You have unfollowed {followee}.')


def print_user_list(rows):
    if not rows:
        print('(none)')
        return
    for row in rows:
        print(f"{row['username']} ({row['name']})")


def view_following(session, username):
    rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'view-following.cypher',
                           username=username)
    print(f'\nFollowing ({len(rows)}):')
    print_user_list(rows)


def view_followers(session, username):
    rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'view-followers.cypher',
                           username=username)
    print(f'\nFollowers ({len(rows)}):')
    print_user_list(rows)


def view_connections(session, username):
    view_following(session, username)
    view_followers(session, username)


def mutual_connections(session, username):
    user_a = input(f'First username [{username}]: ').strip() or username
    user_b = ask('Second username: ')

    for candidate in (user_a, user_b):
        if not user_exists(session, candidate):
            print(f'No user named {candidate}.')
            return

    rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'mutual-connections.cypher',
                           user_a=user_a, user_b=user_b)
    print(f'\nMutual connections of {user_a} and {user_b} ({len(rows)}):')
    print_user_list(rows)


def logout(session, username):
    raise Logout


def quit_app(session, username):
    raise Quit

def friend_suggestion(session, username):
    rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'reccomendation.cypher', username=username)
    i = 0
    for row in rows:
        #print(row['friend_suggestion'], row['mutual_follows'])
        #print(row['user'])
        print(row['friend_suggestion'])
        i+= 1
    print("total suggestions:", i)
    


def search_users(session, username):
    term = input("Search for a user: ").strip()
    if not term:
        return
    rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'search-user.cypher',
                           username=username, term=term)
    if not rows:
        print("No users found.")
        return
    for row in rows:
        print(row['user'])

def view_all(session, username):
    rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'view-all-users.cypher', username=username)
    print("All users: ")
    for row in rows:
        print('Username:', row['username'], 'name:', row['name'])

def most_popular(session, username):
    rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'most-followers.cypher', username=username)
    print("Top 10 users: ")
    for row in rows:
        print("Username:", row['user'], "Followers: ", row['followers'])

def degree_of_seperation(session, username):

    from_user = input("From username: ").strip()
    to_user = input("To username: ").strip()

    if (from_user == to_user):
            print("Please enter two different usernames!")
            return 

    rows = run_cypher_file(session, QUERIES_DIR / 'queries' / 'seperation.cypher',username_a=from_user, username_b=to_user )

    if not rows:
        print("No connection found")
        return
    

    row = rows[0]
    print(" -> ".join(row['paths'])) 
    print("Degrees:", row['degrees'])

    # 
    

MENU = [
    # ('My feature', my_feature),
    ('View Profile', view_profile),
    ('Edit Profile', edit_profile),
    ('Follow a User', follow_user),
    ('Unfollow a User', unfollow_user),
    ('View Following/Followers', view_connections),
    ('Mutual Connections', mutual_connections),
    ('Log out', logout),
    ('Quit', quit_app),
    ('View Friend Suggestion', friend_suggestion),
    ('Search', search_users),
    ('View all users', view_all),
    ('Most followed users', most_popular),
    ('Relationship ', degree_of_seperation)
]


def main_menu(session, username):
    while True:
        action = pick(MENU, f'Logged in as {username}')
        action(session, username)


def main():
    driver = connect()
    try:
        with driver.session() as session:
            while True:
                username = start_menu(session)
                try:
                    main_menu(session, username)
                except Logout:
                    print('Logged out.')
    except (Quit, KeyboardInterrupt, EOFError):
        print('\nBye!')
    finally:
        driver.close()


if __name__ == '__main__':
    main()
