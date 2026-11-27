from traffic_classifier import classify_traffic
from policies import get_priority_number, get_policy
from monitor import TrafficMonitor


class SDNController:
    """Application-level traffic classification, not physical network enforcement."""
    def __init__(self):
        self.monitor = TrafficMonitor()
        print("[SDN] Controller initialized.")

    def process_traffic(self, request):
        classification = classify_traffic(request)
        traffic_type = classification["traffic_type"]
        priority = classification["priority"]
        self.monitor.record(traffic_type, priority)
        policy = get_policy(priority)
        return {
            "traffic_type": traffic_type,
            "category": classification["category"],
            "priority": priority,
            "priority_number": get_priority_number(priority),
            "queue": policy["queue"],
            "policy": policy["description"],
            "classification": classification,
        }

    def show_statistics(self):
        print("\n========== SDN STATISTICS ==========")
        counts = self.monitor.report()
        for priority in ["HIGH", "MEDIUM", "LOW"]:
            print(f"{priority}: {counts.get(priority, 0)} messages")
        print("====================================\n")


if __name__ == "__main__":
    controller = SDNController()
    for example in [
        {"type": "private", "receiver": "Prajna", "message": "Private message"},
        {"type": "say", "room": "project", "message": "Room message"},
        {"type": "ping"},
    ]:
        print("Decision:", controller.process_traffic(example))
    controller.show_statistics()
