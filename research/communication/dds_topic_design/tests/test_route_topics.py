"""Check route conversion, sending and vehicle-side acceptance without the DDS network."""

import unittest

from dds.messages.route import MAX_WAYPOINTS, RouteAssignmentV1, Waypoint
from dds.route_topics import RoutePublisher, RouteReceiver, to_path, to_route_message, to_waypoints

PATH = [(35.0, 80.0), (35.25, 80.5), (36, 81)]
NOW_MS = 1_800_000_000_000


class RecordingWriter:
    def __init__(self):
        self.samples = []

    def write(self, sample):
        self.samples.append(sample)


def route(target="sim-02", route_id=7, path=PATH):
    return to_route_message(target, "command-center", route_id, 1, path, NOW_MS)


class WaypointConversionTest(unittest.TestCase):
    def test_tuples_become_named_waypoints_in_order(self):
        self.assertEqual(to_waypoints(PATH), [Waypoint(35.0, 80.0), Waypoint(35.25, 80.5),
                                              Waypoint(36.0, 81.0)])

    def test_route_round_trips_to_the_same_tuples(self):
        self.assertEqual(to_path(route()), [(35.0, 80.0), (35.25, 80.5), (36.0, 81.0)])

    def test_invalid_routes_are_rejected(self):
        cases = {
            "empty": [],
            "three values": [(1.0, 2.0, 3.0)],
            "not finite": [(1.0, float("nan"))],
            "not a number": [(1.0, "2")],
            "too many": [(0.0, 0.0)] * (MAX_WAYPOINTS + 1),
        }
        for name, path in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                to_waypoints(path)

    def test_route_needs_a_target_and_positive_id(self):
        with self.assertRaises(ValueError):
            route(target=" ")
        with self.assertRaises(ValueError):
            route(route_id=0)

    def test_largest_route_serializes(self):
        message = route(path=[(float(i), 0.0) for i in range(MAX_WAYPOINTS)])
        self.assertEqual(RouteAssignmentV1.deserialize(message.serialize()), message)


class RoutePublisherTest(unittest.TestCase):
    def test_route_is_sent_whole_with_increasing_sequence(self):
        writer = RecordingWriter()
        publisher = RoutePublisher(writer, "command-center", clock=lambda: NOW_MS)
        publisher.assign("sim-02", 7, PATH)
        publisher.assign("sim-03", 8, PATH[:1])
        self.assertEqual(writer.samples[0], RouteAssignmentV1(
            target_vehicle_id="sim-02", source_id="command-center", route_id=7, sequence=1,
            sample_time_ms=NOW_MS, coordinate_frame="local", waypoints=to_waypoints(PATH),
        ))
        self.assertEqual([s.sequence for s in writer.samples], [1, 2])

    def test_rejected_route_is_not_sent_and_keeps_sequence(self):
        writer = RecordingWriter()
        publisher = RoutePublisher(writer, "command-center", clock=lambda: NOW_MS)
        with self.assertRaises(ValueError):
            publisher.assign("sim-02", 7, [])
        publisher.assign("sim-02", 7, PATH)
        self.assertEqual([s.sequence for s in writer.samples], [1])


class RouteReceiverTest(unittest.TestCase):
    def test_vehicle_takes_only_its_own_new_routes(self):
        receiver = RouteReceiver("sim-02")
        self.assertIsNone(receiver.accept(route(target="sim-03")))
        self.assertEqual(receiver.accept(route(route_id=7)), to_path(route()))
        self.assertIsNone(receiver.accept(route(route_id=7)), "Repeated route ID")
        self.assertIsNotNone(receiver.accept(route(route_id=8, path=PATH[:1])))
        self.assertEqual(receiver.current.route_id, 8)


if __name__ == "__main__":
    unittest.main()
