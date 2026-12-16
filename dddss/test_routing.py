import unittest
from unittest.mock import Mock, patch

from simulator import MotionSample, Publisher, create_app, parse_args, receive_samples


class RoutingTests(unittest.TestCase):
    def test_http_to_dds(self):
        for recipient, expected in (("desk1", {"desk1"}), ("all", {"desk1", "desk2"})):
            with self.subTest(recipient=recipient), patch("builtins.print"):
                args = parse_args("send", ["laptop", "--to", recipient])
                writer = Mock()
                publisher = Publisher(args.node, writer, args.hz, args.viewer)
                data = dict(time=2, playerPos=dict(x=1, y=2, z=3), playerSpeed=4)
                response = create_app(publisher).test_client().post("/info", json=data)
                self.assertEqual(response.status_code, 200)
                writer.write.assert_called_once()
                sample = MotionSample.deserialize(writer.write.call_args.args[0].serialize())
                self.assertEqual(sample.viewer, recipient)
                for name in ("desk1", "desk2", "laptop"):
                    reader = Mock()
                    reader.take.return_value = [sample, sample]
                    peers, batch = {}, []
                    receive_samples(reader, name, peers, 1, batch)
                    self.assertEqual(bool(peers), name in expected)
                    self.assertEqual(batch, [(sample, 1)] if name in expected else [])

    def test_cli(self):
        self.assertEqual(parse_args("send", []).viewer, "all")
        self.assertEqual(parse_args("send", ["--to", "ALL"]).viewer, "all")
        for argv in (["ALL"], ["--to", "laptop"], ["--to", ""], ["--to", "desk 1"]):
            with patch("sys.stderr"), self.assertRaises(SystemExit):
                parse_args("send", argv)
