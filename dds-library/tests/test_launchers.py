import unittest
import subprocess
import sys
from pathlib import Path


class LauncherTest(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows PowerShell required")
    def test_launchers_reach_python_argument_parser(self):
        root = Path(__file__).resolve().parents[2]
        for pc in ("desktop", "laptop"):
            for mode in ("publish", "subscribe"):
                with self.subTest(pc=pc, mode=mode):
                    # Stop at argument parsing before starting DDS or Flask.
                    result = subprocess.run(
                        ["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                         f"{pc}-{mode}.ps1", "-LocalIP", "invalid-ip"],
                        cwd=root, capture_output=True, timeout=15,
                    )
                    self.assertIn(b"argument --multicast-interface:", result.stderr)

    def test_matching_local_ids_and_distinct_peers(self):
        root = Path(__file__).resolve().parents[2]
        for pc, local in (("desktop", "sim-1"), ("laptop", "sim-2")):
            for mode in ("publish", "subscribe"):
                script = (root / f"{pc}-{mode}.ps1").read_text(encoding="utf8")
                self.assertIn("run-simulator.ps1", script)
                self.assertIn(f"-Mode {mode} -SimulatorId {local}", script)
                self.assertNotIn("192.168.", script)
