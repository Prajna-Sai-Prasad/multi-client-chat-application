import json
import os
import threading

USERS_FILE = "users.json"

users_lock = threading.Lock()


def load_users():

    if not os.path.exists(USERS_FILE):
        return {}

    try:

        with open(USERS_FILE, "r") as file:
            return json.load(file)

    except (json.JSONDecodeError, FileNotFoundError):

        return {}


def save_users(users):

    with open(USERS_FILE, "w") as file:
        json.dump(users, file, indent=4)


def register_user(username, password):

    username = username.strip()

    if not username or not password:
        return False, "Username and password cannot be empty."

    with users_lock:

        users = load_users()

        if username in users:
            return False, "Username already exists."

        users[username] = password

        save_users(users)

        return True, "Registration successful."


def login_user(username, password):

    with users_lock:

        users = load_users()

        if username not in users:
            return False, "User does not exist."

        if users[username] != password:
            return False, "Incorrect password."

        return True, "Login successful."
