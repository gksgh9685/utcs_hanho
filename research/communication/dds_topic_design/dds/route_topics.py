"""Send central-server routes to a vehicle and accept them on the vehicle side.

A route is a list of (x, z) tuples from the path planner. The whole route is
sent once in one message; the vehicle keeps it and follows the points in order.
"""

from collections.abc import Callable, Iterable
from math import isfinite
from time import time_ns
from typing import Protocol

from cyclonedds.domain import DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.qos import Policy, Qos
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic
from cyclonedds.util import duration

from dds.messages.route import (
    MAX_WAYPOINTS,
    ROUTE_ASSIGNMENT_TOPIC,
    RouteAssignmentV1,
    Waypoint,
)

# A route is sent rarely and must not be lost, so unlike the vehicle topics it is
# reliable. TransientLocal lets a vehicle that starts later receive the last route.
ROUTE_QOS = Qos(
    Policy.Reliability.Reliable(duration(seconds=1)),
    Policy.Durability.TransientLocal,
    Policy.History.KeepLast(1),
)
DEFAULT_COORDINATE_FRAME = "local"

Path = list[tuple[float, float]]


class MessageWriter(Protocol):
    def write(self, sample) -> None: ...


def to_waypoints(path: Iterable[tuple[float, float]]) -> list[Waypoint]:
    """Convert (x, z) tuples to waypoints, rejecting empty, oversized or non-finite routes."""
    waypoints = []
    for point in path:
        if len(point) != 2:
            raise ValueError("Each route point must be an (x, z) tuple")
        x, z = point
        if not all(type(v) in (int, float) and isfinite(v) for v in (x, z)):
            raise ValueError("Route coordinates must be finite numbers")
        waypoints.append(Waypoint(x=float(x), z=float(z)))
    if not waypoints:
        raise ValueError("A route needs at least one waypoint")
    if len(waypoints) > MAX_WAYPOINTS:
        raise ValueError(f"A route has at most {MAX_WAYPOINTS} waypoints")
    return waypoints


def to_path(message: RouteAssignmentV1) -> Path:
    """Return the route as (x, z) tuples in driving order."""
    return [(point.x, point.z) for point in message.waypoints]


def to_route_message(
    target_vehicle_id: str,
    source_id: str,
    route_id: int,
    sequence: int,
    path: Iterable[tuple[float, float]],
    sample_time_ms: int,
    coordinate_frame: str = DEFAULT_COORDINATE_FRAME,
) -> RouteAssignmentV1:
    if not target_vehicle_id.strip():
        raise ValueError("Set the vehicle that receives the route")
    if route_id < 1:
        raise ValueError("Route IDs start at 1")
    return RouteAssignmentV1(
        target_vehicle_id=target_vehicle_id,
        source_id=source_id,
        route_id=route_id,
        sequence=sequence,
        sample_time_ms=sample_time_ms,
        coordinate_frame=coordinate_frame,
        waypoints=to_waypoints(path),
    )


def read_epoch_ms() -> int:
    return time_ns() // 1_000_000


class RoutePublisher:
    """Central-server side: send each route as one message, with one sequence per publisher.

    The caller owns route IDs and must not reuse one for a different route, for
    example by using a database ID.
    """

    def __init__(
        self,
        writer: MessageWriter,
        source_id: str,
        coordinate_frame: str = DEFAULT_COORDINATE_FRAME,
        clock: Callable[[], int] = read_epoch_ms,
    ):
        self._writer = writer
        self._source_id = source_id
        self._coordinate_frame = coordinate_frame
        self._clock = clock
        self._sequence = 0

    def assign(
        self, target_vehicle_id: str, route_id: int, path: Iterable[tuple[float, float]]
    ) -> RouteAssignmentV1:
        message = to_route_message(target_vehicle_id, self._source_id, route_id,
                                   self._sequence + 1, path, self._clock(),
                                   self._coordinate_frame)
        self._writer.write(message)
        self._sequence = message.sequence
        return message


class RouteReceiver:
    """Vehicle side: keep routes for this vehicle and apply each route ID once."""

    def __init__(self, vehicle_id: str):
        self.vehicle_id = vehicle_id
        self.current: RouteAssignmentV1 | None = None

    def accept(self, message: RouteAssignmentV1) -> Path | None:
        """Return the new route's (x, z) points, or None for another vehicle or a repeat."""
        if message.target_vehicle_id != self.vehicle_id:
            return None
        if self.current is not None and self.current.route_id == message.route_id:
            return None
        self.current = message
        return to_path(message)


def create_route_publisher(participant: DomainParticipant, source_id: str,
                           coordinate_frame: str = DEFAULT_COORDINATE_FRAME) -> RoutePublisher:
    topic = Topic(participant, ROUTE_ASSIGNMENT_TOPIC, RouteAssignmentV1)
    return RoutePublisher(DataWriter(participant, topic, qos=ROUTE_QOS), source_id,
                          coordinate_frame)


def create_route_reader(participant: DomainParticipant) -> DataReader:
    topic = Topic(participant, ROUTE_ASSIGNMENT_TOPIC, RouteAssignmentV1)
    return DataReader(participant, topic, qos=ROUTE_QOS)
