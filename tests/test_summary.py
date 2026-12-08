"""A paper's summary (claimset spec v0.41 §3.1, as amended on 2026-11-11): rule 94, warning 45 and the reading view."""

import os
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset.render import render  # noqa: E402
from claimset.validate import validate  # noqa: E402
from shapes import v047  # noqa: E402

NATIVE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))
TEXT = "Method M forecasts UK retail sales better than the seasonal naive benchmark, with error $e_t$ lower by a tenth."


def doc(**study):
    d = copy.deepcopy(NATIVE)
    d["study"].update(study)
    return d


def found(report, rule):
    return [x for x in report.errors + report.warnings if x["rule"] == rule]


class TestSummary(unittest.TestCase):
    def test_rule_94(self):
        self.assertEqual(found(validate(doc(summary=TEXT)), "94"), [])
        self.assertEqual(found(validate(NATIVE), "94"), [])                        # optional
        for bad in ("", "   ", 3, ["a"]):
            self.assertEqual(len(found(validate(doc(summary=bad)), "94")), 1, bad)

    def test_warning_45(self):
        self.assertEqual(found(validate(doc(summary=TEXT)), "W45"), [])
        self.assertEqual(found(validate(doc(summary=" ".join(["word"] * 250))), "W45"), [])   # 150 until 2026-11-17
        self.assertEqual(len(found(validate(doc(summary=" ".join(["word"] * 251))), "W45")), 1)

    def test_reading_view(self):
        lines = render(doc(summary="A  finding,\nin plain words.")).splitlines()
        self.assertEqual(lines[1], "summary A finding, in plain words.")
        self.assertFalse(any(x.startswith("summary ") for x in render(NATIVE).splitlines()))


if __name__ == "__main__":
    unittest.main()


class TestExplorationInWords(unittest.TestCase):
    def test_the_reading_view_counts_in_words(self):
        d = copy.deepcopy(NATIVE)
        d["study"]["exploration"] = {"lab_record": "A10", "questions": 2,
                                     "hypotheses": {"supported": 2, "not_supported": 1, "revised": 0},
                                     "runs": {"confirmatory": 2, "exploratory": 7, "failed": 0}}
        line = next(x for x in render(d).splitlines() if x.startswith("exploration "))
        # v0.48: the totals are sums, and the tests are counted from the claims (none of NATIVE's names a plan)
        self.assertEqual(line, "exploration 2 questions; hypotheses 3: 2 supported, 1 not supported; tests 0; "
                               "runs 9: 2 confirmatory, 7 exploratory; lab record A10")
        d = v047(d)
        d["study"]["exploration"] = {"lab_record": "A10", "questions": 2,
                                     "hypotheses": {"total": 3, "supported": 2, "not_supported": 1, "revised": 0},
                                     "tests": {"total": 1, "supported": 1},
                                     "runs": {"total": 9, "confirmatory": 2, "exploratory": 7, "failed": 0}}
        line = next(x for x in render(d).splitlines() if x.startswith("exploration "))
        self.assertEqual(line, "exploration 2 questions; hypotheses 3: 2 supported, 1 not supported; tests 1: 1 "
                               "supported; runs 9: 2 confirmatory, 7 exploratory; lab record A10")
        self.assertNotIn("{", line)
