"""What to do next (`claimset lab next`, and the hint after every writing command), and the harness guard: inside an
agent harness, a command written as a person is refused (lab record §4.6, as amended on 2026-11-12). From a pilot in
which smaller models stopped with work undone and recorded a run as the human (entrylib:2026.000005, C17, L6)."""

import os
import unittest
from pathlib import Path
from unittest import mock

os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests
from claimset.lab import nextstep
from claimset.lab.core import Lab

from test_lab import DECISION, TestCli, run_body, ticking_clock


def first(events):
    todo = nextstep.steps(events)
    return todo[0][0] if todo else ""


class TestSteps(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # begun under v0.22: the steps are written with a result event (§5.10)
        self.lab = Lab.create(Path(self.tmp.name) / "lab", "Study", clock=ticking_clock(), lab_spec_version="0.22")

    def add(self, etype, body, by="AC1"):
        return self.lab.append(etype, body, by=by)["id"]

    def test_the_steps_in_order_to_the_end(self):
        self.assertIn("register yourself", first(self.lab.read()))
        self.add("actor", {"kind": "agent", "name": "A", "models": [{"provider": "P", "name": "M", "version": "1"}]})
        self.assertIn("register the person", first(self.lab.read()))
        self.add("actor", {"kind": "human", "name": "R", "words": "I am R."})
        self.assertIn("agree the research question with the supervisor", first(self.lab.read()))
        q = self.add("question", {"text": "Does X help?"})
        self.assertIn("requirement of the brief", first(self.lab.read()))            # the path's step 2
        self.add("note", {"text": "Brief requirements: none beyond the question."})
        self.assertIn(f"state what you expect for {q}", first(self.lab.read()))
        h = self.add("hypothesis", {"statement": "X helps.", "question": q, "origin": "a_priori"})
        step, command = nextstep.steps(self.lab.read())[0]
        self.assertIn(f"agree the design of the test of {h} with the supervisor", step)
        self.assertIn(f"--hypotheses {h}", command)
        pl = self.add("plan", {"kind": "confirmatory", "hypotheses": [h], "design": "d", "analysis": "a",
                               "decision": DECISION, "requires_approval": True})
        step, command = nextstep.steps(self.lab.read())[0]
        self.assertIn(f"rehearse {pl} before its deciding run", step)                  # §5.7.2, *Rehearsals*
        self.assertIn(f"claimset lab run --plan {pl} --rehearse", command)
        self.add("run", run_body(plan=pl, label="exploratory"))                        # a rehearsal
        step, command = nextstep.steps(self.lab.read())[0]
        self.assertIn(f"show {pl} to AC2", step)
        self.assertIn("--on-behalf-of AC2", command)
        self.add("approval", {"target": pl, "on_behalf_of": "AC2", "words": "Approved."})
        self.assertIn(f"run the test {pl} plans", first(self.lab.read()))
        self.assertIn("code_changed_after_plan", first(self.lab.read()))      # the code commit the plan recorded
        rn = self.add("run", run_body(plan=pl, label="confirmatory"))
        self.add("result", {"run": rn, "variable": "q", "value": 1, "source": "results.json"})
        step, command = nextstep.steps(self.lab.read())[0]
        self.assertIn(f"read the verdict of {pl} and record it for {h}", step)
        self.assertIn(f"claimset lab verdict {pl}", command)
        self.assertIn(f"--plan {pl} --evidence {rn}", command)
        self.add("status", {"target": h, "to": "supported", "rationale": "the rule", "evidence": [rn], "plan": pl})
        self.assertEqual(nextstep.steps(self.lab.read()), [])
        self.assertIn("claimset lab export", nextstep.line(self.lab.read()))

    def test_a_plan_naming_a_corrected_hypothesis_plans_it(self):
        """A plan that names the correction of a hypothesis plans that hypothesis: it is not listed as unplanned."""
        self.add("actor", {"kind": "agent", "name": "A", "models": [{"provider": "P", "name": "M", "version": "1"}]})
        self.add("actor", {"kind": "human", "name": "R", "words": "I am R."})
        q = self.add("question", {"text": "Does X help?"})
        h = self.add("hypothesis", {"statement": "X helps.", "question": q, "origin": "a_priori"})
        h2 = self.lab.append("hypothesis", {"statement": "X helps on monthly data.", "question": q,
                                            "origin": "a_priori"}, by="AC1", supersedes=h)["id"]
        pl = self.add("plan", {"kind": "confirmatory", "hypotheses": [h2], "design": "d", "analysis": "a",
                               "decision": DECISION, "requires_approval": True})
        steps = [step for step, _ in nextstep.steps(self.lab.read())]
        self.assertFalse(any("agree the design" in step for step in steps), steps)
        self.assertTrue(any(f"show {pl} to AC2" in step for step in steps), steps)

    def test_the_person_is_asked_the_question_then_the_kind_of_work_then_the_stage(self):
        """The first thing asked of the person who supervises is the research question, then the kind of work that
        answers it, each kind in a few words, then the stage, where the kind leaves a choice, exploration being the
        default; the person's reply is recorded with the question, or the question says nobody confirmed it (lab
        record §5.3, L48)."""
        lab = Lab.create(Path(self.tmp.name) / "staged", "Study", clock=ticking_clock())
        lab.append("actor", {"kind": "agent", "name": "A", "models": [{"provider": "P", "name": "M", "version": "1"}]},
                   by="AC1")
        what, command = nextstep.steps(lab.read())[0]
        ask = what.index("what the research question is")
        kind = what.index("the kind of work that answers it")
        self.assertLess(ask, kind)
        self.assertLess(kind, what.index("their name and ORCID iD"))
        for k in ("data (", "review (", "proofs (", "design (", "replication (", "other ("):
            self.assertIn(k, what)
        self.assertIn("claimset lab actor --kind human", command)
        lab.append("actor", {"kind": "human", "name": "R", "words": "I am R."},
                   by="AC1")
        (what, command), (then, _) = nextstep.steps(lab.read())[:2]
        self.assertIn("draft the research question as AC2 gave it", what)
        self.assertIn("data (", what)                                   # the kind of work first
        for flag in ("--work", "--stage exploration", "--on-behalf-of AC2", "--words", "--draft"):
            self.assertIn(flag, command)
        self.assertIn("then ask AC2 the stage", then)                   # then the stage, each in a few words
        self.assertIn("exploration, the default (", then)
        self.assertIn("confirmation (", then)
        self.assertIn("both in turn (", then)
        self.assertIn("--unconfirmed", then)                            # if nobody answers

    def test_a_question_without_its_kind_of_work_is_asked_for_it_until_the_first_run(self):
        lab = Lab.create(Path(self.tmp.name) / "asked", "Study", clock=ticking_clock())
        agent = lab.append("actor", {"kind": "agent", "name": "A",
                                     "models": [{"provider": "P", "name": "M", "version": "1"}]}, by="AC1")["id"]
        human = lab.append("actor", {"kind": "human", "name": "R", "words": "I am R."}, by=agent)["id"]
        q = lab.append("question", {"text": "Q?", "stage": "exploration"}, by=agent)["id"]
        asked = [w for w, _ in nextstep.steps(lab.read()) if "has no kind of work recorded" in w]
        self.assertEqual(len(asked), 1)
        self.assertFalse(nextstep.steps(lab.read())[0][0].startswith(q))       # after the step the work is at
        lab.append("question", {"text": "Q?", "stage": "exploration", "work": "data", "on_behalf_of": human,
                                "words": "Data analysis; explore first."}, by=agent, supersedes=q)
        self.assertFalse([w for w, _ in nextstep.steps(lab.read()) if "has no kind of work recorded" in w])

    def test_the_brief_step_is_met_by_a_note_and_gone_once_runs_exist(self):
        self.add("actor", {"kind": "agent", "name": "A", "models": [{"provider": "P", "name": "M", "version": "1"}]})
        self.add("actor", {"kind": "human", "name": "R", "words": "I am R."})
        self.add("question", {"text": "Does X help?"})
        self.assertTrue(any("requirement of the brief" in w for w, _ in nextstep.steps(self.lab.read())))
        self.add("note", {"text": "Something else."})
        self.assertTrue(any("requirement of the brief" in w for w, _ in nextstep.steps(self.lab.read())))
        self.add("note", {"text": "brief: MASE on the M4 monthly series."})
        self.assertFalse(any("requirement of the brief" in w for w, _ in nextstep.steps(self.lab.read())))

    def test_each_step_is_short_and_names_where_the_skill_says_more(self):
        """Steps are short instructions, not the skill retold: each at most 520 characters."""
        self.add("actor", {"kind": "agent", "name": "A", "models": [{"provider": "P", "name": "M", "version": "1"}]})
        for what, _ in nextstep.steps(self.lab.read()):
            self.assertLessEqual(len(what), 520, what)
            self.assertIn("claimset-lab", what)

    def test_anchoring_when_set_up(self):
        self.assertIn(("anchor the record, so its time is attested", "claimset lab anchor"),
                      nextstep.steps(self.lab.read(), anchored=False))


HARNESS = {"CLAUDECODE": "1"}


class TestCommandLine(TestCli):
    def start(self):
        self.run_cli("lab", "init", "--title", "Study")
        self.run_cli("lab", "actor", "--kind", "agent", "--name", "A", "--model", "P|M|1",
                     "--record-source", "self_reported")
        self.run_cli("lab", "actor", "--kind", "human", "--name", "R", "--words", "I am R.", "--by", "AC1")

    def test_next_and_the_hint(self):
        self.start()
        code, out, _ = self.run_cli("lab", "question", "Does X help?", "--by", "AC1")
        self.assertEqual((code, out), (0, "Q1"))                 # in exploration, the default (lab record v0.25)
        self.assertTrue(self.hint.startswith("claimset: next: before any code, list in a note every requirement of "
                                             "the brief"), self.hint)
        self.run_cli("lab", "note", "Brief requirements: compare X with Y on MASE.", "--by", "AC1")
        # first, who searches the wider literature: the person, the agent or both (lab record §5.3, review protocol)
        self.assertTrue(self.hint.startswith("claimset: next: before exploring Q1, ask AC2 how the wider literature"),
                        self.hint)
        self.assertIn("claimset lab protocol --question Q1", self.hint)
        code, out, _ = self.run_cli("lab", "protocol", "--question", "Q1", "--source", "EntryLib (by the tool)",
                                    "--source", "Google Scholar (by AC2)", "--include", "studies of X", "--by", "AC1")
        self.assertEqual(code, 0)
        self.assertTrue(self.hint.startswith("claimset: next: explore Q1"), self.hint)
        self.assertIn("claimset lab stage Q1", self.hint)
        code, out, _ = self.run_cli("lab", "question", "How large is X's gain?", "--stage", "confirmation",
                                    "--by", "AC1")
        self.assertEqual((code, out), (0, "Q2"))
        code, out, _ = self.run_cli("lab", "next")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("Next: explore Q1"))
        self.assertIn("state what you expect for Q2", out)
        self.assertIn("claimset lab hypothesis", out)
        self.assertIn("--basis", out)

    def test_inside_a_harness_an_agent_writes_as_itself(self):
        self.start()
        with mock.patch.dict(os.environ, HARNESS):
            code, out, err = self.run_cli("lab", "note", "a note", "--by", "AC2")
            self.assertEqual(code, 1)
            self.assertIn("[harness] AC2 is a person", err)
            self.assertIn("--on-behalf-of AC2", err)
            self.assertEqual(self.run_cli("lab", "note", "a note", "--by", "AC1")[:2], (0, "NT1"))
        self.assertEqual(self.run_cli("lab", "note", "theirs", "--by", "AC2")[:2], (0, "NT2"))   # their own terminal


if __name__ == "__main__":
    unittest.main()


class TestOptionsExist(unittest.TestCase):
    """What the tool tells an agent to type is something the tool accepts: every option named by `claimset lab
    next`, by the lab's messages and by the skills is an option of some command."""

    #: Options of git, which the lab's own code passes to it.
    GIT = {"--name-only", "--show-toplevel", "--porcelain"}

    def options(self):
        import argparse
        from claimset.cli import build_parser
        found = set()

        def walk(parser):
            for action in parser._actions:
                found.update(action.option_strings)
                if isinstance(action, argparse._SubParsersAction):
                    for sub in action.choices.values():
                        walk(sub)
        walk(build_parser())
        return found

    def test_every_option_named_is_an_option_of_the_tool(self):
        import re
        root = Path(__file__).resolve().parent.parent
        known = self.options() | self.GIT
        files = [root / "src" / "claimset" / "lab" / f"{m}.py" for m in ("nextstep", "draft", "core", "export")]
        files += sorted((root / "skills").glob("*/*.md"))
        for path in files:
            named = set(re.findall(r"(?<![\w-])--[a-z][a-z0-9-]*[a-z0-9]", path.read_text(encoding="utf-8")))
            self.assertEqual(sorted(named - known), [], path.name)


from test_lab_export import ExportCase, rule  # noqa: E402


class TestNextAgreesWithTheRules(ExportCase):
    """The steps `next` offers and the rules of order are read from one description of what stands in the way of
    an action (`run_gaps`, `plan_gaps`, `verdict_gaps`), so a step offered is never one a rule refuses."""

    def steps(self):
        return nextstep.steps(self.lab.read(), self.agent)

    def offered(self, word):
        return [(what, command) for what, command in self.steps() if word in what]

    def assertOfferedIsNotRefused(self):
        """Every run and every verdict that `next` offers now passes the rule that would refuse it."""
        import re
        from claimset.lab.core import run_gaps, verdict_gaps
        st = self.lab.state()
        for what, command in self.steps():
            run = re.match(r"claimset lab run --plan (\S+) --by", command)
            if run:
                self.assertEqual(run_gaps(st, run.group(1)), [], what)
            verdict = re.search(r"claimset lab status (\S+) <the verdict> --plan (\S+)", command)
            if verdict:
                self.assertEqual(verdict_gaps(st, verdict.group(2), verdict.group(1)), [], what)

    def test_a_plan_of_two_runs_is_run_twice_before_its_verdict_is_read(self):
        two = rule()
        two["quantities"]["d"]["run"] = 1
        pl = self.plan(runs=2, decision=two)
        self.run_(0.1, "monthly", plan=pl)
        self.assertTrue(self.offered(f"run the test {pl}"))                 # one run made, one to make
        self.assertIn("runs still to make", self.offered(f"run the test {pl}")[0][0])
        self.assertFalse(self.offered("read the verdict"))                  # a verdict now would be refused (L17)
        self.assertOfferedIsNotRefused()
        self.run_(0.1, "monthly", plan=pl)
        self.assertFalse(self.offered(f"run the test {pl}"))                # a third run would be refused (L16)
        self.assertTrue(self.offered(f"read the verdict of {pl}"))
        self.assertOfferedIsNotRefused()

    def test_a_plan_awaiting_approval_is_approved_before_it_is_run(self):
        pl = self.plan(requires_approval=True)
        self.assertTrue(self.offered(f"show {pl}"))
        self.assertFalse(self.offered(f"run the test {pl}"))                # a run now would be refused (L23)
        self.add("approval", {"target": pl}, by=self.human)
        self.assertFalse(self.offered(f"show {pl}"))
        self.assertTrue(self.offered(f"run the test {pl}"))
        self.assertOfferedIsNotRefused()

    def test_a_hypothesis_without_its_atom_gets_one_before_its_test_is_planned(self):
        h = self.hyp("Z helps.", about=None)
        step = self.offered(f"{h} cannot be planned yet")
        self.assertTrue(step)                                               # a plan now would be refused (L49)
        self.assertIn("--subject", step[0][1])
        self.assertNotIn("--basis", step[0][1])                             # it has a basis
        self.assertFalse([w for w, _ in self.steps() if "agree the design" in w and h in w])
        self.add("hypothesis", {"statement": "Z helps.", "question": self.q, "origin": "a_priori"}, supersedes=h)
        self.assertFalse(self.offered(f"{h} cannot be planned yet"))
        self.assertTrue([w for w, _ in self.steps() if "agree the design" in w and h in w])

    def test_a_void_plan_is_not_run_and_a_decided_one_is_not_run_again(self):
        pl = self.plan()
        self.run_(0.1, "monthly", plan=pl)
        self.assertFalse(self.offered(f"run the test {pl}"))
        self.assertOfferedIsNotRefused()
