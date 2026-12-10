"""A spent hold-out (lab record v0.26 as amended on 2026-12-10, §5.3, §5.7.5, rule L41, §9): data a question holds out
of its exploration are spent once every plan that reads them is decided. Exploratory runs may then read them, as
"exploration on a spent hold-out", and from the first such run no confirmatory run reads them again. The flag
`holdout_used_elsewhere` counts only runs made before the test, and not the runs of a plan made void and repeated by
the plan it flags.

From a study whose follow-up (does a fifth setting continue the trend?) was refused on the test set of its confirmed
results, and had to run on an older, smaller test set that could not be compared with them."""

import contextlib
import io
import sys
import unittest

from claimset.lab import summary
from claimset.lab.core import LabError, file_hash, plan_flags, spent_holdouts
from claimset.lab.export import export
from claimset.lab.run import run_command

from test_lab_stages import StageCase

WORDS = "Yes: the defect made the runs meaningless; void it."


class SpentCase(StageCase):
    """Q3, in confirmation, holds out `held.csv`; PL1 tests H1 on it."""

    def setUp(self):
        super().setUp()
        self.q3 = self.add("question", {"text": "Does it hold on the test set?", "stage": "confirmation",
                                        "holdout": self.files(self.held)})
        self.h1 = self.hyp("X helps on the test set.", question=self.q3)
        self.pl1 = self.plan([self.h1], holdout=self.files(self.held))

    def flags(self, pl):
        st = self.lab.state()
        pv, runs = st.deciding_runs(pl)
        return plan_flags(st, pv, runs)


class TestSpent(SpentCase):
    def test_spent_once_every_plan_that_reads_it_is_decided(self):
        self.assertEqual(spent_holdouts(self.lab.state()), {})
        with self.assertRaises(LabError) as cm:                  # before the test: L41, as ever
            self.run_(exploratory=True, data=[self.held])
        self.assertEqual(cm.exception.rule, "L41")
        self.assertIn("until it is spent", cm.exception.message)
        self.run_(plan=self.pl1, data=[self.held])
        self.assertEqual(spent_holdouts(self.lab.state()), {file_hash(self.held): [self.pl1]})
        rn, _ = self.run_(exploratory=True, data=[self.held])   # the follow-up, on the same data
        self.assertTrue(rn.startswith("RN"))

    def test_not_while_another_plan_that_reads_it_is_undecided(self):
        self.run_(plan=self.pl1, data=[self.held])
        h2 = self.hyp("Z helps on the test set.", question=self.q3)
        self.plan([h2], holdout=self.files(self.held))
        self.assertEqual(spent_holdouts(self.lab.state()), {})
        with self.assertRaises(LabError) as cm:
            self.run_(exploratory=True, data=[self.held])
        self.assertEqual(cm.exception.rule, "L41")

    def test_no_confirmatory_run_reads_it_after_an_exploratory_one(self):
        self.run_(plan=self.pl1, data=[self.held])
        h2 = self.hyp("Z helps on the test set.", question=self.q3)
        pl2 = self.plan([h2])                                    # declares nothing: written while it was spent
        rn, _ = self.run_(exploratory=True, data=[self.held])
        with self.assertRaises(LabError) as cm:
            self.run_(plan=pl2, data=[self.held])
        self.assertEqual(cm.exception.rule, "L41")
        self.assertIn(f"exploratory run {rn}", cm.exception.message)
        self.assertIn("a repeat included", cm.exception.message)
        self.run_(plan=pl2, data=[self.data])                   # other data: as ever

    def test_a_correction_of_the_question_keeps_its_hold_out(self):
        self.run_(plan=self.pl1, data=[self.held])
        self.run_(exploratory=True, data=[self.held])
        self.add("question", {"text": "Does it hold on the test set, worded better?", "stage": "confirmation",
                              "holdout": self.files(self.held)}, supersedes=self.q3)
        self.assertRefused("L41", "question", {"text": "A new question.", "stage": "exploration",
                                               "holdout": self.files(self.held)})

    def test_the_tool_says_so(self):
        self.run_(plan=self.pl1, data=[self.held])
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            run_command(self.lab, self.agent, [sys.executable, str(self.script), "0.1", "0.05", "0.15", "0.01"],
                        exploratory=True, data=[str(self.held)], echo=True, cwd=self.tmp.name)
        said = err.getvalue()
        self.assertIn("exploration on a spent hold-out", said)
        self.assertIn(f"test set of {self.pl1}", said)
        self.assertIn("no confirmatory run reads it", said)
        s = summary.build(self.lab.read())
        self.assertEqual([x["plans"] for x in s["spent_holdouts"]], [[self.pl1]])
        self.assertTrue(s["spent_holdouts"][0]["explored_by"])
        self.assertIn("Spent hold-out: held.csv", summary.render(s))


class TestFlag(SpentCase):
    def test_an_exploratory_run_after_the_test_does_not_flag_it(self):
        self.run_(plan=self.pl1, data=[self.held])
        self.run_(exploratory=True, data=[self.held])
        self.assertNotIn("holdout_used_elsewhere", self.flags(self.pl1))

    def test_a_run_before_the_test_does(self):
        other = self.plan([self.hyp("Y helps.")])               # another test reads PL1's hold-out first
        self.run_(plan=other, data=[self.held])
        self.run_(plan=self.pl1, data=[self.held])
        self.assertIn("holdout_used_elsewhere", self.flags(self.pl1))

    def test_not_the_runs_of_the_plan_it_repeats(self):
        rn1, _ = self.run_(plan=self.pl1, data=[self.held])
        dv = self.add("deviation", {"plan": self.pl1, "run": rn1, "text": "The script read the wrong column.",
                                    "reason": "A defect."})
        pl2 = self.add("plan", {"kind": "confirmatory", "hypotheses": [self.h1], "design": "d, the column fixed",
                                "analysis": "a", "decision": self.lab.state().latest(self.pl1)["body"]["decision"],
                                "holdout": self.files(self.held)})
        self.run_(plan=pl2, data=[self.held])
        self.assertIn("holdout_used_elsewhere", self.flags(pl2))   # PL1's run read it, and PL1 still stands
        self.add("decision", {"text": "The wrong column made PL1's run meaningless.",
                              "void": {"plan": self.pl1, "repeated_by": pl2, "defects": [dv]},
                              "on_behalf_of": self.human, "words": WORDS})
        self.assertNotIn("holdout_used_elsewhere", self.flags(pl2))


class TestExport(SpentCase):
    def test_the_follow_up_says_where_it_was_found(self):
        rn, rs = self.run_(plan=self.pl1, data=[self.held])
        self.add("status", {"target": self.h1, "to": "supported", "rationale": "r", "evidence": rs,
                            "plan": self.pl1})
        rn2, rs2 = self.run_(exploratory=True, data=[self.held])
        h2 = self.add("hypothesis", {"statement": "A fifth setting continues the trend.", "question": self.q3,
                                     "origin": "from_exploration", "prompted_by": [rn2],
                                     "basis": {"kind": "exploration"}})
        rn3, _ = self.run_(exploratory=True, data=[self.held])  # L6: not the run that prompted it
        self.add("status", {"target": h2, "to": "supported", "rationale": "The fifth setting continues it.",
                            "evidence": [rn3]})
        out = export(self.lab)
        lim = [x for x in out["draft"]["limitations"] if x["statement"].startswith("Exploration on a spent hold-out")]
        self.assertEqual(len(lim), 1, out["draft"]["limitations"])
        self.assertIn(f"test set of plan {self.pl1} (hypotheses {self.h1})", lim[0]["statement"])
        self.assertIn(f"lab run {rn3} read held.csv", lim[0]["statement"])
        self.assertIn("it confirms nothing", lim[0]["statement"])
        claim = next(c for c in out["draft"]["claims"] if c["id"] in lim[0]["affects"])
        self.assertEqual(claim["hypothesis"]["lab_event"], h2)


if __name__ == "__main__":
    unittest.main()
