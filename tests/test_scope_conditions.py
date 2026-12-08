"""Warning 74 (claimset spec §3.3.2, from v0.48): a claim's scope does not restate the term or short label of a
definition that its `about.conditions` names."""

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


def c2(d):
    return next(c for c in d["claims"] if c["id"] == "C2")


class TestScopeRestatingConditions(unittest.TestCase):
    def test_a_scope_that_narrows_the_conditions_is_not_warned(self):
        self.assertEqual(warned(EXAMPLE), [])

    def test_a_scope_field_naming_the_conditions_term_is_warned(self):
        d = copy.deepcopy(EXAMPLE)
        c2(d)["scope"]["population"] = "  uk Monthly  retail sales "
        self.assertEqual(warned(d), ["claims:C2.scope.population"])

    def test_an_item_of_scope_conditions_naming_the_short_label_is_warned(self):
        d = copy.deepcopy(EXAMPLE)
        d["definitions"][3]["short"] = "UK retail"
        c2(d)["scope"]["conditions"].append("UK retail")
        self.assertEqual(warned(d), ["claims:C2.scope.conditions[1]"])

    def test_a_definition_the_conditions_do_not_name_is_not_compared(self):
        d = copy.deepcopy(EXAMPLE)
        c2(d)["scope"]["setting"] = "rolling-origin evaluation"
        self.assertEqual(warned(d), [])

    def test_a_cited_definition_in_the_conditions_is_compared(self):
        d = copy.deepcopy(EXAMPLE)
        target = "entrylib:2026.000013@v6#D5"
        d["cited_definitions"] = [{"target": target, "term": "M4 monthly series",
                                   "definition": "The 48,000 monthly series of the M4 competition."}]
        c2(d)["about"]["conditions"].append(target)
        c2(d)["statement"] += " The same holds on the [[2026.000013@v6#D5:M4 monthly series]]."
        c2(d)["scope"]["population"] = "M4 monthly series"
        self.assertEqual(warned(d), ["claims:C2.scope.population"])


if __name__ == "__main__":
    unittest.main()
