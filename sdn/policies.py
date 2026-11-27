# Priority and queue policies adapted from the SDN team's policy module.
# Lower queue numbers indicate higher priority in this prototype.
PRIORITY_LEVELS = {"HIGH": 1, "MEDIUM": 2, "LOW": 3}
TRAFFIC_POLICIES = {
    "private": "HIGH", "login": "HIGH", "say": "MEDIUM",
    "register": "LOW", "users": "LOW", "rooms": "LOW",
    "join": "LOW", "leave": "LOW", "ping": "LOW", "quit": "LOW",
}
QUEUE_POLICIES = {
    "HIGH": {"queue": 1, "description": "Prioritize private/authentication traffic"},
    "MEDIUM": {"queue": 2, "description": "Handle normal room messages"},
    "LOW": {"queue": 3, "description": "Handle background/control traffic"},
}
def get_priority(message_type):
    return TRAFFIC_POLICIES.get(str(message_type).lower(), "LOW")
def get_priority_number(priority):
    return PRIORITY_LEVELS.get(priority, 3)
def get_policy(priority):
    return QUEUE_POLICIES.get(priority, QUEUE_POLICIES["LOW"])
