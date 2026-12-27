"""A claim's scope (claimset spec §3.3.2): two lists, `conditions` and `excludes`, of definition IDs or short texts
(rule 138); text that is the term or short label of a definition is warned, the ID being the way to name it
(warning 74)."""

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from claimset import validate as V  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))


def warned(d):
    return [w["where"] for w in V.validate(d).warnings if w["rule"] == "W74"]


def rules(d):
    return sorted({e["rule"] for e in V.validate(d).errors})


def c2(d):
    return next(c for c in d["claims"] if c["id"] == "C2")


class TestRule138(unittest.TestCase):
    def test_the_example_names_a_definition_and_gives_a_text(self):
        self.assertEqual(c2(EXAMPLE)["scope"], {"conditions": ["D4", "horizons of 1 to 12 months"]})
        self.assertEqual(rules(EXAMPLE), [])

    def test_excludes_alone_is_a_scope(self):
        d = copy.deepcopy(EXAMPLE)
        c2(d)["scope"] = {"excludes": ["series shorter than 36 observations"]}
        self.assertEqual(rules(d), [])

    def test_only_the_two_lists(self):
        for bad in ({}, [], "monthly series", {"population": "UK retailers"}, {"conditions": []},
                    {"conditions": "D4"}, {"conditions": ["D4", ""]}, {"conditions": ["D4", 3]},
                    {"conditions": ["D4", "D4"]}, {"conditions": ["D4"], "data_type": "monthly"},
                    {"excludes": [None]}):
            d = copy.deepcopy(EXAMPLE)
            c2(d)["scope"] = bad
            self.assertEqual(rules(d), ["138"], bad)

    def test_an_id_resolves(self):
        d = copy.deepcopy(EXAMPLE)
        c2(d)["scope"]["conditions"].append("D99")
        self.assertEqual(rules(d), ["138"])
        d = copy.deepcopy(EXAMPLE)
        c2(d)["scope"]["excludes"] = ["entrylib:2026.000013@v6#D5"]       # not among cited_definitions
        self.assertEqual(rules(d), ["138"])

    def test_a_cited_definition_is_named_by_its_versioned_id(self):
        d = copy.deepcopy(EXAMPLE)
        target = "entrylib:2026.000013@v6#D5"
        d["cited_definitions"] = [{"target": target, "term": "M4 monthly series",
                                   "definition": "The 48,000 monthly series of the M4 competition."}]
        c2(d)["scope"]["excludes"] = [target]
        self.assertEqual(rules(d), [])              # and naming it in a scope is naming it (rule 125)

    def test_about_has_no_conditions(self):
        d = copy.deepcopy(EXAMPLE)
        c2(d)["about"]["conditions"] = ["D4"]
        report = V.validate(d)
        self.assertEqual(sorted({e["rule"] for e in report.errors}), ["64"])
        self.assertIn("scope", report.errors[0]["message"])

    def test_a_definition_a_scope_names_need_not_be_marked_in_the_statement(self):
        d = copy.deepcopy(EXAMPLE)
        c2(d)["scope"]["conditions"].append("D5")                 # the evaluation design, not in the statement
        self.assertEqual(rules(d), [])


class TestWarning74(unittest.TestCase):
    def test_ids_and_text_of_its_own_are_not_warned(self):
        self.assertEqual(warned(EXAMPLE), [])

    def test_text_that_is_a_definitions_term_is_warned(self):
        d = copy.deepcopy(EXAMPLE)
        c2(d)["scope"]["conditions"].append("  uk Monthly  retail sales ")
        self.assertEqual(warned(d), ["claims:C2.scope.conditions[2]"])

    def test_text_that_is_a_short_label_is_warned(self):
        d = copy.deepcopy(EXAMPLE)
        d["definitions"][3]["short"] = "UK retail"
        c2(d)["scope"]["excludes"] = ["UK retail"]
        self.assertEqual(warned(d), ["claims:C2.scope.excludes[0]"])

    def test_text_that_is_a_cited_definitions_term_is_warned(self):
        d = copy.deepcopy(EXAMPLE)
        target = "entrylib:2026.000013@v6#D5"
        d["cited_definitions"] = [{"target": target, "term": "M4 monthly series",
                                   "definition": "The 48,000 monthly series of the M4 competition."}]
        c2(d)["statement"] += " The same holds on the [[2026.000013@v6#D5:M4 monthly series]]."
        c2(d)["scope"]["conditions"].append("M4 monthly series")
        self.assertEqual(warned(d), ["claims:C2.scope.conditions[2]"])


if __name__ == "__main__":
    unittest.main()
