import unittest
from unittest.mock import Mock, patch

from simulator import Publisher, create_app, parse_args


class SimulatorTests(unittest.TestCase):
    def test_role_aliases(self):
        base = ["desk1", "--ip", "127.0.0.1"]
        for mode, expected in (("publish", "send"), ("subscribe", "receive"),
                               ("send", "send"), ("receive", "receive"), ("both", "both")):
            self.assertEqual(parse_args(base + ["--mode", mode]).mode, expected)

    def setUp(self):
        self.writer = Mock()
        self.publisher = Publisher("desk1", self.writer, 1)
        self.client = create_app(self.publisher).test_client()
        self.data = dict(time=1.25, playerPos=dict(x=1, y=2, z=3), playerSpeed=4)

    def test_motion_fields_only(self):
        response = self.client.post("/info", json=dict(self.data, extra="ignored"))
        self.assertEqual(response.get_json()["control"], "")
        sample = self.writer.write.call_args.args[0]
        self.assertIs(self.publisher.latest, sample)
        self.assertEqual((sample.sequence, sample.sim_time, sample.x, sample.y, sample.z, sample.speed),
                         (1, 1.25, 1, 2, 3, 4))
        self.assertFalse(hasattr(sample, "extra"))

    def test_bad_speed(self):
        for value in (None, "1", False, float("inf")):
            response = self.client.post("/info", json=dict(self.data, playerSpeed=value))
            self.assertEqual(response.status_code, 400)
        self.writer.write.assert_not_called()

    def test_rate_limit(self):
        with patch("simulator.monotonic", side_effect=[1, 1.5, 2]):
            for _ in range(3):
                self.publisher.publish((1, 2, 3, 4, 5))
        self.assertEqual(self.publisher.sent, 2)

    def test_all_valid_frames(self):
        publisher = Publisher("desk1", self.writer, 0)
        for _ in range(3):
            publisher.publish((1, 2, 3, 4, 5))
        self.assertEqual(publisher.sent, 3)
