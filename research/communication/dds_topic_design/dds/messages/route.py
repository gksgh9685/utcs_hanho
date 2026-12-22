"""DDS schema for a driving route sent from the central server to one vehicle.

Unlike the vehicle topics in status.py, this is a command from the central
server and does not come from onboard/src/vehicle.py.
"""

from dataclasses import dataclass

from cyclonedds.idl import IdlStruct
from cyclonedds.idl.annotations import key
from cyclonedds.idl.types import sequence, uint64

ROUTE_ASSIGNMENT_TOPIC = "UtcsRouteAssignmentV1"

# Current Hybrid A* routes have up to about 3,400 points at 0.25 m spacing.
MAX_WAYPOINTS = 4096


@dataclass
class Waypoint(IdlStruct):
    """One point the vehicle passes, in meters on the ground plane."""

    x: float
    z: float


@dataclass
class RouteAssignmentV1(IdlStruct):
    """The whole route from start to goal for target_vehicle_id, in order."""

    target_vehicle_id: str
    key("target_vehicle_id")
    source_id: str
    route_id: uint64
    sequence: uint64
    sample_time_ms: uint64
    coordinate_frame: str
    waypoints: sequence[Waypoint, MAX_WAYPOINTS]
