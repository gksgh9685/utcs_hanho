"""Verify each simulated onboard publishes its own vehicle and receives its peers."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from urllib.error import URLError
from urllib.request import Request, urlopen
import json
from contextlib import ExitStack


class MulticastIntegrationTest(unittest.TestCase):
    def test_five_publishers_and_subscribers_exchange_vehicle_status(self):
        root = Path(__file__).resolve().parents[2]
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (
            str(root / "dds-library"), env.get("PYTHONPATH")
        )))
        topic = f"VehicleStatusTest{os.getpid()}"
        samples = {
            "time": 1,
            "playerPos": {"x": 1, "y": 2, "z": 3},
            "playerSpeed": 4,
            "enemyPos": {"x": 5, "y": 6, "z": 7},
            "enemySpeed": 8,
        }
        with ExitStack() as stack:
            peers = {}
            log_dir = Path(stack.enter_context(TemporaryDirectory()))
            for index in range(1, 6):
                peer = f"sim-{index}"
                port = 25000 + index
                log_path = log_dir / f"{peer}.log"
                command = [sys.executable, "-B", "-m", "dds.vehicle_telemetry"]
                settings = ["--topic", topic]
                interface = env.get("VEHICLE_TEST_MULTICAST_IPV4")
                if interface:
                    settings.extend(["--multicast-interface", interface])
                with log_path.open("wb") as output:
                    consumer = subprocess.Popen(
                        command + ["subscribe", "--exclude-simulator", peer] + settings,
                        cwd=root, env=env, stdout=output, stderr=subprocess.STDOUT,
                    )
                stack.callback(self.stop_process, consumer)
                producer = subprocess.Popen(
                    command + [
                        "publish", "--simulator-id", peer, "--own-vehicle", "player",
                        "--port", str(port),
                    ] + settings,
                    cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                stack.callback(self.stop_process, producer)
                peers[peer] = (port, log_path)

            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                for port, _ in peers.values():
                    request = Request(
                        f"http://127.0.0.1:{port}/info",
                        data=json.dumps(samples).encode(),
                        headers={"Content-Type": "application/json"},
                    )
                    try:
                        with urlopen(request, timeout=0.5) as response:
                            self.assertEqual(response.status, 200)
                    except (URLError, TimeoutError):
                        continue

                complete = True
                for peer, (_, output) in peers.items():
                    text = output.read_text(encoding="utf8", errors="replace")
                    self.assertNotIn(f"[{peer} / player]", text)
                    self.assertNotIn(" / enemy]", text)
                    if " / player]" in text:
                        self.assertRegex(text, r"\[송신 #[1-9]\d*\] \[수신 #1\]")
                        self.assertRegex(text, r"수신 경과  .*\.\d{3}초\s+왕복 시간")
                    complete &= "편도 추정" in text
                    complete &= all(
                        f"[{remote} / player]" in text for remote in peers if remote != peer
                    )
                if complete:
                    return
                time.sleep(0.25)

            for peer, (_, output) in peers.items():
                text = output.read_text(encoding="utf8", errors="replace")
                self.assertIn("편도 추정", text, f"Missing timing for {peer}")
                for remote in peers:
                    if remote != peer:
                        self.assertIn(f"[{remote} / player]", text, f"Output from {peer}")

    @staticmethod
    def stop_process(process):
        if process.poll() is None:
            if os.name == "nt":
                # The Windows venv launcher starts a child that inherits the log handle.
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    check=True, stdout=subprocess.DEVNULL,
                )
            else:
                process.terminate()
        process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
