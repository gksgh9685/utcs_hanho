import os
from pathlib import Path
import subprocess
import sys
import unittest

from dds.rate_probe import Counts, configuration


class RateProbeTests(unittest.TestCase):
    def test_ignore_late_join_and_duplicates(self):
        counts = Counts()
        for seq in [20, 21, 21, 24]:
            counts.observe(seq, 1)
        self.assertEqual((counts.received, counts.gaps), (3, 2))

    def test_multicast_policy(self):
        for policy in ("spdp", "true"):
            self.assertIn(f"<AllowMulticast>{policy}</AllowMulticast>",
                          configuration(policy, None))

    def test_two_processes_on_loopback(self):
        cmd = [sys.executable, "-B", "-m", "dds.rate_probe",
               "--ip", "127.0.0.1", "--domain", str(100 + os.getpid() % 30),
               "--hz", "10", "--seconds", "4"]
        processes = []
        try:
            for node in ("a", "b"):
                processes.append(subprocess.Popen(
                    cmd + [node], cwd=Path(__file__).resolve().parents[1],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
            for process, other in zip(processes, ("b", "a")):
                output = process.communicate(timeout=12)[0]
                self.assertEqual(process.returncode, 0, output)
                self.assertRegex(output, other + r"/\w+ received=[1-9]", output)
        finally:
            for process in processes:
                if process.poll() is None:
                    process.kill()
                process.communicate()
