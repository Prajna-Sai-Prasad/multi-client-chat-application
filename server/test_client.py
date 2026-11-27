import socket
import json


HOST = "127.0.0.1"
PORT = 5000


def send(data):

    message = json.dumps(data) + "\n"
    client.sendall(message.encode())


client = socket.socket(
    socket.AF_INET,
    socket.SOCK_STREAM
)

client.connect((HOST, PORT))

print("Connected to server")


# Receive welcome

print(
    client.recv(4096).decode()
)


# Register

send({
    "type": "register",
    "username": "Pruthvik",
    "password": "1234"
})

print(
    client.recv(4096).decode()
)


# Login

send({
    "type": "login",
    "username": "Pruthvik",
    "password": "1234"
})

print(
    client.recv(4096).decode()
)


# Get online users

send({
    "type": "users"
})

print(
    client.recv(4096).decode()
)


# Get rooms

send({
    "type": "rooms"
})

print(
    client.recv(4096).decode()
)


client.close()
