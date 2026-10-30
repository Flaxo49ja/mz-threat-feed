"""Offline tests for the cross-reference step (no network, no API keys).

Run: python3 -m unittest discover -s tests -v
"""
import ipaddress
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import cross_reference as cr  # noqa: E402

NETWORKS = [
    (ipaddress.ip_network("197.218.49.0/24"), "AS37342", "Movitel SA", "MZ"),
    (ipaddress.ip_network("41.221.96.0/20"), "AS37662", "Telkom SA", "ZA"),
]


def ioc(addr, source="urlhaus"):
    return {"ioc": addr, "type": "domain_or_ip", "source": source, "tags": ""}


class FindMatchesTest(unittest.TestCase):
    def test_ip_inside_a_prefix_is_matched_with_its_holder(self):
        matches = cr.find_matches([ioc("197.218.49.7")], ["197.218.49.7"], NETWORKS)

        self.assertEqual(len(matches), 1)
        match = matches[0]
        self.assertEqual(match["ioc"], "197.218.49.7")
        self.assertEqual(match["resolved_ip"], "197.218.49.7")
        self.assertEqual(match["matched_asn"], "AS37342")
        self.assertEqual(match["matched_org"], "Movitel SA")
        self.assertEqual(match["matched_country"], "MZ")

    def test_ip_outside_every_prefix_is_not_a_match(self):
        matches = cr.find_matches([ioc("8.8.8.8")], ["8.8.8.8"], NETWORKS)

        self.assertEqual(matches, [])

    def test_unresolved_host_is_skipped_not_crashed(self):
        matches = cr.find_matches([ioc("dead-host.example")], [None], NETWORKS)

        self.assertEqual(matches, [])

    def test_first_matching_network_wins(self):
        nested = [
            (ipaddress.ip_network("197.218.0.0/16"), "AS-PARENT", "Parent ISP", "MZ"),
            (ipaddress.ip_network("197.218.49.0/24"), "AS37342", "Movitel SA", "MZ"),
        ]

        matches = cr.find_matches([ioc("197.218.49.7")], ["197.218.49.7"], nested)

        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["matched_asn"], "AS-PARENT")

    def test_match_keeps_the_original_ioc_fields(self):
        matches = cr.find_matches([ioc("41.221.96.1", source="otx")], ["41.221.96.1"], NETWORKS)

        self.assertEqual(matches[0]["source"], "otx")
        self.assertEqual(matches[0]["matched_country"], "ZA")


class LoadNetworksTest(unittest.TestCase):
    def test_missing_country_code_defaults_to_mz_and_bad_cidrs_are_skipped(self):
        payload = [
            {"asn": "AS1", "name": "No Code ISP", "prefixes": ["197.218.49.0/24", "not-a-cidr"]},
            {"code": "ZA", "asn": "AS2", "name": "SA ISP", "prefixes": ["41.221.96.0/20"]},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prefixes.json"
            path.write_text(json.dumps(payload))
            networks = cr.load_networks(path)

        self.assertEqual(len(networks), 2)
        self.assertEqual(networks[0][3], "MZ")
        self.assertEqual(networks[1][3], "ZA")
        self.assertEqual(str(networks[0][0]), "197.218.49.0/24")


if __name__ == "__main__":
    unittest.main()
