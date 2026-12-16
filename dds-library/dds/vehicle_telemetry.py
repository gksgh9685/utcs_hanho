"""Run the local telemetry bridge or print vehicle statuses from DDS."""

import argparse
import logging
from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from ipaddress import IPv4Address
from threading import Lock, Thread
from time import monotonic, time_ns

from cyclonedds.core import ReadCondition, SampleState, InstanceState, ViewState, WaitSet
from cyclonedds.domain import Domain, DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from .messages.status import VehicleStatus
from .round_trip import Receipt, RoundTrips, receipt_topic


TimedStatus = tuple[VehicleStatus, int, int | None, int | None]
REPORT_INTERVAL = 1.0


def kst(ns: int) -> str:
    seconds, fraction = divmod(ns, 1_000_000_000)
    stamp = datetime.fromtimestamp(seconds, timezone(timedelta(hours=9)))
    return f"{stamp:%Y-%m-%d %H:%M:%S}.{fraction // 1_000_000:03d} KST"


def print_statuses(samples: Iterable[TimedStatus]) -> None:
    paragraphs = [
        f"[{sample.simulator_id} / {sample.vehicle_id}] "
        f"[송신 #{sample.sequence}]"
        + (f" [수신 #{number}]" if number is not None else "")
        + f"\n  시뮬레이션 시간  {sample.time:.3f}\n"
        f"  송신 시각  {kst(sent)}\n"
        + (f"  수신 시각  {kst(received)}\n" if received is not None else "")
        + f"  Position x={sample.x:.3f}, y={sample.y:.3f}, z={sample.z:.3f}\n"
        f"  Speed    {sample.speed:.3f}"
        for sample, sent, received, number in samples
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
        self.report_at = clock() + REPORT_INTERVAL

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
                self.report_at = now + REPORT_INTERVAL


class VehiclePublisher:
    def __init__(self, topic: Topic, simulator_id: str, own_vehicle: str | None = None):
        self.writer = DataWriter(topic.participant, topic)
        self.simulator_id = simulator_id
        self.own_vehicle = own_vehicle
        self.output_lock = Lock()
        self.sent_count = 0
        self.trips = RoundTrips(simulator_id)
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
        with self.output_lock:
            timed = []
            for sample in samples:
                sample.sequence = self.sent_count + 1
                sent = time_ns()
                self.trips.start(sample.sequence, sent)
                self.writer.write(sample, timestamp=sent)
                self.sent_count = sample.sequence
                timed.append((sample, sent, None, None))

            now = monotonic()
            if now >= self.next_output:
                print_statuses(timed)
                self.next_output = now + REPORT_INTERVAL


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
    parser.add_argument("--max-hz", type=int, default=1, help="Maximum published frames/s (default 1, 0 for unlimited)")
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
    receipts = DataReader(participant, receipt_topic(topic))
    Thread(target=publisher.trips.report, args=(receipts,), daemon=True).start()
    app.config["VEHICLE_TELEMETRY_PUBLISHER"] = (
        PublicationLimit(publisher.publish, args.max_hz) if args.max_hz else publisher.publish
    )
    app.logger.setLevel(logging.WARNING)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    app.run(host="127.0.0.1", port=args.port)


def receive_status(topic: Topic, exclude_simulator: str | None = None) -> None:
    reader = DataReader(topic.participant, topic)
    replies = DataWriter(topic.participant, receipt_topic(topic)) if exclude_simulator else None
    ready = ReadCondition(reader, SampleState.Any | ViewState.Any | InstanceState.Any)
    waitset = WaitSet(topic.participant)
    waitset.attach(ready)
    print(f"Listening on DDS topic {topic.name}", flush=True)
    latest: dict[tuple[str, str], TimedStatus] = {}
    received_counts: Counter[str] = Counter()
    next_output = monotonic() + REPORT_INTERVAL
    try:
        while True:
            for sample in reader.take(100):
                if isinstance(sample, VehicleStatus) and sample.simulator_id != exclude_simulator:
                    received = time_ns()
                    stamp = sample.sample_info.source_timestamp
                    if replies is not None:
                        replies.write(Receipt(sample.simulator_id, exclude_simulator, sample.sequence, stamp))
                    received_counts[sample.simulator_id] += 1
                    latest[sample.simulator_id, sample.vehicle_id] = (
                        sample, stamp, received,
                        received_counts[sample.simulator_id],
                    )

            now = monotonic()
            if now >= next_output:
                print_statuses(latest.values())
                latest.clear()
                next_output = now + REPORT_INTERVAL
            waitset.wait(max(0, int((next_output - monotonic()) * 1_000_000_000)))
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
