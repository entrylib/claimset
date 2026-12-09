"""Epistemic status (claimset spec v0.50 §3.3.3, §5): a formal claim and an interpretive claim with no test or estimate
have no planning; an interpretive claim the claimset argues has a verification; warning 79 flags a label of a result's
rank in its name or at the start of its statement. Files of earlier versions keep what their version derives."""

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from claimset import validate as V  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))


def errors(d):
    return {e["rule"] for e in V.validate(d).errors}


def warned(d, rule):
    return [w["where"] for w in V.validate(d).warnings if w["rule"] == rule]


def claim(d, cid):
    return next(c for c in d["claims"] if c["id"] == cid)


def with_formal(version=None, principal=False, **extra):
    """The example with a formal claim C4, proved by E2."""
    d = copy.deepcopy(EXAMPLE)
    if version:
        d["schema_version"] = version
    d["evidence"].append({"id": "E2", "profile": "formal", "availability": {"level": "public"},
                          "description": "Derivation.", "foundation": "ZFC",
                          "steps": [{"id": "S1", "statement": "$x=x$", "by": [], "rule": "identity"}]})
    c = {"id": "C4", "statement": "Identity holds for every real $x$.", "type": "formal", "novelty": "no_prior_found",
         "support": [{"kind": "formal_proof", "evidence": "E2"}], "provenance": "author_stated"}
    c.update(extra)
    d["claims"].append(c)
    if principal:
        d["study"]["contributions"].append("C4")
    return d


def with_argued(version=None, principal=False, **extra):
    """The example with an interpretive claim C5 the claimset argues by warrant W1."""
    d = copy.deepcopy(EXAMPLE)
    if version:
        d["schema_version"] = version
    d["warrants"] = [{"id": "W1", "text": "A method that fails on short series is not a default for retail data.",
                      "reasoning": "deductive"}]
    c = {"id": "C5", "statement": "The method is not a sensible default for retail demand.", "type": "interpretive",
         "novelty": "no_prior_found", "support": [{"kind": "argument", "warrant": "W1"}],
         "depends_on": ["C2"], "provenance": "author_stated"}
    c.update(extra)
    d["claims"].append(c)
    if principal:
        d["study"]["contributions"].append("C5")
    return d


class TestNoPlanning(unittest.TestCase):
    def test_a_formal_claim_has_no_planning(self):
        d = with_formal(principal=True)
        self.assertIsNone(V.derived_planning(d, claim(d, "C4")))
        self.assertNotIn("110", errors(d))
        self.assertIsNone(V.with_derived_values(d)["claims"][-1].get("planning"))

    def test_an_argued_interpretive_claim_has_no_planning(self):
        d = with_argued(principal=True)
        self.assertIsNone(V.derived_planning(d, claim(d, "C5")))
        self.assertNotIn("110", errors(d))

    def test_a_planning_written_on_them_disagrees_with_the_derived(self):
        for d, cid in ((with_formal(), "C4"), (with_argued(), "C5")):
            claim(d, cid)["planning"] = "exploratory"
            self.assertTrue(V.validate(d).errors, cid)

    def test_an_interpretive_claim_with_a_test_keeps_its_planning(self):
        d = with_argued()
        c = claim(d, "C5")
        c["test"] = {"framework": "frequentist", "supported": "p < 0.05", "not_supported": "p >= 0.05"}
        self.assertFalse(V.has_no_planning(d, c))

    def test_earlier_versions_keep_their_planning(self):
        for version in ("0.48", "0.49"):
            d = with_formal(version)
            self.assertEqual(V.derived_planning(d, claim(d, "C4")), "exploratory", version)
            d = with_argued(version)
            self.assertEqual(V.derived_planning(d, claim(d, "C5")), "exploratory", version)
            self.assertIsNone(V.derived_verification(d, claim(d, "C5")), version)


class TestRulesExempt(unittest.TestCase):
    def test_rule_42_a_hypothesis_without_planning(self):
        """A formal claim may carry a hypothesis (a conjecture it proves) and have no planning."""
        d = with_formal(hypothesis={"outcome": "supported"})
        self.assertNotIn("42", errors(d))
        claim(d, "C4")["hypothesis"] = {"outcome": "proved"}
        self.assertIn("42", errors(d))

    def test_rule_112_only_a_planned_claim_of_another_kind_is_refused_an_exploration(self):
        only = "only an exploratory claim"
        d = with_argued(exploration={"lab_plan": "PL1"})
        self.assertFalse([e for e in V.validate(d).errors if e["rule"] == "112" and only in e["message"]])

    def test_a_formal_claims_test_is_still_checked(self):
        d = with_formal(test={"framework": "formal"})
        self.assertTrue([e for e in V.validate(d).errors if e["where"].startswith("claims:C4.")], "an incomplete test")
        self.assertIsNone(V.derived_planning(d, claim(d, "C4")))


class TestVerificationOfArguments(unittest.TestCase):
    def test_an_argued_interpretive_claim_is_unchecked_by_default(self):
        d = with_argued()
        self.assertTrue(V.verified(claim(d, "C5"), d))
        self.assertEqual(V.derived_verification(d, claim(d, "C5")), "unchecked")
        self.assertEqual(V.with_derived_values(d)["claims"][-1]["verification"], "unchecked")   # what pages show

    def test_a_full_check_by_a_person_makes_it_peer_checked(self):
        d = with_argued()
        human = next(p["id"] for p in d["contributors"] if p["type"] == "human")
        claim(d, "C5")["checks"] = [{"by": human, "outcome": "confirmed", "extent": "full", "notes": "Read it."}]
        self.assertEqual(V.derived_verification(d, claim(d, "C5")), "peer_checked")
        claim(d, "C5")["checks"] = [{"by": human, "outcome": "disputed", "extent": "full", "notes": "A gap."}]
        self.assertEqual(V.derived_verification(d, claim(d, "C5")), "disputed")

    def test_without_an_argument_it_needs_none(self):
        d = copy.deepcopy(EXAMPLE)
        self.assertIsNone(V.derived_verification(d, claim(d, "C2")))
        self.assertFalse(V.verified(claim(d, "C2"), d))


class TestW79RankLabels(unittest.TestCase):
    def test_names_that_say_what_the_claim_says_are_not_warned(self):
        for name in ("Zorn's lemma gives a maximal chain", "Results differ by horizon", "Claim rates rise in winter",
                     "sMAPE targets a weighted median", "Median target"):
            d = with_formal(name=name)
            self.assertEqual(warned(d, "W79"), [], name)
        self.assertEqual(warned(copy.deepcopy(EXAMPLE), "W79"), [])

    def test_rank_labels_in_names_are_warned(self):
        for name in ("Lemma 2", "Theorem on minimisers", "Corollary", "Main result", "Key lemma", "Claim 2",
                     "Proposition 3.1", "Result A"):
            d = with_formal(name=name)
            self.assertEqual(warned(d, "W79"), ["claims:C4.name"], name)

    def test_rank_labels_opening_a_statement_are_warned(self):
        for stmt in ("Theorem 2. Let $x$ be real; then $x=x$.", "Lemma (identity): $x=x$ for every real $x$."):
            d = with_formal(statement=stmt)
            self.assertEqual(warned(d, "W79"), ["claims:C4.statement"], stmt)
        d = with_formal(statement="Lemma 2 of Smith (2020) holds for every real $x$.")
        self.assertEqual(warned(d, "W79"), [])


if __name__ == "__main__":
    unittest.main()
