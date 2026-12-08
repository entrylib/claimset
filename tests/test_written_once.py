"""v0.48: each fact is written once (claimset spec §2.6, *Changes since v0.47*). What other fields determine is
derived: the platform assigns it (rules 24, 27, 13) or it is no longer written (rule 118); readers use the accessors
of `validate.py`, which read files of every version; `claimset migrate` converts earlier files and lists every value
that disagrees with what is derived. New rules 117 to 121 and warning 72; revised rules 3 and 6."""

import os
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import validate as V  # noqa: E402
from claimset.migrate import migrate  # noqa: E402
from claimset.validate import validate  # noqa: E402

EXAMPLES = ROOT / "examples"
COMPAT = ROOT / "tests" / "compat"


def load(name, version=None):
    path = (COMPAT / version / name) if version else (EXAMPLES / name)
    return json.loads(path.read_text(encoding="utf-8"))


def claim(d, cid):
    return next(c for c in d["claims"] if c["id"] == cid)


def rules(d, published=False):
    return sorted({e["rule"] for e in validate(d, published=published).errors})


def where(d, rule, published=False):
    return [e["where"] for e in validate(d, published=published).errors if e["rule"] == rule]


class TestPlatformAssigned(unittest.TestCase):
    """Rules 24, 27 and 13: a claim's role, planning, limitations, verification and (when a relation gives it)
    novelty, the study's origin and each model's weights are the platform's (§2.2)."""

    def test_a_submission_gives_none(self):
        d = load("submission-native.json")
        self.assertEqual(rules(d), [])
        for field, value in (("role", "principal"), ("planning", "exploratory"), ("limitations", ["L1"]),
                             ("verification", "unchecked"), ("verifiability", "verifiable"),
                             ("verifiability_flags", [])):
            bad = copy.deepcopy(d)
            claim(bad, "C2")[field] = value
            self.assertEqual(where(bad, "24"), [f"claims:C2.{field}"], field)
        bad = copy.deepcopy(d)
        bad["study"]["origin"] = "native"
        self.assertEqual(where(bad, "24"), ["study.origin"])
        bad = copy.deepcopy(d)
        bad["models"][0]["weights"] = "api_only"
        self.assertEqual(where(bad, "24"), ["models:M1.weights"])

    def test_a_novelty_the_relations_give(self):
        d = load("submission-native.json")
        c = claim(d, "C2")
        c["relations"] = [{"type": "replicates", "target": "doi:10.1/x", "id_type": "doi", "self": False}]
        c.pop("novelty")
        self.assertEqual(rules(d), [])
        self.assertEqual(V.claim_novelty(d, c), "replication")
        c["novelty"] = "replication"
        self.assertEqual(where(d, "24"), ["claims:C2.novelty"])
        c["novelty"] = "no_prior_found"                         # the author's label is the relation's to give
        self.assertEqual(where(d, "24"), ["claims:C2.novelty"])
        c["relations"][0]["type"] = "addresses"                 # the closest work: the label is the author's
        self.assertEqual(rules(d), [])
        self.assertEqual(V.claim_novelty(d, c), "no_prior_found")

    def test_a_published_file_gives_them_as_computed(self):
        d = load("published-native.json")
        self.assertEqual(rules(d, published=True), [])
        bad = copy.deepcopy(d)
        del claim(bad, "C2")["role"]
        self.assertEqual(where(bad, "27", published=True), ["claims:C2.role"])
        bad = copy.deepcopy(d)
        claim(bad, "C2")["role"] = "secondary"
        self.assertEqual(where(bad, "13", published=True), ["claims:C2.role"])
        bad = copy.deepcopy(d)
        del bad["study"]["origin"]
        self.assertEqual(where(bad, "27", published=True), ["study.origin"])
        bad = copy.deepcopy(d)
        bad["models"][0]["weights"] = "open"
        self.assertEqual(where(bad, "13", published=True), ["models:M1.weights"])

    def test_publication_fills_them_and_a_correction_starts_without_them(self):
        published = load("published-native.json")
        bare = V.without_platform_values(published)
        for c in bare["claims"]:
            for f in ("role", "planning", "limitations", "verification", "verifiability"):
                self.assertNotIn(f, c)
        self.assertNotIn("origin", bare["study"])
        self.assertEqual(V.with_platform_values(bare, validate(bare, published=True).computed), published)


class TestDerivations(unittest.TestCase):
    def test_role(self):
        d = load("submission-native.json")
        roles = {c["id"]: V.claim_role(d, c) for c in d["claims"]}
        self.assertEqual(roles, {"C1": "supporting", "C2": "principal", "C3": "supporting"})
        claim(d, "C2")["assumptions"] = ["C1"]                  # C3 no longer rests under a principal claim
        self.assertEqual(V.claim_role(d, claim(d, "C3")), "secondary")
        d["study"]["contributions"] = ["C2", "C3"]
        self.assertEqual(V.claim_role(d, claim(d, "C3")), "principal")

    def test_planning(self):
        d = load("submission-from-lab.json")
        tested = next(c for c in d["claims"] if V.claim_test(d, c))
        self.assertIn(V.claim_planning(d, tested), ("confirmatory", "confirmatory_with_deviations"))
        d["limitations"] = [x for x in d["limitations"] if x["category"] != "deviation"]
        self.assertEqual(V.claim_planning(d, tested), "confirmatory")
        d["limitations"].append({"id": "L9", "category": "deviation", "statement": "A run differed from the plan.",
                                 "affects": [tested["id"]], "impact": "could_bias_magnitude", "mitigation": "none"})
        self.assertEqual(V.claim_planning(d, tested), "confirmatory_with_deviations")
        self.assertEqual(V.claim_limitations(d, tested)[-1], "L9")
        tested.pop("plan")
        self.assertEqual(V.claim_planning(d, tested), "exploratory")
        assumption = next(c for c in d["claims"] if V.is_assumption(c))
        self.assertIsNone(V.claim_planning(d, assumption))

    def test_origin_and_converter(self):
        d = load("submission-native.json")
        self.assertEqual(V.study_origin(d), "native")
        d["study"]["converted_from"] = {}
        d["contributors"][0]["positions"].append("converter")
        self.assertEqual(V.study_origin(d), "converted")
        self.assertEqual(V.converter(d), d["contributors"][0]["id"])

    def test_weights(self):
        d = load("submission-native.json")
        m = d["models"][0]
        self.assertEqual(V.model_weights(d, m), "api_only")
        m["weights_uri"] = "https://example.org/weights"
        self.assertEqual(V.model_weights(d, m), "open")

    def test_verdict_and_axiom_check(self):
        self.assertEqual(V.test_verdict({"quantities": {"d": {"variable": "x"}}}), "computed")
        self.assertEqual(V.test_verdict({"supported": "a proof"}), "judged")
        self.assertEqual(V.test_verdict({"verdict": "judged", "quantities": {"d": {}}}), "judged")     # before v0.48
        self.assertEqual(V.assumption_check({"assumption_category": "axiom"}), "untestable")
        self.assertEqual(V.assumption_check({"assumption_category": "data", "check": "tested"}), "tested")

    def test_exploration_counts(self):
        d = load("submission-from-lab.json")
        counted = V.exploration_counts(d)
        exp = d["study"]["exploration"]
        self.assertEqual(counted["hypotheses"]["total"], sum(exp["hypotheses"].values()) -
                         exp["hypotheses"].get("from_exploration", 0))
        self.assertEqual(counted["runs"]["total"], exp["runs"]["confirmatory"] + exp["runs"]["exploratory"])
        self.assertEqual(counted["tests"]["total"], sum(1 for c in d["claims"]
                                                        if (V.claim_test(d, c) or {}).get("lab_plan")))

    def test_preregistered_and_units(self):
        d = load("submission-native.json")
        self.assertFalse(V.evidence_preregistered(d, d["evidence"][0]))
        reg = load("submission-registered.json", "0.48")
        cited = next(s["evidence"] for c in reg["claims"] if (V.claim_test(reg, c) or {}).get("registration")
                     for s in c["support"] if s.get("evidence"))
        self.assertTrue(V.evidence_preregistered(reg, next(e for e in reg["evidence"] if e["id"] == cited)))
        d["definitions"][0]["unit"] = "1"
        self.assertEqual(V.observation_unit(d, d["definitions"][0]["id"]), "1")
        self.assertEqual(V.observation_unit(d, d["definitions"][0]["id"], "%"), "%")


class TestEarlierVersions(unittest.TestCase):
    """The accessors read a file of an earlier version as it was written."""

    def test_stored_values_are_read(self):
        d = load("submission-from-lab.json", "0.47")
        for c in d["claims"]:
            self.assertEqual(V.claim_role(d, c), c.get("role"))
            self.assertEqual(V.claim_planning(d, c), c.get("planning"))
            self.assertEqual(V.claim_limitations(d, c), c.get("limitations") or [])
            if c.get("test"):
                self.assertEqual(V.test_verdict(c["test"]), c["test"]["verdict"])
        self.assertEqual(V.study_origin(d), d["study"]["origin"])
        self.assertEqual(V.exploration_counts(d), d["study"]["exploration"])
        self.assertEqual(V.with_derived_values(d), d)            # an earlier file is copied as it is

    def test_corrections_of_earlier_files(self):
        d = load("submission-native.json", "0.47")
        d["study"]["published_as"] = {"id_type": "doi", "id": "10.1/x", "corrections": [
            {"kind": "correction", "field": "C2.statement", "where": "p2", "printed": "a", "recorded": "b",
             "reason": "r"}]}
        self.assertEqual([x["against"] for x in V.corrections(d)], ["published"])

    def test_a_figure_s_data(self):
        self.assertEqual(V.figure_data({"underlying_data": "A3", "shows": ["A4"]}), ["A3", "A4"])
        self.assertEqual(V.figure_data({"shows": ["A4", "E1.R1"]}), ["A4"])


class TestRule117(unittest.TestCase):
    """A test makes a claim confirmatory: it names the plan it was fixed in; a claim gives a test or an estimate,
    not both; a plan's time is given only with what the plan fixed."""

    def test_a_test_names_its_plan(self):
        d = load("submission-from-lab.json")
        self.assertEqual(rules(d), [])
        c = next(c for c in d["claims"] if V.claim_test(d, c))
        plan = V.claim_plan(d, c)
        plan["test"].pop("lab_plan")
        self.assertEqual(where(d, "117"), [f"claims:{c['id']}.test"])      # the claim as read with its plan

    def test_a_plan_s_time_without_what_it_planned(self):
        d = load("submission-from-lab.json")
        c = next(c for c in d["claims"] if V.claim_test(d, c))
        V.claim_plan(d, c).pop("test")
        self.assertIn(f"claims:{c['id']}.planned_at", where(d, "117"))
        self.assertIn(f"plans:{c['plan']}", where(d, "126"))


class TestRule118(unittest.TestCase):
    def test_removed_fields(self):
        cases = [
            (lambda d: d["study"]["exploration"]["hypotheses"].update(total=6), "study.exploration.hypotheses.total"),
            (lambda d: d["study"]["exploration"].update(tests={"supported": 1}), "study.exploration.tests"),
            (lambda d: d["study"]["exploration"]["runs"].update(total=40), "study.exploration.runs.total"),
            (lambda d: d["study"]["exploration"].update(stages=[{"question": "Q1"}]), "study.exploration.questions"),
            (lambda d: d["plans"][0]["test"].update(verdict="computed"), "plans:G1.test.verdict"),
            (lambda d: d["evidence"][0].update(preregistered=False), "preregistered"),
            (lambda d: d["evidence"][0].update(estimand="d", estimate=0.1), ".estimand"),
        ]
        for change, ending in cases:
            d = load("submission-from-lab.json")
            change(d)
            found = where(d, "118")
            self.assertTrue(any(w.endswith(ending) for w in found), (ending, found))
        d = load("submission-native.json")
        d["artefacts"].append({"id": "A9", "kind": "figure", "function": "data_plot", "underlying_data": "A2",
                               "description": "A plot.", "availability": {"level": "public"}})
        self.assertEqual(where(d, "118"), ["artefacts:A9.underlying_data"])

    def test_questions_only_without_stages(self):
        d = load("submission-from-lab.json")
        self.assertNotIn("stages", d["study"]["exploration"])
        self.assertEqual(rules(d), [])                      # a count, for a record begun before lab record v0.25


class TestRule120(unittest.TestCase):
    def test_a_unit_is_written_once(self):
        d = load("submission-native.json")
        d["definitions"][0]["unit"] = "1"
        did = d["definitions"][0]["id"]
        d["evidence"][0]["results"].append({"id": "R9", "variable": did, "value": 0.5})
        self.assertEqual(rules(d), [])
        d["evidence"][0]["results"][-1]["unit"] = "1"
        self.assertEqual(where(d, "120"), ["evidence:E1.results[1].unit"])
        d["evidence"][0]["results"][-1]["unit"] = "%"
        self.assertNotIn("120", rules(d))
        self.assertIn("W72", {w["rule"] for w in validate(d).warnings})


class TestRules3And6(unittest.TestCase):
    def test_an_axiom_has_no_check(self):
        d = load("submission-native.json")
        c = claim(d, "C1")
        c["assumption_category"] = "axiom"
        c.pop("check", None)
        self.assertEqual(rules(d), [])
        self.assertEqual(V.assumption_check(c), "untestable")
        c["check"] = "untestable"
        self.assertEqual(where(d, "3"), ["claims:C1.check"])

    def test_a_warrant_is_given_once(self):
        d = load("submission-native.json")
        d["warrants"] = [{"id": "W1", "text": "Shortages and overstock both cost money.", "reasoning": "deductive"}]
        d["claims"].append({"id": "C9", "statement": "Accurate forecasts lower the cost of stock.",
                            "type": "descriptive", "novelty": "not_applicable",
                            "support": [{"kind": "argument", "warrant": "W1"}], "provenance": "author_stated"})
        self.assertNotIn("6", rules(d))
        claim(d, "C9")["warrant"] = "W1"
        self.assertEqual(where(d, "6"), ["claims:C9.warrant"])
        self.assertEqual(V.claim_warrants(claim(d, "C9")), ["W1"])


class TestMigrate(unittest.TestCase):
    """`claimset migrate` moves a file of v0.47 to v0.48: what agrees with what is derived is removed, and every
    value that disagrees is listed for the writer to decide."""

    def test_the_v047_examples_migrate_cleanly(self):
        for name in ("submission-native.json", "submission-from-lab.json", "submission-registered.json",
                     "submission-observation.json", "submission-linguistics.json"):
            out, done, todo = migrate(load(name, "0.47"))
            self.assertEqual(out["schema_version"], V.SCHEMA_VERSION)
            self.assertEqual([e for e in validate(out).errors], [], name)
            self.assertEqual([t for t in todo if not t.startswith("study.highlights")], [], name)

    def conflicts(self, change):
        d = load("submission-from-lab.json", "0.47")
        change(d)
        return migrate(d)[2]

    def test_conflicts_are_listed(self):
        def principal(d):
            return next(c for c in d["claims"] if c.get("role") == "principal")

        def tested(d):
            return next(c for c in d["claims"] if c.get("test"))
        cases = [
            (lambda d: principal(d).update(role="secondary"), "role is \"secondary\", but v0.48 derives "
                                                              "\"principal\""),
            (lambda d: tested(d)["test"].update(verdict="judged"), "verdict is \"judged\", but v0.48 derives "
                                                                    "\"computed\""),
            (lambda d: d["study"].update(origin="converted"), "origin is \"converted\", but v0.48 derives "
                                                              "\"native\""),
            (lambda d: d["models"][0].update(weights="open"), "weights is \"open\", but v0.48 derives "
                                                              "\"api_only\""),
            (lambda d: principal(d).update(novelty="refutation"), "novelty is refutation, but the claim names no "
                                                                  "work"),
            (lambda d: d["study"]["exploration"]["tests"].update(supported=9, total=99),
             "study.exploration.tests counts"),
            (lambda d: d["study"]["exploration"].update(questions=7, covers={"questions": ["Q1"]}),
             "study.exploration.questions is 7, but stages lists 1"),
            (lambda d: d["evidence"][0].update(preregistered=True), "preregistered, but no claim citing it names "
                                                                    "its registration"),
            (lambda d: d["artefacts"].append({"id": "A99", "kind": "manuscript", "uri": "https://doi.org/10.1/x",
                                              "description": "The paper", "availability": {"level": "public"}}),
             "artefacts:A99 names a published paper"),
        ]
        for change, text in cases:
            todo = self.conflicts(change)
            self.assertTrue(any(text in t for t in todo), (text, todo))

    def test_a_conflict_is_kept_until_decided(self):
        todo = self.conflicts(lambda d: next(c for c in d["claims"] if c.get("role") == "principal")
                              .update(role="secondary"))
        self.assertTrue(any("list it in study.contributions" in t and t.endswith("then remove role")
                            for t in todo), todo)

    def test_limitations_merge_into_affects(self):
        d = load("submission-native.json", "0.47")
        lim = d["limitations"][0]
        other = next(c["id"] for c in d["claims"] if c["id"] not in lim["affects"])
        claim(d, other).setdefault("limitations", []).append(lim["id"])
        out, done, todo = migrate(d)
        self.assertIn(other, next(x for x in out["limitations"] if x["id"] == lim["id"])["affects"])
        self.assertFalse(any("limitations" in c for c in out["claims"]))

    def test_corrections_move_to_one_list(self):
        d = load("submission-native.json", "0.47")
        d["study"]["published_as"] = {"id_type": "doi", "id": "10.1/x", "corrections": [
            {"kind": "correction", "field": "C2.statement", "where": "p2", "printed": "a", "recorded": "b",
             "reason": "r"}]}
        out, done, todo = migrate(d)
        self.assertNotIn("corrections", out["study"]["published_as"])
        self.assertEqual(out["study"]["corrections"][0]["printed"], "a")


if __name__ == "__main__":
    unittest.main()
