"""Check how this PC's vehicle ID is read from --vehicle-id, the environment and a .env file."""

import tempfile
import unittest
from pathlib import Path

from dds.vehicle_env import VEHICLE_ID_ENV, read_env_file, resolve_vehicle_id


class VehicleEnvTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.env_file = Path(self.folder.name) / ".env"

    def write(self, text):
        self.env_file.write_text(text, encoding="utf-8")

    def test_env_file_sets_the_vehicle_id(self):
        self.write(f"# tank PC\n\n{VEHICLE_ID_ENV}=sim-02\n")
        self.assertEqual(resolve_vehicle_id(None, {}, self.env_file), "sim-02")

    def test_quotes_export_and_spaces_are_removed(self):
        self.write(f'export {VEHICLE_ID_ENV} = " sim-03 "\nOTHER=\'x\'\n')
        self.assertEqual(read_env_file(self.env_file), {VEHICLE_ID_ENV: " sim-03 ", "OTHER": "x"})
        self.assertEqual(resolve_vehicle_id(None, {}, self.env_file), "sim-03")

    def test_command_line_then_environment_win_over_env_file(self):
        self.write(f"{VEHICLE_ID_ENV}=from-file\n")
        environ = {VEHICLE_ID_ENV: "from-env"}
        self.assertEqual(resolve_vehicle_id("from-cli", environ, self.env_file), "from-cli")
        self.assertEqual(resolve_vehicle_id(None, environ, self.env_file), "from-env")

    def test_blank_values_fall_through_and_missing_file_gives_none(self):
        self.write(f"{VEHICLE_ID_ENV}=   \n")
        self.assertIsNone(resolve_vehicle_id("  ", {VEHICLE_ID_ENV: ""}, self.env_file))
        self.assertIsNone(resolve_vehicle_id(None, {}, Path(self.folder.name) / "missing.env"))

    def test_line_without_equals_is_rejected(self):
        self.write("ONBOARD_VEHICLE_ID sim-01\n")
        with self.assertRaisesRegex(ValueError, "KEY=VALUE"):
            read_env_file(self.env_file)


if __name__ == "__main__":
    unittest.main()
