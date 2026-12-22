"""Build and publish vehicle DDS topics from onboard vehicle records.

Records are read by attribute only, following onboard/src/vehicle.py, so this
module does not import the onboard package.
"""

from dataclasses import dataclass
from time import monotonic, time_ns
from typing import Callable, Protocol

from cyclonedds.domain import DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.qos import Policy, Qos
from cyclonedds.topic import Topic

from dds.messages.status import (
    NO_EVENT_TIME_MS,
    VEHICLE_ACTIVITY_TOPIC,
    VEHICLE_STATE_TOPIC,
    VehicleActivityV1,
    VehicleStateV1,
)

VEHICLE_TOPIC_QOS = Qos(Policy.Reliability.BestEffort, Policy.History.KeepLast(1))


class PositionRecord(Protocol):
    received_at: float
    x: float
    y: float
    z: float
    source: str
    coordinate_frame: str


class TelemetryRecord(Protocol):
    received_at: float
    heading_deg: float
    speed_mps: float


class TurretRecord(Protocol):
    received_at: float
    yaw_deg: float
    pitch_deg: float


class EventRecord(Protocol):
    received_at: float


class ActionRecord(Protocol):
    received_at: float
    move_ws: str
    ws_weight: float
    move_ad: str
    ad_weight: float


class VehicleSnapshot(Protocol):
    vehicle_id: str
    session_id: str
    at: float
    last_collision: EventRecord | None
    last_action: ActionRecord | None


class VehicleRecords(Protocol):
    vehicle_id: str
    session_id: str

    def state_at(self, at: float) -> VehicleSnapshot: ...


class MessageWriter(Protocol):
    def write(self, sample) -> None: ...


@dataclass(frozen=True)
class ClockReference:
    """One paired reading of the record clock (monotonic seconds) and the PC clock."""

    monotonic_s: float
    epoch_ns: int


def read_clock() -> ClockReference:
    return ClockReference(monotonic(), time_ns())


def to_epoch_ms(record_time_s: float, clock: ClockReference) -> int:
    """Convert a monotonic record time to PC Unix epoch milliseconds."""
    epoch_ms = clock.epoch_ns // 1_000_000 - round((clock.monotonic_s - record_time_s) * 1000)
    if epoch_ms <= NO_EVENT_TIME_MS:
        raise ValueError("Record time must be after the Unix epoch")
    return epoch_ms


def event_time_ms(record: EventRecord | None, clock: ClockReference) -> int:
    if record is None:
        return NO_EVENT_TIME_MS
    return to_epoch_ms(record.received_at, clock)


def to_state_message(
    vehicle: VehicleRecords,
    sequence: int,
    position: PositionRecord,
    telemetry: TelemetryRecord,
    clock: ClockReference,
    turret: TurretRecord | None = None,
) -> VehicleStateV1:
    turret_yaw_deg, turret_pitch_deg = (0.0, 0.0) if turret is None else (
        turret.yaw_deg, turret.pitch_deg)
    return VehicleStateV1(
        vehicle_id=vehicle.vehicle_id,
        session_id=vehicle.session_id,
        sequence=sequence,
        sample_time_ms=to_epoch_ms(position.received_at, clock),
        coordinate_frame=position.coordinate_frame,
        source=position.source,
        x=position.x,
        y=position.y,
        z=position.z,
        heading_deg=telemetry.heading_deg,
        speed_mps=telemetry.speed_mps,
        turret_time_ms=event_time_ms(turret, clock),
        turret_yaw_deg=turret_yaw_deg,
        turret_pitch_deg=turret_pitch_deg,
    )


def to_activity_message(
    snapshot: VehicleSnapshot, sequence: int, clock: ClockReference
) -> VehicleActivityV1:
    action = snapshot.last_action
    if action is None:
        move_ws, ws_weight, move_ad, ad_weight = "", 0.0, "", 0.0
    else:
        move_ws, ws_weight = action.move_ws, action.ws_weight
        move_ad, ad_weight = action.move_ad, action.ad_weight
    return VehicleActivityV1(
        vehicle_id=snapshot.vehicle_id,
        session_id=snapshot.session_id,
        sequence=sequence,
        sample_time_ms=to_epoch_ms(snapshot.at, clock),
        last_collision_time_ms=event_time_ms(snapshot.last_collision, clock),
        last_action_time_ms=event_time_ms(action, clock),
        move_ws=move_ws,
        ws_weight=ws_weight,
        move_ad=move_ad,
        ad_weight=ad_weight,
    )


class VehicleTopicPublisher:
    """Publish one vehicle session with a separate sequence for each topic.

    Sequences advance after a successful write. Gateway sampling can skip numbers.
    """

    def __init__(
        self,
        vehicle: VehicleRecords,
        state_writer: MessageWriter,
        activity_writer: MessageWriter | None,
        clock: Callable[[], ClockReference] = read_clock,
    ):
        self._vehicle = vehicle
        self._state_writer = state_writer
        self._activity_writer = activity_writer
        self._clock = clock
        self._state_sequence = 0
        self._activity_sequence = 0

    def publish_state(
        self,
        position: PositionRecord,
        telemetry: TelemetryRecord,
        turret: TurretRecord | None = None,
    ) -> VehicleStateV1:
        message = to_state_message(
            self._vehicle, self._state_sequence + 1, position, telemetry, self._clock(), turret
        )
        self._state_writer.write(message)
        self._state_sequence = message.sequence
        return message

    def publish_activity(self) -> VehicleActivityV1:
        if self._activity_writer is None:
            raise RuntimeError("Activity publisher disabled")
        clock = self._clock()
        snapshot = self._vehicle.state_at(clock.monotonic_s)
        message = to_activity_message(snapshot, self._activity_sequence + 1, clock)
        self._activity_writer.write(message)
        self._activity_sequence = message.sequence
        return message


def create_vehicle_publisher(
    participant: DomainParticipant, vehicle: VehicleRecords, *, activity: bool = True
) -> VehicleTopicPublisher:
    state_topic = Topic(participant, VEHICLE_STATE_TOPIC, VehicleStateV1)
    activity_writer = None
    if activity:
        activity_topic = Topic(participant, VEHICLE_ACTIVITY_TOPIC, VehicleActivityV1)
        activity_writer = DataWriter(participant, activity_topic, qos=VEHICLE_TOPIC_QOS)
    return VehicleTopicPublisher(
        vehicle,
        DataWriter(participant, state_topic, qos=VEHICLE_TOPIC_QOS),
        activity_writer,
    )
