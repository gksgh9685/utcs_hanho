"""Send both vehicle topics through DDS and check the received field values."""

import unittest
import os
from time import monotonic, sleep
from types import SimpleNamespace

from cyclonedds.domain import DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from dds.domains import Domains
from dds.messages.status import (
    VEHICLE_ACTIVITY_TOPIC,
    VEHICLE_STATE_TOPIC,
    VehicleActivityV1,
    VehicleStateV1,
)
from dds.vehicle_topics import VEHICLE_TOPIC_QOS, ClockReference, VehicleTopicPublisher

CLOCK = ClockReference(monotonic_s=100.0, epoch_ns=1_800_000_000_000 * 1_000_000)


class TestVehicle:
    vehicle_id = "test-vehicle"
    session_id = "test-session"

    def state_at(self, at):
        action = SimpleNamespace(received_at=99.0, move_ws="W", ws_weight=0.5,
                                 move_ad="A", ad_weight=0.25)
        return SimpleNamespace(vehicle_id=self.vehicle_id, session_id=self.session_id, at=at,
                               last_collision=None, last_action=action)


@unittest.skipIf(os.getenv("UTCS_OFFLINE_TESTS") == "1", "Enable DDS with --network")
class VehicleTopicsNetworkTest(unittest.TestCase):
    def connect(self, name, message_type):
        # Test-only topic names keep running demos out of the test.
        sender = DomainParticipant(Domains.load().external)
        receiver = DomainParticipant(Domains.load().external)
        writer = DataWriter(sender, Topic(sender, f"{name}Test", message_type),
                            qos=VEHICLE_TOPIC_QOS)
        reader = DataReader(receiver, Topic(receiver, f"{name}Test", message_type),
                            qos=VEHICLE_TOPIC_QOS)
        return writer, reader

    def test_received_messages_match_published_fields(self) -> None:
        state_writer, state_reader = self.connect(VEHICLE_STATE_TOPIC, VehicleStateV1)
        activity_writer, activity_reader = self.connect(VEHICLE_ACTIVITY_TOPIC,
                                                        VehicleActivityV1)
        publisher = VehicleTopicPublisher(TestVehicle(), state_writer, activity_writer,
                                          clock=lambda: CLOCK)
        position = SimpleNamespace(received_at=99.5, x=1.25, y=-2.5, z=3.75,
                                   source="/info", coordinate_frame="local")
        telemetry = SimpleNamespace(received_at=99.5, heading_deg=45.0, speed_mps=2.0)
        turret = SimpleNamespace(received_at=99.5, yaw_deg=60.0, pitch_deg=3.0)

        received = {}
        deadline = monotonic() + 8
        while monotonic() < deadline and len(received) < 2:
            sent = {VehicleStateV1: publisher.publish_state(position, telemetry, turret),
                    VehicleActivityV1: publisher.publish_activity()}
            sleep(0.1)
            for reader in (state_reader, activity_reader):
                for sample in reader.take():
                    if type(sample) in sent:
                        received[type(sample)] = (sample, sent[type(sample)])

        self.assertEqual(set(received), {VehicleStateV1, VehicleActivityV1},
                         "Not every vehicle topic was received")
        for message_type, (sample, sent_sample) in received.items():
            with self.subTest(topic=message_type.__name__):
                # Earlier sends may arrive first, so compare everything but sequence.
                self.assertEqual(sample, type(sample)(**{**vars(sent_sample),
                                                         "sequence": sample.sequence}))
