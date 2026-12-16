import io
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

from probe import Stats, pack, parse_args, unpack, run


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.args = ["desk1", "--ip", "127.0.0.1"]

    def test_reject_unicast(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            parse_args(self.args + ["--group", "127.0.0.1"])

    def test_sizes_and_session_filter(self):
        for size in (64, 256, 512, 1200):
            packet = pack(parse_args(self.args + ["--size", str(size)]), b"a"*16, 5)
            self.assertEqual(len(packet), size)
            self.assertIsNone(unpack(packet, b"a"*16))
            self.assertIsNone(unpack(packet[:-1], b"b"*16))
            self.assertEqual(unpack(packet, b"b"*16)[2:], (5, 1, size))

    def test_late_join_duplicate_and_reordering(self):
        stats = Stats()
        for seq in (19, 20, 23, 20, 21):
            stats.add(seq, 1)
        self.assertEqual((stats.gaps, stats.duplicates, stats.reordered), (1, 1, 1))
        stats.add(22, 2)
        self.assertEqual(stats.gaps, 0)

    @patch("probe.report")
    @patch("probe.sleep")
    @patch("probe.monotonic", side_effect=[0, 0, 0, 1, 1])
    @patch("probe.socket.socket")
    def test_single_group_send(self, sock, *_):
        run(parse_args(self.args + ["--mode", "send", "--seconds", "1"]))
        tx = sock.return_value.__enter__.return_value
        tx.sendto.assert_called_once()
        self.assertEqual(tx.sendto.call_args.args[1], ("239.255.73.19", 30731))
