import asyncio
import json
import os
from datetime import datetime

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

TCP_HOST = "127.0.0.1"
TCP_PORT = 5000
app = FastAPI(title="MultiClientChat Web Gateway")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])
web_clients = {}
USERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server", "users.json")
OFFLINE_MESSAGES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server", "offline_messages.json")
offline_lock = asyncio.Lock()


def load_offline_messages():
    try:
        with open(OFFLINE_MESSAGES_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_offline_messages(data):
    temporary = OFFLINE_MESSAGES_FILE + ".tmp"
    with open(temporary, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
    os.replace(temporary, OFFLINE_MESSAGES_FILE)


def canonical_username(username):
    wanted = str(username or "").strip().casefold()
    return next((name for name in registered_users() if name.casefold() == wanted), None)


def registered_users():
    """Return registered usernames from the TCP server account database."""
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as file:
            accounts = json.load(file)
        if isinstance(accounts, dict):
            return sorted(accounts.keys(), key=str.casefold)
    except (OSError, json.JSONDecodeError):
        pass
    return []


def now():
    return datetime.now().strftime("%H:%M")


async def ws_send(ws, payload):
    await ws.send_text(json.dumps(payload))


async def tcp_send(writer, payload):
    writer.write((json.dumps(payload) + "\n").encode("utf-8"))
    await writer.drain()


async def tcp_read(reader):
    line = await reader.readline()
    if not line:
        raise ConnectionError("TCP chat server disconnected")
    return json.loads(line.decode("utf-8", errors="replace"))


async def publish_users():
    online = sorted(web_clients, key=str.casefold)
    accounts = registered_users()
    for client_ws in list(web_clients.values()):
        try:
            await ws_send(client_ws, {"type": "users", "users": online})
            await ws_send(client_ws, {"type": "accounts", "accounts": accounts})
        except Exception:
            pass


@app.get("/")
async def root():
    return {"status": "running", "service": "WebSocket-to-TCP bridge",
            "websocket": "/ws", "tcp_backend": f"{TCP_HOST}:{TCP_PORT}"}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    username = None
    reader = writer = None
    try:
        try:
            auth = json.loads(await ws.receive_text())
        except (json.JSONDecodeError, WebSocketDisconnect):
            await ws_send(ws, {"type": "auth", "success": False,
                               "message": "Send valid login/register details."})
            await ws.close(code=1008)
            return

        if auth.get("type") != "auth":
            await ws_send(ws, {"type": "auth", "success": False,
                               "message": "Authentication is required."})
            await ws.close(code=1008)
            return

        username = str(auth.get("username", "")).strip()[:24]
        password = auth.get("password", "")
        mode = auth.get("mode", "login")
        room = str(auth.get("room", "general")).strip().lower()[:24]
        room = "".join(c for c in room if c.isalnum() or c == "-") or "general"

        if not username or not isinstance(password, str) or not password:
            await ws_send(ws, {"type": "auth", "success": False,
                               "message": "Username and password are required."})
            await ws.close(code=1008)
            return
        if mode not in ("login", "register"):
            await ws_send(ws, {"type": "auth", "success": False,
                               "message": "Invalid authentication mode."})
            await ws.close(code=1008)
            return
        if username in web_clients:
            await ws_send(ws, {"type": "auth", "success": False,
                               "message": "That username is already connected in the web interface."})
            await ws.close(code=1008)
            return

        try:
            reader, writer = await asyncio.open_connection(TCP_HOST, TCP_PORT)
            await tcp_read(reader)  # consume initial welcome message
            await tcp_send(writer, {"type": mode, "username": username, "password": password})
            response = await tcp_read(reader)
            if mode == "register" and response.get("success"):
                # Registration creates the account but does not authenticate the TCP socket.
                await tcp_send(writer, {"type": "login", "username": username, "password": password})
                response = await tcp_read(reader)
        except (OSError, ConnectionError, json.JSONDecodeError):
            await ws_send(ws, {"type": "auth", "success": False,
                               "message": "Cannot reach TCP server. Start server/server.py first."})
            await ws.close(code=1011)
            return

        if response.get("type") != "response" or not response.get("success"):
            await ws_send(ws, {"type": "auth", "success": False,
                               "message": response.get("message", "Authentication failed.")})
            await ws.close(code=1008)
            return

        if room != "general":
            await tcp_send(writer, {"type": "join", "room": room})
            join_response = await tcp_read(reader)
            # Login emits a system broadcast before the join acknowledgement.
            while join_response.get("type") == "system":
                await ws_send(ws, {"type": "system", "text": join_response.get("message", "System message"),
                                   "time": join_response.get("time", now())})
                join_response = await tcp_read(reader)
            if not join_response.get("success"):
                await ws_send(ws, {"type": "auth", "success": False,
                                   "message": join_response.get("message", "Could not join room.")})
                await tcp_send(writer, {"type": "quit"})
                await ws.close(code=1008)
                return

        web_clients[username] = ws
        await ws_send(ws, {"type": "auth", "success": True,
                           "message": f"Welcome, {username}!"})
        await publish_users()
        # Deliver and remove queued private messages only after the recipient is authenticated.
        async with offline_lock:
            pending_store = load_offline_messages()
            pending = pending_store.pop(username.casefold(), [])
            if pending:
                save_offline_messages(pending_store)
        for queued in pending:
            try:
                await ws_send(ws, {
                    "type": "message", "from": queued.get("from", ""),
                    "to": username, "text": queued.get("text", ""),
                    "direct": True, "priority": "HIGH",
                    "time": queued.get("time", now()), "offline": True
                })
            except Exception:
                async with offline_lock:
                    pending_store = load_offline_messages()
                    pending_store.setdefault(username.casefold(), []).insert(0, queued)
                    save_offline_messages(pending_store)
                break

        async def from_browser():
            while True:
                data = json.loads(await ws.receive_text())
                kind = data.get("type")
                if kind == "delete_account":
                    # Require the current account password before deleting the account.
                    supplied_password = data.get("password", "")
                    try:
                        with open(USERS_FILE, "r", encoding="utf-8") as account_file:
                            accounts = json.load(account_file)
                        if not isinstance(accounts, dict) or accounts.get(username) != supplied_password:
                            await ws_send(ws, {"type": "account_deleted", "success": False,
                                               "message": "Password incorrect; account was not deleted."})
                            continue
                        del accounts[username]
                        with open(USERS_FILE, "w", encoding="utf-8") as account_file:
                            json.dump(accounts, account_file, indent=4)
                        async with offline_lock:
                            pending_store = load_offline_messages()
                            pending_store.pop(username.casefold(), None)
                            # Also remove this user as sender from other users' queued messages.
                            for recipient in list(pending_store):
                                pending_store[recipient] = [m for m in pending_store[recipient]
                                    if str(m.get("from", "")).casefold() != username.casefold()]
                                if not pending_store[recipient]:
                                    pending_store.pop(recipient, None)
                            save_offline_messages(pending_store)
                    except (OSError, json.JSONDecodeError) as exc:
                        print(f"[WEB GATEWAY] Could not delete account for {username}: {exc}")
                        await ws_send(ws, {"type": "account_deleted", "success": False,
                                           "message": "Could not update the account database."})
                        continue
                    await ws_send(ws, {"type": "account_deleted", "success": True,
                                       "message": "Account deleted successfully."})
                    return
                elif kind == "join":
                    nonlocal room
                    new_room = str(data.get("room", "general")).strip().lower()
                    new_room = "".join(c for c in new_room if c.isalnum() or c == "-")[:24]
                    if new_room and new_room != room:
                        if room:
                            await tcp_send(writer, {"type": "leave", "room": room})
                        await tcp_send(writer, {"type": "join", "room": new_room})
                        room = new_room
                elif kind == "message":
                    message = str(data.get("text", "")).strip()[:2000]
                    if not message:
                        continue
                    if data.get("direct"):
                        requested_target = str(data.get("target", "")).strip()[:24]
                        target = canonical_username(requested_target)
                        if not target or target.casefold() == username.casefold():
                            await ws_send(ws, {"type": "error", "text": "Choose a valid registered user to message."})
                            continue
                        stamp = now()
                        packet = {"type": "message", "from": username, "to": target,
                                  "text": message, "direct": True, "priority": "HIGH", "time": stamp}
                        recipient_ws = next((client for name, client in web_clients.items()
                                             if name.casefold() == target.casefold()), None)
                        delivered = False
                        if recipient_ws is not None:
                            try:
                                await ws_send(recipient_ws, packet)
                                delivered = True
                            except Exception:
                                delivered = False
                        if not delivered:
                            # Persist the message so it is delivered the next time the user logs in.
                            queued = {"from": username, "to": target, "text": message, "time": stamp}
                            async with offline_lock:
                                pending_store = load_offline_messages()
                                pending_store.setdefault(target.casefold(), []).append(queued)
                                save_offline_messages(pending_store)
                        await ws_send(ws, packet)
                    else:
                        active_room = str(data.get("room", "general")).strip().lower()
                        active_room = "".join(c for c in active_room if c.isalnum() or c == "-")[:24] or "general"
                        await tcp_send(writer, {"type": "say", "room": active_room,
                                                "message": message})

        async def to_browser():
            while True:
                data = await tcp_read(reader)
                kind = data.get("type")
                if kind == "chat":
                    await ws_send(ws, {"type": "message", "from": data.get("sender", ""),
                        "text": data.get("message", ""), "direct": False, "priority": "MEDIUM",
                        "time": data.get("time", now()), "room": data.get("room", "general")})
                elif kind == "private":
                    await ws_send(ws, {"type": "message", "from": data.get("sender", ""),
                        "to": username, "text": data.get("message", ""), "direct": True,
                        "priority": "HIGH", "time": now()})
                elif kind == "system":
                    await ws_send(ws, {"type": "system", "text": data.get("message", "System message"),
                                       "time": data.get("time", now())})
                elif kind == "users":
                    await ws_send(ws, {"type": "users", "users": data.get("users", [])})
                elif kind == "error":
                    await ws_send(ws, {"type": "error", "text": data.get("message", "Server error")})
                elif kind == "response" and not data.get("success"):
                    await ws_send(ws, {"type": "error", "text": data.get("message", "Request failed")})

        tasks = [asyncio.create_task(from_browser()), asyncio.create_task(to_browser())]
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        for task in done:
            try:
                exc = task.exception()
                if exc and not isinstance(exc, (WebSocketDisconnect, asyncio.CancelledError, ConnectionError)):
                    print(f"[WEB GATEWAY] {username}: {exc}")
            except asyncio.CancelledError:
                pass

    except WebSocketDisconnect:
        pass
    except (ConnectionError, OSError, json.JSONDecodeError) as exc:
        print(f"[WEB GATEWAY] Connection for {username}: {exc}")
    finally:
        if username and web_clients.get(username) is ws:
            web_clients.pop(username, None)
            await publish_users()
        if writer is not None:
            try:
                await tcp_send(writer, {"type": "quit"})
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass


if __name__ == "__main__":
    uvicorn.run("web_gateway:app", host="0.0.0.0", port=8000, reload=False)
