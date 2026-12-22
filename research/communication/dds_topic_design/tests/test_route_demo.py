"""Check that the route demo sends a shared route or one route per target vehicle."""

import unittest

from dds.route_demo import assign_all
from dds.route_topics import RoutePublisher, to_path

PATH = [(35.0, 80.0), (36.0, 81.5)]
OTHER_PATH = [(60.0, 200.0), (59.0, 198.5)]


class RecordingWriter:
    def __init__(self):
        self.samples = []

    def write(self, sample):
        self.samples.append(sample)


class AssignAllTest(unittest.TestCase):
    def test_each_target_gets_the_route_with_its_own_route_id(self):
        writer = RecordingWriter()
        publisher = RoutePublisher(writer, "command-center", clock=lambda: 1)
        assign_all(publisher, ["sim-01", "sim-02"], 1, [PATH])
        self.assertEqual([(s.target_vehicle_id, s.route_id, s.sequence) for s in writer.samples],
                         [("sim-01", 1, 1), ("sim-02", 2, 2)])
        self.assertTrue(all(to_path(s) == PATH for s in writer.samples))

    def test_repeated_target_is_rejected_before_sending(self):
        writer = RecordingWriter()
        publisher = RoutePublisher(writer, "command-center", clock=lambda: 1)
        with self.assertRaises(ValueError):
            assign_all(publisher, ["sim-01", "sim-01"], 1, [PATH])
        self.assertEqual(writer.samples, [])

    def test_each_target_gets_its_own_route_in_order(self):
        writer = RecordingWriter()
        publisher = RoutePublisher(writer, "command-center", clock=lambda: 1)
        assign_all(publisher, ["sim-01", "sim-02"], 1, [PATH, OTHER_PATH])
        self.assertEqual([(s.target_vehicle_id, to_path(s)) for s in writer.samples],
                         [("sim-01", PATH), ("sim-02", OTHER_PATH)])

    def test_route_count_must_match_targets_before_sending(self):
        writer = RecordingWriter()
        publisher = RoutePublisher(writer, "command-center", clock=lambda: 1)
        with self.assertRaises(ValueError):
            assign_all(publisher, ["sim-01", "sim-02", "sim-03"], 1, [PATH, OTHER_PATH])
        self.assertEqual(writer.samples, [])


if __name__ == "__main__":
    unittest.main()
