import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sdn"))
from controller import SDNController


class TestController(unittest.TestCase):
    def setUp(self):
        self.controller = SDNController()

    def test_private_message(self):
        result = self.controller.process_traffic({"type": "private"})
        self.assertEqual(result["priority"], "HIGH")
        self.assertEqual(result["queue"], 1)

    def test_room_message(self):
        result = self.controller.process_traffic({"type": "say"})
        self.assertEqual(result["priority"], "MEDIUM")
        self.assertEqual(result["queue"], 2)

    def test_background(self):
        result = self.controller.process_traffic({"type": "ping"})
        self.assertEqual(result["priority"], "LOW")
        self.assertEqual(result["queue"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
