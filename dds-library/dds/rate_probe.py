"""Synthetic DDS traffic experiment, independent of HTTP and vehicle topics."""

import argparse
from dataclasses import dataclass
from ipaddress import IPv4Address
from time import monotonic, sleep
from uuid import uuid4

from cyclonedds.domain import Domain, DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.idl.annotations import key
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic


@dataclass
class Probe(IdlStruct):
    source: str
    key("source")
    run: str
    sequence: int


@dataclass
class Counts:
    received: int = 0
    gaps: int = 0
    last: int = 0
    last_seen: float = 0

    def observe(self, sequence, now):
        if sequence <= self.last:
            return
        if self.last:
            self.gaps += sequence - self.last - 1
        self.received += 1
        self.last = sequence
        self.last_seen = now


def configuration(policy, address):
    interface = f'<Interfaces><NetworkInterface address="{address}"/></Interfaces>' if address else ""
    return (
        f"<CycloneDDS><Domain><General>{interface}"
        f"<AllowMulticast>{policy}</AllowMulticast></General></Domain></CycloneDDS>"
    )


def run(args):
    domain = Domain(args.domain, configuration(args.policy, args.ip))
    participant = DomainParticipant(domain.domain_id)
    topic = Topic(participant, "UtcsSyntheticRateProbe", Probe)
    reader = DataReader(participant, topic) if args.mode != "send" else None
    writer = DataWriter(participant, topic) if args.mode != "receive" else None
    session = uuid4().hex
    peers = {}
    sent = 0
    start = next_send = monotonic()
    report = start + 3
    print(f"{args.node} {args.mode} policy={args.policy} domain={args.domain} hz={args.hz}", flush=True)
    while True:
        now = monotonic()
        done = now >= start + args.seconds
        if writer is not None and not done and now >= next_send:
            sent += 1
            writer.write(Probe(args.node, session, sent))
            # Skip missed slots instead of sending a burst after a stall.
            next_send += 1 / args.hz
            if next_send <= now:
                next_send = now + 1 / args.hz
        if reader is not None:
            for sample in reader.take(256):
                if isinstance(sample, Probe) and sample.run != session:
                    peer = (sample.source, sample.run)
                    peers.setdefault(peer, Counts()).observe(sample.sequence, now)
        if now >= report or done:
            print(f"elapsed={now-start:.1f}s sent={sent} sources={len(peers)}", flush=True)
            for (source, run_id), counts in peers.items():
                print(f"  {source}/{run_id[:6]} received={counts.received} "
                      f"gaps={counts.gaps} idle={now-counts.last_seen:.2f}s", flush=True)
            report = now + 3
        if done:
            return
        sleep(0.002)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("node")
    parser.add_argument("--mode", choices=["send", "receive", "both"], default="both")
    parser.add_argument("--policy", choices=["spdp", "true"], default="spdp")
    parser.add_argument("--ip", type=IPv4Address)
    parser.add_argument("--domain", type=int, default=72)
    parser.add_argument("--hz", type=int, choices=[1, 10, 20, 30, 60], default=1)
    parser.add_argument("--seconds", type=int, default=60)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("--seconds must be positive")
    run(args)


if __name__ == "__main__":
    main()
