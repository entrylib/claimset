"""The lab record at v0.60: the tool writes records of its own version only (L29); each event names the release
that wrote it (§4.1); what the tool refused or warned of is kept beside the record (§4.8); the record is pushed at
the points that must be anchored, and committed otherwise (§7.1)."""

import json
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
