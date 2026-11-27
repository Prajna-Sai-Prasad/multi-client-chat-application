import socket
import json
import threading
import sys

HOST = "127.0.0.1"
PORT = 5000

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

# Prevent multiple threads from mixing outgoing messages.
send_lock = threading.Lock()

# Buffer for incoming TCP data.
receive_buffer = ""

current_room = "general"


def send_json(data):
    """Send one newline-delimited JSON message."""

    message = json.dumps(data) + "\n"

    with send_lock:
        client.sendall(message.encode("utf-8"))


def receive_messages():
    """Continuously receive messages from the server."""

    global receive_buffer

    try:
        while True:
            data = client.recv(4096)

            if not data:
                print("\nServer disconnected.")
                break

            receive_buffer += data.decode("utf-8")

            while "\n" in receive_buffer:
                line, receive_buffer = receive_buffer.split("\n", 1)

                if not line.strip():
                    continue

                try:
                    message = json.loads(line)
                    print("\n[SERVER]", json.dumps(message, indent=2))
                    print("> ", end="", flush=True)

                except json.JSONDecodeError:
                    print("\nInvalid response received.")

    except OSError:
        pass


def main():
    global current_room

    try:
        client.connect((HOST, PORT))

    except OSError as error:
        print("Could not connect to the server:", error)
        return

    print("=" * 45)
    print("       MULTI-CLIENT CHAT")
    print("=" * 45)
    print("Connected to server.")
    print()
    print("Commands:")
    print("/register PASSWORD")
    print("/login PASSWORD")
    print("/users")
    print("/rooms")
    print("/join ROOM")
    print("/leave ROOM")
    print("/say MESSAGE")
    print("/msg USERNAME MESSAGE")
    print("/quit")
    print()

    receiver = threading.Thread(
        target=receive_messages,
        daemon=True
    )

    receiver.start()

    username = sys.argv[1] if len(sys.argv) > 1 else input(
        "Enter username: "
    ).strip()

    print(f"\nYour username is: {username}")

    try:
        while True:
            command = input("> ").strip()

            if not command:
                continue

            parts = command.split(" ", 1)
            action = parts[0].lower()
            argument = parts[1] if len(parts) > 1 else ""

            if action == "/register":
                send_json({
                    "type": "register",
                    "username": username,
                    "password": argument
                })

            elif action == "/login":
                send_json({
                    "type": "login",
                    "username": username,
                    "password": argument
                })

            elif action == "/users":
                send_json({
                    "type": "users"
                })

            elif action == "/rooms":
                send_json({
                    "type": "rooms"
                })

            elif action == "/join":
                if not argument:
                    print("Usage: /join ROOM")
                    continue

                send_json({
                    "type": "join",
                    "room": argument
                })

                current_room = argument

            elif action == "/leave":
                if not argument:
                    print("Usage: /leave ROOM")
                    continue

                send_json({
                    "type": "leave",
                    "room": argument
                })

                if current_room == argument:
                    current_room = "general"

            elif action == "/say":
                if not argument:
                    print("Usage: /say MESSAGE")
                    continue

                send_json({
                    "type": "say",
                    "room": current_room,
                    "message": argument
                })

            elif action == "/msg":
                fields = argument.split(" ", 1)

                if len(fields) != 2:
                    print("Usage: /msg USERNAME MESSAGE")
                    continue

                send_json({
                    "type": "private",
                    "receiver": fields[0],
                    "message": fields[1]
                })

            elif action == "/quit":
                send_json({
                    "type": "quit"
                })
                break

            else:
                print("Unknown command. Type one of the listed commands.")

    except (KeyboardInterrupt, EOFError):
        print("\nClosing client.")

    except OSError as error:
        print("Connection error:", error)

    finally:
        try:
            client.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

        client.close()


if __name__ == "__main__":
    main()
