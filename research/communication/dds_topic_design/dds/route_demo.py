"""Send a route to one or more vehicles, or receive the routes addressed to this vehicle."""

import csv
from argparse import ArgumentParser
from pathlib import Path as FilePath
from time import sleep

from cyclonedds.domain import DomainParticipant

from dds.messages.route import RouteAssignmentV1
from dds.domains import Domains
from dds.route_topics import (
    RoutePublisher,
    RouteReceiver,
    create_route_publisher,
    create_route_reader,
)
from dds.vehicle_env import DEFAULT_ENV_FILE, VEHICLE_ID_ENV, resolve_vehicle_id

DEMO_VEHICLE_ID = "demo-vehicle"
SYNTHETIC_ROUTE = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (20.0, 10.0)]


def read_route_csv(path: FilePath) -> list[tuple[float, float]]:
    """Read (x, z) points from a planner CSV with x_m and z_m columns."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        return [(float(row["x_m"]), float(row["z_m"])) for row in csv.DictReader(file)]


def describe(message: RouteAssignmentV1) -> str:
    first, last = message.waypoints[0], message.waypoints[-1]
    return (f"route {message.route_id} for {message.target_vehicle_id} from {message.source_id}: "
            f"{len(message.waypoints)} waypoints, ({first.x:.2f}, {first.z:.2f}) -> "
            f"({last.x:.2f}, {last.z:.2f})")


Route = list[tuple[float, float]]


def assign_all(publisher: RoutePublisher, targets: list[str], first_route_id: int,
               routes: list[Route]) -> list[RouteAssignmentV1]:
    """Send routes[i] to targets[i], or one shared route to every target.

    Route IDs are numbered from first_route_id in target order.
    """
    if len(set(targets)) != len(targets):
        raise ValueError("Each target vehicle may appear only once")
    if len(routes) == 1:
        routes = routes * len(targets)
    if len(routes) != len(targets):
        raise ValueError(f"Give one route or one route per vehicle: "
                         f"{len(targets)} vehicles, {len(routes)} routes")
    return [publisher.assign(target, first_route_id + index, route)
            for index, (target, route) in enumerate(zip(targets, routes))]


def send(participant: DomainParticipant, source_id: str, targets: list[str], route_id: int,
         routes: list[Route]) -> None:
    publisher = create_route_publisher(participant, source_id)
    for message in assign_all(publisher, targets, route_id, routes):
        print(f"Sent {describe(message)}", flush=True)
    # Keep the writer alive so vehicles that start later still receive the route.
    print("Keeping the route available. Press Ctrl+C to stop.", flush=True)
    while True:
        sleep(1)


def receive(participant: DomainParticipant, vehicle_id: str) -> None:
    reader = create_route_reader(participant)
    receiver = RouteReceiver(vehicle_id)
    print(f"Waiting for routes to {vehicle_id}...", flush=True)
    while True:
        for sample in reader.take():
            if isinstance(sample, RouteAssignmentV1) and receiver.accept(sample) is not None:
                print(f"Received {describe(sample)}", flush=True)
        sleep(0.2)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("send", "receive"))
    parser.add_argument("--vehicle-id", nargs="+",
                        help="Target vehicles when sending, this one vehicle when receiving "
                             f"(receive default: {VEHICLE_ID_ENV}, then {DEMO_VEHICLE_ID})")
    parser.add_argument("--env-file", type=FilePath, default=DEFAULT_ENV_FILE,
                        help=f".env file read for {VEHICLE_ID_ENV} (default: .env.simule_id in the current folder)")
    parser.add_argument("--source-id", default="command-center")
    parser.add_argument("--route-id", type=int, default=1,
                        help="Route ID of the first target; later targets get the next IDs")
    parser.add_argument("--csv", type=FilePath, nargs="+",
                        help="Planner CSV with x_m and z_m columns: one for all vehicles, "
                             "or one per --vehicle-id in the same order")
    args = parser.parse_args()
    if args.role == "receive" and args.vehicle_id and len(args.vehicle_id) != 1:
        parser.error("receive takes exactly one --vehicle-id")

    domains = Domains.for_process()
    participant = DomainParticipant(domains.external if args.role == "send" else domains.internal)
    try:
        if args.role == "send":
            routes = [read_route_csv(path) for path in args.csv] if args.csv else [SYNTHETIC_ROUTE]
            if len(routes) not in (1, len(args.vehicle_id)):
                parser.error("give one --csv, or one --csv per --vehicle-id")
            send(participant, args.source_id, args.vehicle_id or [DEMO_VEHICLE_ID], args.route_id,
                 routes)
        else:
            own_id = args.vehicle_id[0] if args.vehicle_id else None
            receive(participant,
                    resolve_vehicle_id(own_id, env_file=args.env_file) or DEMO_VEHICLE_ID)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
