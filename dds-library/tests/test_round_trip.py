import unittest

from dds.round_trip import Receipt, RoundTrips


class RoundTripTest(unittest.TestCase):
    def test_independent_receivers_and_duplicate(self):
        times = iter([0, 4_500_000, 7_000_000])
        trips = RoundTrips("a", lambda: next(times))
        trips.start(1, 987654321)
        ack = Receipt("a", "b", 1, 987654321)
        self.assertIsNone(trips.elapsed_ms(Receipt("a", "b", 1, 123)))
        self.assertEqual(trips.elapsed_ms(ack), 4.5)
        self.assertIsNone(trips.elapsed_ms(ack))
        self.assertEqual(trips.elapsed_ms(Receipt("a", "c", 1, 987654321)), 7)
