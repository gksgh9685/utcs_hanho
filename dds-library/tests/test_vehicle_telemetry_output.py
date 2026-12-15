"""Check the subscriber's console output with synthetic telemetry."""

from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from dds.messages.status import VehicleStatus
from dds.vehicle_telemetry import VehiclePublisher, receive_status


class VehicleTelemetryOutputTest(unittest.TestCase):
    def test_update_groups_vehicles_and_displays_coordinates_on_one_line(self):
        samples = [
            VehicleStatus("sim-1", "vehicle-a", 1, 2, 3, 4, 5, 5),
            VehicleStatus("sim-2", "vehicle-b", 6, 7, 8, 9, 10, 7),
        ]
        for sample in samples:
            sample.sample_info = SimpleNamespace(source_timestamp=123456789)
        topic = SimpleNamespace(participant=object(), name="test-status")
        output = StringIO()
        with (
            patch("dds.vehicle_telemetry.DataReader") as reader,
            patch("dds.vehicle_telemetry.sleep", side_effect=KeyboardInterrupt),
            patch("dds.vehicle_telemetry.perf_counter_ns", side_effect=[0, 456000000, 456000000]),
            redirect_stdout(output),
        ):
            reader.return_value.take.side_effect = [samples, []]
            receive_status(topic)

        self.assertEqual(
            output.getvalue(),
            "Listening on DDS topic test-status\n\n"
            "-----\n"
            "[sim-1 / vehicle-a] [송신 #5] [수신 #1]\n"
            "  시뮬레이션 시간  1.000\n"
            "  수신 경과  0.456초\n"
            "  왕복 시간  미측정\n"
            "  Position x=2.000, y=3.000, z=4.000\n"
            "  Speed    5.000\n\n"
            "[sim-2 / vehicle-b] [송신 #7] [수신 #1]\n"
            "  시뮬레이션 시간  6.000\n"
            "  수신 경과  0.456초\n"
            "  왕복 시간  미측정\n"
            "  Position x=7.000, y=8.000, z=9.000\n"
            "  Speed    10.000\n"
            "-----\n",
        )

    def test_sender_shows_only_send_time(self):
        output = StringIO()
        state = {"speed": 5, "position": {"x": 2, "y": 3, "z": 4}}
        with (
            patch("dds.vehicle_telemetry.DataWriter"),
            patch("dds.vehicle_telemetry.monotonic", side_effect=[0, 1]),
            patch("dds.vehicle_telemetry.perf_counter_ns", return_value=0),
            redirect_stdout(output),
        ):
            publisher = VehiclePublisher(SimpleNamespace(participant=object()), "sim-2")
            for i in range(2):
                publisher.publish(i, {"a": state})
        self.assertIn("[송신 #1]", output.getvalue())
        self.assertIn("[송신 #2]", output.getvalue())
        self.assertIn("송신 경과  0.000초", output.getvalue())
        self.assertNotIn("수신 경과", output.getvalue())

    def test_repeated_samples_count_across_batches_and_skip_self(self):
        other = VehicleStatus("sim-1", "a", 1, 2, 3, 4, 5)
        other.sample_info = SimpleNamespace(source_timestamp=0)
        own = VehicleStatus("sim-2", "a", 1, 2, 3, 4, 5)
        output = StringIO()
        with patch("dds.vehicle_telemetry.DataReader") as reader, redirect_stdout(output):
            reader.return_value.take.side_effect = [[own, other, other], [other], KeyboardInterrupt]
            receive_status(SimpleNamespace(participant=object(), name="test"), "sim-2")
        labels = [line for line in output.getvalue().splitlines() if line.startswith("[sim-")]
        self.assertEqual(labels, [f"[sim-1 / a] [송신 #0] [수신 #{n}]" for n in range(1, 4)])

    def test_message_round_trip_and_output_rate(self):
        state = {"speed": 5, "position": {"x": 2, "y": 3, "z": 4}}
        with (
            patch("dds.vehicle_telemetry.DataWriter"),
            patch("dds.vehicle_telemetry.monotonic", side_effect=[0, 0.5, 1]),
            patch("dds.vehicle_telemetry.print_statuses") as log,
        ):
            publisher = VehiclePublisher(SimpleNamespace(participant=object()), "sim-2")
            for i in range(3):
                publisher.publish(i, {"player": state})
        messages = [call.args[0] for call in publisher.writer.write.call_args_list]
        self.assertEqual([VehicleStatus.deserialize(m.serialize()).sequence for m in messages], [1, 2, 3])
        self.assertEqual([call.args[0][0][0].sequence for call in log.call_args_list], [1, 3])
