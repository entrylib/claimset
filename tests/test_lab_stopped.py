"""A deciding run that failed without writing a result (lab record v0.26 as amended on 2026-12-10, §5.7.2, §5.7.4,
rules L16 and L37; v0.27, rule L45): the tool says how many deciding runs a plan has made and which count, before each
confirmatory run and when a plan that has some is corrected; such a plan is repeated and made void before it is
decided; a record begun under v0.27 refuses further runs under it.

From a study whose plan had five deciding runs, four model fits and an analysis: the first fit crashed on a defect
before computing anything; the plan was corrected, which kept the crashed run as a deciding run without saying so;
four fits later (9.5 GPU-hours) the analysis was refused, and the plan could only be inconclusive."""

import contextlib
import io
import os
import sys
import unittest
from pathlib import Path

os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests
from claimset.lab import nextstep
from claimset.lab.core import Lab, LabError, deciding_note, verify, void_decisions
from claimset.lab.export import export
from claimset.lab.run import run_command

from test_lab_export import ExportCase, rule

DEFECT = "The fitting script read the data before the folder it writes to existed, and stopped."


def two_runs():
    two = rule()
    two["quantities"]["d"]["run"] = 2             # the second run, the analysis, gives the quantity
    return two


class StoppedCase(ExportCase):
    """PL1: two deciding runs; its first, RN1, failed without writing a result."""

    def setUp(self):
        super().setUp()
        self.crash = Path(self.tmp.name) / "crash.py"
        self.crash.write_text("import sys\nsys.exit(1)\n")
        self.pl1 = self.plan(design="Fit, then analyse.", analysis="Mean relative reduction.", runs=2,
                             decision=two_runs())
        self.rn1 = self.crashed(self.pl1)

    def crashed(self, plan, lab=None):
        out = run_command(lab or self.lab, self.agent, [sys.executable, str(self.crash)], plan=plan, echo=False,
                          cwd=self.tmp.name)
        return out["run"]["id"]

    def repeat(self):
        """DV1, the defect; PL2, the repeat, planned after RN1 and decided by two runs."""
        self.dv1 = self.add("deviation", {"plan": self.pl1, "run": self.rn1, "text": DEFECT,
                                          "reason": "A defect in the script."})
        self.pl2 = self.plan(design="Fit, then analyse; the folder made first.", analysis="Mean relative reduction.",
                             runs=2, decision=two_runs())
        self.rn2, _ = self.run_(0.1, "monthly", plan=self.pl2)
        self.rn3, _ = self.run_(0.1, "monthly", plan=self.pl2)

    def void(self, defects=None):
        return self.add("decision", {"text": "RN1 stopped before writing anything; PL2 repeats PL1.",
                                     "void": {"plan": self.pl1, "repeated_by": self.pl2,
                                              "defects": [self.dv1] if defects is None else defects}},
                        by=self.human)


class TestWhatTheToolSays(StoppedCase):
    def test_before_each_run_and_when_a_plan_is_corrected(self):
        st = self.lab.state()
        note = deciding_note(st, self.pl1)
        self.assertIn(f"deciding run 2 of 2 of {self.pl1}, the last", note)
        self.assertIn(f"counted so far: {self.rn1} (failed, no results)", note)
        self.assertIn("failed without writing a result", note)
        note = deciding_note(st, self.pl1, correcting=True)
        self.assertIn(f"has 1 of its 2 deciding runs: {self.rn1} (failed, no results)", note)
        self.assertIn("A correction gives it no new deciding runs", note)
        fresh = self.plan(design="Not run yet.", analysis="Mean relative reduction.")
        self.assertEqual(deciding_note(self.lab.state(), fresh, correcting=True), "")
        self.assertEqual(deciding_note(self.lab.state(), fresh), f"this is deciding run 1 of 1 of {fresh}, the last.")

    def test_the_run_prints_it_first(self):
        err = io.StringIO()
        old = self.plan(design="Run in an earlier record.", analysis="Mean relative reduction.")
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            run_command(self.lab, self.agent, [sys.executable, str(self.script), "0.1", "monthly"], plan=old,
                        echo=True, cwd=self.tmp.name)
        self.assertIn(f"claimset: this is deciding run 1 of 1 of {old}, the last.", err.getvalue())

    def test_next_says_to_repeat_and_not_to_run_again(self):
        todo = nextstep.steps(self.lab.read(), self.agent)
        hit = [(w, cmd) for w, cmd in todo if self.rn1 in w]
        self.assertTrue(hit, todo)
        self.assertIn(f"--repeat-of {self.pl1}", hit[0][1])
        self.assertFalse([w for w, _ in todo if w.startswith(f"run the test {self.pl1}")])


class TestRuleL45(StoppedCase):
    def test_no_further_run_under_the_plan(self):
        with self.assertRaises(LabError) as cm:
            self.run_(0.1, "monthly", plan=self.pl1)
        self.assertEqual(cm.exception.rule, "L45")
        self.assertIn(f"--repeat-of {self.pl1}", cm.exception.message)

    def test_a_record_begun_under_v026_says_so_and_runs(self):
        lab = Lab.create(Path(self.tmp.name) / "old", "Old", lab_spec_version="0.26")
        h = lab.append("actor", {"kind": "human", "name": "R"}, by="AC1")["id"]
        a = lab.append("actor", {"kind": "agent", "name": "A", "models": [{"provider": "P", "name": "M", "version": "1"}]},
                       by=h)["id"]
        q = lab.append("question", {"text": "Q?", "stage": "confirmation"}, by=h)["id"]
        hy = lab.append("hypothesis", {"statement": "X helps.", "question": q, "origin": "a_priori",
                                       "basis": {"kind": "brief"}}, by=h)["id"]
        pl = lab.append("plan", {"kind": "confirmatory", "hypotheses": [hy], "design": "d", "analysis": "a",
                                 "decision": two_runs(), "runs": 2}, by=h)["id"]
        self.agent, saved = a, self.agent
        try:
            self.crashed(pl, lab=lab)
            out = run_command(lab, a, [sys.executable, str(self.script), "0.1", "monthly"], plan=pl, echo=False,
                              cwd=self.tmp.name)
        finally:
            self.agent = saved
        self.assertEqual(out["run"]["body"]["label"], "confirmatory")

    def test_a_run_that_failed_after_writing_results_counts_as_before(self):
        pl = self.plan(design="Two runs.", analysis="Mean relative reduction.", runs=2, decision=two_runs())
        self.run_(0.1, "monthly", plan=pl, code=1)       # failed, with results: a deciding run, as ever
        self.assertEqual(self.lab.state().stopped_runs(pl), [])
        self.run_(0.1, "monthly", plan=pl)


class TestVoidBeforeDecided(StoppedCase):
    def test_repeated_and_made_void(self):
        self.repeat()
        dc = self.void()
        rep = verify(self.lab)
        self.assertTrue(rep["ok"], rep["errors"])
        self.assertIn(self.pl1, void_decisions(self.lab.state()))
        self.assertEqual(void_decisions(self.lab.state())[self.pl1]["id"], dc)

    def test_no_run_under_a_void_plan(self):
        self.repeat()
        self.void()
        with self.assertRaises(LabError) as cm:
            self.run_(0.1, "monthly", plan=self.pl1)
        self.assertEqual(cm.exception.rule, "L16")
        self.assertIn("is void", cm.exception.message)

    def test_the_defects_name_the_run_that_stopped(self):
        pl = self.plan(design="Two runs; the first wrote results.", analysis="Mean relative reduction.", runs=2,
                       decision=two_runs())
        rn, _ = self.run_(0.1, "monthly", plan=pl)
        with self.assertRaises(LabError) as cm:     # undecided, and no run of it stopped: as before
            self.add("decision", {"text": "t", "void": {"plan": pl, "repeated_by": self.pl1, "defects": []}},
                     by=self.human)
        self.assertEqual(cm.exception.rule, "L37")
        self.repeat()
        other = self.add("deviation", {"plan": self.pl1, "run": self.rn1, "text": "late", "reason": "later"})
        with self.assertRaises(LabError):           # written after the repeat
            self.void(defects=[other])

    def test_the_repeat_is_decided_first(self):
        self.dv1 = self.add("deviation", {"plan": self.pl1, "run": self.rn1, "text": DEFECT, "reason": "r"})
        self.pl2 = self.plan(design="The repeat.", analysis="Mean relative reduction.", runs=2, decision=two_runs())
        with self.assertRaises(LabError) as cm:
            self.void()
        self.assertIn("the repeat, is not decided", cm.exception.message)

    def test_plan_repeat_of_copies_it(self):
        from claimset.cli import build_parser
        from claimset.lab import cli as labcli
        args = build_parser().parse_args(["lab", "plan", "--lab", str(self.lab.root), "--repeat-of", self.pl1,
                                                 "--design", "The repeat."])
        copied = labcli._repeat_of(args)
        self.assertEqual(copied["runs"], 2)

    def test_the_repeats_claim_says_nothing_was_seen(self):
        self.repeat()
        self.void()
        self.status(self.h, "supported", [self.rn2, self.rn3], plan=self.pl2, why="PL2's rule on its runs.")
        out = export(self.lab)
        lim = next(x for x in out["draft"]["limitations"] if f"Lab plan {self.pl1} was made void" in x["statement"])
        self.assertIn("before it was decided", lim["statement"])
        self.assertIn(f"no run of {self.pl1} had written a result", lim["statement"])
        self.assertEqual(lim["mitigation"], "addressed")
        self.assertFalse([t for t in out["completion"] if t["where"] == f"limitations.{lim['id']}"
                          and "could have shown" in t["what"]])


if __name__ == "__main__":
    unittest.main()
