"""Tests registered outside a lab record (spec v0.39 §3.3.3): rules 42, 44 and 46 as revised, rule 81, warning 34,
the anchor `registry`, the limitation category `deviation`, the migration of a v0.38 registration URI and the
reading view."""

import os
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset.migrate import migrate  # noqa: E402
from claimset.render import render  # noqa: E402
from claimset.validate import validate  # noqa: E402
from shapes import inlined, old_shape, planned, with_plans  # noqa: E402

BASE = json.loads((ROOT / "tests" / "files" / "submission-registered.json").read_text(encoding="utf-8"))
FROM_LAB = json.loads((ROOT / "examples" / "submission-from-lab.json").read_text(encoding="utf-8"))


def doc():
    """The registered example with each claim's plan on the claim (`inlined`), and its claim C2; `check` validates
    it as the current version writes it (`planned`)."""
    d = inlined(BASE)
    return d, next(c for c in d["claims"] if c["id"] == "C2")


def check(d):
    return validate(planned(d))


#: The warnings the example itself raises (no subfield, and the two about its text).
QUIET = ["W55", "W60", "W61"]


def rules(report):
    return sorted({e["rule"] for e in report.errors})


def warnings(report):
    return sorted({w["rule"] for w in report.warnings})


class TestRegisteredTest(unittest.TestCase):
    def test_a_registered_test_is_valid_without_a_lab_record(self):
        d, _ = doc()
        r = check(d)
        self.assertEqual(r.errors, [])
        self.assertEqual(warnings(r), QUIET)
        self.assertNotIn("exploration", d["study"])

    def test_a_trial_registry_number_as_a_curie(self):
        d, _ = doc()
        d["references"][0] = {"id": "B1", "target": "clinicaltrials:NCT01234567", "id_type": "curie"}
        self.assertEqual(check(d).errors, [])

    def test_a_hypothesis_stated_in_the_paper_is_exploratory(self):
        d, c = doc()
        from claimset.validate import claim_planning
        for k in ("planned_at", "planned_at_anchor", "test"):
            del c[k]
        del d["references"]
        d["limitations"] = [x for x in d["limitations"] if x["id"] != "L2"]
        self.assertEqual(check(d).errors, [])
        self.assertEqual(claim_planning(planned(d), next(x for x in planned(d)["claims"] if x["id"] == "C2")),
                         "exploratory")


class TestRule42(unittest.TestCase):
    def test_outcome_and_planning_are_required(self):
        d, c = doc()
        del c["hypothesis"]["outcome"]
        self.assertIn("42", rules(check(d)))

    def test_a_lab_event_is_an_event_id_when_given(self):
        d, c = doc()
        c["hypothesis"]["lab_event"] = ""
        self.assertIn("42", rules(check(d)))


class TestRules44And46(unittest.TestCase):
    def test_exploration_is_needed_only_for_claims_from_a_lab_record(self):
        d, c = doc()
        c["hypothesis"]["lab_event"] = "H1"
        c["test"]["lab_plan"] = "PL1"
        self.assertIn("44", rules(check(d)))

    def test_registered_tests_are_not_counted_against_the_exploration(self):
        d = inlined(FROM_LAB)                   # each claim's test on the claim; `planned` writes it in plans
        self.assertEqual(validate(planned(d)).errors, [])
        extra = copy.deepcopy(next(c for c in d["claims"] if c.get("test")))
        extra["id"] = "C99"
        del extra["hypothesis"]["lab_event"]
        extra["test"].pop("lab_plan", None)
        extra["test"]["registration"] = "B99"
        extra["planned_at_anchor"] = "registry"
        extra.pop("depends_on", None)
        d["claims"].append(extra)
        d.setdefault("references", []).append({"id": "B99", "target": "10.17605/OSF.IO/ABCDE", "id_type": "doi"})
        self.assertEqual(validate(planned(d)).errors, [])


class TestRule43(unittest.TestCase):
    def test_a_registered_test_may_leave_out_its_date(self):
        d, c = doc()
        del c["planned_at"]
        r = check(d)
        self.assertEqual(r.errors, [])
        self.assertEqual(warnings(r), sorted(QUIET + ["W36"]))

    def test_other_confirmatory_tests_need_the_date(self):
        d, c = doc()
        del c["planned_at"]
        c["planned_at_anchor"] = "none"
        self.assertEqual(rules(check(d)), ["43"])
        d, c = doc()
        del c["planned_at"]
        del c["test"]["registration"]
        c["test"]["lab_plan"] = "PL1"
        c["planned_at_anchor"] = "rfc3161"
        del d["references"]
        self.assertEqual(rules(check(d)), ["43"])


class TestRule81(unittest.TestCase):
    def test_a_confirmatory_test_names_its_plan(self):
        d, c = doc()
        del c["test"]["registration"]
        c["planned_at_anchor"] = "none"
        del d["references"]
        r = check(d)
        self.assertEqual(rules(r), ["117"])            # a test names the plan it was fixed in
        self.assertIn("lab_plan", r.errors[0]["message"])

    def test_the_registration_is_a_reference(self):
        d, c = doc()
        c["test"]["registration"] = "https://doi.org/10.17605/OSF.IO/ABCDE"
        r = check(d)
        self.assertIn("81", rules(r))
        self.assertIn("51", rules(r))          # B1 is then listed but never cited

    def test_a_registry_anchor_needs_a_registration(self):
        d, c = doc()
        del c["test"]["registration"]
        c["test"]["lab_plan"] = "PL1"
        del d["references"]
        r = check(d)
        self.assertEqual(rules(r), ["81"])
        self.assertIn("registry", r.errors[0]["message"])

    def test_a_confirmatory_claim_tests_a_hypothesis(self):
        d, c = doc()
        del c["hypothesis"]
        self.assertEqual(rules(check(d)), ["81"])

    def test_the_registration_counts_as_citing_the_reference(self):
        d, _ = doc()
        self.assertNotIn("51", rules(check(d)))


class TestDeviations(unittest.TestCase):
    def test_warning_34_without_a_deviation_limitation(self):
        # the planning follows the limitations (§2.2): without a deviation the test is confirmatory, and nothing
        # is left for warning 34 to find
        from claimset.validate import claim_planning
        d, c = doc()
        d["limitations"] = [x for x in d["limitations"] if x["id"] != "L2"]
        r = check(d)
        self.assertEqual(r.errors, [])
        self.assertEqual(warnings(r), QUIET)
        self.assertEqual(claim_planning(planned(d), next(x for x in planned(d)["claims"] if x["id"] == "C2")),
                         "confirmatory")

    def test_a_deviation_with_another_category_raises_warning_34(self):
        d, _ = doc()
        next(x for x in d["limitations"] if x["id"] == "L2")["category"] = "other"
        self.assertEqual(warnings(check(d)), QUIET)          # then no deviation: the test is confirmatory


class TestEarlierVersions(unittest.TestCase):
    def v038(self):
        d, c = doc()
        old_shape(d, "0.38")
        c["test"]["registration"] = "https://doi.org/10.17605/OSF.IO/ABCDE"
        c["planned_at_anchor"] = "none"
        del d["references"]
        next(x for x in d["limitations"] if x["id"] == "L2")["category"] = "other"
        return d

    def test_migrate_turns_the_uri_into_a_reference(self):
        d = self.v038()
        out, done, todo = migrate(d)
        c = next(x for x in with_plans(out)["claims"] if x["id"] == "C2")
        self.assertEqual(c["test"]["registration"], "B1")
        self.assertEqual(out["references"], [{"id": "B1", "target": "10.17605/OSF.IO/ABCDE", "id_type": "doi"}])
        self.assertIn("C2.test.registration: https://doi.org/10.17605/OSF.IO/ABCDE -> reference B1", done)
        # the highlights are chosen by the guarantor; L2, of category other, does not make C2's planning one with
        # deviations, as v0.48 derives it (`claimset migrate` lists the conflict)
        self.assertEqual([t for t in todo if not t.startswith(("study.highlights", "claims:C2: planning is "))], [])
        self.assertTrue(any(t.startswith('claims:C2: planning is "confirmatory_with_deviations", but v0.48 derives '
                                         '"confirmatory"') for t in todo), todo)

    def test_migrate_lists_the_archive_of_a_url_registration(self):
        d = self.v038()
        next(c for c in d["claims"] if c["id"] == "C2")["test"]["registration"] = "https://aspredicted.org/x.pdf"
        out, _, todo = migrate(d)
        self.assertEqual(out["references"][0]["id_type"], "url")
        self.assertTrue(any("archive_uri" in t for t in todo))


class TestReadingView(unittest.TestCase):
    def test_the_plan_is_shown(self):
        d, _ = doc()
        self.assertIn("plan G1: registered B1; planned 2026-01-15T00:00:00Z; anchor registry", render(planned(d)))


if __name__ == "__main__":
    unittest.main()
