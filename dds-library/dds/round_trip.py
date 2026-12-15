"""DDS receipt timing using the original publisher's monotonic clock."""

from dataclasses import dataclass
from threading import Event, Thread
from time import perf_counter_ns
from uuid import uuid4

from cyclonedds.idl import IdlStruct
from cyclonedds.idl.annotations import key
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic


@dataclass
class Receipt(IdlStruct):
    sender: str
    key("sender")
    receiver: str
    key("receiver")
    sequence: int
    token: str
    duration_ns: int = -1


def timing_text(ns):
    if ns is None:
        return "왕복 시간  미측정"
    return f"왕복 시간  {ns / 1e6:.3f} ms  |  편도 추정  {ns / 2e6:.3f} ms"


class ReceiptChannel:
    def __init__(self, topic, identity):
        self.identity = identity
        self.topic = Topic(topic.participant, topic.name + "_Receipt", Receipt)
        self.reader = DataReader(topic.participant, self.topic)
        self.writer = DataWriter(topic.participant, self.topic)

    def read(self):
        for item in self.reader.take(100):
            if isinstance(item, Receipt):
                yield item


class PublisherTiming(ReceiptChannel):
    def __init__(self, topic, identity):
        super().__init__(topic, identity)
        self.pending = {}
        self.stop = Event()
        self.worker = Thread(target=self.run, daemon=True)

    def __enter__(self):
        self.worker.start()
        return self

    def __exit__(self, *args):
        self.stop.set()
        self.worker.join()

    def run(self):
        while not self.stop.is_set():
            for ack in self.read():
                if ack.sender != self.identity or ack.duration_ns != -1:
                    continue
                start = self.pending.get(ack.sequence)
                if start is None:
                    continue
                ack.duration_ns = perf_counter_ns() - start
                self.writer.write(ack)
                print(f"[{ack.receiver} 응답 / 송신 #{ack.sequence}] {timing_text(ack.duration_ns)}",
                      flush=True)
            self.stop.wait(0.001)


class SubscriberTiming(ReceiptChannel):
    def __init__(self, topic, identity):
        super().__init__(topic, identity)
        self.tokens = {}
        self.results = {}

    def acknowledge(self, sample):
        token = uuid4().hex
        self.tokens[token] = (sample.simulator_id, sample.sequence)
        self.writer.write(Receipt(sample.simulator_id, self.identity, sample.sequence, token))

    def collect(self):
        for result in self.read():
            pair = (result.sender, result.sequence)
            if (result.receiver == self.identity and result.duration_ns >= 0
                    and self.tokens.get(result.token) == pair):
                self.results[pair] = result.duration_ns
                del self.tokens[result.token]
