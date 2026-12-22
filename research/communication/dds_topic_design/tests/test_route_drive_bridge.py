"""Check how received routes are handed to the driving server, with a fake server."""

import unittest

from dds.route_drive_bridge import forward_route, to_drive_payload, vehicle_height

PATH = [(35.0, 80.0), (36.0, 81.5)]


class FakeServer:
    """Answers GET / and POST /drive_route from queued replies and records the calls."""

    def __init__(self, positions, drive_replies):
        self.positions = list(positions)
        self.drive_replies = list(drive_replies)
        self.calls = []

    def __call__(self, method, path, body):
        self.calls.append((method, path, body))
        if (method, path) == ("GET", "/"):
            return 200, {"latest_position": self.positions.pop(0)}
        return self.drive_replies.pop(0)


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def wait(self, seconds):
        self.now += seconds


class DrivePayloadTest(unittest.TestCase):
    def test_points_keep_order_and_use_vehicle_height(self):
        self.assertEqual(to_drive_payload(PATH, 8.5, "pure_pursuit"), {
            "waypoints": [{"x": 35.0, "y": 8.5, "z": 80.0}, {"x": 36.0, "y": 8.5, "z": 81.5}],
            "control_profile": "pure_pursuit",
            "steering_sign": 1,
        })

    def test_height_is_read_from_server_status(self):
        self.assertEqual(vehicle_height(FakeServer([{"x": 1, "y": 7.5, "z": 2}], [])), 7.5)
        self.assertIsNone(vehicle_height(FakeServer([None], [])))


class ForwardRouteTest(unittest.TestCase):
    def forward(self, server, limit_s=30.0):
        clock = FakeClock()
        return forward_route(server, PATH, "pure_pursuit", clock=clock, wait=clock.wait,
                             limit_s=limit_s), clock

    def test_route_is_sent_once_the_server_is_ready(self):
        server = FakeServer(
            [None, {"x": 35, "y": 8, "z": 80}, {"x": 35, "y": 8, "z": 80}],
            [(409, {"status": "waiting for simulator position and heading"}),
             (200, {"status": "armed", "route_size": 2})],
        )
        reply, clock = self.forward(server)
        self.assertEqual(reply["status"], "armed")
        posts = [body for method, _, body in server.calls if method == "POST"]
        self.assertEqual(len(posts), 2)
        self.assertEqual(posts[-1]["waypoints"][0], {"x": 35.0, "y": 8, "z": 80.0})
        self.assertEqual(clock.now, 2.0)

    def test_rejected_route_is_reported(self):
        server = FakeServer([{"x": 0, "y": 0, "z": 0}], [(400, {"status": "invalid waypoint"})])
        with self.assertRaisesRegex(RuntimeError, "rejected"):
            self.forward(server)

    def test_partial_acceptance_is_reported(self):
        server = FakeServer([{"x": 0, "y": 0, "z": 0}], [(200, {"route_size": 1})])
        with self.assertRaisesRegex(RuntimeError, "1 of 2"):
            self.forward(server)

    def test_gives_up_when_the_simulator_never_reports(self):
        server = FakeServer([None] * 10, [])
        with self.assertRaisesRegex(RuntimeError, "no simulator position"):
            self.forward(server, limit_s=3.0)


if __name__ == "__main__":
    unittest.main()
