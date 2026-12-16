"""Measure application round trips using only the publisher's monotonic clock."""

from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock
from time import monotonic_ns

from cyclonedds.idl import IdlStruct
from cyclonedds.idl.annotations import key
from cyclonedds.topic import Topic


@dataclass
class Receipt(IdlStruct):
    sender: str
    key("sender")
    receiver: str
    key("receiver")
    sequence: int
    stamp: int


def receipt_topic(topic):
    return Topic(topic.participant, topic.name + "_Receipts", Receipt)


class RoundTrips:
    def __init__(self, sender, clock=monotonic_ns):
        self.sender = sender
        self.clock = clock
        self.pending = OrderedDict()
        self.lock = Lock()

    def start(self, sequence, stamp):
        with self.lock:
            self.pending[sequence, stamp] = (self.clock(), set())
            if len(self.pending) > 1024:
                self.pending.popitem(last=False)

    def elapsed_ms(self, receipt):
        if receipt.sender != self.sender:
            return None
        with self.lock:
            entry = self.pending.get((receipt.sequence, receipt.stamp))
            if entry is None:
                return None
            start, seen = entry
            if receipt.receiver in seen:
                return None
            seen.add(receipt.receiver)
            return (self.clock() - start) / 1_000_000

    def report(self, reader):
        for ack in reader.take_iter():
            if isinstance(ack, Receipt):
                ms = self.elapsed_ms(ack)
                if ms is not None:
                    print(f"[송신 #{ack.sequence} / {ack.receiver}] 왕복 시간(RTT) {ms:.2f} ms", flush=True)
