"""The lab record at v0.60: the tool writes records of the baseline and later versions only (L29); each event names the release
that wrote it (§4.1); what the tool refused or warned of is kept beside the record (§4.8); the record is pushed at
the points that must be anchored, and committed otherwise (§7.1)."""

import json
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import LAB_SPEC_VERSION, __version__  # noqa: E402
from claimset.lab import core  # noqa: E402
from claimset.lab.core import Lab, LabError  # noqa: E402


class TestOneVersion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_a_new_record_is_of_the_tools_version(self):
        lab = Lab.create(Path(self.tmp.name) / "lab", "Study")
        self.assertEqual(lab.read()[0]["body"]["lab_spec_version"], LAB_SPEC_VERSION)
        self.assertEqual(LAB_SPEC_VERSION, ".".join(__version__.split(".")[:2]))

    def test_a_record_begun_under_the_baseline_is_continued_by_a_later_tool(self):
        # the first version after the baseline: a study begun under v0.60 is carried on, by the rules of v0.60
        from unittest import mock
        with mock.patch.object(core, "LAB_SPEC_VERSION", "0.60"):
            begun = Lab.create(Path(self.tmp.name) / "begun", "Begun")
        later = Lab(begun.root)                                 # as the tool of a later version opens it
        later.append("actor", {"kind": "human", "name": "A. Researcher"}, by="AC1")
        self.assertTrue(later.state().current)
        self.assertEqual(later.read()[0]["body"]["lab_spec_version"], "0.60")
        self.assertGreater(core.version_tuple(LAB_SPEC_VERSION), (0, 60))

    def test_L29_a_record_of_an_earlier_version_is_read_and_not_written(self):
        old = Lab.create(Path(self.tmp.name) / "old", "Old", lab_spec_version="0.27")
        old.append("actor", {"kind": "human", "name": "A. Researcher"}, by="AC1")       # as its own tool wrote it
        again = Lab(old.root)                                   # as the tool opens it
        with self.assertRaises(LabError) as refused:
            again.append("actor", {"kind": "human", "name": "B. Other"}, by="AC2")
        self.assertEqual(refused.exception.rule, "L29")
        self.assertIn("claimset==0.51.4", refused.exception.message)
        self.assertEqual(len(again.read()), 2)                  # nothing was written
        self.assertEqual(core.verify_events(again.read())["errors"], [])     # and it still verifies

    def test_each_event_names_the_release_that_wrote_it(self):
        lab = Lab.create(Path(self.tmp.name) / "lab", "Study")
        actor = lab.append("actor", {"kind": "human", "name": "A. Researcher"}, by="AC1")
        self.assertEqual(actor["tool"], __version__)
        self.assertEqual(core.header_of(actor)["tool"], __version__)          # under the hash
        lab.append("actor", {"kind": "human", "name": "B. Other"}, by="AC2")
        events = lab.read()
        self.assertEqual(core.verify_events(events)["errors"], [])
        events[1] = dict(events[1], tool="9.9.9")                             # the next event's prev covers it
        self.assertTrue(core.verify_events(events)["errors"])                   # so a changed release is found

    def test_an_event_without_it_keeps_its_hash(self):
        event = {"seq": 1, "id": "L1", "type": "init", "at": "2026-01-01T00:00:00Z", "by": None, "prev": "x",
                 "content_hash": "y", "supersedes": None, "origin": None, "body": {}}
        self.assertNotIn("tool", core.header_of(event))


class TestWhoChoseTheStage(unittest.TestCase):
    """§5.3, L48: the stage a question begins in is chosen by the person who supervises, in their words, or the
    question says that nobody confirmed it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.lab = Lab.create(Path(self.tmp.name) / "lab", "Study")
        self.agent = self.lab.append("actor", {"kind": "agent", "name": "A", "models": [
            {"provider": "P", "name": "M", "version": "1"}]}, by="AC1")["id"]
        self.human = self.lab.append("actor", {"kind": "human", "name": "R", "words": "I am R."}, by=self.agent)["id"]

    def question(self, by=None, **body):
        return self.lab.append("question", dict({"text": "Does X help?", "stage": "exploration"}, **body),
                               by=by or self.agent)

    def refused(self, **body):
        with self.assertRaises(LabError) as cm:
            self.question(**body)
        self.assertEqual(cm.exception.rule, "L48", cm.exception.message)
        return cm.exception

    def test_with_the_persons_words(self):
        q = self.question(on_behalf_of=self.human, words="Explore first.")
        self.assertEqual(q["body"]["words"], "Explore first.")
        self.assertTrue(core.verify_events(self.lab.read())["ok"])
        self.question(stage="confirmation", on_behalf_of=self.human, words="We test the result of Smith (2020).")

    def test_a_person_writes_their_own_choice(self):
        self.question(by=self.human, stage="confirmation")
        self.refused(by=self.human, on_behalf_of=self.human, words="x")

    def test_a_word_is_a_persons(self):
        exc = self.refused(on_behalf_of=self.human)                 # no words
        self.assertIn("--unconfirmed", exc.message)
        self.assertIn("the stage it begins in", exc.ask)            # the question to put to the person
        self.refused(on_behalf_of=self.agent, words="Yes.")         # an agent's word is not a person's

    def test_unconfirmed_begins_in_exploration(self):
        q = self.question(unconfirmed=True)
        self.assertIs(q["body"]["unconfirmed"], True)
        self.refused(unconfirmed=True, stage="confirmation")
        self.refused(unconfirmed=True, on_behalf_of=self.human, words="x")
        self.refused(unconfirmed=False)

    def test_a_question_records_no_kind_of_work(self):
        """What a result rests on is recorded on each hypothesis and its plan, not declared for the question."""
        from claimset.cli import build_parser
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            build_parser().parse_args(["lab", "question", "Q?", "--work", "data"])
        self.assertNotIn("work", core.QUESTION_FIELDS)
        self.question()                                 # says neither: `claimset lab next` asks who chose the stage

    def test_one_form_of_a_persons_word(self):
        """L22: a person's word is their words; no event of a record of v0.60 gives `given_at` or `channel`."""
        for extra in ({"given_at": "2026-12-27T10:00:00Z"}, {"channel": "chat"}):
            with self.assertRaises(LabError) as cm:
                self.lab.append("actor", dict({"kind": "human", "name": "S", "words": "I am S."}, **extra),
                                by=self.agent)
            self.assertEqual(cm.exception.rule, "L22")

    def test_the_summary_shows_it(self):
        from claimset.lab import summary
        self.question(unconfirmed=True)
        self.question(on_behalf_of=self.human, words="Explore.")
        s = summary.build(self.lab.read())
        self.assertEqual([(q.get("chosen"), q.get("unconfirmed")) for q in s["questions"]], [(None, True), (True, None)])
        self.assertIn("Q1 [exploration, unconfirmed]", summary.render(s))


class TestPlannedTestNamesWhatItTests(unittest.TestCase):
    """L49: a confirmatory or estimation plan names its setup, and each hypothesis it names has an atom."""

    RULE = {"framework": "deterministic", "quantities": {"d": {"variable": "mean difference"}},
            "supported": "d > 0", "not_supported": "d <= 0"}
    PROOF = {"framework": "formal", "supported": "the proof is checked", "not_supported": "a step fails"}
    ATOM = {"subject": "X", "relation": "improves", "object": "Y"}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.lab = Lab.create(Path(self.tmp.name) / "lab", "Study")
        self.agent = self.lab.append("actor", {"kind": "agent", "name": "A", "models": [
            {"provider": "P", "name": "M", "version": "1"}]}, by="AC1")["id"]
        self.q = self.lab.append("question", {"text": "Does X help?", "stage": "confirmation"}, by=self.agent)["id"]
        self.term = self.lab.append("term", {"term": "X", "kind": "method", "definition": "The method."},
                                    by=self.agent)["id"]

    def hyp(self, **body):
        return self.lab.append("hypothesis", dict({"statement": "X improves Y.", "question": self.q,
                                                   "origin": "a_priori", "basis": {"kind": "brief"}}, **body),
                               by=self.agent)["id"]

    def plan(self, **body):
        return self.lab.append("plan", dict({"design": "d", "analysis": "a"}, **body), by=self.agent)["id"]

    def refused(self, **body):
        with self.assertRaises(LabError) as cm:
            self.plan(**body)
        self.assertEqual(cm.exception.rule, "L49", cm.exception.message)
        return cm.exception.message

    def test_a_test_with_its_setup_and_atom_is_planned(self):
        h = self.hyp(about=self.ATOM)
        self.plan(kind="confirmatory", hypotheses=[h], decision=self.RULE, setup={"studied": [self.term]})

    def test_a_test_without_a_setup_is_refused(self):
        h = self.hyp(about=self.ATOM)
        self.assertIn("names its setup", self.refused(kind="confirmatory", hypotheses=[h], decision=self.RULE))

    def test_a_test_of_a_hypothesis_without_an_atom_is_refused(self):
        h = self.hyp()
        message = self.refused(kind="confirmatory", hypotheses=[h], decision=self.RULE,
                               setup={"studied": [self.term]})
        self.assertIn(f"{h} has no atom", message)

    def test_an_estimate_names_its_setup(self):
        body = {"kind": "estimation", "question": self.q, "estimands": {"d": {"variable": "mean difference"}}}
        self.assertIn("names its setup", self.refused(**body))
        self.plan(**body, setup={"studied": [self.term]})

    def test_a_plan_decided_by_proof_names_neither_in_a_record_of_v060(self):
        from unittest import mock
        with mock.patch.object(core, "LAB_SPEC_VERSION", "0.60"):
            self.setUp()                                        # the same record, begun under the baseline
        self.plan(kind="confirmatory", hypotheses=[self.hyp(statement="The bound holds.")], decision=self.PROOF)

    def test_an_exploratory_plan_names_neither(self):
        self.plan(kind="exploratory")


class TestRecordTools(unittest.TestCase):
    """§10.1: the tools that keep the record's storage are top-level commands, and keep their names under
    `claimset lab`, which hooks installed earlier call."""

    def test_both_names_run_the_same_command(self):
        from claimset.cli import build_parser
        parser = build_parser()
        for tool in ("guard", "protect", "move", "anchor"):
            top = parser.parse_args([tool])
            under = parser.parse_args(["lab", tool])
            self.assertIs(top.func, under.func, tool)
            self.assertEqual((top.lab_command, under.lab_command), (tool, tool))


class TestToolLog(unittest.TestCase):
    """§4.8: `lab/tool.jsonl`, what the tool refused or warned of, beside the record and outside it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAIMSET_LAB", "CLAIMSET_ACTOR")}
        self.env.update(PYTHONPATH=str(ROOT / "src"), CLAIMSET_SEARCH="off")
        self.assertEqual(self.run_lab("init", "--title", "T").returncode, 0)
        self.assertEqual(self.run_lab("actor", "--kind", "human", "--name", "R").stdout.strip(), "AC1")
        self.log = self.dir / "lab" / "tool.jsonl"

    def run_lab(self, command, *args):
        import subprocess
        return subprocess.run([sys.executable, "-m", "claimset", "lab", command, "--lab", "lab", *args],
                              cwd=self.dir, env=self.env, capture_output=True, text=True)

    def lines(self):
        return [json.loads(x) for x in self.log.read_text(encoding="utf-8").splitlines()] if self.log.exists() else []

    def test_a_refusal_by_a_rule_leaves_one_short_line(self):
        out = self.run_lab("hypothesis", "H.", "--question", "Q9", "--by", "AC1")
        self.assertEqual(out.returncode, 1)
        self.assertIn("[L12]", out.stderr)
        (line,) = self.lines()
        self.assertEqual({k: v for k, v in line.items() if k != "at"},
                         {"kind": "refusal", "rule": "L12", "by": "AC1",
                          "command": "hypothesis --lab lab H. --question Q9 --by AC1"})
        self.assertNotIn("not an earlier event", self.log.read_text(encoding="utf-8"))     # no message text

    def test_a_command_tried_again_is_not_noted_again(self):
        for _ in range(3):
            self.run_lab("hypothesis", "H.", "--question", "Q9", "--by", "AC1")
        self.assertEqual(len(self.lines()), 1)
        self.run_lab("hypothesis", "Another.", "--question", "Q9", "--by", "AC1")
        self.assertEqual(len(self.lines()), 2)

    def test_a_usage_error_is_not_noted(self):
        self.assertNotEqual(self.run_lab("hypothesis", "--by", "AC1").returncode, 0)        # no statement
        self.assertNotEqual(self.run_lab("hypothesis", "H.", "--question", "Q9").returncode, 0)   # L8: no actor
        self.assertEqual([x["rule"] for x in self.lines()], ["L8"])                         # a rule, so noted

    def test_it_is_outside_the_record(self):
        self.run_lab("hypothesis", "H.", "--question", "Q9", "--by", "AC1")
        lab = Lab(self.dir / "lab")
        self.assertEqual([e["type"] for e in lab.read()], ["init", "actor"])
        self.assertTrue(core.verify_events(lab.read())["ok"])
        self.log.write_text("not json\n", encoding="utf-8")                # and a damaged log breaks nothing
        self.assertEqual(self.run_lab("verify").returncode, 0)
        self.assertEqual(self.run_lab("question", "Q?", "--by", "AC1").returncode, 0)

    def test_summary_gives_its_counts(self):
        self.assertIn("nothing refused", self.run_lab("summary", "--tool").stdout)
        for q in ("Q8", "Q9"):
            self.run_lab("hypothesis", "H.", "--question", q, "--by", "AC1")
        self.assertIn("refused by L12 ×2", self.run_lab("summary", "--tool").stdout)
        self.assertEqual(json.loads(self.run_lab("summary", "--tool", "--json").stdout), {"refusal": {"L12": 2}})


if __name__ == "__main__":
    unittest.main()
