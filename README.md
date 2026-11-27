# MultiClientChat — Integrated Project

Combines Pruthvik's TCP chat server/authentication, Prajna's browser UI, and Parvathi's SDN traffic classification/priority policies.

## Architecture
Browser (`web/index.html`) -> WebSocket bridge (`web_gateway.py`, port 8000)
-> TCP chat server (`server/server.py`, port 5000) -> integrated SDN classifier.

The TCP server remains the source of truth for registration, login, group chat and private messages. The gateway translates browser WebSocket messages into the TCP server's JSON-lines protocol.

**SDN note:** this prototype classifies application messages and prints priority plus a logical queue label. It does not install OpenFlow rules or enforce physical network packet queues.

## Run on Ubuntu

Terminal 1:
```bash
cd MultiClientChat_Integrated
python3 server/server.py
```

Terminal 2:
```bash
cd MultiClientChat_Integrated
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python web_gateway.py
```

Open `web/index.html` in a browser. Select **Create account** for a new account, or **Log in** for an existing account. Passwords are verified by the TCP server and accounts are saved in `server/users.json`.

For another device on the same LAN, set `const host = 'HOST_LAN_IP';` in the HTML JavaScript, replacing it with the host computer's LAN IP. Allow ports 5000 and 8000 only on a trusted private network. The gateway itself connects to the TCP server at `127.0.0.1:5000`.

## Tests
```bash
python3 -m unittest discover -s testing -v
python3 -m py_compile server/server.py web_gateway.py sdn/controller.py sdn/traffic_classifier.py sdn/policies.py
```

## Notes
- `server/users.json` starts as `{}`; existing plaintext passwords were not included.
- Backups, bytecode caches, and the uploaded virtual environment were omitted.
- Use for a trusted classroom demo only; this prototype has no TLS or hardened password storage.

## Offline private messages and unread indicators

Private messages are routed by the WebSocket gateway. If the recipient is offline, the message is saved in `server/offline_messages.json` and delivered when that account next logs in. Unread private messages show a red dot beside the sender in Direct Messages and Online Now. Opening that direct conversation clears the red dot for the current browser session. The queue is persisted on disk; conversation history itself is not a full permanent chat archive.
