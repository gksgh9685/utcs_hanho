"""Check vehicle topic conversion and sequencing without the DDS network."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

from dds.messages.status import NO_EVENT_TIME_MS, VehicleActivityV1, VehicleStateV1
from dds.vehicle_topics import (
    ClockReference,
    VehicleTopicPublisher,
    to_activity_message,
    to_epoch_ms,
    to_state_message,
)

# Record clock at 100 s corresponds to PC time 1_800_000_000_000 ms.
CLOCK = ClockReference(monotonic_s=100.0, epoch_ns=1_800_000_000_000 * 1_000_000)
REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


def position(received_at=99.5, x=1.0):
    return SimpleNamespace(received_at=received_at, x=x, y=2.0, z=3.0,
                           source="/info", coordinate_frame="local")


def telemetry(received_at=99.5):
    return SimpleNamespace(received_at=received_at, heading_deg=90.0, speed_mps=2.5)


def turret(received_at=99.5):
    return SimpleNamespace(received_at=received_at, yaw_deg=135.0, pitch_deg=-2.0)


def action(received_at=99.8):
    return SimpleNamespace(received_at=received_at, move_ws="W", ws_weight=0.5,
                           move_ad="A", ad_weight=0.25)


class FakeVehicle:
    vehicle_id = "sim-02"
    session_id = "session-a"

    def __init__(self, last_collision=None, last_action=None):
        self.last_collision = last_collision
        self.last_action = last_action

    def state_at(self, at):
        return SimpleNamespace(vehicle_id=self.vehicle_id, session_id=self.session_id, at=at,
                               last_collision=self.last_collision, last_action=self.last_action)


class RecordingWriter:
    def __init__(self):
        self.samples = []

    def write(self, sample):
        self.samples.append(sample)


class FailingWriter:
    def write(self, sample):
        raise RuntimeError("write failed")


class TimeConversionTest(unittest.TestCase):
    def test_record_time_is_shifted_by_elapsed_monotonic_time(self):
        self.assertEqual(to_epoch_ms(99.5, CLOCK), 1_799_999_999_500)
        self.assertEqual(to_epoch_ms(100.0, CLOCK), 1_800_000_000_000)

    def test_time_before_epoch_is_rejected(self):
        early = ClockReference(monotonic_s=100.0, epoch_ns=1_000_000)
        with self.assertRaises(ValueError):
            to_epoch_ms(50.0, early)


class MessageConversionTest(unittest.TestCase):
    def test_state_message_copies_position_telemetry_and_turret(self):
        message = to_state_message(FakeVehicle(), 3, position(), telemetry(), CLOCK, turret())
        self.assertEqual(message, VehicleStateV1(
            vehicle_id="sim-02", session_id="session-a", sequence=3,
            sample_time_ms=1_799_999_999_500, coordinate_frame="local", source="/info",
            x=1.0, y=2.0, z=3.0, heading_deg=90.0, speed_mps=2.5,
            turret_time_ms=1_799_999_999_500, turret_yaw_deg=135.0, turret_pitch_deg=-2.0,
        ))

    def test_state_without_turret_uses_empty_values(self):
        message = to_state_message(FakeVehicle(), 1, position(), telemetry(), CLOCK)
        self.assertEqual((message.turret_time_ms, message.turret_yaw_deg,
                          message.turret_pitch_deg), (NO_EVENT_TIME_MS, 0.0, 0.0))

    def test_activity_message_copies_latest_collision_and_action(self):
        snapshot = FakeVehicle(SimpleNamespace(received_at=90.0), action()).state_at(100.0)
        message = to_activity_message(snapshot, 4, CLOCK)
        self.assertEqual(message, VehicleActivityV1(
            vehicle_id="sim-02", session_id="session-a", sequence=4,
            sample_time_ms=1_800_000_000_000, last_collision_time_ms=1_799_999_990_000,
            last_action_time_ms=1_799_999_999_800,
            move_ws="W", ws_weight=0.5, move_ad="A", ad_weight=0.25,
        ))

    def test_activity_without_events_uses_empty_values(self):
        message = to_activity_message(FakeVehicle().state_at(100.0), 1, CLOCK)
        self.assertEqual(message.last_collision_time_ms, NO_EVENT_TIME_MS)
        self.assertEqual(message.last_action_time_ms, NO_EVENT_TIME_MS)
        self.assertEqual((message.move_ws, message.ws_weight, message.move_ad, message.ad_weight),
                         ("", 0.0, "", 0.0))


class PublisherSequenceTest(unittest.TestCase):
    def make_publisher(self, state_writer=None, activity_writer=None):
        return VehicleTopicPublisher(FakeVehicle(), state_writer or RecordingWriter(),
                                     activity_writer or RecordingWriter(), clock=lambda: CLOCK)

    def test_each_topic_counts_from_one_independently(self):
        state_writer, activity_writer = RecordingWriter(), RecordingWriter()
        publisher = self.make_publisher(state_writer, activity_writer)
        publisher.publish_state(position(), telemetry())
        publisher.publish_activity()
        publisher.publish_state(position(x=2.0), telemetry())
        self.assertEqual([s.sequence for s in state_writer.samples], [1, 2])
        self.assertEqual([s.sequence for s in activity_writer.samples], [1])

    def test_failed_write_does_not_skip_a_sequence(self):
        publisher = self.make_publisher(state_writer=FailingWriter())
        with self.assertRaises(RuntimeError):
            publisher.publish_state(position(), telemetry())
        publisher._state_writer = writer = RecordingWriter()
        publisher.publish_state(position(), telemetry())
        self.assertEqual(writer.samples[0].sequence, 1)

    def test_new_publisher_restarts_sequence(self):
        writer = RecordingWriter()
        for _ in range(2):
            self.make_publisher(state_writer=writer).publish_state(position(), telemetry())
        self.assertEqual([s.sequence for s in writer.samples], [1, 1])


class OnboardVehicleCompatibilityTest(unittest.TestCase):
    """Use the real onboard records so field changes in vehicle.py are caught."""

    def setUp(self):
        sys.path.insert(0, str(REPOSITORY_ROOT))
        self.addCleanup(sys.path.remove, str(REPOSITORY_ROOT))
        try:
            from onboard.src import vehicle
        except ImportError as error:
            self.skipTest(f"onboard package is not available: {error}")
        self.records = vehicle

    def test_onboard_records_convert_to_both_topics(self):
        records = self.records
        vehicle = records.Vehicle(vehicle_id="sim-02")
        first = records.Position(99.0, 60.0, 8.0, 27.25, "/info")
        vehicle.record(first)
        vehicle.record(records.Telemetry(99.0, 90.0, 3.0))
        vehicle.record(records.TurretPose(99.0, 135.0, -2.0))
        vehicle.record(records.Collision(98.0))
        vehicle.record(records.MovementAction(99.5, first, "W", 0.5, "D", 0.25))

        publisher = VehicleTopicPublisher(vehicle, state := RecordingWriter(),
                                          activity := RecordingWriter(), clock=lambda: CLOCK)
        snapshot = vehicle.state_at(99.0)
        publisher.publish_state(snapshot.position, snapshot.telemetry, snapshot.turret)
        publisher.publish_activity()

        self.assertEqual(state.samples[0], VehicleStateV1(
            vehicle_id="sim-02", session_id=vehicle.session_id, sequence=1,
            sample_time_ms=1_799_999_999_000, coordinate_frame="local", source="/info",
            x=60.0, y=8.0, z=27.25, heading_deg=90.0, speed_mps=3.0,
            turret_time_ms=1_799_999_999_000, turret_yaw_deg=135.0, turret_pitch_deg=-2.0,
        ))
        self.assertEqual(activity.samples[0], VehicleActivityV1(
            vehicle_id="sim-02", session_id=vehicle.session_id, sequence=1,
            sample_time_ms=1_800_000_000_000, last_collision_time_ms=1_799_999_998_000,
            last_action_time_ms=1_799_999_999_500,
            move_ws="W", ws_weight=0.5, move_ad="D", ad_weight=0.25,
        ))


if __name__ == "__main__":
    unittest.main()
