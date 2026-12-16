import unittest
from unittest.mock import Mock

from dds.vehicle_telemetry import PublicationLimit
from onboard.app import create_app


class HttpLimitTest(unittest.TestCase):
    def test_one_second_gate(self):
        output = Mock()
        now = 0
        limit = PublicationLimit(output, 1, lambda: now)
        for now in (0, 0.999, 1, 1.999, 2):
            limit(now, {})
        self.assertEqual([call.args[0] for call in output.call_args_list], [0, 1, 2])

    def test_info_preserves_simulation_time_and_limits_frames(self):
        app = create_app()
        output = Mock()
        now = 0
        app.config["VEHICLE_TELEMETRY_PUBLISHER"] = PublicationLimit(output, 10, lambda: now)
        client = app.test_client()
        self.assertEqual(client.post("/info", json={}).status_code, 400)
        pos = dict(x=1, y=2, z=3)
        for stamp, now in enumerate([0, 0.05, 0.1]):
            data = dict(time=stamp, playerPos=pos, enemyPos=pos, playerSpeed=4, enemySpeed=0)
            self.assertEqual(client.post("/info", json=data).status_code, 200)
        self.assertEqual([call.args[0] for call in output.call_args_list], [0, 2])
        self.assertEqual(output.call_args.args[1]["player"]["position"], pos)
