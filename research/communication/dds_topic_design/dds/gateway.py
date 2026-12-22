"""One gateway per simulator ID. Relay only the three explicitly allowed flows."""
import argparse
import logging
from time import perf_counter, sleep

from cyclonedds.domain import DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from dds.domains import Domains
from dds.messages.route import ROUTE_ASSIGNMENT_TOPIC, RouteAssignmentV1
from dds.messages.status import (
    VEHICLE_ACTIVITY_TOPIC, VEHICLE_STATE_TOPIC, VehicleActivityV1, VehicleStateV1,
)
from dds.route_topics import ROUTE_QOS
from dds.vehicle_env import resolve_vehicle_id
from dds.vehicle_topics import VEHICLE_TOPIC_QOS


class Relay:
    """Match one ID and retain only the newest pending state during throttling."""

    def __init__(self, vehicle_id, schema, writer, clock=perf_counter):
        self.vehicle_id = vehicle_id
        self.schema = schema
        self.writer = writer
        self.clock = clock
        self.pending = None
        self.next_send = 0
        self.last_route = None

    def accept(self, sample):
        if not isinstance(sample, self.schema):
            return
        if self.schema is RouteAssignmentV1:
            if sample.target_vehicle_id != self.vehicle_id:
                return
            if (sample.source_id, sample.route_id) == self.last_route:
                return
        elif sample.vehicle_id != self.vehicle_id:
            return
        self.pending = sample

    def flush(self):
        if self.pending is None or self.clock() < self.next_send:
            return
        sample = self.pending
        self.writer.write(sample)
        self.pending = None
        if self.schema is RouteAssignmentV1:
            self.last_route = (sample.source_id, sample.route_id)
            logging.info("Forwarded route %s to %s", sample.route_id, self.vehicle_id)
        else:
            self.next_send = self.clock() + 1.0


class Gateway:
    def __init__(self, domains, vehicle_id):
        self.external = DomainParticipant(domains.external)
        self.internal = DomainParticipant(domains.internal)
        self.flows = []
        for name, schema, qos, source, destination in (
            (VEHICLE_STATE_TOPIC, VehicleStateV1, VEHICLE_TOPIC_QOS, self.internal, self.external),
            (VEHICLE_ACTIVITY_TOPIC, VehicleActivityV1, VEHICLE_TOPIC_QOS, self.internal, self.external),
            (ROUTE_ASSIGNMENT_TOPIC, RouteAssignmentV1, ROUTE_QOS, self.external, self.internal),
        ):
            reader = DataReader(source, Topic(source, name, schema), qos=qos)
            writer = DataWriter(destination, Topic(destination, name, schema), qos=qos)
            self.flows.append((reader, Relay(vehicle_id, schema, writer)))

    def poll(self):
        for reader, relay in self.flows:
            try:
                for sample in reader.take(64):
                    relay.accept(sample)
                relay.flush()
            except Exception:
                logging.exception("Failed to relay %s", relay.schema.__name__)
                relay.next_send = perf_counter() + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vehicle-id")
    args = parser.parse_args()
    vehicle_id = resolve_vehicle_id(args.vehicle_id)
    if not vehicle_id:
        parser.error("Set --vehicle-id or ONBOARD_VEHICLE_ID")
    domains = Domains.for_process()
    gateway = Gateway(domains, vehicle_id)
    logging.basicConfig(level=logging.INFO)
    print(f"Gateway {vehicle_id}: external={domains.external} internal={domains.internal}", flush=True)
    try:
        while True:
            gateway.poll()
            sleep(0.01)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
