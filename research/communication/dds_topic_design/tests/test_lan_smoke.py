"""Exercise the sender and receiver entry points in separate processes."""

import subprocess
import sys
import unittest
import os
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

WORKING_DIRECTORY = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.getenv("UTCS_OFFLINE_TESTS") == "1", "Enable DDS with --network")
class LanSmokeTest(unittest.TestCase):
    def start_module(self, module: str) -> subprocess.Popen:
        process = subprocess.Popen(
            [sys.executable, "-m", module],
            cwd=WORKING_DIRECTORY,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait, timeout=5)
        self.addCleanup(process.terminate)
        return process

    def test_sender_message_reaches_receiver(self) -> None:
        receiver = self.start_module("dds.receiver")
        output = Queue()

        def read_receiver_output() -> None:
            for line in receiver.stdout:
                output.put(line.strip())
            output.put(None)

        listener = Thread(target=read_receiver_output, daemon=True)
        listener.start()
        self.start_module("dds.sender")

        received_lines = []
        try:
            while (line := output.get(timeout=10)) is not None:
                if line == "Received: hello-dds":
                    return
                received_lines.append(line)
        except Empty:
            pass
        self.fail(f"DDS message was not received. Receiver output: {received_lines}")
