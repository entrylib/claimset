"""Exploration and confirmation (lab record v0.25, claimset v0.48): the stage of each question (L38), planned tests and
estimates only in confirmation (L39), the basis of a hypothesis (L40), data held out of the exploration (L41), the
flag exploration_data_reused, and what export writes of them (claimset rules 115-116; 114 withdrawn)."""

import os
import copy
import json
import sys
import unittest
from pathlib import Path

os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests
from claimset.lab import draft as _draft
from claimset.lab import nextstep
from claimset.lab.core import LabError, file_hash, plan_flags, question_stage
from claimset.lab.export import check, export
from claimset.lab.run import run_command
from claimset.validate import SCHEMA_VERSION, schema_version_tuple, validate

from test_lab import LabCase, TestCli
from test_lab_decision import FREQ, SCRIPT
from shapes import example

FORMAL = {"framework": "formal", "supported": "The proof is complete and an independent checker confirms it.",
          "not_supported": "A counterexample that no correction of the proof removes."}
WORDS = "Yes, the exploration is done: test it."


def rules(report):
    return {e["rule"] for e in report.errors}

def setUpModule():
    """These tests record proofs as plans whose rule is formal, as a record begun under v0.60 does (L50)."""
    from claimset.lab import core as _core
    global _TOOL_VERSION
    _TOOL_VERSION = _core.LAB_SPEC_VERSION
    _core.LAB_SPEC_VERSION = "0.60"


def tearDownModule():
    from claimset.lab import core as _core
    _core.LAB_SPEC_VERSION = _TOOL_VERSION



class StageCase(LabCase):
    """A record begun under v0.25 with a question in exploration (Q2) beside LabCase's question in confirmation (Q1)."""

    def setUp(self):
        super().setUp()
        self.e = self.add("question", {"text": "What does the data show?", "stage": "exploration"})
        self.script = Path(self.tmp.name) / "exp.py"
        self.script.write_text(SCRIPT)
        self.data = Path(self.tmp.name) / "seen.csv"
        self.data.write_text("a,b\n1,2\n")
        self.held = Path(self.tmp.name) / "held.csv"
        self.held.write_text("a,b\n3,4\n")

    def files(self, *paths):
        return [{"path": p.name, "hash": file_hash(p)} for p in paths]

    def move(self, q, **extra):
        body = {"question": q, "to": "confirmation", "on_behalf_of": self.human, "words": WORDS}
        body.update(extra)
        return self.add("stage", body)

    def run_(self, plan=None, exploratory=False, data=()):
        out = run_command(self.lab, self.agent, [sys.executable, str(self.script), "0.1", "0.05", "0.15", "0.01", "0"],
                          plan=plan, exploratory=exploratory, data=[str(p) for p in data] or None, echo=False,
                          cwd=self.tmp.name)
        return out["run"]["id"], [r["id"] for r in out["results"]]

    def plan(self, hyps, rule=FREQ, **extra):
        body = {"kind": "confirmatory", "hypotheses": hyps, "design": "d", "analysis": "a", "decision": rule}
        body.update(extra)
        return self.add("plan", body)


class TestLiteratureMayWait(StageCase):
    """The search of the wider literature is asked for before exploring, and may wait until the question moves to
    confirmation (lab record §10, as amended on 2026-12-10): the tool asks again then."""

    def steps(self):
        return [s for s, _ in nextstep.steps(self.lab.read())]

    def test_it_may_wait_and_is_asked_again_before_confirmation(self):
        first = next(s for s in self.steps() if s.startswith(f"before exploring {self.e}"))
        self.assertIn(f"or whether it waits until {self.e} moves to confirmation", first)
        rn, _ = self.run_()                                         # they chose to wait: exploring begins
        self.assertFalse(any(s.startswith("before exploring") for s in self.steps()))
        self.add("hypothesis", {"statement": "X helps.", "question": self.e, "prompted_by": [rn],
                                "basis": {"kind": "exploration"}})
        move = next(s for s in self.steps() if "came out of the exploration of " + self.e in s)
        self.assertIn("The search of the wider literature waited: ask now how it is searched", move)

    def test_a_recorded_protocol_is_not_asked_for_again(self):
        self.add("extension", {"name": "review", "version": "0.2"})
        self.add("protocol", {"question": self.e, "sources": ["EntryLib (by the tool)"], "include": ["X"]})
        rn, _ = self.run_()
        self.add("hypothesis", {"statement": "X helps.", "question": self.e, "prompted_by": [rn],
                                "basis": {"kind": "exploration"}})
        move = next(s for s in self.steps() if "came out of the exploration of " + self.e in s)
        self.assertNotIn("wider literature", move)


class TestL38Stages(StageCase):
    def test_a_question_gives_its_stage(self):
        self.assertRefused("L38", "question", {"text": "Q?"})
        self.assertRefused("schema", "question", {"text": "Q?", "stage": "testing"})
        self.assertEqual(question_stage(self.lab.state(), self.q), "confirmation")
        self.assertEqual(question_stage(self.lab.state(), self.e), "exploration")

    def test_a_stage_event_moves_a_question_once(self):
        sg = self.move(self.e, summary="Two candidate effects.")
        self.assertTrue(sg.startswith("SG"))
        self.assertEqual(question_stage(self.lab.state(), self.e), "confirmation")
        self.assertRefused("L38", "stage", {"question": self.e, "to": "confirmation", "on_behalf_of": self.human,
                                           "words": WORDS})                       # moved already

    def test_only_to_confirmation_and_only_from_exploration(self):
        self.assertRefused("L38", "stage", {"question": self.e, "to": "exploration", "on_behalf_of": self.human,
                                           "words": WORDS})
        self.assertRefused("L38", "stage", {"question": self.q, "to": "confirmation", "on_behalf_of": self.human,
                                           "words": WORDS})                       # began in confirmation

    def test_the_move_is_the_supervisors_word(self):
        with self.assertRaises(LabError) as cm:
            self.lab.append("stage", {"question": self.e, "to": "confirmation"}, by=self.agent)
        self.assertEqual(cm.exception.rule, "L38")
        self.assertIn("Shall I move it?", cm.exception.ask)
        self.assertRefused("L38", "stage", {"question": self.e, "to": "confirmation", "on_behalf_of": self.human})
        self.lab.append("stage", {"question": self.e, "to": "confirmation"}, by=self.human)    # a person, themselves

    def test_a_correction_keeps_the_stage_of_its_question(self):
        self.assertRefused("L38", "question", {"text": "Better worded?", "stage": "confirmation"}, supersedes=self.e)
        better = self.add("question", {"text": "Better worded?", "stage": "exploration"}, supersedes=self.e)
        self.move(self.e)
        self.assertRefused("L38", "question", {"text": "Again?", "stage": "exploration"}, supersedes=better)
        self.add("question", {"text": "Again?", "stage": "confirmation"}, supersedes=better)

    def test_records_begun_earlier_have_no_stages(self):
        from claimset.lab.core import Lab
        lab = Lab.create(Path(self.tmp.name) / "old", "Old", lab_spec_version="0.24")
        h = lab.append("actor", {"kind": "human", "name": "R"}, by="AC1")["id"]
        lab.append("question", {"text": "Q?"}, by=h)                              # no stage needed
        for body in ({"text": "Q?", "stage": "exploration"}, {"text": "Q?", "holdout": self.files(self.held)}):
            with self.assertRaises(LabError) as cm:
                lab.append("question", body, by=h)
            self.assertEqual(cm.exception.rule, "schema")
        with self.assertRaises(LabError):
            lab.append("stage", {"question": "Q1", "to": "confirmation"}, by=h)


class TestL39PlannedOnlyInConfirmation(StageCase):
    def test_a_confirmatory_plan_tests_a_question_in_confirmation(self):
        h = self.hyp("X shows.", question=self.e, basis=None)
        with self.assertRaises(LabError) as cm:
            self.plan([h])
        self.assertEqual(cm.exception.rule, "L39")
        self.assertIn("claimset lab stage", cm.exception.message)
        self.add("plan", {"kind": "exploratory", "hypotheses": [h], "design": "d", "analysis": "a"})   # allowed
        self.move(self.e)
        with self.assertRaises(LabError) as cm:          # in confirmation now, but H rests on nothing stated
            self.plan([h])
        self.assertEqual(cm.exception.rule, "L40")
        h2 = self.add("hypothesis", {"statement": "X shows.", "question": self.e, "origin": "a_priori",
                                     "basis": {"kind": "theory", "text": "Derived from the model."}}, supersedes=h)
        self.plan([h2])

    def test_a_plan_decided_by_proof_is_exempt(self):
        h = self.hyp("The bound holds.", question=self.e, basis=None)
        self.plan([h], rule=FORMAL)                      # a derivation is often how a study explores

    def test_an_estimation_plan_answers_a_question_in_confirmation(self):
        body = {"kind": "estimation", "question": self.e, "design": "d", "analysis": "a",
                "estimands": {"d": {"variable": "mean difference"}}}
        self.assertRefused("L39", "plan", body)
        self.move(self.e)
        self.add("plan", body)


class TestL40Basis(StageCase):
    def test_a_hypothesis_in_confirmation_says_what_it_rests_on(self):
        self.assertRefused("L40", "hypothesis", {"statement": "X.", "question": self.q, "origin": "a_priori"})
        for basis in ({"kind": "literature", "ref": "10.1016/j.ijforecast.2006.03.001"}, {"kind": "supervisor"},
                      {"kind": "other", "text": "A pilot in another lab."}, {"kind": "brief", "text": "The task."},
                      {"kind": "review", "ref": "entrylib:2026.000001@v1/RV1.c2"}):
            self.add("hypothesis", {"statement": "X.", "question": self.q, "origin": "a_priori", "basis": basis})
        self.add("hypothesis", {"statement": "Y.", "question": self.e, "origin": "a_priori"})   # a candidate

    def test_the_form_of_a_basis(self):
        base = {"statement": "X.", "question": self.q, "origin": "a_priori"}
        for basis in ("literature", {}, {"kind": "hunch"}, {"kind": "other"}, {"kind": "theory", "ref": ""},
                      {"kind": "theory", "why": "w"}, {"kind": "literature", "ref": "SR9"}):
            self.assertRefused("L40", "hypothesis", dict(base, basis=basis))
        nt = self.add("note", {"text": "A derivation."})
        self.add("hypothesis", dict(base, basis={"kind": "theory", "ref": nt}))
        self.add("hypothesis", dict(base, basis={"kind": "literature", "ref": "B4"}))    # not a record ID

    def test_the_origin_is_derived_from_the_basis(self):
        """Where a hypothesis comes from is said once, by basis.kind; the tool writes origin from it (§5.4)."""
        rn, _ = self.run_()
        base = {"statement": "X.", "question": self.q}

        def origin(h):
            return self.lab.state().get(h)["body"]["origin"]
        h1 = self.lab.append("hypothesis", dict(base, origin="a_priori", prompted_by=[rn],
                                                basis={"kind": "exploration"}), by=self.agent)["id"]
        self.assertEqual(origin(h1), "from_exploration")
        h2 = self.lab.append("hypothesis", dict(base, origin="from_exploration", prompted_by=[rn],
                                                basis={"kind": "brief"}), by=self.agent)["id"]
        self.assertEqual(origin(h2), "a_priori")
        h3 = self.lab.append("hypothesis", dict(base, basis={"kind": "literature", "ref": "doi:10.1/x"}),
                             by=self.agent)["id"]                                  # origin may be left out
        self.assertEqual(origin(h3), "a_priori")
        h4 = self.lab.append("hypothesis", dict(base, origin="from_exploration", prompted_by=[rn]),
                             by=self.agent)["id"]                                  # the basis it implies
        self.assertEqual(self.lab.state().get(h4)["body"]["basis"], {"kind": "exploration"})
        self.assertRefused("schema", "hypothesis", dict(base, basis={"kind": "exploration"}))   # says what suggested it
        d = _draft.add(self.lab, "plan", "hypothesis", dict(base, origin="a_priori", prompted_by=[rn],
                                                         basis={"kind": "exploration"}), self.agent)[0]
        self.assertEqual(d["body"]["origin"], "from_exploration")
        from claimset.lab.core import verify_events
        self.assertEqual(verify_events(self.lab.read())["errors"], [])                 # replayed, as written

    def test_records_begun_earlier_keep_origin_as_given(self):
        from claimset.lab.core import Lab
        lab = Lab.create(Path(self.tmp.name) / "old", "Old", lab_spec_version="0.24")
        h = lab.append("actor", {"kind": "human", "name": "R"}, by="AC1")["id"]
        q = lab.append("question", {"text": "Q?"}, by=h)["id"]
        nt = lab.append("note", {"text": "pilot"}, by=h)["id"]
        hy = lab.append("hypothesis", {"statement": "X.", "question": q, "origin": "from_exploration",
                                       "prompted_by": [nt]}, by=h)["id"]
        self.assertNotIn("basis", lab.state().get(hy)["body"])

    def test_another_basis_meets_rule_l31(self):
        self.run_()
        base = {"statement": "X.", "question": self.q, "origin": "a_priori"}
        self.assertRefused("L31", "hypothesis", base)
        self.assertRefused("L31", "hypothesis", {"statement": "Y.", "question": self.e, "origin": "a_priori"})
        self.add("hypothesis", dict(base, basis={"kind": "supervisor", "text": "Their prior work."}))


class TestL41HeldOut(StageCase):
    def test_no_exploratory_run_reads_held_out_data(self):
        q = self.add("question", {"text": "Does it hold on new data?", "stage": "exploration",
                                  "holdout": self.files(self.held)})
        self.assertEqual(q, "Q3")
        with self.assertRaises(LabError) as cm:
            self.run_(data=[self.held])
        self.assertEqual(cm.exception.rule, "L41")
        self.run_(data=[self.data])

    def test_data_already_explored_cannot_be_held_out(self):
        self.run_(data=[self.data])
        self.assertRefused("L41", "question", {"text": "Q?", "stage": "exploration",
                                               "holdout": self.files(self.data)})
        self.assertRefused("schema", "question", {"text": "Q?", "stage": "exploration", "holdout": [{"path": "x"}]})


class TestExplorationDataReused(StageCase):
    def explored(self, data=(), **question):
        q = self.add("question", dict({"text": "What is there?", "stage": "exploration"}, **question))
        rn, _ = self.run_(data=data)
        h = self.add("hypothesis", {"statement": "X helps.", "question": q, "origin": "from_exploration",
                                    "prompted_by": [rn], "basis": {"kind": "exploration"}})
        self.move(q)
        return h

    def flags(self, pl):
        st = self.lab.state()
        pv, runs = st.deciding_runs(pl)
        return plan_flags(st, pv, runs)

    def test_a_test_on_the_data_the_exploration_saw_is_flagged(self):
        h = self.explored(data=[self.data])
        pl = self.plan([h])
        self.run_(plan=pl, data=[self.data])
        self.assertIn("exploration_data_reused", self.flags(pl))

    def test_a_test_on_held_out_data_is_not(self):
        h = self.explored(data=[self.data], holdout=self.files(self.held))
        pl = self.plan([h])
        self.run_(plan=pl, data=[self.held])
        self.assertNotIn("exploration_data_reused", self.flags(pl))

    def test_new_data_said_in_the_plan_is_not(self):
        h = self.explored(data=[self.data])
        pl = self.plan([h], new_data="A second sample, collected after the exploration.")
        self.run_(plan=pl, data=[self.data])
        self.assertNotIn("exploration_data_reused", self.flags(pl))

    def test_a_hypothesis_from_elsewhere_is_not(self):
        h = self.hyp("X helps.")
        pl = self.plan([h])
        self.run_(plan=pl, data=[self.data])
        self.assertNotIn("exploration_data_reused", self.flags(pl))


class TestExport(StageCase):
    def test_claims_and_questions_carry_their_stages(self):
        h = self.hyp("X helps.", basis={"kind": "literature", "ref": "10.1016/j.ijforecast.2006.03.001"})
        pl = self.plan([h])
        _, rs = self.run_(plan=pl)
        self.add("status", {"target": h, "to": "supported", "rationale": "r", "evidence": rs, "plan": pl,
                            "rule": "supported"})
        rn, _ = self.run_()
        c = self.add("hypothesis", {"statement": "Y differs.", "question": self.e, "origin": "from_exploration",
                                    "prompted_by": [rn], "basis": {"kind": "exploration"}})
        self.add("status", {"target": c, "to": "inconclusive", "rationale": "seen once", "evidence": [rn]})
        sg = self.move(self.e)
        out = export(self.lab)["draft"]
        self.assertEqual(out["schema_version"], SCHEMA_VERSION)
        by_h = {cl["hypothesis"]["lab_event"]: cl for cl in out["claims"] if cl.get("hypothesis")}
        self.assertFalse(any("stage" in cl for cl in out["claims"]))   # the stage is the question's, written once
        self.assertEqual(by_h[h]["hypothesis"]["basis"], {"kind": "literature",
                                                          "ref": "10.1016/j.ijforecast.2006.03.001"})
        self.assertEqual(by_h[c]["hypothesis"]["basis"], {"kind": "exploration"})
        stages = {s["question"]: s for s in out["study"]["exploration"]["stages"]}
        self.assertEqual(stages[self.q]["stage"], "confirmation")
        self.assertEqual(stages[self.e]["since"], self.lab.state().get(sg)["at"])
        self.assertEqual(stages[self.e]["since_anchor"], "none")
        self.assertFalse(rules(validate(out)) & {"114", "115", "116"})
        done = copy.deepcopy(out)
        next(cl for cl in done["claims"] if cl.get("hypothesis", {}).get("lab_event") == c)["hypothesis"]["basis"] = \
            {"kind": "theory"}
        self.assertTrue(any(".hypothesis" in m for m in check(self.lab, done)))

    def test_a_review_basis_names_no_comment(self):
        """Claimset v0.48 §3.3.3: the comment a test answers is its plan's `addresses`; the basis names none, and the
        completion list names a comment the plan does not address."""
        h = self.hyp("X helps.", basis={"kind": "review", "ref": "entrylib:2026.000001@v1/RV1.c2"})
        pl = self.plan([h])
        _, rs = self.run_(plan=pl)
        self.add("status", {"target": h, "to": "supported", "rationale": "r", "evidence": rs, "plan": pl,
                            "rule": "supported"})
        res = export(self.lab)
        claim = next(cl for cl in res["draft"]["claims"] if cl.get("hypothesis", {}).get("lab_event") == h)
        self.assertEqual(claim["hypothesis"]["basis"], {"kind": "review"})
        self.assertIn("RV1.c2", json.dumps(res["completion"]))
        self.assertNotIn("115", rules(validate(res["draft"])))

    def test_records_begun_earlier_list_their_questions_without_stages(self):
        """A record begun before v0.25 has no stages: export lists its questions in `stages` by their IDs alone,
        which is where claimset v0.48 counts them (§3.1.1)."""
        from claimset.lab.core import Lab
        lab = Lab.create(Path(self.tmp.name) / "old", "Old", lab_spec_version="0.24")
        h = lab.append("actor", {"kind": "human", "name": "R"}, by="AC1")["id"]
        q = lab.append("question", {"text": "Q?"}, by=h)["id"]
        lab.append("hypothesis", {"statement": "X.", "question": q, "origin": "a_priori"}, by=h)
        out = export(lab)["draft"]
        self.assertEqual(out["study"]["exploration"]["stages"], [{"question": q}])
        self.assertNotIn("116", {e["rule"] for e in validate(out).errors})
        self.assertFalse(any("stage" in c for c in out["claims"]))


class TestNextAndDrafts(StageCase):
    def test_next_asks_to_move_a_question_whose_exploration_suggests_a_hypothesis(self):
        rn, _ = self.run_()
        self.add("hypothesis", {"statement": "X helps.", "question": self.e, "origin": "from_exploration",
                                "prompted_by": [rn], "basis": {"kind": "exploration"}})
        todo = [w for w, _ in nextstep.steps(self.lab.read(), self.agent)]
        self.assertTrue(any(f"whether {self.e} moves to confirmation" in w for w in todo), todo)

    def test_the_draft_groups_the_questions_by_stage(self):
        q = _draft.add(self.lab, "plan", "question", {"text": "Does X help?", "stage": "exploration"}, self.agent,
                       None)[0]["id"]
        q2 = _draft.add(self.lab, "plan", "question", {"text": "How large is X's gain?", "stage": "confirmation"},
                        self.agent, None)[0]["id"]
        _draft.add(self.lab, "plan", "hypothesis", {"statement": "X's gain exceeds 5%.", "question": q2,
                                                    "origin": "a_priori", "basis": {"kind": "brief"}}, self.agent, None)
        text = _draft.render(self.lab, "plan", self.agent)
        self.assertIn("Stages proposed, to confirm or change in one reply:", text)
        self.assertLess(text.index("  exploration"), text.index("  confirmation"))
        self.assertIn(f"{q2} How large is X's gain? (rests on", text)
        self.assertIn(f"{q}  Question (exploration): Does X help?", text)
        with self.assertRaises(LabError) as cm:              # a drafted hypothesis is checked as if recorded
            _draft.add(self.lab, "plan", "hypothesis", {"statement": "X helps.", "question": q2,
                                                        "origin": "a_priori"}, self.agent, None)
        self.assertEqual(cm.exception.rule, "L40")


class TestCommandLine(TestCli):
    def test_the_path_through_the_stages(self):
        self.run_cli("lab", "init", "--title", "Study")
        self.run_cli("lab", "actor", "--kind", "human", "--name", "R")
        self.run_cli("lab", "actor", "--kind", "agent", "--name", "A", "--model", "P|M|1", "--by", "AC1")
        self.assertEqual(self.run_cli("lab", "question", "What is there?", "--by", "AC2")[:2], (0, "Q1"))
        self.run_cli("lab", "note", "pilot", "--by", "AC2")
        code, _, err = self.run_cli("lab", "hypothesis", "X helps.", "--question", "Q1", "--from-exploration",
                                    "--prompted-by", "NT1", "--by", "AC2")
        self.assertEqual(code, 1)                        # one input says where a hypothesis comes from: its basis
        self.assertIn("--basis exploration", err)
        code, out, _ = self.run_cli("lab", "hypothesis", "X helps.", "--question", "Q1", "--basis", "exploration",
                                    "--prompted-by", "NT1", "--by", "AC2")
        self.assertEqual((code, out), (0, "H1"))
        from claimset.lab.core import Lab
        state = Lab(Path(self.tmp.name) / "lab").state()
        self.assertEqual(state.get("Q1")["body"]["stage"], "exploration")
        self.assertEqual(state.get("H1")["body"]["basis"], {"kind": "exploration"})
        self.assertEqual(state.get("H1")["body"]["origin"], "from_exploration")
        plan = ("lab", "plan", "--kind", "confirmatory", "--hypotheses", "H1", "--design", "d", "--analysis", "a",
                "--framework", "deterministic", "--quantity", "d=mean difference", "--supported", "d > 0",
                "--not-supported", "d < 0", "--new-data", "seeds 100-199", "--by", "AC2")
        code, _, err = self.run_cli(*plan)
        self.assertEqual(code, 1)
        self.assertIn("[L39]", err)
        self.assertIn("claimset: ask:", err)
        code, _, err = self.run_cli("lab", "stage", "Q1", "--by", "AC2")
        self.assertEqual(code, 1)
        self.assertIn("[L38]", err)
        code, out, _ = self.run_cli("lab", "stage", "Q1", "--summary", "One candidate.", "--on-behalf-of", "AC1",
                                    "--words", WORDS, "--by", "AC2")
        self.assertEqual((code, out), (0, "SG1"))
        self.assertEqual(self.run_cli(*plan)[:2], (0, "PL1"))
        code, out, _ = self.run_cli("lab", "hypothesis", "Y helps.", "--question", "Q1", "--basis", "other",
                                    "--basis-text", "A colleague's unpublished pilot.", "--by", "AC2")
        self.assertEqual((code, out), (0, "H2"))
        code, _, err = self.run_cli("lab", "hypothesis", "Z.", "--question", "Q1", "--basis-ref", "SR1",
                                    "--by", "AC2")
        self.assertEqual(code, 1)
        self.assertIn("--basis", err)
        held = Path(self.tmp.name) / "held.csv"
        held.write_text("a\n1\n")
        code, out, _ = self.run_cli("lab", "question", "Does it hold?", "--stage", "confirmation", "--holdout",
                                    str(held), "--by", "AC2")
        self.assertEqual((code, out), (0, "Q2"))
        self.assertEqual(Lab(Path(self.tmp.name) / "lab").state().get("Q2")["body"]["holdout"][0]["hash"],
                         file_hash(held))
        code, out, _ = self.run_cli("lab", "summary")
        self.assertIn("Q1 [confirmation]: What is there?", out)


class TestClaimsetRules(unittest.TestCase):
    """Rules 115-116 of claimset v0.48: a hypothesis's basis, the stages of the questions (114 was withdrawn)."""

    def doc(self):
        d = example("submission-from-lab.json")
        self.assertGreaterEqual(schema_version_tuple(d["schema_version"]), (0, 48))
        return d

    def claim(self, d):
        return next(c for c in d["claims"] if c.get("hypothesis"))

    def test_rule_114_was_withdrawn_a_claim_gives_no_stage(self):
        d = self.doc()
        self.claim(d)["stage"] = "testing"                  # not a field of a claim: the stage is the question's
        self.assertNotIn("114", rules(validate(d)))

    def test_rule_115_a_hypothesis_basis(self):
        for ok in ({"kind": "literature", "ref": "B1"}, {"kind": "other", "text": "A pilot."}, {"kind": "exploration"},
                   {"kind": "review"}):
            d = self.doc()
            self.claim(d)["hypothesis"]["basis"] = ok
            self.assertNotIn("115", rules(validate(d)), ok)
        for bad in ("literature", {"kind": "hunch"}, {"kind": "other"}, {"kind": "theory", "ref": ""},
                    {"kind": "theory", "why": "w"}, {"kind": "review", "ref": "entrylib:2026.000001@v1/RV1.c2"}):
            d = self.doc()
            self.claim(d)["hypothesis"]["basis"] = bad
            self.assertIn("115", rules(validate(d)), bad)

    def test_rule_116_the_stages_of_the_questions(self):
        good = [{"question": "Q1", "stage": "exploration", "since": "2026-12-01T09:12:00Z"},
                {"question": "Q2", "stage": "confirmation", "since": "2026-12-05T14:03:00Z",
                 "since_anchor": "git_remote"}]
        d = self.doc()
        d["study"]["exploration"]["stages"] = good
        self.assertNotIn("116", rules(validate(d)))
        for bad in ([], "Q1", [dict(good[0], stage="testing")], [good[0], good[0]], [dict(good[0], since="Monday")],
                    [{k: v for k, v in good[1].items() if k != "since_anchor"}], [dict(good[0], note="n")]):
            d = self.doc()
            d["study"]["exploration"]["stages"] = bad
            self.assertIn("116", rules(validate(d)), bad)

    def test_a_file_of_v047_is_checked_by_its_own_rules(self):
        d = self.doc()
        d["schema_version"] = "0.47"
        self.claim(d)["hypothesis"]["basis"] = {"kind": "nonsense"}     # not a field of v0.47: not checked by rule 115
        self.assertNotIn("115", rules(validate(d)))


if __name__ == "__main__":
    unittest.main()
