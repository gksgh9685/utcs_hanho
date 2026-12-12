import unittest
from pathlib import Path
from time import sleep

from cyclonedds.domain import DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic
from dds.messages.status import VehicleStatus


class DirectionTest(unittest.TestCase):
    def test_only_remote_samples_reach_each_reader(self):
        root = Path(__file__).resolve().parents[2]
        nodes = [DomainParticipant(91) for _ in range(2)]
        writers, readers = [], []
        for node, pc in zip(nodes, ("desktop", "laptop")):
            for role, factory, endpoints in [
                ("publish", DataWriter, writers), ("subscribe", DataReader, readers)
            ]:
                args = (root / f"{pc}-{role}.ps1").read_text().split()
                name = args[args.index("--topic") + 1]
                endpoints.append(factory(node, Topic(node, name, VehicleStatus)))
        seen = [set(), set()]
        for _ in range(20):
            for i, writer in enumerate(writers):
                writer.write(VehicleStatus(f"sim-{i+1}", "test", 1., 2., 3., 4., 5.))
            sleep(0.1)
            for ids, reader in zip(seen, readers):
                ids.update(sample.simulator_id for sample in reader.take(100))
        self.assertEqual(seen, [{"sim-2"}, {"sim-1"}])
