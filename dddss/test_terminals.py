import unittest
from unittest.mock import Mock, patch

from probe import configuration
from simulator import parse_args, experiment, main


class TerminalTests(unittest.TestCase):
    options = ["laptop", "--ip", "127.0.0.1"]

    def test_capture_path_is_ascii_for_both_terminals(self):
        for mode in ("send", "receive"):
            with (
                self.subTest(mode=mode),
                patch("sys.argv", ["terminal", *self.options, "--capture"]),
                patch("simulator.Process") as process,
                patch("simulator.inspect_capture", return_value={}) as inspect,
                patch("simulator.verdict", return_value="MULTICAST_ONLY"),
                patch("builtins.print"),
            ):
                process.return_value.exitcode = 0
                process.return_value.is_alive.return_value = False
                main(mode)
                args, path, stop = process.call_args.kwargs["args"]
                self.assertFalse(path.is_absolute())
                self.assertTrue(configuration(args.ip, path).isascii())
                inspect.assert_called_once_with(path)
                self.assertFalse(path.parent.exists())

    def test_laptop_publisher(self):
        args = parse_args("send", self.options + ["--port", "5001"])
        self.assertEqual((args.port, args.hz, args.domain, args.capture), (5001, 1, 74, False))
        self.assertIn("PacketCaptureFile", configuration(args.ip, "motion.pcap"))

    def test_manual_stop_after_old_time_limit(self):
        for mode in ("send", "receive", "both"):
            args = parse_args(mode, self.options)
            with (
                self.subTest(mode=mode),
                patch("simulator.signal.signal"), patch("simulator.Domain"), patch("simulator.DomainParticipant"),
                patch("simulator.Topic"), patch("simulator.DataReader") as reader,
                patch("simulator.DataWriter"), patch("simulator.make_server") as server,
                patch("simulator.Thread"), patch("simulator.external_readers", return_value=0),
                patch("simulator.monotonic", side_effect=[0, 601, 86400]),
                patch("simulator.sleep") as pause,
                patch("builtins.print"),
            ):
                reader.return_value.take.return_value = []
                stop = Mock()
                stop.is_set.side_effect = [False, False, True]
                experiment(args, None, stop)
                self.assertEqual(pause.call_count, 2)
                if mode != "receive":
                    server.return_value.server_close.assert_called_once()
        self.assertNotIn("PacketCaptureFile", configuration(args.ip, None))

    def test_receiver_never_opens_http_or_writer(self):
        args = parse_args("receive", self.options)
        with (
            patch("simulator.signal.signal"), patch("simulator.Domain"), patch("simulator.DomainParticipant"),
            patch("simulator.Topic"), patch("simulator.DataReader") as reader,
            patch("simulator.DataWriter") as writer, patch("simulator.make_server") as server,
        ):
            stop = Mock()
            stop.is_set.side_effect = [False, True]
            reader.return_value.take.return_value = []
            experiment(args, None, stop)
            reader.return_value.take.assert_called_once_with(256)
            writer.assert_not_called()
            server.assert_not_called()
