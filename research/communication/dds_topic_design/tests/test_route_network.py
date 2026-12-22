"""Send a route through DDS, including to a vehicle that starts after the route was sent."""

import os
import unittest
from time import monotonic, sleep

from cyclonedds.domain import DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from dds.messages.route import ROUTE_ASSIGNMENT_TOPIC, RouteAssignmentV1
from dds.domains import Domains
from dds.route_topics import ROUTE_QOS, RoutePublisher, RouteReceiver

PATH = [(float(i) * 0.25, 80.0) for i in range(3400)]


@unittest.skipIf(os.getenv("UTCS_OFFLINE_TESTS") == "1", "Enable DDS with --network")
class RouteNetworkTest(unittest.TestCase):
    def test_late_vehicle_receives_the_last_full_route(self) -> None:
        # A test-only topic name keeps running demos out of the test.
        name = f"{ROUTE_ASSIGNMENT_TOPIC}Test{os.getpid()}"
        center = DomainParticipant(Domains.load().external)
        writer = DataWriter(center, Topic(center, name, RouteAssignmentV1), qos=ROUTE_QOS)
        sent = RoutePublisher(writer, "command-center").assign("sim-02", 7, PATH)

        # The vehicle joins only after the route was written.
        vehicle = DomainParticipant(Domains.load().external)
        reader = DataReader(vehicle, Topic(vehicle, name, RouteAssignmentV1), qos=ROUTE_QOS)
        receiver = RouteReceiver("sim-02")

        deadline = monotonic() + 8
        while monotonic() < deadline:
            for sample in reader.take():
                if isinstance(sample, RouteAssignmentV1) and receiver.accept(sample):
                    self.assertEqual(sample, sent)
                    return
            sleep(0.1)
        self.fail("The late vehicle did not receive the route")


if __name__ == "__main__":
    unittest.main()
