"""Standalone UDP multicast experiment with synthetic, numbered packets."""

import argparse
import csv
from contextlib import ExitStack
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
import socket
import struct
from time import monotonic, sleep
from uuid import uuid4


HEADER = struct.Struct("!4s16s16sIHH")
MAGIC = b"MCT1"
LOCAL_GROUPS = IPv4Network("239.0.0.0/8")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="Unique PC name, 1-16 ASCII letters/digits")
    parser.add_argument("--ip", required=True, type=IPv4Address, help="Local interface IPv4")
    parser.add_argument("--mode", choices=["send", "receive", "both"], default="both")
    parser.add_argument("--group", type=IPv4Address, default="239.255.73.19")
    parser.add_argument("--port", type=int, default=30731)
    parser.add_argument("--hz", type=int, choices=[1, 10, 30, 60], default=1)
    parser.add_argument("--size", type=int, choices=[64, 256, 512, 1200], default=256)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--csv", type=Path, help="New results file; existing files are protected")
    args = parser.parse_args(argv)
    if not (args.name.isascii() and args.name.isalnum() and len(args.name) <= 16):
        parser.error("Choose a name such as desk1 or laptop")
    if args.group not in LOCAL_GROUPS or not 1024 <= args.port <= 65535:
        parser.error("Use a group in 239.0.0.0/8 and port 1024-65535")
    if args.ip.is_multicast or args.ip.is_unspecified:
        parser.error("Use this PC's interface address for --ip")
    if not 1 <= args.seconds <= 3600:
        parser.error("Choose 1-3600 seconds")
    return args


def pack(args, session, sequence):
    return HEADER.pack(MAGIC, session, args.name.encode("ascii"), sequence,
                       args.hz, args.size).ljust(args.size, b"\0")


def unpack(packet, own_session):
    if not HEADER.size <= len(packet) <= 1200:
        return None
    magic, session, raw, seq, hz, size = HEADER.unpack_from(packet)
    name = raw.rstrip(b"\0")
    if (magic != MAGIC or session == own_session or not name.isalnum()
            or not seq or not hz or size != len(packet)):
        return None
    return name.decode("ascii"), session.hex()[:8], seq, hz, size


@dataclass
class Stats:
    seen: set = field(default_factory=set)
    low: int = 0
    high: int = 0
    duplicates: int = 0
    reordered: int = 0
    last: float = 0

    def add(self, seq, now):
        if seq in self.seen:
            self.duplicates += 1
            return
        self.reordered += int(seq < self.high)
        self.low = min(seq, self.low or seq)
        self.high = max(seq, self.high)
        self.seen.add(seq)
        self.last = now

    @property
    def gaps(self):
        return self.high - self.low + 1 - len(self.seen) if self.seen else 0


def sockets(args, stack):
    interface = args.ip.packed
    tx = rx = None
    if args.mode != "send":
        rx = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        rx.bind(("", args.port))
        rx.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, args.group.packed + interface)
    if args.mode != "receive":
        tx = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, interface)
        tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
    return tx, rx


def report(elapsed, sent, peers, now, log):
    print(f"{elapsed:.1f}s sent={sent} sources={len(peers)}", flush=True)
    if not peers and log:
        log.writerow([round(elapsed, 3), sent, "", "", "", "", "", "", "", 0, 0, 0, 0, ""])
    for (node, ip, session, hz, size), stats in peers.items():
        idle = round(now - stats.last, 3)
        print(f"  {node}@{ip} {session} {hz}Hz {size}B "
              f"range={stats.low}-{stats.high} received={len(stats.seen)} "
              f"gaps={stats.gaps} duplicates={stats.duplicates} "
              f"reordered={stats.reordered} idle={idle}s", flush=True)
        if log:
            log.writerow([round(elapsed, 3), sent, node, ip, session, hz, size,
                          stats.low, stats.high, len(stats.seen), stats.gaps,
                          stats.duplicates, stats.reordered, idle])


def run(args):
    session = uuid4().bytes
    target = (str(args.group), args.port)
    peers = {}
    sent = 0
    with ExitStack() as stack:
        tx, rx = sockets(args, stack)
        log = None
        if args.csv:
            stream = stack.enter_context(args.csv.open("x", newline="", encoding="utf-8"))
            log = csv.writer(stream)
            log.writerow("seconds sent node ip session hz bytes first last received gaps duplicates reordered idle".split())
        print(f"{args.name} {args.mode} {args.ip} -> {target[0]}:{target[1]} "
              f"TTL=1 session={session.hex()[:8]}", flush=True)
        start = next_send = monotonic()
        end = start + args.seconds
        next_report = start + 1
        try:
            while (now := monotonic()) < end:
                if tx and now >= next_send:
                    tx.sendto(pack(args, session, sent + 1), target)
                    sent += 1
                    next_send += 1 / args.hz
                    if next_send <= now:
                        next_send = now + 1 / args.hz
                if now >= next_report:
                    report(now - start, sent, peers, now, log)
                    next_report = now + 1
                wait = min(end, next_report, next_send if tx else end) - monotonic()
                if wait <= 0:
                    continue
                if not rx:
                    sleep(wait)
                    continue
                rx.settimeout(wait)
                try:
                    packet, address = rx.recvfrom(65535)
                except socket.timeout:
                    continue
                sample = unpack(packet, session)
                if sample:
                    name, run_id, seq, hz, size = sample
                    key = (name, address[0], run_id, hz, size)
                    if key not in peers:
                        peers[key] = Stats()
                    peers[key].add(seq, monotonic())
        except KeyboardInterrupt:
            pass
        now = monotonic()
        report(now - start, sent, peers, now, log)


if __name__ == "__main__":
    try:
        run(parse_args())
    except OSError as error:
        raise SystemExit(f"Multicast test: {error}") from error
