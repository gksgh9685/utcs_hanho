import os
import unittest
from time import monotonic, sleep
from unittest.mock import Mock, patch
from xml.etree import ElementTree
from uuid import uuid4

from cyclonedds.domain import DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from dds.domains import Domains
from dds.state_service import StatePublisher, InternalStates
from dds.messages.status import VehicleStateV1
from dds.vehicle_state_demo import SyntheticVehicle
from dds.vehicle_topics import VEHICLE_TOPIC_QOS, VehicleTopicPublisher


class DomainTests(unittest.TestCase):
    def test_config(self):
        self.assertEqual(Domains.load({}), Domains(71, 75))
        self.assertEqual(Domains.load({"UTCS_EXTERNAL_DOMAIN": "0", "UTCS_INTERNAL_DOMAIN": "81"}),
                         Domains(0, 81))
        for invalid in ("71", "-1", "1.5", "", "bad"):
            with self.assertRaises(ValueError):
                Domains.load({"UTCS_INTERNAL_DOMAIN": invalid})

    @patch.dict(os.environ, {"UTCS_EXTERNAL_DOMAIN": "79", "UTCS_INTERNAL_DOMAIN": "80"})
    def test_multicast_config_and_override(self):
        os.environ.pop("CYCLONEDDS_URI", None)
        Domains.for_process()
        blocks = ElementTree.fromstring(os.environ["CYCLONEDDS_URI"]).findall("Domain")
        self.assertEqual([b.get("Id") for b in blocks], ["79", "80"])
        for block in blocks:
            self.assertEqual(block.findtext("General/AllowMulticast"), "true")
            self.assertEqual(block.find(".//NetworkInterface").get("prefer_multicast"), "true")
        os.environ["CYCLONEDDS_URI"] = "custom"
        Domains.for_process()
        self.assertEqual(os.environ["CYCLONEDDS_URI"], "custom")

    def setUp(self):
        self.now = 0
        self.vehicle = SyntheticVehicle("sim-test")
        self.writer = Mock()
        self.activity = Mock()

        def factory(writer, vehicle):
            return VehicleTopicPublisher(vehicle, writer, self.activity)

        self.service = StatePublisher(self.writer, self.vehicle, clock=lambda: self.now, factory=factory)

    def test_rates_freshness_and_session(self):
        first = self.vehicle.step(1)
        first[0].received_at = 0
        self.service.publish(*first)
        self.now = 0.11
        self.assertEqual(self.service.publish(*first), [])
        second = self.vehicle.step(2)
        second[0].received_at = self.now
        self.service.publish(*second)
        self.now = 1.01
        third = self.vehicle.step(3)
        third[0].received_at = self.now
        self.service.publish(*third)
        self.assertEqual(self.activity.write.call_count, 2)
        self.assertEqual([c.args[0].sequence for c in self.writer.write.call_args_list], [1, 2, 3])
        self.vehicle.session_id = "new"
        self.service.publish(*self.vehicle.step(4))
        self.assertEqual(self.writer.write.call_args.args[0].sequence, 1)

    def test_self_and_timeout(self):
        cache = InternalStates("self", clock=lambda: self.now)
        self.assertFalse(cache.accept(Mock(vehicle_id="self")))
        self.assertTrue(cache.accept(self.vehicle))
        self.now = 3
        self.assertEqual(cache.stale(), {"sim-test"})
        cache.accept(self.vehicle)
        self.assertFalse(cache.stale())

    @unittest.skipIf(os.getenv("UTCS_OFFLINE_TESTS") == "1", "DDS disabled")
    def test_same_topic_isolated_in_both_directions(self):
        domains = Domains.load()
        name = "TestDomains" + uuid4().hex
        readers, publishers = [], []
        for number in (domains.external, domains.internal):
            sender = DomainParticipant(number)
            receiver = DomainParticipant(number)
            writer = DataWriter(sender, Topic(sender, name, VehicleStateV1), qos=VEHICLE_TOPIC_QOS)
            readers.append(DataReader(receiver, Topic(receiver, name, VehicleStateV1),
                                      qos=VEHICLE_TOPIC_QOS))
            publishers.append(VehicleTopicPublisher(SyntheticVehicle(str(number)), writer, None))
        seen = [set(), set()]
        deadline = monotonic() + 5
        while monotonic() < deadline:
            for publisher in publishers:
                publisher.publish_state(*self.vehicle.step(1))
            sleep(0.05)
            for ids, reader in zip(seen, readers):
                ids.update(s.vehicle_id for s in reader.take() if isinstance(s, VehicleStateV1))
            if all(seen) and all(len(r.get_matched_publications()) == 1 for r in readers):
                break
        self.assertEqual(seen, [{str(domains.external)}, {str(domains.internal)}])
        self.assertEqual([len(r.get_matched_publications()) for r in readers], [1, 1])
