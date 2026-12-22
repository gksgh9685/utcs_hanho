"""Verify IDL compatibility without starting the DDS runtime."""
import unittest

from dds.messages.smoke import SmokeMessage, SMOKE_TEXT
from dds.messages.status import VehicleActivityV1, VehicleStateV1


class SchemaTest(unittest.TestCase):
    def test_serialization(self):
        samples = (
            SmokeMessage(SMOKE_TEXT),
            VehicleStateV1("demo", "session", 42, 1800000000000, "local", "/info",
                           1.5, 0.0, -3.0, 90.0, 2.5, 1800000000000, 135.0, -2.0),
            VehicleActivityV1("demo", "session", 7, 1800000000000, 0, 1799999999900,
                              "W", 0.5, "A", 0.25),
        )
        for sample in samples:
            with self.subTest(schema=type(sample).__name__):
                self.assertEqual(type(sample).deserialize(sample.serialize()), sample)
