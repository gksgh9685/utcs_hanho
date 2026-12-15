import unittest
from unittest.mock import patch

from dds import vehicle_telemetry as telemetry


class SimulatorPortTest(unittest.TestCase):
    def test_publish_port(self):
        for simulator, options, expected in (
            ("sim-2", [], 5003),
            ("sim-1", [], 5000),
            ("sim-2", ["--port", "5010"], 5010),
        ):
            argv = ["telemetry", "publish", "--simulator-id", simulator, *options]
            with (
                self.subTest(argv=argv),
                patch("sys.argv", argv),
                patch.object(telemetry, "Domain"),
                patch.object(telemetry, "DomainParticipant"),
                patch.object(telemetry, "Topic"),
                patch.object(telemetry, "VehiclePublisher"),
                patch.object(telemetry, "PublisherTiming"),
                patch("onboard.app.create_app") as factory,
            ):
                telemetry.main()
                factory.return_value.run.assert_called_once_with(host="127.0.0.1", port=expected)
