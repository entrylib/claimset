"""An evidence object's name (claimset spec v0.50 as amended on 2026-12-10, §3.4, rule 130): what the evidence is, in
a few words, so a claim resting on several can be read; the reading view writes it after the ID."""

import copy
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset.render import render  # noqa: E402
from claimset.validate import validate  # noqa: E402

NATIVE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))


def two_evidence():
    """The example with a second evidence object, E2, a copy of E1 under its own ID and description."""
    d = copy.deepcopy(NATIVE)
    e2 = copy.deepcopy(d["evidence"][0])
    e2.update(id="E2", description="The same benchmark on the 400 shortest series.")
    for res in e2.get("results") or []:
        res.pop("artefact", None)
    e2.pop("artefacts", None)
    d["evidence"].append(e2)
    return d


def rules(report):
    return sorted({e["rule"] for e in report.errors})


class TestRule130(unittest.TestCase):
    def test_a_name_is_valid(self):
        d = two_evidence()
        base = rules(validate(d))
        d["evidence"][0]["name"] = "Benchmark on 1,200 retail series"
        d["evidence"][1]["name"] = "Benchmark on the shortest series"
        self.assertEqual(rules(validate(d)), base)
        self.assertNotIn("130", base)

    def test_no_name_is_valid(self):
        self.assertNotIn("130", rules(validate(copy.deepcopy(NATIVE))))

    def test_a_broken_name_is_refused(self):
        for bad in ("", "   ", 7, "Two\nlines", "x" * 101):
            d = copy.deepcopy(NATIVE)
            d["evidence"][0]["name"] = bad
            self.assertIn("130", rules(validate(d)), repr(bad)[:20])

    def test_two_evidence_objects_do_not_share_a_name(self):
        d = two_evidence()
        d["evidence"][0]["name"] = "Benchmark on retail series"
        d["evidence"][1]["name"] = " benchmark on  RETAIL series "
        errors = [e for e in validate(d).errors if e["rule"] == "130"]
        self.assertEqual(len(errors), 1)
        self.assertIn("E1 has the same name", errors[0]["message"])


class TestReadingView(unittest.TestCase):
    def test_the_name_follows_the_id(self):
        d = copy.deepcopy(NATIVE)
        d["evidence"][0]["name"] = "Benchmark on 1,200 retail series"
        self.assertIn('\nE1 "Benchmark on 1,200 retail series" [quant;', render(d))
        self.assertIn("\nE1 [quant;", render(copy.deepcopy(NATIVE)))


if __name__ == "__main__":
    unittest.main()
