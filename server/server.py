import socket
import threading
import json
import time
import os
import sys

# ------------------------------
# SDN CONTROLLER IMPORT
# ------------------------------

sys.path.insert(
    0,
    os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "sdn")
    )
)

try:
    from controller import SDNController
    sdn_controller = SDNController()
except Exception as e:
    print(f"[SDN WARNING] Controller unavailable: {e}")
    sdn_controller = None


# ------------------------------
# SERVER CONFIGURATION
# ------------------------------

HOST = "0.0.0.0"
PORT = 5000

clients = {}

rooms = {
    "general": set(),
    "project": set(),
    "gaming": set()
}

lock = threading.Lock()


# ------------------------------
# USER DATABASE
# ------------------------------

USERS_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "users.json"
)


def load_users():
    try:
        with open(USERS_FILE, "r") as file:
            users = json.load(file)

        if isinstance(users, dict):
            return users

    except (FileNotFoundError, json.JSONDecodeError):
        pass

    return {}


def save_users(users):
    with open(USERS_FILE, "w") as file:
        json.dump(users, file, indent=4)


# ------------------------------
# SEND JSON
# ------------------------------

def send_json(client, data):
    try:
        message = json.dumps(data) + "\n"
        client.sendall(message.encode("utf-8"))
    except (OSError, TypeError, ValueError):
        pass


# ------------------------------
# BROADCAST MESSAGE
# ------------------------------

def broadcast(message, room=None, exclude=None):
    with lock:
        if room:
            usernames = rooms.get(room, set())

            targets = [
                clients[user]
                for user in usernames
                if user in clients
            ]
        else:
            targets = list(clients.values())

    for client in targets:
        if client != exclude:
            send_json(client, message)


# ------------------------------
# HANDLE CLIENT
# ------------------------------

def handle_client(client, address):

    username = None

    print(f"[NEW CONNECTION] {address}")

    send_json(
        client,
        {
            "type": "welcome",
            "message": "Welcome to Multi-Client Chat Server"
        }
    )

    try:
        buffer = ""

        while True:

            data = client.recv(4096)

            if not data:
                break

            buffer += data.decode("utf-8")

            while "\n" in buffer:

                line, buffer = buffer.split("\n", 1)

                if not line.strip():
                    continue

                # ------------------------------
                # PARSE JSON REQUEST
                # ------------------------------

                try:
                    request = json.loads(line)

                    if not isinstance(request, dict):
                        raise ValueError("Request must be a JSON object")

                except (json.JSONDecodeError, ValueError):
                    send_json(
                        client,
                        {
                            "type": "error",
                            "message": "Invalid JSON"
                        }
                    )
                    continue

                # ------------------------------
                # SDN CONTROLLER
                # ------------------------------

                if sdn_controller is not None:
                    try:
                        decision = sdn_controller.process_traffic(
                            request
                        )

                        if isinstance(decision, dict):
                            print(
                                f"[SDN DECISION] "
                                f"Type={decision.get('traffic_type', 'unknown')} "
                                f"| Priority={decision.get('priority', 'unknown')} "
                                f"| Queue={decision.get('queue', 'unknown')}"
                            )

                    except Exception as e:
                        print(f"[SDN ERROR] {e}")

                command = request.get("type")

                # ------------------------------
                # REGISTER
                # ------------------------------

                if command == "register":

                    username_temp = request.get("username")
                    password = request.get("password")

                    if (
                        not isinstance(username_temp, str)
                        or not username_temp.strip()
                        or not isinstance(password, str)
                        or not password
                    ):
                        send_json(
                            client,
                            {
                                "type": "response",
                                "success": False,
                                "message": "Username and password are required"
                            }
                        )
                        continue

                    username_temp = username_temp.strip()

                    with lock:

                        users = load_users()

                        if username_temp in users:

                            send_json(
                                client,
                                {
                                    "type": "response",
                                    "success": False,
                                    "message": "Username already exists"
                                }
                            )

                        else:

                            users[username_temp] = password
                            save_users(users)

                            send_json(
                                client,
                                {
                                    "type": "response",
                                    "success": True,
                                    "message": "Registration successful"
                                }
                            )

                # ------------------------------
                # LOGIN
                # ------------------------------

                elif command == "login":

                    username_temp = request.get("username")
                    password = request.get("password")

                    users = load_users()

                    if username_temp not in users:

                        send_json(
                            client,
                            {
                                "type": "response",
                                "success": False,
                                "message": "User does not exist"
                            }
                        )

                    elif users[username_temp] != password:

                        send_json(
                            client,
                            {
                                "type": "response",
                                "success": False,
                                "message": "Wrong password"
                            }
                        )

                    else:

                        with lock:

                            if username_temp in clients:

                                send_json(
                                    client,
                                    {
                                        "type": "response",
                                        "success": False,
                                        "message": "User already online"
                                    }
                                )
                                continue

                            username = username_temp
                            clients[username] = client
                            rooms["general"].add(username)

                        send_json(
                            client,
                            {
                                "type": "response",
                                "success": True,
                                "message": "Login successful"
                            }
                        )

                        broadcast(
                            {
                                "type": "system",
                                "message": f"{username} joined the chat"
                            }
                        )

                        print(f"[LOGIN] {username}")

                # ------------------------------
                # LIST ONLINE USERS
                # ------------------------------

                elif command == "users":

                    with lock:
                        online_users = list(clients.keys())

                    send_json(
                        client,
                        {
                            "type": "users",
                            "users": online_users
                        }
                    )

                # ------------------------------
                # LIST ROOMS
                # ------------------------------

                elif command == "rooms":

                    with lock:
                        room_info = {
                            room: list(usernames)
                            for room, usernames in rooms.items()
                        }

                    send_json(
                        client,
                        {
                            "type": "rooms",
                            "rooms": room_info
                        }
                    )

                # ------------------------------
                # JOIN ROOM
                # ------------------------------

                elif command == "join":

                    if username is None:
                        send_json(
                            client,
                            {
                                "type": "response",
                                "success": False,
                                "message": "Please log in first"
                            }
                        )
                        continue

                    room = request.get("room")

                    with lock:

                        if not isinstance(room, str) or not room.strip():
                            send_json(client, {
                                "type": "response", "success": False,
                                "message": "Invalid room name"
                            })
                            continue

                        room = "".join(c for c in room.lower().strip()
                                       if c.isalnum() or c == "-")[:24]
                        if not room:
                            send_json(client, {
                                "type": "response", "success": False,
                                "message": "Invalid room name"
                            })
                            continue

                        rooms.setdefault(room, set()).add(username)
                        send_json(client, {
                            "type": "response", "success": True,
                            "message": f"Joined {room}"
                        })

                # ------------------------------
                # LEAVE ROOM
                # ------------------------------

                elif command == "leave":

                    if username is None:
                        continue

                    room = request.get("room")

                    with lock:

                        if room in rooms:
                            rooms[room].discard(username)

                    send_json(
                        client,
                        {
                            "type": "response",
                            "success": True,
                            "message": f"Left {room}"
                        }
                    )

                # ------------------------------
                # GROUP CHAT MESSAGE
                # ------------------------------

                elif command == "say":

                    if username is None:
                        send_json(
                            client,
                            {
                                "type": "response",
                                "success": False,
                                "message": "Please log in first"
                            }
                        )
                        continue

                    room = request.get("room", "general")
                    message = request.get("message", "")

                    if not isinstance(message, str):
                        message = ""

                    with lock:
                        in_room = (
                            room in rooms
                            and username in rooms[room]
                        )

                    if not in_room:

                        send_json(
                            client,
                            {
                                "type": "response",
                                "success": False,
                                "message": "You are not in this room"
                            }
                        )
                        continue

                    broadcast(
                        {
                            "type": "chat",
                            "sender": username,
                            "room": room,
                            "message": message,
                            "time": time.strftime("%H:%M:%S")
                        },
                        room=room
                    )

                # ------------------------------
                # PRIVATE MESSAGE
                # ------------------------------

                elif command == "private":

                    if username is None:
                        send_json(
                            client,
                            {
                                "type": "response",
                                "success": False,
                                "message": "Please log in first"
                            }
                        )
                        continue

                    receiver = request.get("receiver")
                    message = request.get("message", "")

                    with lock:
                        receiver_client = clients.get(receiver)

                    if receiver_client:

                        send_json(
                            receiver_client,
                            {
                                "type": "private",
                                "sender": username,
                                "message": message
                            }
                        )

                        send_json(
                            client,
                            {
                                "type": "response",
                                "success": True,
                                "message": "Private message sent"
                            }
                        )

                    else:

                        send_json(
                            client,
                            {
                                "type": "response",
                                "success": False,
                                "message": "User is offline"
                            }
                        )

                # ------------------------------
                # PING
                # ------------------------------

                elif command == "ping":

                    send_json(
                        client,
                        {
                            "type": "pong",
                            "time": time.time()
                        }
                    )

                # ------------------------------
                # QUIT
                # ------------------------------

                elif command == "quit":
                    break

                # ------------------------------
                # UNKNOWN COMMAND
                # ------------------------------

                else:

                    send_json(
                        client,
                        {
                            "type": "error",
                            "message": "Unknown command"
                        }
                    )

    except Exception as e:
        print(f"[ERROR] {address}: {e}")

    finally:

        if username:

            with lock:

                clients.pop(username, None)

                for room_users in rooms.values():
                    room_users.discard(username)

            broadcast(
                {
                    "type": "system",
                    "message": f"{username} left the chat"
                }
            )

            print(f"[DISCONNECT] {username}")

        try:
            client.close()
        except OSError:
            pass


# ------------------------------
# START SERVER
# ------------------------------

def start_server():

    server = socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM
    )

    server.setsockopt(
        socket.SOL_SOCKET,
        socket.SO_REUSEADDR,
        1
    )

    server.bind((HOST, PORT))
    server.listen(50)

    print("=" * 50)
    print("       MULTI CLIENT CHAT SERVER")
    print("=" * 50)
    print(f"Listening on {HOST}:{PORT}")
    print("Waiting for clients...")
    print("=" * 50)

    try:

        while True:

            client, address = server.accept()

            thread = threading.Thread(
                target=handle_client,
                args=(client, address),
                daemon=True
            )

            thread.start()

            print(
                f"[CLIENT CONNECTED] {address} "
                f"| Threads: {threading.active_count()}"
            )

    except KeyboardInterrupt:
        print("\n[SERVER] Shutting down...")

    finally:
        server.close()


# ------------------------------
# MAIN
# ------------------------------

if __name__ == "__main__":
    start_server()
