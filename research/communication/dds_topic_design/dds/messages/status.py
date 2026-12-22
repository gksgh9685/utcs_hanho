"""DDS schemas for vehicle records received through the simulator API.

The fields follow onboard/src/vehicle.py. All times are PC wall-clock Unix
epoch milliseconds, and positions are in meters in the named coordinate frame.
"""

from dataclasses import dataclass

from cyclonedds.idl import IdlStruct
from cyclonedds.idl.annotations import key
from cyclonedds.idl.types import uint64

VEHICLE_STATE_TOPIC = "UtcsVehicleStateV1"
VEHICLE_ACTIVITY_TOPIC = "UtcsVehicleActivityV1"

# Event time sent when the vehicle has not recorded that event yet.
NO_EVENT_TIME_MS = 0


@dataclass
class VehicleStateV1(IdlStruct):
    """Position, Telemetry and TurretPose from the same simulator /info sample.

    The turret pose tells where the turret-mounted stereo camera looks. It is
    reported state only; turret_time_ms is NO_EVENT_TIME_MS without a pose.
    """

    vehicle_id: str
    key("vehicle_id")
    session_id: str
    sequence: uint64
    sample_time_ms: uint64
    coordinate_frame: str
    source: str
    x: float
    y: float
    z: float
    heading_deg: float
    speed_mps: float
    turret_time_ms: uint64
    turret_yaw_deg: float
    turret_pitch_deg: float


@dataclass
class VehicleActivityV1(IdlStruct):
    """Latest Collision and MovementAction of a vehicle at sample_time_ms."""

    vehicle_id: str
    key("vehicle_id")
    session_id: str
    sequence: uint64
    sample_time_ms: uint64
    last_collision_time_ms: uint64
    last_action_time_ms: uint64
    move_ws: str
    ws_weight: float
    move_ad: str
    ad_weight: float
