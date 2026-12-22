"""Publish or display synthetic vehicle state and activity topics."""

from argparse import ArgumentParser
from pathlib import Path as FilePath
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

from cyclonedds.domain import DomainParticipant
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from dds.messages.status import (
    VEHICLE_ACTIVITY_TOPIC,
    VEHICLE_STATE_TOPIC,
    VehicleActivityV1,
    VehicleStateV1,
)
from dds.vehicle_env import DEFAULT_ENV_FILE, VEHICLE_ID_ENV, resolve_vehicle_id
from dds.domains import Domains
from dds.state_service import InternalStates, StatePublisher
from dds.vehicle_topics import VEHICLE_TOPIC_QOS

SYNTHETIC_FRAME = "local"
SYNTHETIC_SOURCE = "synthetic"


class SyntheticVehicle:
    """Stand-in for the onboard Vehicle that moves along +x at 1 m/s."""

    def __init__(self, vehicle_id: str):
        self.vehicle_id = vehicle_id
        self.session_id = uuid4().hex
        self.last_action = None

    def step(self, distance_m: float) -> tuple[SimpleNamespace, ...]:
        """Return Position, Telemetry and TurretPose stand-ins for one synthetic /info."""
        now = monotonic()
        position = SimpleNamespace(received_at=now, x=distance_m, y=0.0, z=0.0,
                                   source=SYNTHETIC_SOURCE, coordinate_frame=SYNTHETIC_FRAME)
        telemetry = SimpleNamespace(received_at=now, heading_deg=90.0, speed_mps=1.0)
        turret = SimpleNamespace(received_at=now, yaw_deg=90.0, pitch_deg=0.0)
        self.last_action = SimpleNamespace(received_at=now, move_ws="W", ws_weight=0.5,
                                           move_ad="", ad_weight=0.0)
        return position, telemetry, turret

    def state_at(self, at: float) -> SimpleNamespace:
        return SimpleNamespace(vehicle_id=self.vehicle_id, session_id=self.session_id, at=at,
                               last_collision=None, last_action=self.last_action)


def send(participant, vehicle_id: str) -> None:
    vehicle = SyntheticVehicle(vehicle_id)
    publisher = StatePublisher(participant, vehicle)
    start = monotonic()
    while True:
        for sample in publisher.publish(*vehicle.step(monotonic() - start)):
            print(f"[internal] Sent: {sample}", flush=True)
        sleep(0.1)


def receive(participant, network, exclude_id) -> None:
    readers = []
    states = InternalStates(exclude_id)
    stale = set()
    for name, schema in ((VEHICLE_STATE_TOPIC, VehicleStateV1),
                         (VEHICLE_ACTIVITY_TOPIC, VehicleActivityV1)):
        topic = Topic(participant, name, schema)
        readers.append(DataReader(participant, topic, qos=VEHICLE_TOPIC_QOS))
        print(f"[{network}] Waiting for {name}...", flush=True)
    while True:
        for reader in readers:
            for sample in reader.take(64):
                if isinstance(sample, VehicleStateV1):
                    if not states.accept(sample):
                        continue
                elif not isinstance(sample, VehicleActivityV1) or sample.vehicle_id == exclude_id:
                    continue
                print(f"[{network}] Received: {sample}", flush=True)
        current = states.stale()
        for vehicle_id in current - stale:
            print(f"[{network}] Stale: {vehicle_id}", flush=True)
        stale = current
        sleep(0.02)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("send", "receive"))
    parser.add_argument("--vehicle-id",
                        help=f"This vehicle's ID (default: {VEHICLE_ID_ENV}, then demo-vehicle)")
    parser.add_argument("--env-file", type=FilePath, default=DEFAULT_ENV_FILE,
                        help=f".env file read for {VEHICLE_ID_ENV} (default: .env.simule_id in the current folder)")
    parser.add_argument("--network", choices=("external", "internal"))
    parser.add_argument("--exclude-id", help="Ignore this vehicle when monitoring")
    args = parser.parse_args()

    try:
        domains = Domains.for_process()
        vehicle_id = resolve_vehicle_id(args.vehicle_id, env_file=args.env_file)
    except ValueError as error:
        parser.error(str(error))
    network = args.network or ("internal" if args.role == "send" else "external")
    if args.role == "send" and network != "internal":
        parser.error("State originates on internal. Start dds.gateway for external delivery.")
    participant = DomainParticipant(getattr(domains, network))
    try:
        if args.role == "send":
            send(participant, vehicle_id or "demo-vehicle")
        else:
            receive(participant, network, args.exclude_id)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
