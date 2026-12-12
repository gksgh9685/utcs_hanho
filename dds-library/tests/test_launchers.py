import unittest
from pathlib import Path
from ipaddress import IPv4Address



class LauncherTest(unittest.TestCase):
    def test_multicast_launchers(self):
        root = Path(__file__).resolve().parents[2]
        addresses = set()
        for pc, local in (("desktop", "sim-1"), ("laptop", "sim-2")):
            interfaces = set()
            for mode in ("publish", "subscribe"):
                script = (root / f"{pc}-{mode}.ps1").read_text(encoding="utf8")
                self.assertNotIn("<Peer", script)
                self.assertIn("$env:CYCLONEDDS_URI = $null", script)
                args = script.splitlines()[-1].split()
                self.assertEqual(args[args.index("dds.vehicle_telemetry") + 1], mode)
                flag = "--simulator-id" if mode == "publish" else "--exclude-simulator"
                self.assertEqual(args[args.index(flag) + 1], local)
                interfaces.add(IPv4Address(args[args.index("--multicast-interface") + 1]))
            self.assertEqual(len(interfaces), 1)
            addresses.update(interfaces)
        self.assertEqual(len(addresses), 2)
