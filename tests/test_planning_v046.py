"""v0.46 (§3.3.3): every principal claim states its planning (rule 110), a change of planning keeps where it started
(rule 111), a designed exploration names its plan (rule 112); the reading view gives the planning first (§2.3)."""

import os
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import validate as _cv  # noqa: E402
from claimset.render import render  # noqa: E402
from claimset.validate import validate  # noqa: E402
from shapes import planned, v047  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))


def rules(rep):
    return sorted({e["rule"] for e in rep.errors})


class TestRule110(unittest.TestCase):
    def doc(self):
        return copy.deepcopy(EXAMPLE)

    def principal(self, d):
        return next(c for c in d["claims"] if _cv.claim_role(d, c) == "principal")

    def test_a_principal_claim_states_its_planning(self):
        d = self.doc()
        self.assertEqual(rules(validate(d)), [])
        self.assertEqual(_cv.claim_planning(d, self.principal(d)), "exploratory")   # v0.48: always derived
        d = v047(d)
        del self.principal(d)["planning"]
        self.assertEqual(rules(validate(d)), ["110"])

    def test_a_claim_that_is_not_principal_need_not(self):
        d = v047(self.doc())
        c = self.principal(d)
        c["role"] = "secondary"
        del c["planning"]
        self.assertNotIn("110", rules(validate(d)))


class TestRule111(unittest.TestCase):
    def test_a_change_of_planning_keeps_where_it_started_and_why(self):
        d = copy.deepcopy(EXAMPLE)
        c = next(c for c in d["claims"] if _cv.claim_role(d, c) == "principal")
        c["planning_changed"] = {"from": "planned_estimate", "reason": "the plan was abandoned after a pilot run"}
        self.assertEqual(rules(validate(d)), [])
        for bad in ({"from": "exploratory", "reason": "x"},              # the same as its planning now
                    {"from": "tested", "reason": "x"},                   # not a planning
                    {"from": "confirmatory"},                            # no reason
                    {"from": "confirmatory", "reason": "x", "when": 1},  # not a field of it
                    "confirmatory"):
            c["planning_changed"] = bad
            self.assertEqual(rules(validate(d)), ["111"], bad)


class TestRule112(unittest.TestCase):
    def doc(self, exploration, **fields):
        """The principal claim drawn from a designed exploration, written on the claim; `planned` writes it in
        plans, as v0.48 gives it (§3.3.3)."""
        d = copy.deepcopy(EXAMPLE)
        c = next(c for c in d["claims"] if _cv.claim_role(d, c) == "principal")
        c["exploration"] = exploration
        c.update(fields)
        return d, c

    def test_a_designed_exploration_names_its_plan_and_when_it_was_recorded(self):
        anchored = {"planned_at": "2026-11-20T10:00:00Z", "planned_at_anchor": "git_remote"}
        d, _ = self.doc({"lab_plan": "PL3"}, **anchored)
        self.assertEqual(rules(validate(planned(d))), [])
        for bad, extra in (({"lab_plan": "PL3"}, {}),                                    # no planned_at, no anchor
                           ({}, anchored),                                              # names no plan
                           ({"lab_plan": "PL3", "registration": "B1"}, anchored),       # two plans
                           ({"registration": "B99"}, anchored),                          # not a reference
                           ({"lab_plan": "PL3", "runs": 2}, anchored)):                  # not a field of it
            d, _ = self.doc(bad, **extra)
            self.assertEqual(rules(validate(planned(d))), ["112"], bad)

    def test_only_an_exploratory_claim_names_an_exploration(self):
        d, c = self.doc({"lab_plan": "PL3"}, planned_at="2026-11-20T10:00:00Z", planned_at_anchor="git_remote")
        d = v047(d)                     # from v0.48 the planning follows from the claim's test or estimate
        c = next(x for x in d["claims"] if x["id"] == c["id"])
        c["planning"] = "planned_estimate"
        self.assertIn("112", rules(validate(planned(d))))


class TestReadingView(unittest.TestCase):
    def test_the_planning_comes_first_in_words(self):
        d = copy.deepcopy(EXAMPLE)
        c = next(c for c in d["claims"] if _cv.claim_role(d, c) == "principal")
        self.assertIn(f"{c['id']} [exploratory; descriptive; principal;", render(d))
        d = v047(d)
        c = next(x for x in d["claims"] if x["id"] == c["id"])
        c["planning"] = "confirmatory_with_deviations"
        self.assertRegex(render(d), rf"{c['id']}[^\n]*\[confirmatory with deviations; descriptive; principal;")
        self.assertNotIn("planning confirmatory", render(d))


if __name__ == "__main__":
    unittest.main()
