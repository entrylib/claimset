"""A claim decided by a proof is formal (lab record v0.26 and v0.27 §9, errata 2026-12-10): export writes `type:
formal` for a hypothesis its plan decides by a rule of framework `formal`, so the claim has no planning (claimset v0.50
§3.3.3); and `claimset lab export --check` derives the planning the record gives with the type the author gave.

From the mape-target record: every claim of a formal plan was exported descriptive, so it derived planning
`confirmatory`; typed formal by its author, as it is, `export --check` refused it."""

import copy
import unittest

from claimset.lab.export import check, export
from claimset.validate import validate

from test_lab_decision import FREQ
from test_lab_stages import FORMAL, StageCase

def setUpModule():
    """These tests record proofs as plans whose rule is formal, as a record begun under v0.60 does (L50)."""
    from claimset.lab import core as _core
    global _TOOL_VERSION
    _TOOL_VERSION = _core.LAB_SPEC_VERSION
    _core.LAB_SPEC_VERSION = "0.60"


def tearDownModule():
    from claimset.lab import core as _core
    _core.LAB_SPEC_VERSION = _TOOL_VERSION



class FormalCase(StageCase):
    def decided(self, rule):
        h = self.hyp("X holds.")
        pl = self.plan([h], rule=rule)
        _, rs = self.run_(plan=pl)
        self.add("status", {"target": h, "to": "supported", "rationale": "r", "evidence": rs, "plan": pl,
                            "rule": "supported"})
        draft = export(self.lab)["draft"]
        return draft, next(c for c in draft["claims"] if c.get("hypothesis", {}).get("lab_event") == h)


class TestType(FormalCase):
    def test_a_proof_gives_a_formal_claim_without_planning(self):
        draft, c = self.decided(FORMAL)
        self.assertEqual(c["type"], "formal")
        self.assertNotIn("planning", c)
        errors = [e for e in validate(draft).errors if e["where"].startswith(f"claims:{c['id']}")
                  and e["rule"] in ("35", "42", "43")]
        self.assertEqual(errors, [])

    def test_a_statistical_test_stays_descriptive(self):
        _, c = self.decided(FREQ)
        self.assertEqual(c["type"], "descriptive")


class TestCheck(FormalCase):
    def test_the_export_itself_passes(self):
        draft, _ = self.decided(FORMAL)
        self.assertEqual(check(self.lab, draft), [])

    def test_the_planning_follows_the_authors_type(self):
        """A claim the author typed otherwise is compared with the planning its own type gives."""
        draft, c = self.decided(FORMAL)
        mine = copy.deepcopy(draft)
        next(x for x in mine["claims"] if x["id"] == c["id"])["type"] = "descriptive"
        self.assertFalse([m for m in check(self.lab, mine) if ".planning " in m])
        draft, c = self.decided(FREQ)
        mine = copy.deepcopy(draft)
        next(x for x in mine["claims"] if x["id"] == c["id"])["type"] = "formal"
        self.assertFalse([m for m in check(self.lab, mine) if ".planning " in m])

    def test_other_changes_are_still_reported(self):
        draft, c = self.decided(FORMAL)
        mine = copy.deepcopy(draft)
        next(x for x in mine["claims"] if x["id"] == c["id"])["hypothesis"]["outcome"] = "not_supported"
        self.assertTrue(check(self.lab, mine))


if __name__ == "__main__":
    unittest.main()
