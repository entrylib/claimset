"""A proof is recorded on the status that decides the hypothesis (lab record v0.61 §5.5, *Proofs*; rule L50): no
plan, no stage and no decision rule. The proof has the form of the claimset's formal evidence; export makes the claim
formal with that evidence; in a record begun under v0.61 no plan has a formal rule, and a record begun under v0.60
keeps them."""

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from claimset.lab import core, nextstep
from claimset.lab.core import LabError
from claimset.lab.export import export
from claimset.validate import validate

from test_lab_stages import FORMAL, StageCase

STEPS = [{"id": "s1", "statement": "x = y", "by": [], "rule": "assumption"},
         {"id": "s2", "statement": "f(x) = f(y)", "by": ["s1"], "rule": "substitution"}]


class ProofCase(StageCase):
    def proof(self, **changes):
        proof = {"foundation": "Peano arithmetic", "steps": [dict(s) for s in STEPS]}
        proof.update(changes)
        return {k: v for k, v in proof.items() if v is not None}

    def proved(self, h=None, to="supported", **extra):
        h = h or self.hyp("f respects equality.")
        body = {"target": h, "to": to, "rationale": "Proved by substitution.", "proof": self.proof()}
        body.update(extra)
        return h, self.add("status", body)

    def refused(self, rule, **extra):
        with self.assertRaises(LabError) as cm:
            self.proved(**extra)
        self.assertEqual(cm.exception.rule, rule, cm.exception.message)
        return cm.exception.message


class TestRuleL50(ProofCase):
    def test_a_proof_decides_a_hypothesis_without_a_plan_or_evidence(self):
        h, st = self.proved()
        self.assertEqual(self.lab.state().latest(st)["body"]["proof"]["foundation"], "Peano arithmetic")

    def test_a_refutation_is_a_proof_too(self):
        self.proved(to="not_supported")

    def test_a_proof_decides_and_does_not_leave_open(self):
        self.assertIn("proved", self.refused("L50", to="inconclusive"))

    def test_it_names_its_foundation(self):
        self.assertIn("foundation", self.refused("L50", proof=self.proof(foundation=None)))

    def test_it_gives_steps_or_a_machine_checkable_proof(self):
        self.assertIn("steps", self.refused("L50", proof=self.proof(steps=None)))

    def test_each_step_says_what_it_rests_on(self):
        steps = [{"id": "s1", "statement": "x = y", "rule": "assumption"}]
        self.assertIn("step 1", self.refused("L50", proof=self.proof(steps=steps)))

    def test_a_step_rests_on_earlier_steps_or_on_the_record(self):
        steps = [{"id": "s1", "statement": "x = y", "by": ["s2"], "rule": "assumption"}]
        self.assertIn("'s2'", self.refused("L50", proof=self.proof(steps=steps)))
        a = self.add("assumption", {"statement": "x = y.", "category": "theorem_condition", "check": "untestable"})
        self.proved(proof=self.proof(steps=[{"id": "s1", "statement": "x = y", "by": [a], "rule": "assumption"}]))

    def test_a_machine_checkable_proof_names_its_file_and_checker(self):
        a = self.add("artefact", {"kind": "proof", "path_or_uri": "proofs/f.lean", "hash": "sha256:" + "0" * 64})
        self.assertIn("checker", self.refused("L50", proof=self.proof(steps=None, proof_artefact=a)))
        self.proved(proof=self.proof(steps=None, proof_artefact=a, checker="Lean 4.12"))

    def test_a_proof_is_not_a_planned_test(self):
        h = self.hyp("X holds.")
        self.plan([h])
        self.assertIn("plan's verdict", self.refused("L50", h=h))

    def test_no_plan_has_a_formal_rule_from_v061(self):
        with self.assertRaises(LabError) as cm:
            self.plan([self.hyp("The bound holds.")], rule=FORMAL)
        self.assertEqual(cm.exception.rule, "L50")
        self.assertIn("status H… supported --proof", cm.exception.message)

    def test_a_record_begun_under_v060_keeps_formal_plans_and_takes_no_proof(self):
        with mock.patch.object(core, "LAB_SPEC_VERSION", "0.60"):
            self.setUp()
        self.plan([self.hyp("The bound holds.")], rule=FORMAL)
        self.assertIn("v0.61", self.refused("schema"))


class TestWhoseProof(ProofCase):
    def test_the_writer_of_a_proof_does_not_check_it(self):
        _, st = self.proved()
        with self.assertRaises(LabError) as cm:
            self.add("check", {"target": st, "outcome": "confirmed", "extent": "full"})
        self.assertEqual(cm.exception.rule, "L9")

    def test_a_persons_derivation_is_theirs_and_they_do_not_check_it(self):
        _, st = self.proved(on_behalf_of=self.human, words="Here is my derivation.")
        with self.assertRaises(LabError) as cm:
            self.add("check", {"target": st, "outcome": "confirmed", "extent": "full",
                               "on_behalf_of": self.human, "words": "It is right."})
        self.assertEqual(cm.exception.rule, "L9")

    def test_whose_it_is_goes_with_a_proof_only(self):
        h = self.hyp("X holds.")
        with self.assertRaises(LabError):
            self.add("status", {"target": h, "to": "abandoned", "rationale": "r", "on_behalf_of": self.human,
                                "words": "Drop it."})


class TestNext(ProofCase):
    def steps(self):
        return [s for s, _ in nextstep.steps(self.lab.read())]

    def test_an_unchecked_proof_is_the_next_thing_to_check(self):
        h, st = self.proved()
        self.assertTrue(any(s.startswith(f"the proof of {h} ({st}) is unchecked") for s in self.steps()))

    def test_a_checked_proof_is_not_asked_again(self):
        h, st = self.proved()
        self.add("check", {"target": st, "outcome": "confirmed", "extent": "full"}, by=self.human)
        self.assertFalse(any("is unchecked" in s for s in self.steps()))


class TestExport(ProofCase):
    def test_the_claim_is_formal_and_rests_on_the_proof(self):
        a = self.add("assumption", {"statement": "x = y.", "category": "theorem_condition", "check": "untestable"})
        steps = [{"id": "s1", "statement": "x = y", "by": [a], "rule": "assumption"}, dict(STEPS[1])]
        h, st = self.proved(proof=self.proof(steps=steps))
        out = export(self.lab)
        draft = out["draft"]
        c = next(c for c in draft["claims"] if c.get("hypothesis", {}).get("lab_event") == h)
        self.assertEqual(c["type"], "formal")
        self.assertNotIn("plan", c)
        self.assertNotIn("test", c)
        self.assertEqual(c["hypothesis"]["outcome"], "supported")
        self.assertEqual(len(c["support"]), 1)                 # the proof alone; its kind follows from the evidence
        ev = next(e for e in draft["evidence"] if e["id"] == c["support"][0]["evidence"])
        self.assertEqual((ev["profile"], ev["foundation"]), ("formal", "Peano arithmetic"))
        assumption = next(x["id"] for x in draft["claims"] if x.get("assumption_category"))
        self.assertEqual(ev["steps"][0]["by"], [assumption])
        self.assertEqual(ev["steps"][1]["by"], ["s1"])
        self.assertEqual(ev["assumptions"], [assumption])
        self.assertFalse([t for t in out["completion"] if "no run lies behind" in t["what"]])
        # the draft still lacks what only its authors give (a licence, a guarantor); its proof is complete
        self.assertFalse([e for e in validate(draft).errors if e["where"].startswith("evidence")],
                         validate(draft).errors)


if __name__ == "__main__":
    unittest.main()
