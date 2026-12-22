"""Hand routes received over DDS to a local driving server's POST /drive_route.

The driving server (for example research/driving/path_planning_and_benchmark/
src/simulator_movement_test.py) talks to the simulator and follows the route.
This bridge only forwards each new route for this vehicle once.
"""

import json
from argparse import ArgumentParser
from pathlib import Path as FilePath
from collections.abc import Callable
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from cyclonedds.domain import DomainParticipant

from dds.messages.route import RouteAssignmentV1
from dds.domains import Domains
from dds.route_topics import Path, RouteReceiver, create_route_reader
from dds.vehicle_env import DEFAULT_ENV_FILE, VEHICLE_ID_ENV, resolve_vehicle_id

DEFAULT_SERVER = "http://127.0.0.1:5000"
CONTROL_PROFILES = ("pure_pursuit", "default")
# The driving server answers 409 until it has a fresh simulator position and heading.
RETRY_SECONDS = 1.0
RETRY_LIMIT_SECONDS = 30.0

# A server call takes (method, path, JSON body or None) and returns (status, JSON body).
ServerCall = Callable[[str, str, dict | None], tuple[int, dict]]


def to_drive_payload(path: Path, height: float, control_profile: str,
                     steering_sign: int = 1) -> dict:
    """Build the /drive_route body; the server needs y, so every point uses the vehicle height."""
    return {
        "waypoints": [{"x": x, "y": height, "z": z} for x, z in path],
        "control_profile": control_profile,
        "steering_sign": steering_sign,
    }


def http_server(base_url: str) -> ServerCall:
    def call(method: str, path: str, body: dict | None) -> tuple[int, dict]:
        data = None if body is None else json.dumps(body).encode()
        request = Request(base_url.rstrip("/") + path, data=data, method=method,
                          headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=4) as response:
                return response.status, json.loads(response.read() or b"{}")
        except HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")
    return call


def vehicle_height(server: ServerCall) -> float | None:
    """Return the latest simulator height from the driving server, or None before any position."""
    status, body = server("GET", "/", None)
    position = body.get("latest_position") if status == 200 else None
    return position.get("y") if isinstance(position, dict) else None


def forward_route(server: ServerCall, path: Path, control_profile: str, steering_sign: int = 1,
                  clock: Callable[[], float] = monotonic, wait: Callable[[float], None] = sleep,
                  limit_s: float = RETRY_LIMIT_SECONDS) -> dict:
    """Send the route once the server knows the vehicle position; return the server reply.

    Raises RuntimeError if the server keeps refusing for limit_s or rejects the route.
    """
    deadline = clock() + limit_s
    while True:
        height = vehicle_height(server)
        if height is not None:
            status, body = server("POST", "/drive_route",
                                  to_drive_payload(path, height, control_profile, steering_sign))
            if status in (200, 201):
                if body.get("route_size") != len(path):
                    raise RuntimeError(f"Server accepted {body.get('route_size')} of {len(path)} points")
                return body
            if status != 409:
                raise RuntimeError(f"Server rejected the route ({status}): {body}")
            reason = body.get("status", "busy")
        else:
            reason = "no simulator position yet"
        if clock() >= deadline:
            raise RuntimeError(f"Driving server not ready after {limit_s:.0f} s: {reason}")
        wait(RETRY_SECONDS)


def run(vehicle_id: str, server: ServerCall, control_profile: str, steering_sign: int) -> None:
    participant = DomainParticipant(Domains.for_process().internal)
    reader = create_route_reader(participant)
    receiver = RouteReceiver(vehicle_id)
    print(f"Waiting for routes to {vehicle_id}...", flush=True)
    while True:
        for sample in reader.take():
            if not isinstance(sample, RouteAssignmentV1):
                continue
            path = receiver.accept(sample)
            if path is None:
                continue
            print(f"Received route {sample.route_id}: {len(path)} waypoints, "
                  f"first {path[0]}, last {path[-1]}", flush=True)
            try:
                reply = forward_route(server, path, control_profile, steering_sign)
            except (RuntimeError, URLError, OSError) as error:
                print(f"Route {sample.route_id} not started: {error}", flush=True)
            else:
                print(f"Route {sample.route_id} started: {reply}", flush=True)
        sleep(0.2)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--vehicle-id",
                        help=f"Routes addressed to this ID are driven (default: {VEHICLE_ID_ENV})")
    parser.add_argument("--env-file", type=FilePath, default=DEFAULT_ENV_FILE,
                        help=f".env file read for {VEHICLE_ID_ENV} (default: .env.simule_id in the current folder)")
    parser.add_argument("--server", default=DEFAULT_SERVER, help="Driving server base URL")
    parser.add_argument("--control-profile", choices=CONTROL_PROFILES, default="pure_pursuit")
    parser.add_argument("--steering-sign", type=int, choices=(-1, 1), default=1)
    args = parser.parse_args()
    vehicle_id = resolve_vehicle_id(args.vehicle_id, env_file=args.env_file)
    if vehicle_id is None:
        parser.error(f"give --vehicle-id or set {VEHICLE_ID_ENV} in the environment or {args.env_file}")
    try:
        run(vehicle_id, http_server(args.server), args.control_profile, args.steering_sign)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
