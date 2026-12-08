"""Plans (claimset v0.48 §3.3.3, *Plans*; rules 126 to 128): a plan written once, in `plans`, named by each claim it
decided and by each entry of `not_claimed` it gave; the accessors that read a claim's plan in files of every
version; the migration of a file of v0.47; and what the renumbering, the claim bundle and the reading view make of
them."""

import os
import copy
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import validate as V  # noqa: E402
from claimset.claim import claim_bundle  # noqa: E402
from claimset.migrate import migrate, plans_once  # noqa: E402
from claimset.pages import FORMAT  # noqa: E402
from claimset.render import render  # noqa: E402
from claimset.renumber import renumber  # noqa: E402
from shapes import inlined, planned  # noqa: E402

LAB = json.loads((ROOT / "examples" / "submission-from-lab.json").read_text(encoding="utf-8"))
LAB_047 = json.loads((ROOT / "tests" / "compat" / "0.47" / "submission-from-lab.json").read_text(encoding="utf-8"))
REGISTERED = json.loads((ROOT / "tests" / "compat" / "0.48" / "submission-registered.json").read_text("utf-8"))


def lab():
    return copy.deepcopy(LAB)


def claim(d, cid):
    return next(c for c in d["claims"] if c["id"] == cid)


def plan(d, pid):
    return next(p for p in d["plans"] if p["id"] == pid)


def where(d, rule):
    return [e["where"] for e in V.validate(d).errors if e["rule"] == rule]


def rules(d):
    return sorted({e["rule"] for e in V.validate(d).errors})


def two_hypotheses():
    """The example with C2's and C4's plans made one, G1, that decides each hypothesis by its own rules (lab record
    §5.7.2, `decision.rules`): C2's G1's, C4's G2's, on G2's quantities renamed wlower and wupper."""
    d = lab()
    g1, g2 = plan(d, "G1"), plan(d, "G2")
    d["plans"].remove(g2)
    t, t2 = g1["test"], g2["test"]
    claim(d, "C2")["rules"] = {"supported": t.pop("supported"), "not_supported": t.pop("not_supported")}
    t["quantities"].update(wlower=t2["quantities"]["lower"], wupper=t2["quantities"]["upper"])

    def renamed(rule):
        return re.sub(r"\b(lower|upper)\b", r"w\1", rule)
    claim(d, "C4")["plan"] = "G1"
    claim(d, "C4")["rules"] = {"framework": "equivalence",
                               "parameters": {k: v for k, v in t2["parameters"].items() if k != "alpha"},
                               "supported": renamed(t2["supported"]), "not_supported": renamed(t2["not_supported"])}
    return d


class TestTheExample(unittest.TestCase):
    def test_its_plans_are_valid(self):
        self.assertEqual(V.validate(lab()).errors, [])
        self.assertEqual([p["id"] for p in LAB["plans"]], ["G1", "G2"])
        self.assertEqual([(c["id"], c.get("plan")) for c in LAB["claims"]],
                         [("C1", None), ("C3", None), ("C2", "G1"), ("C4", "G2")])

    def test_a_registered_test(self):
        self.assertEqual(V.validate(REGISTERED).errors, [])
        c = next(c for c in REGISTERED["claims"] if c.get("plan"))
        self.assertEqual(V.claim_test(REGISTERED, c)["registration"], "B1")
        self.assertEqual(V.claim_planning(REGISTERED, c), "confirmatory_with_deviations")


class TestRule126(unittest.TestCase):
    """The plans themselves."""

    def test_a_list_of_objects(self):
        d = lab()
        d["plans"] = {"G1": {}}
        self.assertIn("plans", where(d, "126"))
        d = lab()
        d["plans"].append("G3")
        self.assertIn("plans[2]", where(d, "126"))

    def test_its_id(self):
        d = lab()
        plan(d, "G2")["id"] = "P2"
        claim(d, "C4")["plan"] = "P2"
        self.assertIn("plans:P2.id", where(d, "126"))
        d = lab()
        plan(d, "G2")["id"] = "G1"
        claim(d, "C4")["plan"] = "G1"
        self.assertIn("plans:G1.id", where(d, "126"))

    def test_its_fields(self):
        d = lab()
        plan(d, "G1")["hypothesis"] = {"outcome": "supported"}
        self.assertEqual(where(d, "126"), ["plans:G1.hypothesis"])
        d = lab()
        plan(d, "G1")["planned_at"] = "2 October 2026"
        self.assertEqual(where(d, "126"), ["plans:G1.planned_at"])
        d = lab()
        plan(d, "G1")["planned_at_anchor"] = "notary"
        self.assertEqual(where(d, "126"), ["plans:G1.planned_at_anchor"])
        d = lab()
        plan(d, "G1")["test"]["outcome"] = "supported"
        self.assertEqual(where(d, "126"), ["plans:G1.test.outcome"])

    def test_exactly_one_body(self):
        d = lab()
        plan(d, "G1")["estimate"] = {"estimands": {"d": {"variable": "x"}}, "lab_plan": "PL9"}
        self.assertEqual(where(d, "126"), ["plans:G1"])
        d = lab()
        del plan(d, "G1")["test"]
        self.assertEqual(where(d, "126"), ["plans:G1"])
        d = lab()
        plan(d, "G1")["test"] = "lower > 0"
        self.assertEqual(where(d, "126"), ["plans:G1.test"])

    def test_one_lab_record_plan_is_one_plan(self):
        d = lab()
        plan(d, "G2")["test"]["lab_plan"] = "PL3"
        self.assertEqual(where(d, "126"), ["plans:G2.test.lab_plan"])

    def test_a_verdict_is_rule_118s(self):
        d = lab()
        plan(d, "G1")["test"]["verdict"] = "computed"
        self.assertEqual((where(d, "126"), where(d, "118")), ([], ["plans:G1.test.verdict"]))

    def test_what_a_body_gives_is_checked_of_its_claims(self):
        d = lab()
        plan(d, "G1")["test"].pop("lab_plan")
        self.assertEqual((where(d, "126"), where(d, "117")), ([], ["claims:C2.test"]))
        d = lab()
        plan(d, "G1")["test"]["registration"] = "B9"
        self.assertEqual(where(d, "81"), ["claims:C2.test.registration"])


class TestRule127(unittest.TestCase):
    """Claims, entries of not_claimed and their plans."""

    def test_a_claim_names_a_plan_of_plans(self):
        d = lab()
        claim(d, "C4")["plan"] = "G7"
        self.assertIn("claims:C4.plan", where(d, "127"))

    def test_every_plan_is_named(self):
        d = lab()
        del claim(d, "C4")["plan"]
        self.assertEqual(where(d, "127"), ["plans:G2"])

    def test_a_plan_decides_several_claims(self):
        d = lab()
        claim(d, "C2")["plan"] = "G2"
        d["plans"].remove(plan(d, "G1"))
        self.assertEqual(where(d, "127"), [])
        self.assertEqual(V.claim_test(d, claim(d, "C2")), V.claim_test(d, claim(d, "C4")))

    def test_not_claimed_names_its_plan(self):
        d = lab()
        d["plans"].append({"id": "G3", "test": {"lab_plan": "PL2"}})
        exp = d["study"]["exploration"]
        exp["not_claimed"] = [{"lab_event": "H2", "plan": "G3", "outcome": "not_supported", "because": "defective",
                               "into": "C2", "runs": ["RN2"], "why": "The script read the wrong column."}]
        self.assertEqual(where(d, "127"), [])
        self.assertEqual(V.with_derived_values(d)["study"]["exploration"]["not_claimed"][0]["lab_plan"], "PL2")
        exp["not_claimed"][0]["plan"] = "G9"
        self.assertIn("study.exploration.not_claimed[0].plan", where(d, "127"))
        del exp["not_claimed"][0]["plan"]
        self.assertIn("study.exploration.not_claimed[0].plan", where(d, "127"))
        exp["not_claimed"][0]["plan"] = "G3"
        plan(d, "G3")["exploration"] = plan(d, "G3").pop("test")
        self.assertIn("study.exploration.not_claimed[0].plan", where(d, "127"))

    def test_rules_per_hypothesis(self):
        d = two_hypotheses()
        self.assertEqual(V.validate(d).errors, [])
        t2, t4 = V.claim_test(d, claim(d, "C2")), V.claim_test(d, claim(d, "C4"))
        self.assertEqual((t2["supported"], set(t2["quantities"])), ("lower > 0", {"lower", "upper"}))
        self.assertEqual((t4["framework"], t4["parameters"]["upper_bound"], t4["parameters"]["alpha"]),
                         ("equivalence", 0.02, 0.05))
        self.assertEqual(set(t4["quantities"]), {"wlower", "wupper"})        # only those its own rules use

    def test_every_claim_of_the_plan_gives_its_rules(self):
        d = two_hypotheses()
        del claim(d, "C4")["rules"]
        self.assertIn("claims:C4.rules", where(d, "127"))

    def test_the_plan_gives_no_rule_of_its_own_then(self):
        d = two_hypotheses()
        plan(d, "G1")["test"]["supported"] = "lower > 0"
        self.assertEqual(where(d, "127"), ["plans:G1.test.supported"])

    def test_rules_are_well_formed(self):
        d = two_hypotheses()
        del claim(d, "C4")["rules"]["not_supported"]
        self.assertEqual(where(d, "127"), ["claims:C4.rules.not_supported"])
        d = two_hypotheses()
        claim(d, "C4")["rules"]["quantities"] = {}
        self.assertEqual(where(d, "127"), ["claims:C4.rules.quantities"])
        d = two_hypotheses()
        claim(d, "C4")["rules"] = "upper < bound"
        self.assertIn("claims:C4.rules", where(d, "127"))

    def test_rules_repeat_no_value_of_the_plan(self):
        d = two_hypotheses()
        claim(d, "C4")["rules"]["framework"] = "frequentist"
        self.assertEqual(where(d, "127"), ["claims:C4.rules.framework"])
        d = two_hypotheses()
        claim(d, "C4")["rules"]["parameters"]["alpha"] = 0.05
        self.assertEqual(where(d, "127"), ["claims:C4.rules.parameters.alpha"])

    def test_only_a_test_has_rules(self):
        d = planned(json.loads(json.dumps(inlined(lab()))))
        est = {"estimands": {"d": {"variable": "mean relative MASE reduction, method M vs seasonal naive",
                                   "conditions": {"frequency": "weekly"}}}, "runs": 1, "lab_plan": "PL4"}
        g2 = plan(d, "G2")
        g2["estimate"] = est
        del g2["test"]
        c4 = claim(d, "C4")
        del c4["hypothesis"]
        c4["rules"] = {"supported": "d > 0", "not_supported": "d <= 0"}
        self.assertEqual(where(d, "127"), ["claims:C4.rules"])


class TestRule128(unittest.TestCase):
    """Nothing of a plan on a claim of v0.48."""

    def test_a_claim_gives_no_test_of_its_own(self):
        for f in ("test", "planned_at", "planned_at_anchor"):
            d = lab()
            c = claim(d, "C2")
            c[f] = plan(d, "G1")[f]
            self.assertEqual(where(d, "128"), [f"claims:C2.{f}"], f)
        d = lab()
        claim(d, "C1")["exploration"] = {"lab_plan": "PL1"}
        self.assertIn("claims:C1.exploration", where(d, "128"))
        d = lab()
        claim(d, "C1")["estimate"] = {"estimands": {"d": {"variable": "x"}}, "lab_plan": "PL1"}
        self.assertIn("claims:C1.estimate", where(d, "128"))

    def test_not_claimed_gives_no_lab_plan(self):
        d = lab()
        d["plans"].append({"id": "G3", "test": {"lab_plan": "PL2"}})
        d["study"]["exploration"]["not_claimed"] = [
            {"lab_event": "H2", "plan": "G3", "lab_plan": "PL2", "outcome": "not_supported", "because": "defective",
             "into": "C2", "why": "The script read the wrong column."}]
        self.assertEqual(where(d, "128"), ["study.exploration.not_claimed[0].lab_plan"])

    def test_a_file_of_v0_47_keeps_its_tests_on_its_claims(self):
        self.assertEqual(V.validate(LAB_047).errors, [])
        self.assertNotIn("plans", LAB_047)


class TestAccessors(unittest.TestCase):
    def test_v0_48(self):
        d = lab()
        c2 = claim(d, "C2")
        self.assertIs(V.claim_plan(d, c2), plan(d, "G1"))
        self.assertEqual(V.claim_test(d, c2), plan(d, "G1")["test"])
        self.assertIsNone(V.claim_estimate(d, c2))
        self.assertIsNone(V.claim_exploration(d, c2))
        self.assertIsNone(V.claim_plan(d, claim(d, "C1")))
        self.assertIsNone(V.claim_test(d, claim(d, "C1")))
        self.assertEqual(V.plan_lab_plan(plan(d, "G2")), "PL4")

    def test_earlier_versions_read_the_claim(self):
        c2 = claim(LAB_047, "C2")
        self.assertEqual(V.claim_plan(LAB_047, c2), {"planned_at": c2["planned_at"],
                                                     "planned_at_anchor": c2["planned_at_anchor"],
                                                     "test": c2["test"]})
        self.assertIs(V.claim_test(LAB_047, c2), c2["test"])
        self.assertIsNone(V.claim_plan(LAB_047, claim(LAB_047, "C1")))

    def test_an_estimate_and_an_exploration(self):
        d = planned(inlined(lab()))
        self.assertEqual(V.validate(d).errors, [])
        d = inlined(lab())
        c4 = claim(d, "C4")
        for f in ("hypothesis", "test"):
            del c4[f]
        c4["estimate"] = {"estimands": {"d": {"variable": "mean relative MASE reduction, method M vs seasonal naive",
                                              "conditions": {"frequency": "weekly"}}}, "runs": 1, "lab_plan": "PL4"}
        c1 = claim(d, "C1")
        c1.update(exploration={"lab_plan": "PL1"}, planned_at="2026-10-01T09:00:00Z", planned_at_anchor="none")
        d = planned(d)
        self.assertEqual(V.claim_estimate(d, claim(d, "C4"))["lab_plan"], "PL4")
        self.assertEqual(V.claim_exploration(d, claim(d, "C1")), {"lab_plan": "PL1"})
        self.assertEqual(V.claim_planning(d, claim(d, "C4")), "planned_estimate")

    def test_with_rules(self):
        test = {"framework": "frequentist", "parameters": {"alpha": 0.05, "sides": "greater"},
                "quantities": {"lower": {"variable": "x"}, "upper": {"variable": "x"}, "p": {"variable": "p"}},
                "runs": 1, "lab_plan": "PL3"}
        mine = V.with_rules(test, {"parameters": {"sides": "two", "bound": 1}, "supported": "lower > bound",
                                   "not_supported": "upper < bound"})
        self.assertEqual(mine["parameters"], {"alpha": 0.05, "sides": "two", "bound": 1})
        self.assertEqual(set(mine["quantities"]), {"lower", "upper"})          # only those its rules use
        self.assertEqual((mine["framework"], mine["runs"], mine["supported"]), ("frequentist", 1, "lower > bound"))
        self.assertEqual(V.with_rules(test, None), test)
        self.assertEqual(test["parameters"], {"alpha": 0.05, "sides": "greater"})       # the plan's own is kept
        self.assertEqual(V.rule_names({"supported": "p < alpha", "not_supported": "a proof"}), {"p", "alpha"})

    def test_the_derived_view(self):
        d = two_hypotheses()
        view = V.with_derived_values(d)
        c4 = claim(view, "C4")
        self.assertEqual((c4["plan"], c4["planned_at"], c4["planned_at_anchor"]),
                         ("G1", plan(d, "G1")["planned_at"], "git_remote"))
        self.assertEqual({k: v for k, v in c4["test"].items() if k != "verdict"},     # the verdict: derived
                         V.claim_test(d, claim(d, "C4")))
        self.assertNotIn("rules", c4)
        self.assertIn("plans", view)
        self.assertNotIn("test", claim(d, "C4"))                       # the file itself is not changed

    def test_pages_are_given_them(self):
        for name in ("claim_plan", "claim_test", "claim_estimate", "claim_exploration"):
            self.assertIs(getattr(FORMAT, name), getattr(V, name))


class TestMigrate(unittest.TestCase):
    """`claimset migrate`: v0.47's tests on the claims become plans; disagreeing copies are listed."""

    def test_the_example(self):
        out, done, todo = migrate(copy.deepcopy(LAB_047))
        self.assertEqual(V.validate(out).errors, [])
        self.assertEqual([(c["id"], c.get("plan")) for c in out["claims"]],
                         [("C1", None), ("C3", None), ("C2", "G1"), ("C4", "G2")])
        self.assertEqual(list(out).index("plans"), list(out).index("claims") + 1)
        self.assertIn("claims C2: test, planned_at and planned_at_anchor -> plans:G1 (lab plan PL3); each names it "
                      "in plan", done)
        self.assertFalse([t for t in todo if "plan" in t and "planning" not in t], todo)

    def shared(self, change=None):
        """C2 and a copy of it, C9, tested under one lab-record plan; `change(c9)` before migrating."""
        d = inlined(lab())
        c9 = copy.deepcopy(claim(d, "C2"))
        c9["id"] = "C9"
        c9["hypothesis"]["lab_event"] = "H9"
        if change:
            change(c9)
        d["claims"].append(c9)
        done, todo = [], []
        plans_once(d, done, todo)
        return d, done, todo

    def test_claims_of_one_lab_plan_are_one_plan(self):
        d, done, todo = self.shared()
        self.assertEqual(todo, [])
        self.assertEqual((claim(d, "C2")["plan"], claim(d, "C9")["plan"]), ("G1", "G1"))
        self.assertEqual(len(d["plans"]), 2)
        self.assertNotIn("rules", claim(d, "C9"))

    def test_rules_of_their_own(self):
        d, done, todo = self.shared(lambda c: c["test"].update(supported="lower > 0.01",
                                                               parameters=dict(c["test"]["parameters"], alpha=0.01)))
        self.assertEqual(todo, [])
        self.assertEqual(claim(d, "C9")["rules"], {"parameters": {"alpha": 0.01}, "supported": "lower > 0.01",
                                                   "not_supported": "upper < 0.02"})
        self.assertNotIn("alpha", plan(d, "G1")["test"]["parameters"])
        self.assertNotIn("supported", plan(d, "G1")["test"])
        self.assertTrue(done[0].endswith("with its own rules"))
        self.assertEqual(V.claim_test(d, claim(d, "C9"))["parameters"]["alpha"], 0.01)

    def test_copies_that_disagree_are_listed(self):
        d, done, todo = self.shared(lambda c: c["test"].update(runs=2))
        self.assertEqual(todo, ["claims C2, C9: their tests name lab plan PL3, but differ in test.runs. A plan is "
                                "written once (plans, §3.3.3), and v0.48 refuses a test on a claim (rule 128): make "
                                "the copies agree, then run `claimset migrate` again"])
        self.assertIn("test", claim(d, "C9"))                       # left as it was, for the writer to decide
        d, _, todo = self.shared(lambda c: c.update(planned_at="2026-10-03T09:00:00Z"))
        self.assertIn("differ in planned_at", todo[0])
        d, _, todo = self.shared(lambda c: c["test"]["quantities"]["lower"].update(variable="other"))
        self.assertIn("differ in test.quantities.lower", todo[0])
        d, _, todo = self.shared(lambda c: c["test"]["quantities"].update(spare={"variable": "x"}))
        self.assertIn("differ in test.quantities (spare, which C2 does not give)", todo[0])
        d, _, todo = self.shared(lambda c: c["test"].update(supported="lower > 0.01",
                                                            quantities=dict(c["test"]["quantities"], spare={})))
        self.assertIn("differ in the quantities of C9 that its own rules do not use (spare)", todo[0])

    def test_one_registration_may_hold_several_plans(self):
        d = inlined(REGISTERED)
        c = next(c for c in d["claims"] if c.get("test"))
        other = copy.deepcopy(c)
        other["id"] = "C9"
        other["test"]["runs"] = 3
        d["claims"].append(other)
        done, todo = [], []
        plans_once(d, done, todo)
        self.assertTrue(todo[0].startswith(f"claims {c['id']}, C9: their tests name registration B1, but differ in "
                                           f"test.runs"), todo)
        self.assertTrue(todo[0].endswith("; or, if they are different plans of one registration, list each in "
                                         "plans and name it in its claims' plan"))

    def test_what_a_claim_cannot_be_given(self):
        d = inlined(lab())
        c2 = claim(d, "C2")
        c2["estimate"] = {"estimands": {"d": {"variable": "x"}}, "lab_plan": "PL3"}
        c1 = claim(d, "C1")
        c1["planned_at"] = "2026-10-01T09:00:00Z"
        done, todo = [], []
        plans_once(d, done, todo)
        self.assertIn("claims:C2: gives test and estimate: a plan fixed one of them (§3.3.3, rule 117). Keep what "
                      "its plan fixed, then run `claimset migrate` again", todo)
        self.assertIn("claims:C1: planned_at with no test, estimate or exploration: the time of a plan goes with "
                      "what the plan fixed, in plans (§3.3.3); give the plan, or remove it", todo)
        c2["test"]["verdict"] = "judged"                   # a verdict v0.48 does not derive, listed above it
        del c2["estimate"]
        done, todo = [], []
        plans_once(d, done, todo)
        self.assertIn("claims C2: their plan is written once, in plans, when the test's verdict above is settled: "
                      "run `claimset migrate` again", todo)

    def test_not_claimed_names_its_plan(self):
        d = inlined(lab())
        exp = d["study"]["exploration"]
        exp["not_claimed"] = [
            {"lab_event": "H2", "lab_plan": "PL2", "outcome": "not_supported", "because": "defective",
             "into": "C2", "why": "w"},
            {"lab_event": "Q1", "lab_plan": "PL5", "because": "defective", "into": "C4", "why": "w"},
            {"lab_event": "H5", "lab_plan": "PL3", "outcome": "inconclusive", "because": "abandoned", "why": "w"},
            {"lab_event": "H6", "lab_plan": "PL6", "because": "abandoned", "why": "w"}]
        claim(d, "C4")["estimate"] = claim(d, "C4").pop("test")       # its kind is what PL5's repeat fixed
        claim(d, "C4")["estimate"] = {"estimands": {"d": {"variable": "x"}}, "lab_plan": "PL4"}
        del claim(d, "C4")["hypothesis"]
        done, todo = [], []
        plans_once(d, done, todo)
        nc = exp["not_claimed"]
        self.assertEqual([x.get("plan") for x in nc], ["G3", "G4", "G1", None])
        self.assertEqual((plan(d, "G3"), plan(d, "G4")),
                         ({"id": "G3", "test": {"lab_plan": "PL2"}}, {"id": "G4", "estimate": {"lab_plan": "PL5"}}))
        self.assertTrue(todo[-1].startswith("study.exploration.not_claimed[3]: lab_plan PL6 -> plan: list its plan "
                                            "in plans"), todo)
        self.assertNotIn("lab_plan", nc[0])


class TestAroundThem(unittest.TestCase):
    def test_the_reading_view_names_the_plan(self):
        text = render(lab())
        self.assertIn("  plan G1: lab plan PL3", text)
        self.assertIn("  plan G2: lab plan PL4", text)
        self.assertIn("  plan: lab plan PL3", render(LAB_047))
        d = two_hypotheses()
        self.assertEqual(render(d).count("  plan G1: "), 2)          # two claims decided by one plan

    def test_renumbering_numbers_them_by_first_use(self):
        d = lab()
        for p in d["plans"]:
            p["id"] = {"G1": "G7", "G2": "G3"}[p["id"]]
        claim(d, "C2")["plan"], claim(d, "C4")["plan"] = "G7", "G3"
        d["plans"].reverse()
        out, mapping = renumber(d)
        self.assertEqual((mapping["G7"], mapping["G3"]), ("G1", "G2"))
        self.assertEqual([p["id"] for p in out["plans"]], ["G1", "G2"])
        self.assertEqual(V.plan_lab_plan(plan(out, claim(out, mapping["C2"])["plan"])), "PL3")
        self.assertEqual(V.validate(out).errors, [])

    def test_a_claim_bundle_holds_its_plan(self):
        b = claim_bundle(lab(), "C2")
        self.assertEqual([p["id"] for p in b["plans"]], ["G1"])
        self.assertEqual(claim(b, "C2")["test"]["lab_plan"], "PL3")
        b = claim_bundle(lab(), "C1")
        self.assertNotIn("plans", b)


if __name__ == "__main__":
    unittest.main()
