import unittest
from ipaddress import IPv4Address
from xml.etree import ElementTree

from probe import Stats, configuration, outgoing_data, verdict


class MulticastTests(unittest.TestCase):
    def test_separate_multicast_groups(self):
        for capture in (None, "motion.pcap"):
            xml = ElementTree.fromstring(configuration("127.0.0.1", capture))
            self.assertEqual(xml.findtext(".//Discovery/SPDPMulticastAddress"), "239.255.0.1")
            self.assertEqual(xml.findtext(".//Discovery/DefaultMulticastAddress"), "239.255.74.1")

    def test_policy(self):
        config = ElementTree.fromstring(configuration("127.0.0.1", "a&b.pcap"))
        self.assertEqual(config.findtext(".//AllowMulticast"), "true")
        self.assertEqual(config.find(".//NetworkInterface").get("prefer_multicast"), "true")

    def test_independent_verdicts(self):
        group = IPv4Address("239.255.0.1")
        unicast = IPv4Address("127.0.0.1")
        counts = {("SPDP", group): 1, ("SPDP", unicast): 1}
        self.assertEqual(verdict(counts, "DATA"), "INCONCLUSIVE")
        counts["DATA", group] = 5
        self.assertEqual(verdict(counts, "SPDP"), "MIXED")
        self.assertEqual(verdict(counts, "DATA"), "MULTICAST_ONLY")
        counts["DATA", unicast] = 1
        self.assertEqual(verdict(counts, "DATA"), "MIXED")

    def test_outgoing_only(self):
        packet = bytearray(68)
        packet[0], packet[8], packet[9] = 69, 255, 17
        packet[16:20] = IPv4Address("239.255.0.1").packed
        packet[28:32] = b"RTPS"
        packet[48:52] = bytes([21, 1, 16, 0])
        packet[63] = 2
        self.assertEqual(list(outgoing_data(packet)), [("DATA", IPv4Address("239.255.0.1"))])
        packet[8] = 128
        self.assertFalse(list(outgoing_data(packet)))

    def test_late_join_and_reordering(self):
        stats = Stats()
        for n in (5, 7, 7):
            stats.observe(n, 0)
        self.assertEqual(stats.gaps, 1)
        stats.observe(6, 1)
        self.assertEqual(stats.gaps, 0)
