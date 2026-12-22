"""Read this PC's vehicle ID from the command line, the environment or a .env file."""

import os
from collections.abc import Mapping
from pathlib import Path

VEHICLE_ID_ENV = "ONBOARD_VEHICLE_ID"
DEFAULT_ENV_FILE = Path(".env.simule_id")


def read_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE lines; blank lines, # comments and a missing file are ignored."""
    if not path.is_file():
        return {}
    values = {}
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        line = line.removeprefix("export ").strip()
        name, separator, value = line.partition("=")
        if not separator or not name.strip():
            raise ValueError(f"{path}:{number}: expected KEY=VALUE")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[name.strip()] = value
    return values


def resolve_vehicle_id(cli_value: str | None, environ: Mapping[str, str] | None = None,
                       env_file: Path = DEFAULT_ENV_FILE) -> str | None:
    """Pick the vehicle ID: --vehicle-id first, then ONBOARD_VEHICLE_ID, then the .env file."""
    environ = os.environ if environ is None else environ
    for candidate in (cli_value, environ.get(VEHICLE_ID_ENV),
                      read_env_file(env_file).get(VEHICLE_ID_ENV)):
        if candidate is not None and candidate.strip():
            return candidate.strip()
    return None
