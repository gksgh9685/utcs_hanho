"""DDS type for general vehicle telemetry."""

from dataclasses import dataclass

from cyclonedds.idl import IdlStruct
from cyclonedds.idl.annotations import key


@dataclass
class VehicleStatus(IdlStruct):
    simulator_id: str
    key("simulator_id")
    vehicle_id: str
    key("vehicle_id")
    time: float
    x: float
    y: float
    z: float
    speed: float
    sequence: int = 0
