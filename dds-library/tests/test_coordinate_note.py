import unittest
from unittest.mock import Mock, patch

from dds.coordinate_note import DestinationBoard, ScreenNote, display, make_note, project


class NoteTest(unittest.TestCase):
    def test_broadcast_excludes_author_and_confirms_per_viewer(self):
        note = make_note("desk1", "ALL 1 2 3")
        self.assertEqual(note.viewer, "all")
        writer = Mock()
        with patch("builtins.print"):
            for name in ("desk1", "desk2", "desk3"):
                board = DestinationBoard()
                display(name, note, writer, board)
                self.assertEqual(board.marker, None if name == "desk1" else ("desk1", "1 2 3"))
        replies = [call.args[0] for call in writer.write.call_args_list]
        self.assertEqual([r.author for r in replies], ["desk2", "desk3"])
        self.assertTrue(all(r.viewer == "desk1" and r.reference == note.reference and not r.text
                            for r in replies))

    def test_empty_broadcast_is_ignored(self):
        writer = Mock()
        with patch("builtins.print") as output:
            display("desk2", ScreenNote("desk1", "all", "id", ""), writer, DestinationBoard())
            output.assert_not_called()
            writer.write.assert_not_called()

    def test_map_orientation(self):
        (a, b), (x, z) = project([(-20, 0, -5), (20, 1, 5)])
        self.assertLess(a, x)
        self.assertGreater(b, z)
        self.assertAlmostEqual((x-a)/(b-z), 4)

    def test_same_horizontal_position(self):
        self.assertEqual(project([(7, 5, 9), (7, 8, 9)]), [(300, 260)] * 2)

    def test_recipient_and_confirmation(self):
        note = make_note("desk", "laptop -1.5   3.25 20")
        note = ScreenNote.deserialize(note.serialize())
        self.assertEqual(note.text, "-1.5 3.25 20")
        writer = Mock()
        board = DestinationBoard()
        with patch("builtins.print") as output:
            display("other", note, writer, board)
            output.assert_not_called()
            writer.write.assert_not_called()
            display("laptop", note, writer, board)
            self.assertEqual(board.marker, ("desk", "-1.5 3.25 20"))
            board.show()
            self.assertIn("X = -1.5, Y = 3.25, Z = 20", output.call_args.args[0])
            ack = writer.write.call_args.args[0]
            self.assertEqual(ack.reference, note.reference)
            display("desk", ack, writer, board)
            self.assertIn("목적지 설정 완료", output.call_args.args[0])
            writer.write.assert_called_once()

    def test_invalid_received_text_is_not_confirmed(self):
        board = DestinationBoard()
        writer = Mock()
        before = board.current
        with patch("builtins.print"):
            for text in ("1 2", "X = 1, Y = 2, Z = 3", "1 nan 3"):
                display("desk1", ScreenNote("desk2", "desk1", "id", text), writer, board)
        self.assertEqual(board.current, before)
        writer.write.assert_not_called()

    def test_invalid_notes(self):
        for line in ("a 1 2 3", "b nan 0 1", "b 1 inf 2", "b 2 3", "b x y z", "b 1 2 3 4"):
            with self.assertRaises(ValueError):
                make_note("a", line)
