"""Read-only simulation telemetry experiment. Run directly from this directory."""

import argparse
from configparser import ConfigParser
from contextlib import nullcontext
import logging
import signal
from dataclasses import dataclass
from ipaddress import IPv4Address
from math import isfinite
from multiprocessing import Event, Process
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from time import monotonic, sleep
from uuid import uuid4

from cyclonedds.domain import Domain, DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.idl.annotations import key
from cyclonedds.pub import DataWriter
from cyclonedds.qos import Policy, Qos
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic
from flask import Flask, request
from werkzeug.serving import make_server

from probe import Stats, configuration, inspect_capture, verdict


@dataclass
class MotionSample(IdlStruct):
    node: str
    key("node")
    session: str
    sequence: int
    sim_time: float
    x: float
    y: float
    z: float
    speed: float
    viewer: str = "all"


def motion(data):
    position = data["playerPos"]
    values = (data["time"], position["x"], position["y"], position["z"], data["playerSpeed"])
    if any(type(v) not in (int, float) or not isfinite(v) for v in values):
        raise ValueError
    return tuple(map(float, values))


def format_sample(sample, received=None):
    label = f"[{sample.node} / {sample.session[:6]}] [송신 #{sample.sequence}]"
    if sample.viewer != "all":
        label += f" [대상 {sample.viewer}]"
    data = (f"시뮬레이션 시간 {sample.sim_time}초 | "
            f"X={sample.x} Y={sample.y} Z={sample.z} | 속도={sample.speed}")
    if received is None:
        return f"----------\n{label} {data}\n----------"
    else:
        return f"{label} [수신 #{received}]\n{data}"


def receive_samples(reader, node, peers, now, batch):
    for item in reader.take(256):
        if not isinstance(item, MotionSample) or item.node == node:
            continue
        if item.viewer not in ("all", node):
            continue
        source = (item.node, item.session)
        if source not in peers:
            peers[source] = Stats()
        stats = peers[source]
        if item.sequence in stats.numbers:
            continue
        stats.observe(item.sequence, now)
        batch.append((item, len(stats.numbers)))


def flush_received(batch):
    if not batch:
        return
    lines = ["=================="]
    previous = None
    for sample, count in batch:
        if previous is not None and previous != sample.node:
            lines.append("+++")
        lines.append(format_sample(sample, count))
        previous = sample.node
    lines.append("-------------------")
    print("\n".join(lines), flush=True)
    batch.clear()


class Publisher:
    def __init__(self, node, writer, hz, viewer="all"):
        self.node = node
        self.viewer = viewer
        self.session = uuid4().hex
        self.writer = writer
        self.interval = 1 / hz if hz else 0
        self.next_send = 0
        self.received = self.sent = self.invalid = 0
        self.lock = Lock()

    def publish(self, values):
        with self.lock:
            self.received += 1
            now = monotonic()
            if now < self.next_send:
                return
            sample = MotionSample(self.node, self.session, self.sent + 1, *values, viewer=self.viewer)
            self.writer.write(sample)
            self.sent = sample.sequence
            self.next_send = now + self.interval
            print(format_sample(sample), flush=True)


def create_app(publisher):
    app = Flask(__name__, static_folder=None)

    @app.post("/info")
    def receive():
        try:
            values = motion(request.get_json(silent=True))
        except (KeyError, TypeError, ValueError, OverflowError):
            publisher.invalid += 1
            return {"error": "Expected finite time, playerPos and playerSpeed"}, 400
        publisher.publish(values)
        return {"status": "success", "control": ""}

    return app


def reader_tag(node):
    return f"motion-reader:{node}".encode("utf-8")


def external_readers(writer, node, local_reader=None):
    count = 0
    for handle in writer.get_matched_subscriptions():
        if local_reader is not None and handle == local_reader.instance_handle:
            continue
        endpoint = writer.get_matched_subscription_data(handle)
        if endpoint is None:
            continue
        tag = endpoint.qos[Policy.Userdata]
        if tag is None or tag.data != reader_tag(node):
            count += 1
    return count


def experiment(args, path, stop):
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    domain = Domain(args.domain, configuration(args.ip, path))
    participant = DomainParticipant(domain.domain_id)
    topic = Topic(participant, "MulticastMotionExperiment", MotionSample)
    reader = None
    if args.mode != "send":
        qos = Qos(Policy.History.KeepLast(256), Policy.Userdata(reader_tag(args.node)))
        reader = DataReader(participant, topic, qos=qos)
    publisher = server = None
    if args.mode != "receive":
        publisher = Publisher(args.node, DataWriter(participant, topic), args.hz, args.viewer)
        logging.getLogger("werkzeug").setLevel(logging.WARNING)
        server = make_server("127.0.0.1", args.port, create_app(publisher))
        Thread(target=server.serve_forever, daemon=True).start()
        print(f"POST http://127.0.0.1:{args.port}/info max_hz={args.hz} to={args.viewer}", flush=True)
    print(f"{args.node} {args.mode} domain={args.domain} ip={args.ip}", flush=True)
    start = monotonic()
    report = start + 1
    peers = {}
    batch = []
    try:
        while not stop.is_set():
            now = monotonic()
            if reader is not None:
                receive_samples(reader, args.node, peers, now, batch)
            if now >= report:
                flush_received(batch)
                line = f"{now-start:.1f}s"
                if publisher:
                    matched = external_readers(publisher.writer, args.node, reader)
                    line += (f" HTTP={publisher.received} invalid={publisher.invalid}"
                             f" sent={publisher.sent} external_readers={matched}")
                if reader is not None:
                    line += f" sources={len(peers)}"
                print(line, flush=True)
                for (node, session), stats in peers.items():
                    print(f"  {node}/{session[:6]} "
                          f"received={len(stats.numbers)} gaps={stats.gaps} "
                          f"idle={now-stats.seen_at:.2f}s", flush=True)
                report = now + 1
            sleep(0.005)
    finally:
        if server:
            server.shutdown()
            server.server_close()
        flush_received(batch)


def parse_args(mode=None, argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    config = ConfigParser()
    config.read(Path(__file__).with_name("laptop.ini"), encoding="utf-8-sig")
    network = config["network"]
    parser.add_argument("node", nargs="?", default=network["node"])
    parser.add_argument("--ip", type=IPv4Address, default=network["ip"])
    if mode is None:
        parser.add_argument("--mode", choices=["send", "receive", "both"], default="both")
    else:
        parser.set_defaults(mode=mode)
    parser.add_argument("--domain", type=int, default=74)
    if mode != "receive":
        parser.add_argument("--to", dest="viewer", default="all", help="Recipient node or all")
        parser.add_argument("--port", type=int, default=network.getint("port"))
        parser.add_argument("--hz", type=int, choices=[0, 1, 10, 30, 60], default=1)
    parser.add_argument("--capture", action="store_true", help="Record PCAP until Ctrl+C")
    args = parser.parse_args(argv)
    if len(args.node.split()) != 1 or args.node.strip() != args.node or args.node.casefold() == "all":
        parser.error("Use a single node name other than all")
    if hasattr(args, "viewer"):
        if args.viewer.casefold() == "all":
            args.viewer = "all"
        if len(args.viewer.split()) != 1 or args.viewer.strip() != args.viewer or args.viewer == args.node:
            parser.error("--to requires another node name or all")
    return args


def main(mode=None):
    args = parse_args(mode)
    # Keep non-ASCII Windows profile names out of the Cyclone DDS XML.
    with (TemporaryDirectory(dir=".") if args.capture else nullcontext()) as tmp:
        path = Path(Path(tmp).name) / "motion.pcap" if tmp else None
        stop = Event()
        worker = Process(target=experiment, args=(args, path, stop))
        worker.start()
        print("종료하려면 Ctrl+C를 누르세요.", flush=True)
        try:
            while worker.is_alive():
                worker.join(0.2)
        except KeyboardInterrupt:
            stop.set()
            worker.join()
        if worker.exitcode != 0:
            raise SystemExit("Worker failed or interrupted. No verdict.")
        if path is None:
            return
        counts = inspect_capture(path)
        for (kind, ip), count in counts.items():
            print(f"TX {kind} destination={ip} count={count}")
        print("TX SPDP:", verdict(counts, "SPDP"))
        if args.mode != "receive":
            result = verdict(counts, "DATA")
            print("TX user DATA:", result)
            if result != "MULTICAST_ONLY":
                raise SystemExit(2)


if __name__ == "__main__":
    main()
