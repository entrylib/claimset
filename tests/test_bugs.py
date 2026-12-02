"""Bugs fixed in the validator of every version (current and frozen): a value of the wrong type is reported, never a
crash (rule 86 as the last resort), a percentage in a statement matches a value recorded in percent, names with
digits are not numbers (warning 17), and warning 13 reads the assessment rationale (errata of 2026-11-12); a
recommendation alone is not a sign of more than one claim (warning 22, erratum of 2026-11-13)."""

import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from claimset import validate as current  # noqa: E402
from claimset.validate import validate  # noqa: E402

COMPAT = ROOT / "tests" / "compat"
VERSIONS = sorted(p.name for p in COMPAT.iterdir() if p.is_dir())


def load(version, name="submission-native.json"):
    return json.loads((COMPAT / version / name).read_text(encoding="utf-8"))


def rules(report):
    return sorted({e["rule"] for e in report.errors})


class TestWrongTypes(unittest.TestCase):
    def test_a_list_of_mitigation_evidence_is_rule_11(self):
        for v in VERSIONS:
            d = load(v)
            lim = d["limitations"][0]
            lim["mitigation"], lim["mitigation_evidence"] = "partial", ["E1"]
            r = validate(d)
            self.assertEqual(rules(r), ["11"], v)
            self.assertIn("one ID", r.errors[0]["message"])

    def test_lists_and_objects_where_ids_belong_are_reported(self):
        for v in VERSIONS:
            for path, value in ((("definitions", 0, "id"), ["D1"]), (("evidence", 0, "id"), {"id": "E1"}),
                                (("claims", 0, "support", 0, "kind"), ["argument"]),
                                (("definitions", 0, "kind"), ["method"])):
                d = load(v)
                x = d
                for k in path[:-1]:
                    x = x[k]
                x[path[-1]] = value
                r = validate(d)
                self.assertTrue(r.errors, (v, path))
                self.assertNotIn("86", rules(r), (v, path))       # a rule of the field names it

    def test_assessments_that_are_not_a_list_do_not_stop_warning_13(self):
        """An exploratory principal claim whose assessments are not a list never makes the validator fail (rule 86);
        found by tools/fuzz_types.py once the examples' principal claim was exploratory."""
        for v in VERSIONS:
            d = load(v)
            c = next(c for c in d["claims"] if c.get("role") == "principal")
            c["planning"], c["assessments"] = "exploratory", 7
            self.assertNotIn("86", rules(validate(d)), v)

    def test_rule_86_when_nothing_else_does(self):
        with mock.patch.object(current, "_validate", side_effect=TypeError("unhashable type: 'list'")):
            r = validate({})
        self.assertEqual(rules(r), ["86"])
        self.assertIn("unhashable type", r.errors[0]["message"])


class TestPercentages(unittest.TestCase):
    def test_a_percentage_matches_a_value_in_percent_or_as_a_fraction(self):
        for v in VERSIONS:
            for value in (76.7, 0.767):
                d = load(v)
                c = next(c for c in d["claims"] if c["role"] == "principal")
                e = d["evidence"][0]
                e["results"] = [{"id": "R1", "variable": "D1", "value": value, "unit": "%" if value > 1 else "1"}]
                c["support"] = [{"kind": "empirical_quant", "evidence": e["id"], "results": [f"{e['id']}.R1"]}]
                c["statement"] = "[[D2:Method M]] improves [[D1:forecast skill]] by 76.7% over the [[D3:seasonal " \
                                 "naive method]] on the [[D4:UK monthly retail sales]]."
                w = {x["rule"] for x in validate(d).warnings}
                self.assertNotIn("W12", w, (v, value))
                self.assertNotIn("W17", w, (v, value))

    def test_scientific_notation_is_read(self):
        for text in ("(6.5 ± 0.7) × 10^9", "6.5 × 10⁹ ± 0.7 × 10⁹", "6.5 x 10^9 and 0.7 x 10^9",
                     "6.5 \\times 10^{9} \\pm 0.7 \\times 10^{9}"):
            self.assertTrue(current.number_matches(6.5e9, text), text)
            self.assertTrue(current.number_matches(0.7e9, text), text)
        self.assertTrue(current.number_matches(1.2e-3, "1.2 × 10^−3"))
        self.assertFalse(current.number_matches(3e10, "3 x 10 matrices"))

    def test_a_different_number_still_warns(self):
        self.assertFalse(current.number_matches(7.67, "by 76.7%"))
        self.assertFalse(current.number_matches(0.77, "by 76.7%"))


def principal(d):
    return next(c for c in d["claims"] if c.get("role") == "principal")


def warned(d, rule):
    return [w for w in validate(d).warnings if w["rule"] == rule]


class TestNamesWithDigits(unittest.TestCase):
    def test_names_with_digits_are_not_numbers(self):
        for v in VERSIONS:
            for name in ("claimset-haiku-2", "GPT-4o", "M4", "COVID-19", "run_12"):
                d = load(v)
                principal(d)["statement"] = f"[[D2:Method M]] was scored by {name} on the [[D4:UK monthly retail sales]]."
                self.assertEqual(warned(d, "W17"), [], (v, name))

    def test_a_number_still_warns(self):
        for v in VERSIONS:
            for number in ("0.731", "1e-5"):
                d = load(v)
                principal(d)["statement"] = f"[[D2:Method M]] reached {number} on the [[D4:UK monthly retail sales]]."
                self.assertEqual(len(warned(d, "W17")), 1, (v, number))


class TestNumbersInDisplayedFormulas(unittest.TestCase):
    """Erratum of 2026-11-24: a number inside a formula displayed with $$…$$ is not a number of the statement."""

    def test_a_displayed_formula_is_skipped_as_an_inline_one(self):
        for v in VERSIONS:
            for formula in ("$x^{-0.731}$", "$$x^{-0.731}$$", "$$\\begin{aligned} y &= 0.731 x \\\\ z &= 2.5 \\end{aligned}$$"):
                d = load(v)
                principal(d)["statement"] = f"[[D2:Method M]] gives {formula} on the [[D4:UK monthly retail sales]]."
                self.assertEqual(warned(d, "W17"), [], (v, formula))

    def test_a_number_beside_a_displayed_formula_still_warns(self):
        for v in VERSIONS:
            d = load(v)
            principal(d)["statement"] = "[[D2:Method M]] gives $$x^2$$ and reached 0.731 on the [[D4:UK monthly retail sales]]."
            self.assertEqual(len(warned(d, "W17")), 1, v)


class TestExploratoryRationale(unittest.TestCase):
    def test_w13_reads_the_rationale(self):
        for v in VERSIONS:
            d = load(v)
            c = principal(d)
            c["planning"] = "exploratory"
            c["assessments"] = [{"by": "author", "strength": "moderate", "rationale": "One benchmark collection."}]
            self.assertEqual(len(warned(d, "W13")), 1, v)
            c["assessments"][0]["rationale"] = "Exploratory: found while comparing the methods, not planned."
            self.assertEqual(warned(d, "W13"), [], v)


class TestRecommendationSign(unittest.TestCase):
    def statement_warnings(self, v, text):
        d = load(v)
        c = principal(d)
        c["statement"] = text
        return [w for w in warned(d, "W22") if w["where"].endswith(f"{c['id']}.statement")]

    def test_a_recommendation_alone_is_one_claim(self):
        for v in VERSIONS:
            for text in ("[[D2:Method M]] should be evaluated with the pinball loss.",
                         "For monthly series: [[D2:Method M]] is recommended."):
                self.assertEqual(self.statement_warnings(v, text), [], (v, text))

    def test_a_recommendation_with_its_reason_is_a_sign(self):
        for v in VERSIONS:
            for text, cue in (("[[D2:Method M]] should not be used: it rewards forecasts that are too high.",
                               "recommendation 'should'"),
                              ("[[D2:Method M]] should be used because it is consistent for the mean.",
                               "recommendation 'should'"),
                              ("[[D2:Method M]] is faster to fit, so practitioners should use it.",
                               "recommendation 'should'")):
                ws = self.statement_warnings(v, text)
                self.assertEqual(len(ws), 1, (v, text))
                self.assertIn(cue, ws[0]["message"], (v, text))


if __name__ == "__main__":
    unittest.main()
