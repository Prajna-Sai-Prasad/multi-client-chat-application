from collections import Counter
from datetime import datetime
import threading


class TrafficMonitor:

    def __init__(self):
        self.counts = Counter()
        self.lock = threading.Lock()

    def record(self, traffic_type, priority):

        with self.lock:
            self.counts[priority] += 1

        timestamp = datetime.now().strftime(
            "%H:%M:%S"
        )

        print(
            f"[SDN {timestamp}] "
            f"Traffic={traffic_type} | "
            f"Priority={priority}"
        )

    def report(self):

        with self.lock:
            return dict(self.counts)
