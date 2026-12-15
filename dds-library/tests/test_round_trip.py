import unittest
from unittest.mock import Mock, patch

from dds.round_trip import PublisherTiming, SubscriberTiming, Receipt, timing_text


class TimingTest(unittest.TestCase):
    def test_elapsed_uses_only_publisher_clock(self):
        channel = PublisherTiming.__new__(PublisherTiming)
        channel.identity = "sim-1"
        channel.pending = {5: 90000000000}
        channel.stop = Mock()
        channel.stop.is_set.side_effect = [False, True]
        channel.writer = Mock()
        ack = Receipt("sim-1", "sim-2", 5, "abc")
        channel.read = lambda: [ack]
        with patch("dds.round_trip.perf_counter_ns", return_value=90015000000), patch("builtins.print"):
            channel.run()
        channel.writer.write.assert_called_once_with(ack)
        self.assertEqual(ack.duration_ns, 15000000)
        self.assertEqual(timing_text(ack.duration_ns), "왕복 시간  15.000 ms  |  편도 추정  7.500 ms")

    def test_only_matching_receipt_is_used(self):
        channel = SubscriberTiming.__new__(SubscriberTiming)
        channel.identity = "sim-2"
        channel.tokens = {"abc": ("sim-1", 5)}
        channel.results = {}
        channel.read = lambda: [
            Receipt("sim-3", "sim-2", 5, "abc", 1),
            Receipt("sim-1", "sim-2", 5, "abc", 123),
            Receipt("sim-1", "sim-2", 5, "abc", 999),
        ]
        channel.collect()
        self.assertEqual(channel.results, {("sim-1", 5): 123})
