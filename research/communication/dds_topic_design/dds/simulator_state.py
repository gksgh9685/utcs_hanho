"""Read the running simulator HTTP status and publish internal state only."""
import argparse
import json
from math import hypot, isfinite
from time import monotonic, sleep
from types import SimpleNamespace
from urllib.request import urlopen
from uuid import uuid4

from cyclonedds.domain import DomainParticipant

from dds.domains import Domains
from dds.vehicle_topics import create_vehicle_publisher


class StatusAdapter:
    def __init__(self):
        self.previous = None

    def convert(self, status, now):
        if not isinstance(status, dict) or status.get("heading_fresh") is not True:
            self.previous = None
            return None
        point = status.get("latest_position")
        count = status.get("action_requests")
        if not isinstance(point, dict) or type(count) is not int or count < 1:
            self.previous = None
            return None
        x, y, z = (point.get(axis) for axis in "xyz")
        heading = status.get("body_heading_degrees")
        if not all(type(v) in (int, float) and isfinite(v) for v in (x, y, z, heading)):
            self.previous = None
            return None
        prior = self.previous
        if prior and count == prior[0]:
            return None
        self.previous = count, now, x, z
        if not prior or count < prior[0] or not 0 < now - prior[1] <= 3:
            return None
        speed = hypot(x - prior[2], z - prior[3]) / (now - prior[1])
        position = SimpleNamespace(received_at=now, x=x, y=y, z=z,
                                   source="simulator-http-xz", coordinate_frame="local")
        telemetry = SimpleNamespace(received_at=now, heading_deg=heading, speed_mps=speed)
        return position, telemetry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vehicle-id", required=True)
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    if not args.vehicle_id.strip() or not 1 <= args.port <= 65535:
        parser.error("Provide a vehicle ID and a valid local port")
    url = f"http://127.0.0.1:{args.port}/"
    vehicle = SimpleNamespace(vehicle_id=args.vehicle_id, session_id=uuid4().hex)
    participant = DomainParticipant(Domains.for_process().internal)
    publisher = create_vehicle_publisher(participant, vehicle, activity=False)
    adapter = StatusAdapter()
    print(f"Reading {url} for {vehicle.vehicle_id} (GET only)", flush=True)
    last = monotonic()
    try:
        while True:
            try:
                with urlopen(url, timeout=1) as response:
                    status = json.load(response)
            except (OSError, ValueError) as error:
                print(f"Waiting for simulator server: {error}", flush=True)
                adapter = StatusAdapter()
                sleep(2)
                continue
            records = adapter.convert(status, monotonic())
            if records:
                print(f"[internal] Sent: {publisher.publish_state(*records)}", flush=True)
                last = monotonic()
            elif monotonic() - last >= 3:
                print("Waiting for fresh position, heading and action requests", flush=True)
                last = monotonic()
            sleep(0.1)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
