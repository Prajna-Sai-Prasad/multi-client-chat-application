import json


def send_message(sock, data):
    message = json.dumps(data) + "\n"
    sock.sendall(message.encode("utf-8"))


def decode_message(data):
    try:
        return json.loads(data)
    except json.JSONDecodeError:
        return {
            "type": "error",
            "message": "Invalid message format"
        }
