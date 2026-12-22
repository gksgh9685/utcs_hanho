"""Isolated simulator smoke test. No HTTP driving server is started."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep, monotonic
import unittest
from uuid import uuid4


LOOPBACK = """<CycloneDDS><Domain><General><Interfaces>
<NetworkInterface address="127.0.0.1"/></Interfaces><AllowMulticast>false</AllowMulticast>
</General><Discovery><ParticipantIndex>auto</ParticipantIndex>
<Peers><Peer Address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>"""


@unittest.skipIf(os.getenv("UTCS_OFFLINE_TESTS") == "1", "DDS disabled")
class GatewayProcesses(unittest.TestCase):
    def test_gateway(self):
        env = dict(os.environ, CYCLONEDDS_URI=LOOPBACK, UTCS_EXTERNAL_DOMAIN="91",
                   UTCS_INTERNAL_DOMAIN="92")
        executable = sys.executable
        if os.name == "nt" and sys.prefix != sys.base_prefix:
            # Terminate the interpreter itself, not the Windows venv redirector.
            executable = sys._base_executable
            env["PYTHONPATH"] = str(Path(sys.prefix) / "Lib" / "site-packages")
        vehicle = "test-" + uuid4().hex
        folder = Path(self.enterContext(TemporaryDirectory()))
        (folder / "1.png").write_bytes(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="))
        output = folder / "samples.jsonl"
        processes = []

        def launch(name, module, *args):
            log = self.enterContext((folder / name).open("wb"))
            proc = subprocess.Popen([executable, "-B", "-u", "-m", "dds." + module, *args],
                                    cwd=Path(__file__).resolve().parents[1], env=env,
                                    stdout=log, stderr=subprocess.STDOUT)
            processes.append((proc, name))
            self.addCleanup(proc.wait, 5)
            self.addCleanup(proc.terminate)

        launch("gateway", "gateway", "--vehicle-id", vehicle)
        launch("monitor", "vehicle_state_demo", "receive", "--network", "external")
        launch("route", "route_demo", "receive", "--vehicle-id", vehicle)
        launch("record", "recorder", "--vehicle-id", vehicle, "--output", str(output))
        launch("video", "video_status", "--vehicle-id", vehicle, "--folder", str(folder))
        launch("state", "vehicle_state_demo", "send", "--vehicle-id", vehicle)
        launch("central", "route_demo", "send", "--vehicle-id", vehicle)
        deadline = monotonic() + 15
        expected = {"UtcsVehicleStateV1", "UtcsVehicleActivityV1", "UtcsRouteAssignmentV1",
                    "UtcsFrameStatusV1"}
        while monotonic() < deadline:
            sleep(0.25)
            for proc, name in processes:
                if proc.poll() is not None:
                    self.fail((folder / name).read_bytes())
            if not output.exists():
                continue
            rows = output.read_bytes().split(b"\n")[:-1]
            topics = {json.loads(row)["topic"] for row in rows}
            external = [line for line in (folder / "monitor").read_bytes().splitlines()
                        if vehicle.encode() in line]
            if (topics == expected and b"Received" in (folder / "route").read_bytes()
                    and all(any(key in line for line in external)
                            for key in (b"VehicleStateV1", b"VehicleActivityV1"))):
                before = len(rows)
                gateway = processes[0][0]
                gateway.terminate()
                gateway.wait(timeout=5)
                sleep(0.5)
                self.assertGreater(len(output.read_bytes().splitlines()), before)
                return
        self.fail({name: (folder / name).read_bytes()[-350:] for _, name in processes})
