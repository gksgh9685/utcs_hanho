"""Receive general vehicle telemetry from the simulator."""

from math import isfinite

from flask import Blueprint, current_app, request
from flask.typing import ResponseReturnValue

telemetry_bp = Blueprint("telemetry", __name__)


def _number(value: object) -> float:
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("Expected a finite number")
    return float(value)


def _vehicle(data: dict, name: str) -> dict:
    position = data[f"{name}Pos"]
    if not isinstance(position, dict):
        raise ValueError("Expected a position object")
    return {
        "position": {axis: _number(position[axis]) for axis in ("x", "y", "z")},
        "speed": _number(data[f"{name}Speed"]),
    }


@telemetry_bp.route("/info", methods=["POST"])
def receive_info() -> ResponseReturnValue:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return {"error": "Expected a JSON object"}, 400

    try:
        simulation_time = _number(data["time"])
        player = _vehicle(data, "player")
        enemy = _vehicle(data, "enemy")
    except (KeyError, ValueError, OverflowError):
        return {"error": "Expected time, position, and speed for both vehicles"}, 400

    publisher = current_app.config.get("VEHICLE_TELEMETRY_PUBLISHER")
    if publisher is not None:
        publisher(simulation_time, {"player": player, "enemy": enemy})

    current_app.logger.info(
        "Vehicle telemetry time=%s player=%s enemy=%s", simulation_time, player, enemy
    )
    return {"status": "success", "control": ""}

