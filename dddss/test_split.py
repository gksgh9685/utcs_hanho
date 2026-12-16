import unittest
from unittest.mock import Mock, patch

from cyclonedds.qos import Policy, Qos
from simulator import experiment, external_readers, parse_args, reader_tag


class SplitTests(unittest.TestCase):
    args = ["desk2", "--ip", "127.0.0.1"]

    def test_roles(self):
        tx = parse_args("send", self.args)
        rx = parse_args("receive", self.args)
        self.assertEqual((tx.mode, tx.port, tx.hz), ("send", 5001, 1))
        self.assertEqual((rx.mode, rx.domain), ("receive", 74))
        self.assertFalse(hasattr(rx, "port"))
        self.assertEqual(parse_args(None, self.args).mode, "both")

    def test_separate_local_reader_and_disconnected_reader(self):
        writer = Mock()
        writer.get_matched_subscriptions.return_value = [1, 2, 3, 4]
        writer.get_matched_subscription_data.side_effect = [
            Mock(qos=Qos(Policy.Userdata(reader_tag("desk2")))),
            Mock(qos=Qos(Policy.Userdata(reader_tag("desk1")))),
            Mock(qos=Qos()), None,
        ]
        self.assertEqual(external_readers(writer, "desk2"), 2)

    def test_receive_past_ten_minutes_until_stop(self):
        args = parse_args("receive", self.args)
        self.assertFalse(hasattr(parse_args("send", self.args), "seconds"))
        stop = Mock()
        stop.is_set.side_effect = [False, False, False, True]
        with (
            patch("simulator.signal.signal"),
            patch("simulator.Domain"),
            patch("simulator.DomainParticipant"),
            patch("simulator.Topic"),
            patch("simulator.DataReader"),
            patch("simulator.receive_samples") as read,
            patch("simulator.monotonic", side_effect=[0, 121, 601, 3600]),
            patch("simulator.sleep"),
            patch("builtins.print"),
        ):
            experiment(args, "test.pcap", stop)
        self.assertEqual(read.call_count, 3)

    def test_laptop_defaults(self):
        for mode in ("send", "receive"):
            args = parse_args(mode, [])
            self.assertEqual((args.node, str(args.ip), args.domain), ("laptop", "192.168.0.36", 74))
            self.assertFalse(hasattr(args, "seconds"))
        self.assertEqual(parse_args("send", []).port, 5001)
        self.assertFalse(hasattr(parse_args("receive", []), "port"))
