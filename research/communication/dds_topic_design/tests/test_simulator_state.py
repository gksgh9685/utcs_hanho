import unittest

from dds.simulator_state import StatusAdapter


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.adapter = StatusAdapter()
        self.status = dict(heading_fresh=True, action_requests=1, body_heading_degrees=90,
                           latest_position=dict(x=2, y=1, z=5))
        self.assertIsNone(self.adapter.convert(self.status, 1))

    def test_duplicate_and_horizontal_speed(self):
        self.assertIsNone(self.adapter.convert(self.status, 1.5))
        self.status.update(action_requests=2, latest_position=dict(x=5, y=20, z=9))
        position, telemetry = self.adapter.convert(self.status, 2)
        self.assertEqual((position.x, telemetry.heading_deg, telemetry.speed_mps), (5, 90, 5))

    def test_reset_and_stale(self):
        self.assertIsNone(self.adapter.convert(dict(self.status, action_requests=2), 5))
        self.assertIsNone(self.adapter.convert(self.status, 6))
        self.assertIsNone(self.adapter.convert(dict(self.status, heading_fresh=False), 7))
        self.assertIsNone(self.adapter.convert(dict(self.status, action_requests=3), 8))

    def test_invalid(self):
        for field, value in (("latest_position", None), ("body_heading_degrees", float("nan")),
                             ("action_requests", True)):
            self.assertIsNone(self.adapter.convert(dict(self.status, **{field: value}), 2))
