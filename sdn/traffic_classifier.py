from policies import get_priority


def classify_traffic(request):
    """Classify a TCP chat request into an SDN traffic priority."""
    if not isinstance(request, dict):
        request = {"type": str(request)}
    message_type = str(request.get("type", "unknown")).lower()
    priority = get_priority(message_type)
    category = {
        "private": "PRIVATE",
        "say": "ROOM",
        "register": "AUTH",
        "login": "AUTH",
    }.get(message_type, "BACKGROUND")
    return {
        "traffic_type": message_type,
        "category": category,
        "priority": priority,
        "username": request.get("username"),
        "receiver": request.get("receiver"),
        "room": request.get("room"),
    }
