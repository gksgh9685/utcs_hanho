"""Check the subscriber's console output with synthetic telemetry."""

from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from dds.messages.status import VehicleStatus
from dds.vehicle_telemetry import receive_status


class VehicleTelemetryOutputTest(unittest.TestCase):
    def test_update_groups_vehicles_and_displays_coordinates_on_one_line(self):
        samples = [
            VehicleStatus("sim-1", "vehicle-a", 1, 2, 3, 4, 5),
            VehicleStatus("sim-2", "vehicle-b", 6, 7, 8, 9, 10),
        ]
        topic = SimpleNamespace(participant=object(), name="test-status")
        output = StringIO()
        with (
            patch("dds.vehicle_telemetry.DataReader") as reader,
            patch("dds.vehicle_telemetry.monotonic", side_effect=[0, 3, 6]),
            patch("dds.vehicle_telemetry.sleep", side_effect=[None, KeyboardInterrupt]),
            redirect_stdout(output),
        ):
            reader.return_value.take.side_effect = [samples, []]
            receive_status(topic)

        self.assertEqual(
            output.getvalue(),
            "Listening on DDS topic test-status\n\n"
            "-----\n"
            "[sim-1 / vehicle-a]\n"
            "  Time     1.000\n"
            "  Position x=2.000, y=3.000, z=4.000\n"
            "  Speed    5.000\n\n"
            "[sim-2 / vehicle-b]\n"
            "  Time     6.000\n"
            "  Position x=7.000, y=8.000, z=9.000\n"
            "  Speed    10.000\n"
            "-----\n",
        )
