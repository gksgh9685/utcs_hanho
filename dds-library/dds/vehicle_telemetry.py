"""Run the local telemetry bridge or print vehicle statuses from DDS."""

import argparse
import logging
import os
from collections import Counter
from collections.abc import Iterable
from ipaddress import IPv4Address
from threading import Lock
from time import monotonic, sleep, perf_counter_ns

from cyclonedds.domain import Domain, DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from .messages.status import VehicleStatus
from .round_trip import PublisherTiming, SubscriberTiming, timing_text


TimedStatus = tuple[VehicleStatus, int, int | None, int]


def print_statuses(samples: Iterable[TimedStatus], results=None) -> None:
    results = results or {}
    paragraphs = [
        f"[{sample.simulator_id} / {sample.vehicle_id}] [송신 #{sample.sequence}]"
        + (f" [수신 #{number}]" if received is not None else "")
        + f"\n  시뮬레이션 시간  {sample.time:.3f}\n"
        + (f"  송신 경과  {sent / 1e9:.3f}초\n" if received is None else
           f"  수신 경과  {received / 1e9:.3f}초\n"
           f"  {timing_text(results.get((sample.simulator_id, sample.sequence)))}\n")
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

    def __call__(self, simulation_time, vehicles):
        with self.lock:
            now = self.clock()
            self.received += 1
            if now >= self.next_allowed:
                self.publish(simulation_time, vehicles)
                self.forwarded += 1
                self.next_allowed = now + self.interval


class VehiclePublisher:
    def __init__(self, topic: Topic, simulator_id: str, own_vehicle: str | None = None):
        self.writer = DataWriter(topic.participant, topic)
        self.simulator_id = simulator_id
        self.own_vehicle = own_vehicle
        self.output_lock = Lock()
        self.started = perf_counter_ns()
        self.timing = None
        self.sent_count = 0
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
            batch = []
            for sample in samples:
                sample.sequence = self.sent_count + 1
                sent = perf_counter_ns()
                if self.timing is not None:
                    self.timing.pending[sample.sequence] = sent
                    self.timing.pending.pop(sample.sequence - 256, None)
                self.writer.write(sample)
                self.sent_count += 1
                batch.append((sample, sent - self.started, None, self.sent_count))
            now = monotonic()
            if now >= self.next_output:
                print_statuses(batch)
                self.next_output = now + 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("publish", "subscribe"))
    parser.add_argument("--domain", type=int, default=72)
    parser.add_argument("--topic", default="UtcsVehicleStatusThreePC")
    parser.add_argument("--simulator-id", default="sim-2")
    parser.add_argument("--own-vehicle", choices=("player", "enemy"))
    parser.add_argument("--exclude-simulator")
    parser.add_argument("--multicast-interface", type=IPv4Address, metavar="LOCAL_IPV4")
    parser.add_argument("--port", type=int)
    parser.add_argument("--max-hz", type=int, default=1, help="Maximum publish or subscriber output batches/s, 0 for unlimited")
    args = parser.parse_args()
    if args.port is None:
        args.port = 5003 if args.simulator_id == "sim-2" else 5000
    if args.max_hz < 0:
        parser.error("--max-hz must be nonnegative")

    # Keep the domain alive while the participant uses this explicit configuration.
    multicast_domain = None
    if args.multicast_interface is not None or not os.environ.get("CYCLONEDDS_URI"):
        interfaces = ""
        if args.multicast_interface is not None:
            interfaces = (
                f'<Interfaces><NetworkInterface address="{args.multicast_interface}"/></Interfaces>'
            )
        multicast_domain = Domain(
            args.domain,
            f"<CycloneDDS><Domain><General>{interfaces}"
            "<AllowMulticast>spdp</AllowMulticast></General></Domain></CycloneDDS>",
        )
    participant = DomainParticipant(
        multicast_domain.domain_id if multicast_domain is not None else args.domain
    )
    topic = Topic(participant, args.topic, VehicleStatus)
    if args.mode == "subscribe":
        timing = SubscriberTiming(topic, args.exclude_simulator or args.simulator_id)
        receive_status(topic, exclude_simulator=args.exclude_simulator, max_hz=args.max_hz, timing=timing)
        return

    from onboard.app import create_app

    app = create_app()
    publisher = VehiclePublisher(topic, args.simulator_id, args.own_vehicle)
    app.config["VEHICLE_TELEMETRY_PUBLISHER"] = (
        PublicationLimit(publisher.publish, args.max_hz) if args.max_hz else publisher.publish
    )
    app.logger.setLevel(logging.WARNING)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    with PublisherTiming(topic, args.simulator_id) as timing:
        publisher.timing = timing
        app.run(host="127.0.0.1", port=args.port)


def receive_status(topic: Topic, exclude_simulator: str | None = None, max_hz: int = 0, timing=None) -> None:
    reader = DataReader(topic.participant, topic)
    print(f"Listening on DDS topic {topic.name}", flush=True)
    started = perf_counter_ns()
    received_count: Counter[str] = Counter()
    interval = 1 / max_hz if max_hz else 0
    deadline = monotonic() + interval
    grace = min(0.1, interval / 4)
    batch: list[TimedStatus] = []
    try:
        while True:
            samples = reader.take(100)
            for sample in samples:
                if isinstance(sample, VehicleStatus) and sample.simulator_id != exclude_simulator:
                    received = perf_counter_ns() - started
                    if timing is not None:
                        timing.acknowledge(sample)
                    received_count[sample.simulator_id] += 1
                    batch.append((
                        sample, 0, received, received_count[sample.simulator_id]
                    ))
            if timing is not None:
                timing.collect()
            now = monotonic()
            # Give receipts arriving near the display boundary a short grace period.
            waiting = timing is not None and timing.tokens and now < deadline + grace
            if now >= deadline and not waiting:
                if batch:
                    if timing is None:
                        print_statuses(batch)
                    else:
                        print_statuses(batch, timing.results)
                        timing.results.clear()
                        timing.tokens.clear()
                    batch = []
                deadline = max(deadline + interval, now) if interval else now
            if not samples:
                sleep(0.002)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
