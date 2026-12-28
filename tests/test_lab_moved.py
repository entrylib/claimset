"""Formal results moved to another study (lab record v0.27 as amended on 2026-12-10, §5.7.4, §5.11, rule L46, §9;
claimset v0.50 §3.1.1, rule 99): a hypothesis decided by a proof, whose result another study re-derived and published,
is listed in `not_claimed` as `moved`, `into` the versioned ID of the claim of that entry, which the claimset cites.

From a study whose four proved results were moved, by the supervisor's decision, to a separate study that published
them; the next version of the first study's entry had no way to list them, and `export --check` reported their claims
as gone."""

import copy
import os
import unittest

os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests
from claimset.lab import sources
from claimset.lab.core import LabError, moved_hypotheses
from claimset.lab.export import check, export
from claimset.render import render
from claimset.validate import validate

from test_lab_decision import FREQ
from test_lab_stages import FORMAL, StageCase

CLAIM = "entrylib:2026.000042@v1#C3"
WORDS = {"name": "MAPE's target", "statement": "MAPE rewards the forecast that minimises its expected score."}
SAID = "Yes: those proofs are published in the new study; cite them there."

def setUpModule():
    """These tests record proofs as plans whose rule is formal, as a record begun under v0.60 does (L50)."""
    from claimset.lab import core as _core
    global _TOOL_VERSION
    _TOOL_VERSION = _core.LAB_SPEC_VERSION
    _core.LAB_SPEC_VERSION = "0.60"


def tearDownModule():
    from claimset.lab import core as _core
    _core.LAB_SPEC_VERSION = _TOOL_VERSION



class MovedCase(StageCase):
    def run_cli(self, *args):
        import contextlib
        import io
        from claimset import cli
        from shapes import named
        args = named(self, args)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(args))
        return code, out.getvalue().strip(), err.getvalue().strip()
    def decide(self, statement, rule=FORMAL):
        h = self.hyp(statement)
        pl = self.plan([h], rule=rule)
        _, rs = self.run_(plan=pl)
        self.add("status", {"target": h, "to": "supported", "rationale": "The proof checks.", "evidence": rs,
                            "plan": pl, "rule": "supported"})
        return h, pl

    def setUp(self):
        super().setUp()
        self.h1, self.pl1 = self.decide("MAPE rewards a forecast below the median.")
        self.sr = sources.cite(self.lab, self.agent, CLAIM, words=WORDS)["id"]

    def move(self, *pairs, **extra):
        body = {"text": "Re-derived and published in the study of MAPE's target.",
                "moved": [{"hypothesis": h, "claim": c} for h, c in (pairs or [(self.h1, self.sr)])],
                "on_behalf_of": self.human, "words": SAID}
        body.update(extra)
        return self.add("decision", body)


class TestRuleL46(MovedCase):
    def test_a_proved_result_moves_on_a_persons_word(self):
        dc = self.move()
        self.assertEqual({k: (v[0]["id"], v[1]) for k, v in moved_hypotheses(self.lab.state()).items()},
                         {self.h1: (dc, self.sr)})

    def test_refused(self):
        with self.assertRaises(LabError) as cm:                         # an agent's own judgement
            self.add("decision", {"text": "t", "moved": [{"hypothesis": self.h1, "claim": self.sr}]})
        self.assertEqual(cm.exception.rule, "L46")
        self.assertIn("Do you agree", cm.exception.ask)
        h2, _ = self.decide("RMSE rewards the mean.", rule=FREQ)        # a statistical test stays
        for bad, rule in (([{"hypothesis": h2, "claim": self.sr}], "L46"),
                          ([{"hypothesis": self.h1, "claim": self.h1}], "schema"),     # not a source
                          ([{"hypothesis": self.h1}], "L46"),
                          ([], "L46")):
            with self.assertRaises(LabError) as cm:
                self.move(moved=bad)
            self.assertEqual(cm.exception.rule, rule, cm.exception.message)
        note = sources.cite(self.lab, self.agent, "entrylib:2026.000042@v1#D2",
                            words={"term": "MAPE", "definition": "The mean absolute percentage error."})["id"]
        with self.assertRaises(LabError) as cm:                         # a definition, not a claim
            self.move((self.h1, note))
        self.assertEqual(cm.exception.rule, "L46")
        self.move()
        with self.assertRaises(LabError) as cm:                         # once
            self.move()
        self.assertIn("moved once", cm.exception.message)

    def test_on_the_command_line(self):
        code, out, err = self.run_cli("lab", "moved", "--lab", str(self.lab.root), f"{self.h1}={self.sr}", "--why",
                                      "Published there.", "--on-behalf-of", self.human, "--words", SAID,
                                      "--by", self.agent)
        self.assertEqual(code, 0, err)
        self.assertIn(self.h1, moved_hypotheses(self.lab.state()))
        with self.assertRaises(SystemExit):                             # not HYPOTHESIS=SOURCE
            self.run_cli("lab", "moved", "--lab", str(self.lab.root), "H1", "--why", "w", "--by", self.agent)


class TestExport(MovedCase):
    def test_listed_as_moved_and_cited(self):
        h2, _ = self.decide("MAE rewards the median.")
        premise = self.hyp("The measures disagree on skewed outcomes.")
        rn, rs = self.run_()
        self.add("status", {"target": premise, "to": "supported", "rationale": "From H1 and H2.",
                            "evidence": [self.h1, h2]})
        self.move()
        draft = export(self.lab)["draft"]
        self.assertFalse([c for c in draft["claims"] if (c.get("hypothesis") or {}).get("lab_event") == self.h1])
        nc = draft["study"]["exploration"]["not_claimed"]
        entry = next(x for x in nc if x["lab_event"] == self.h1)
        self.assertEqual((entry["because"], entry["into"], entry["outcome"]), ("moved", CLAIM, "supported"))
        self.assertEqual(entry["why"], "Re-derived and published in the study of MAPE's target.")
        self.assertEqual([x["target"] for x in draft["cited_claims"]], [CLAIM])
        rests = next(c for c in draft["claims"] if (c.get("hypothesis") or {}).get("lab_event") == premise)
        self.assertIn(CLAIM, rests["depends_on"])
        report = validate(draft)
        self.assertFalse([e for e in report.errors if e["rule"] in ("99", "124", "127")], report.errors)
        self.assertFalse([w for w in report.warnings if w["rule"] == "W73"])
        self.assertIn(f"supported; moved to {CLAIM}", render(draft))

    def test_export_check_accepts_it(self):
        self.move()
        draft = export(self.lab)["draft"]
        self.assertEqual(check(self.lab, draft), [])


class TestValidator(unittest.TestCase):
    """Rule 99 for `because: moved`, and its `into` named among the cited claims (rule 124, warning 73)."""

    def doc(self, into=CLAIM, cited=True):
        from test_validate import load
        d = load("submission-native.json")
        d["study"].setdefault("exploration", {})["not_claimed"] = [
            {"lab_event": "H1", "lab_plan": "PL7", "outcome": "supported", "because": "moved", "into": into,
             "why": "Published in the study of MAPE's target.", "statement": "MAPE rewards a forecast below the median"}]
        if cited:
            d["cited_claims"] = [{"target": CLAIM, **WORDS}]
        return d

    def rules(self, d):
        rep = validate(d)
        return {e["rule"] for e in rep.errors}, {w["rule"] for w in rep.warnings}

    def test_valid(self):
        errors, warnings = self.rules(self.doc())
        self.assertFalse({"99", "124"} & errors)
        self.assertNotIn("W73", warnings)

    def test_broken(self):
        self.assertIn("99", self.rules(self.doc(into="C1"))[0])                     # a claim of this file
        self.assertIn("99", self.rules(self.doc(into="entrylib:2026.000042#C3"))[0])    # no version
        self.assertIn("124", self.rules(self.doc(cited=False))[0])                   # not listed in cited_claims
        d = self.doc()
        d["study"]["exploration"]["not_claimed"][0]["because"] = "published_elsewhere"
        self.assertIn("99", self.rules(d)[0])


if __name__ == "__main__":
    unittest.main()
