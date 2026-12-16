"""Cyclone DDS multicast experiment with synthetic numbered samples."""

import argparse
from collections import Counter
from dataclasses import dataclass, field
from ipaddress import IPv4Address
from multiprocessing import Process
from pathlib import Path
from struct import unpack_from
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from uuid import uuid4
from xml.sax.saxutils import escape

from cyclonedds.domain import Domain, DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.idl.annotations import key
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic


@dataclass
class TestSample(IdlStruct):
    source: str
    key("source")
    session: str
    sequence: int
    padding: str


@dataclass
class Stats:
    numbers: set = field(default_factory=set)
    first: int = 0
    last: int = 0
    seen_at: float = 0

    def observe(self, number, now):
        if number not in self.numbers:
            self.first = min(self.first or number, number)
            self.last = max(self.last, number)
            self.numbers.add(number)
            self.seen_at = now

    @property
    def gaps(self):
        return self.last - self.first + 1 - len(self.numbers) if self.numbers else 0


def configuration(ip, capture):
    tracing = ""
    if capture is not None:
        tracing = (f"<Tracing><PacketCaptureFile>{escape(str(capture))}"
                   "</PacketCaptureFile></Tracing>")
    return (
        '<CycloneDDS><Domain><General><Interfaces>'
        f'<NetworkInterface address="{ip}" multicast="true" prefer_multicast="true"/>'
        '</Interfaces><AllowMulticast>true</AllowMulticast><MulticastTimeToLive>1</MulticastTimeToLive>'
        '</General><Discovery>'
        '<SPDPMulticastAddress>239.255.0.1</SPDPMulticastAddress>'
        '<DefaultMulticastAddress>239.255.74.1</DefaultMulticastAddress>'
        f'</Discovery>{tracing}</Domain></CycloneDDS>'
    )


def experiment(args, capture):
    domain = Domain(args.domain, configuration(args.ip, capture))
    participant = DomainParticipant(domain.domain_id)
    topic = Topic(participant, "SyntheticMulticastExperiment", TestSample)
    reader = DataReader(participant, topic) if args.mode != "send" else None
    writer = DataWriter(participant, topic) if args.mode != "receive" else None
    session = uuid4().hex
    padding = "x" * args.padding
    sources = {}
    sent = 0
    print(f"{args.node} {args.mode} ip={args.ip} domain={args.domain} "
          f"hz={args.hz} padding={args.padding} prefer_multicast=true", flush=True)
    start = next_send = monotonic()
    report = start + 1
    while True:
        now = monotonic()
        done = now >= start + args.seconds
        if writer is not None and not done and now >= next_send:
            sent += 1
            writer.write(TestSample(args.node, session, sent, padding))
            next_send += 1 / args.hz
            if next_send <= now:
                next_send = now + 1 / args.hz
        if reader is not None:
            for sample in reader.take(256):
                if isinstance(sample, TestSample) and sample.session != session:
                    peer = (sample.source, sample.session)
                    if peer not in sources:
                        sources[peer] = Stats()
                    sources[peer].observe(sample.sequence, now)
        if done or now >= report:
            matches = 0 if writer is None else sum(
                reader is None or handle != reader.instance_handle
                for handle in writer.get_matched_subscriptions()
            )
            print(f"{now-start:.1f}s sent={sent} external_readers={matches}", flush=True)
            for (name, run), stats in sources.items():
                print(f"  {name}/{run[:6]} received={len(stats.numbers)} "
                      f"range={stats.first}-{stats.last} gaps={stats.gaps} "
                      f"idle={now-stats.seen_at:.2f}s", flush=True)
            report = now + 1
        if done:
            return
        sleep(0.002)


def outgoing_data(packet):
    """Read Cyclone's synthetic IPv4 PCAP. TTL 255 denotes local sends."""
    if len(packet) < 48 or packet[8] != 255 or packet[9] != 17:
        return
    start = (packet[0] & 15) * 4 + 8
    if packet[start:start+4] != b"RTPS":
        return
    dest = IPv4Address(bytes(packet[16:20]))
    pos = start + 20
    while pos + 4 <= len(packet):
        kind, flags = packet[pos:pos+2]
        length = unpack_from("<H" if flags & 1 else ">H", packet, pos+2)[0]
        end = pos + 4 + length if length else len(packet)
        if end > len(packet):
            break
        if kind in (0x15, 0x16) and pos + 16 <= end:
            writer_id = packet[pos+12:pos+16]
            if writer_id == bytes.fromhex("000100c2"):
                yield "SPDP", dest
            elif writer_id[-1] in (2, 3):
                yield "DATA", dest
        pos = end


def inspect_capture(path):
    counts = Counter()
    with path.open("rb") as stream:
        header = stream.read(24)
        order = {b"\xd4\xc3\xb2\xa1": "<", b"\xa1\xb2\xc3\xd4": ">"}.get(header[:4])
        if not order or len(header) != 24 or unpack_from(order+"I", header, 20)[0] != 101:
            raise ValueError("Expected raw IP PCAP")
        while record := stream.read(16):
            if len(record) != 16:
                raise ValueError("Incomplete record")
            size = unpack_from(order+"I", record, 8)[0]
            if size > 65535:
                raise ValueError("Unexpected packet size")
            packet = stream.read(size)
            if len(packet) != size:
                raise ValueError("Incomplete packet")
            counts.update(outgoing_data(packet))
    return counts


def verdict(counts, kind):
    routes = {ip.is_multicast for label, ip in counts if label == kind}
    if not routes:
        return "INCONCLUSIVE"
    if len(routes) == 2:
        return "MIXED"
    return "MULTICAST_ONLY" if True in routes else "UNICAST_ONLY"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("node")
    parser.add_argument("--ip", required=True, type=IPv4Address)
    parser.add_argument("--mode", choices=["send", "receive", "both"], default="both")
    parser.add_argument("--domain", type=int, default=74)
    parser.add_argument("--hz", type=int, choices=[1, 10, 30, 60], default=1)
    parser.add_argument("--padding", type=int, choices=[0, 256, 512, 1024], default=0)
    parser.add_argument("--seconds", type=int, default=60)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 600:
        parser.error("Use 1-600 seconds")
    # The worker exits before analysis so Cyclone has flushed the entire capture.
    with TemporaryDirectory(dir=".") as tmp:
        path = Path(Path(tmp).name) / "probe.pcap"
        worker = Process(target=experiment, args=(args, path))
        worker.start()
        try:
            worker.join()
        except KeyboardInterrupt:
            worker.join(2)
            if worker.is_alive():
                worker.terminate()
                worker.join()
        if worker.exitcode:
            raise SystemExit("Experiment interrupted or failed; no verdict")
        counts = inspect_capture(path)
        for (kind, ip), n in counts.items():
            print(f"TX {kind} destination={ip} count={n}")
        print("TX SPDP:", verdict(counts, "SPDP"))
        if args.mode != "receive":
            print("TX user DATA:", verdict(counts, "DATA"))


if __name__ == "__main__":
    main()
