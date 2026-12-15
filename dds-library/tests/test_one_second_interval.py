import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from dds import vehicle_telemetry as telemetry


class OneSecondIntervalTest(unittest.TestCase):
    def test_publish_once_per_second(self):
        now = 0
        send = Mock()
        limit = telemetry.PublicationLimit(send, 1, clock=lambda: now)
        for now in (0, 0.99, 1, 1.99, 2):
            limit(now, {})
        self.assertEqual([c.args[0] for c in send.call_args_list], [0, 1, 2])

    def test_receive_preserves_numbers_in_one_second_batches(self):
        sample = telemetry.VehicleStatus("sim-1", "a", 1, 2, 3, 4, 5)
        sample.sample_info = SimpleNamespace(source_timestamp=0)
        with (
            patch.object(telemetry, "DataReader") as reader,
            patch.object(telemetry, "monotonic", side_effect=[0, .3, .99, 1, 1.5, 2]),
            patch.object(telemetry, "sleep"),
            patch.object(telemetry, "print_statuses") as output,
        ):
            reader.return_value.take.side_effect = [[sample], [sample], [], [sample], [], KeyboardInterrupt]
            telemetry.receive_status(SimpleNamespace(participant=None, name="test"), max_hz=1)
        batches = [[item[3] for item in c.args[0]] for c in output.call_args_list]
        self.assertEqual(batches, [[1, 2], [3]])
