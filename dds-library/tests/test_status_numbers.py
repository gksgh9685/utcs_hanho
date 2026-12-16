import unittest
from unittest.mock import Mock, patch

from dds import vehicle_telemetry as telemetry


class StatusNumbersTest(unittest.TestCase):
    def test_transmitted_number_survives_serialization_and_late_join(self):
        sample = telemetry.VehicleStatus("sim-1", "player", 1, 0, 0, 0, 0, sequence=42)
        decoded = telemetry.VehicleStatus.deserialize(sample.serialize())
        with patch("builtins.print") as output:
            telemetry.print_statuses([(decoded, 100, 200, 1)])
        self.assertIn("[송신 #42] [수신 #1]", output.call_args.args[0])

    def test_sent_count_includes_frames_between_reports(self):
        with patch.object(telemetry, "DataWriter"), patch.object(
            telemetry, "monotonic", side_effect=[1, 1.5, 2]
        ), patch("builtins.print") as output:
            publisher = telemetry.VehiclePublisher(Mock(), "sim-1")
            for t in range(3):
                publisher.publish(t, {"player": {"speed": 0, "position": dict(x=0, y=0, z=0)}})
        self.assertEqual(output.call_count, 2)
        self.assertEqual([c.args[0].sequence for c in publisher.writer.write.call_args_list], [1, 2, 3])
        self.assertIn("[송신 #1]", output.call_args_list[0].args[0])
        self.assertIn("[송신 #3]", output.call_args_list[1].args[0])
