import unittest
from unittest.mock import Mock, patch

from simulator import MotionSample, Publisher, create_app, flush_received, receive_samples


class SimulatorTests(unittest.TestCase):
    def test_received_samples_are_printed_once_per_sender_and_sequence(self):
        reader = Mock()
        peers = {}
        def sample(node, seq):
            return MotionSample(node, "abcdef12", seq, 2.5, 1.0, 2.0, 3.0, 4.0)

        reader.take.side_effect = [
            [sample("desk2", 1), sample("desk1", 5), sample("desk1", 7), sample("laptop", 5)],
            [sample("desk1", 7)], [],
        ]
        batch = []
        with patch("builtins.print") as log:
            for now in range(3):
                receive_samples(reader, "desk2", peers, now, batch)
                flush_received(batch)
        expected = [
            f"[{name} / abcdef] [송신 #{seq}] [수신 #{count}]\n"
            "시뮬레이션 시간 2.5초 | X=1.0 Y=2.0 Z=3.0 | 속도=4.0"
            for name, seq, count in [("desk1", 5, 1), ("desk1", 7, 2), ("laptop", 5, 1)]
        ]
        expected.insert(2, "+++")
        log.assert_called_once_with(
            "\n".join(["==================", *expected, "-------------------"]), flush=True
        )
        self.assertEqual(peers["desk1", "abcdef12"].gaps, 1)

    def test_separator_between_senders_across_reads(self):
        reader = Mock()
        peers = {}
        batch = []
        first = MotionSample("desk1", "a", 1, 1, 2, 3, 4, 5)
        second = MotionSample("laptop", "b", 1, 2, 6, 7, 8, 9)
        reader.take.side_effect = [[first], [], [first], [second], [first]]
        with patch("builtins.print") as log:
            for now in range(5):
                receive_samples(reader, "desk2", peers, now, batch)
            log.assert_not_called()
            flush_received(batch)
            flush_received(batch)
        log.assert_called_once()
        lines = log.call_args.args[0].splitlines()
        self.assertEqual(len(lines), 7)
        self.assertEqual(lines[0], "==================")
        self.assertIn("[desk1 / a]", lines[1])
        self.assertEqual(lines[3], "+++")
        self.assertIn("[laptop / b]", lines[4])
        self.assertIn("X=6 Y=7 Z=8", lines[5])
        self.assertEqual(lines[6], "-------------------")
        self.assertEqual(batch, [])

    def setUp(self):
        self.writer = Mock()
        self.publisher = Publisher("desk1", self.writer, 1)
        self.client = create_app(self.publisher).test_client()
        self.data = dict(time=1.25, playerPos=dict(x=1, y=2, z=3), playerSpeed=4)

    def test_motion_fields_only(self):
        response = self.client.post("/info", json=dict(self.data, extra="ignored"))
        self.assertEqual(response.get_json()["control"], "")
        sample = self.writer.write.call_args.args[0]
        self.assertEqual((sample.sequence, sample.sim_time, sample.x, sample.y, sample.z, sample.speed),
                         (1, 1.25, 1, 2, 3, 4))
        self.assertFalse(hasattr(sample, "extra"))

    def test_prints_only_published_http_samples(self):
        with patch("simulator.monotonic", side_effect=[1, 1.5, 2]), patch("builtins.print") as log:
            for speed in (4, 99, 6):
                self.client.post("/info", json=dict(self.data, playerSpeed=speed))
        self.assertEqual(log.call_count, 2)
        self.assertEqual(self.writer.write.call_count, 2)
        for n, speed in enumerate((4, 6), 1):
            self.assertEqual(log.call_args_list[n-1].args[0],
                             f"----------\n[desk1 / {self.publisher.session[:6]}] [송신 #{n}] "
                             f"시뮬레이션 시간 1.25초 | X=1.0 Y=2.0 Z=3.0 | 속도={speed}.0\n----------")

    def test_failed_write_is_not_logged_as_sent(self):
        self.writer.write.side_effect = RuntimeError("write failed")
        with patch("builtins.print") as log, self.assertRaises(RuntimeError):
            self.publisher.publish((1, 2, 3, 4, 5))
        log.assert_not_called()
        self.assertEqual(self.publisher.sent, 0)

    def test_bad_speed(self):
        for value in (None, "1", False, float("inf")):
            response = self.client.post("/info", json=dict(self.data, playerSpeed=value))
            self.assertEqual(response.status_code, 400)
        self.writer.write.assert_not_called()

    def test_rate_limit(self):
        with patch("simulator.monotonic", side_effect=[1, 1.5, 2]):
            for _ in range(3):
                self.publisher.publish((1, 2, 3, 4, 5))
        self.assertEqual(self.publisher.sent, 2)

    def test_all_valid_frames(self):
        publisher = Publisher("desk1", self.writer, 0)
        for _ in range(3):
            publisher.publish((1, 2, 3, 4, 5))
        self.assertEqual(publisher.sent, 3)
