"""Run the local telemetry bridge or print vehicle statuses from DDS."""

import argparse
import logging
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from ipaddress import IPv4Address
from threading import Lock
from time import monotonic, sleep, time_ns

from cyclonedds.domain import Domain, DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from .messages.status import VehicleStatus


TimedStatus = tuple[VehicleStatus, int, int | None]


def kst(ns: int) -> str:
    seconds, fraction = divmod(ns, 1_000_000_000)
    stamp = datetime.fromtimestamp(seconds, timezone(timedelta(hours=9)))
    return f"{stamp:%Y-%m-%d %H:%M:%S}.{fraction // 1_000_000:03d} KST"


def print_statuses(samples: Iterable[TimedStatus]) -> None:
    paragraphs = [
        f"[{sample.simulator_id} / {sample.vehicle_id}]\n"
        f"  SimTime  {sample.time:.3f}\n"
        f"  Publish  {kst(sent)}\n"
        + (f"  Receive  {kst(received)}\n" if received is not None else "")
        + f"  Position x={sample.x:.3f}, y={sample.y:.3f}, z={sample.z:.3f}\n"
        f"  Speed    {sample.speed:.3f}"
        for sample, sent, received in samples
    ]
    if paragraphs:
        content = "\n\n".join(paragraphs)
        print(f"\n-----\n{content}\n-----", flush=True)


class PublicationLimit:
    """Forward the first valid HTTP sample after each minimum interval."""

    def __init__(self, publish, hz, clock=monotonic):
        self.publish = publish
        self.interval = 1 / hz
        self.clock = clock
        self.next_allowed = 0.0
        self.lock = Lock()
        self.received = self.forwarded = 0
        self.report_at = clock() + 3

    def __call__(self, simulation_time, vehicles):
        with self.lock:
            now = self.clock()
            self.received += 1
            if now >= self.next_allowed:
                self.publish(simulation_time, vehicles)
                self.forwarded += 1
                self.next_allowed = now + self.interval
            if now >= self.report_at:
                print(f"valid_http={self.received} forwarded_frames={self.forwarded}", flush=True)
                self.report_at = now + 3


class VehiclePublisher:
    def __init__(self, topic: Topic, simulator_id: str, own_vehicle: str | None = None):
        self.writer = DataWriter(topic.participant, topic)
        self.simulator_id = simulator_id
        self.own_vehicle = own_vehicle
        self.output_lock = Lock()
        self.next_output = 0.0

    def publish(self, simulation_time: float, vehicles: dict) -> None:
        if self.own_vehicle is not None:
            vehicles = {self.own_vehicle: vehicles[self.own_vehicle]}

        samples = [
            VehicleStatus(
                simulator_id=self.simulator_id,
                vehicle_id=vehicle_id,
                time=simulation_time,
                speed=state["speed"],
                **state["position"],
            )
            for vehicle_id, state in vehicles.items()
        ]
        timed = []
        for sample in samples:
            sent = time_ns()
            self.writer.write(sample, timestamp=sent)
            timed.append((sample, sent, None))

        with self.output_lock:
            now = monotonic()
            if now >= self.next_output:
                print_statuses(timed)
                self.next_output = now + 3.0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("publish", "subscribe"))
    parser.add_argument("--domain", type=int, default=71)
    parser.add_argument("--topic", default="UtcsVehicleStatus")
    parser.add_argument("--simulator-id", default="sim-1")
    parser.add_argument("--own-vehicle", choices=("player", "enemy"))
    parser.add_argument("--exclude-simulator")
    parser.add_argument("--multicast-interface", type=IPv4Address, metavar="LOCAL_IPV4")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--max-hz", type=int, default=0, help="Maximum published frames/s, 0 for unlimited")
    args = parser.parse_args()
    if args.max_hz < 0:
        parser.error("--max-hz must be nonnegative")

    # Keep the domain alive while the participant uses this explicit configuration.
    multicast_domain = None
    if args.multicast_interface is not None:
        multicast_domain = Domain(
            args.domain,
            "<CycloneDDS><Domain><General><Interfaces>"
            f'<NetworkInterface address="{args.multicast_interface}"/>'
            "</Interfaces><AllowMulticast>true</AllowMulticast>"
            "</General></Domain></CycloneDDS>",
        )
    participant = DomainParticipant(
        multicast_domain.domain_id if multicast_domain is not None else args.domain
    )
    topic = Topic(participant, args.topic, VehicleStatus)
    if args.mode == "subscribe":
        receive_status(topic, exclude_simulator=args.exclude_simulator)
        return

    from onboard.app import create_app

    app = create_app()
    publisher = VehiclePublisher(topic, args.simulator_id, args.own_vehicle)
    app.config["VEHICLE_TELEMETRY_PUBLISHER"] = (
        PublicationLimit(publisher.publish, args.max_hz) if args.max_hz else publisher.publish
    )
    app.logger.setLevel(logging.WARNING)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    app.run(host="127.0.0.1", port=args.port)


def receive_status(topic: Topic, exclude_simulator: str | None = None) -> None:
    reader = DataReader(topic.participant, topic)
    print(f"Listening on DDS topic {topic.name}", flush=True)
    latest: dict[tuple[str, str], TimedStatus] = {}
    next_output = monotonic() + 3.0
    try:
        while True:
            for sample in reader.take(100):
                if isinstance(sample, VehicleStatus) and sample.simulator_id != exclude_simulator:
                    latest[sample.simulator_id, sample.vehicle_id] = (
                        sample, sample.sample_info.source_timestamp, time_ns()
                    )

            now = monotonic()
            if now >= next_output:
                print_statuses(latest.values())
                latest.clear()
                next_output = now + 3.0
            sleep(min(0.1, next_output - now))
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
