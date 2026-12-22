import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from dds.gateway import Gateway, Relay
from dds.messages.route import RouteAssignmentV1
from dds.messages.status import VehicleActivityV1
from dds.recorder import record
from dds.route_topics import to_route_message
from dds.video_status import FrameStatusV1, VIDEO_TOPIC, latest_frame


def activity(sequence, vehicle="demo"):
    return VehicleActivityV1(vehicle, "session", sequence, 1, 0, 0, "", 0., "", 0.)


class GatewayTests(unittest.TestCase):
    def test_only_latest_matching_sample_per_second(self):
        writer = Mock()
        now = 0
        relay = Relay("demo", VehicleActivityV1, writer, lambda: now)
        relay.accept(activity(1))
        relay.flush()
        for number in (2, 3):
            relay.accept(activity(number))
            relay.flush()
        relay.accept(activity(4, "other"))
        now = 1
        relay.flush()
        relay.flush()
        self.assertEqual([c.args[0].sequence for c in writer.write.call_args_list], [1, 3])

    def test_route_filter_and_duplicate(self):
        writer = Mock()
        relay = Relay("demo", RouteAssignmentV1, writer)
        for vehicle in ("other", "demo", "demo"):
            route = to_route_message(vehicle, "center", 1, 1, [(0, 0), (2, 2)], 100)
            relay.accept(route)
            relay.flush()
        writer.write.assert_called_once_with(route)

    def test_failed_flow_does_not_stop_others(self):
        gateway = Gateway.__new__(Gateway)
        bad, good = Mock(), Mock()
        bad.write.side_effect = OSError()
        reader = Mock()
        reader.take.return_value = [activity(1)]
        gateway.flows = [(reader, Relay("demo", VehicleActivityV1, w)) for w in (bad, good)]
        with self.assertLogs(level="ERROR"):
            gateway.poll()
        good.write.assert_called_once()

    def test_frame_record_and_filter(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "test.png"
            path.write_bytes(b"\x89PNG\r\n\x1a\n")
            self.assertIsNone(latest_frame(Path(folder), "demo", "L"))
            path.write_bytes(bytes.fromhex("89504e470d0a1a0a0000000d494844520000000100000002"
                                           "0000000049454e44ae426082"))
            frame = latest_frame(Path(folder), "demo", "L")
        self.assertEqual(FrameStatusV1.deserialize(frame.serialize()), frame)
        stream = io.StringIO()
        record(stream, VIDEO_TOPIC, frame, "other")
        self.assertFalse(stream.getvalue())
        record(stream, VIDEO_TOPIC, frame, "demo")
        self.assertEqual(json.loads(stream.getvalue())["data"]["height"], 2)
