"""Study branches (lab record spec v0.7 §3, §3.4, §4.5, §7.1, rule L20): the record lives on claimset/<study>,
checked out at claimset/<study>/, committed and pushed after every command, never merged with code."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests
from claimset import cli
from claimset.lab import anchor as anchor_mod
from claimset.lab import guard, record
from claimset.lab.core import Lab, header_hash, verify

from test_lab_protect import HAVE_GIT, git, make_repo
from shapes import with_plans, ATOM, PART, studied  # noqa: E402

SCRIPT = "import json, os\njson.dump([{'quantity': 'q', 'value': 1.5}], open(os.environ['CLAIMSET_RESULTS'], 'w'))\n"


@unittest.skipUnless(HAVE_GIT, "git is not installed")
class StudyRepo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.top = Path(self.tmp.name).resolve() / "pkg"
        self.top.mkdir()
        self.remote = make_repo(self.top)
        (self.top / "R").mkdir()
        (self.top / "R" / "f.R").write_text("f <- function() 1\n", encoding="utf-8")
        (self.top / ".Rbuildignore").write_text("^\\.git$\n", encoding="utf-8")
        git("add", "-A", cwd=self.top)
        git("commit", "-qm", "code", cwd=self.top)
        git("push", "-q", "origin", "HEAD:refs/heads/master", cwd=self.top)
        self.old_cwd = os.getcwd()
        self.old_env = {k: os.environ.pop(k, None) for k in ("CLAIMSET_LAB", "CLAIMSET_STUDY", "CLAIMSET_ACTOR")}
        os.chdir(self.top)

    def tearDown(self):
        os.chdir(self.old_cwd)
        for k, v in self.old_env.items():
            if v is not None:
                os.environ[k] = v
            else:
                os.environ.pop(k, None)
        self.tmp.cleanup()

    def cli(self, *args):
        from shapes import named
        args = named(self, args)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(args))
        return code, out.getvalue().strip(), err.getvalue().strip()

    def remote_log(self, study):
        show = subprocess.run(["git", "show", f"refs/heads/claimset/{study}:lab/lab.jsonl"], cwd=self.remote,
                              capture_output=True, text=True)
        return [json.loads(l) for l in show.stdout.splitlines() if l.strip()]

    def new_study(self, name="alpha"):
        code, out, err = self.cli("setup", "--study", name, "--title", "Study " + name)
        self.assertEqual(code, 0, err)
        code, out, err = self.cli("lab", "actor", "--kind", "human", "--name", "R", "--study", name)
        self.assertEqual(code, 0, err)
        self.pushed(name)               # the tests begin from a record that is on the remote
        return Lab(self.top / "claimset" / name / "lab")

    def pushed(self, name="alpha"):
        """Push the study branch now (`claimset anchor`): between the points that must be anchored (a plan, a move
        to confirmation, export) the tool commits and does not push (lab record §7.1)."""
        code, _, err = self.cli("anchor", "--study", name)
        self.assertEqual(code, 0, err)


class TestSetup(StudyRepo):
    def test_a_new_study_gets_its_own_branch_and_checkout(self):
        lab = self.new_study()
        self.assertEqual(record.branch_of(self.top / "claimset" / "alpha"), "claimset/alpha")
        self.assertEqual(lab.state().study, "alpha")
        self.assertIn("/claimset/", (self.top / ".gitignore").read_text())
        self.assertIn("^claimset$", (self.top / ".Rbuildignore").read_text())
        self.assertIn("^claimset-code$", (self.top / ".Rbuildignore").read_text())
        # the code checkout does not see the record, and the study branch shares no history with the code
        status = git("status", "--porcelain", cwd=self.top)
        self.assertNotIn("claimset/", status)
        out = subprocess.run(["git", "merge-base", "refs/heads/master", "refs/heads/claimset/alpha"], cwd=self.top,
                             capture_output=True, text=True)
        self.assertEqual((out.returncode, out.stderr), (1, ""))           # no common ancestor, and no error
        # every command that writes is committed; the branch is pushed at the points that must be anchored
        self.assertEqual([e["id"] for e in self.remote_log("alpha")], ["INIT", "AC1"])
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        self.assertEqual(self.cli("lab", "question", "Q?", "--stage", "confirmation")[0], 0)
        self.assertEqual(git("status", "--porcelain", cwd=self.top / "claimset" / "alpha"), "")     # committed
        self.assertEqual([e["id"] for e in self.remote_log("alpha")], ["INIT", "AC1"])              # not pushed
        self.assertIn("1 commits not pushed", self.cli("studies")[1])
        self.pushed()
        self.assertEqual([e["id"] for e in self.remote_log("alpha")], ["INIT", "AC1", "Q1"])
        self.assertTrue(verify(lab)["ok"])
        self.assertEqual(anchor_mod.read_anchors(lab)[-1]["receipt"]["branch"], "claimset/alpha")

    def test_init_in_a_repository_makes_a_study_branch(self):
        code, out, err = self.cli("lab", "init", "--study", "beta", "--title", "B")
        self.assertEqual(code, 0, err)
        self.assertIn("on branch claimset/beta", out)
        self.assertEqual(record.branch_of(self.top / "claimset" / "beta"), "claimset/beta")

    def test_a_fresh_clone_attaches_every_study(self):
        self.new_study("alpha")
        self.new_study("beta")
        clone = Path(self.tmp.name) / "clone"
        git("clone", "-q", str(self.remote), str(clone), cwd=Path(self.tmp.name))
        os.chdir(clone)
        code, out, err = self.cli("setup")
        self.assertEqual(code, 0, err)
        self.assertIn("alpha: attached", out)
        self.assertIn("beta: attached", out)
        self.assertTrue((clone / "claimset" / "beta" / "lab" / "lab.jsonl").exists())
        code, out, _ = self.cli("studies")
        self.assertIn("alpha: 2 events", out)
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        self.assertEqual(self.cli("lab", "question", "Q?", "--stage", "confirmation", "--study", "beta")[0], 0)
        self.pushed("beta")
        self.assertEqual([e["id"] for e in self.remote_log("beta")][-1], "Q1")

    def test_setup_and_studies_say_what_to_do_next(self):
        """`claimset setup` ends with the new study's next step, and `claimset studies`, which agents' harnesses run at
        the start of a session, gives each study's: the agent is led by the record, not by the skill alone."""
        code, out, _ = self.cli("studies")
        self.assertIn("claimset setup --study NAME", out)
        code, out, err = self.cli("setup", "--study", "alpha", "--title", "Study alpha")
        self.assertEqual(code, 0, err)
        self.assertIn("claimset: next: register yourself as the agent", err)
        code, out, _ = self.cli("studies")
        self.assertIn("alpha: ", out)
        self.assertIn("  next: register yourself as the agent", out)
        self.assertIn("Run `claimset lab next`", out)

    def test_ci_workflow(self):
        code, out, _ = self.cli("setup", "--ci")
        self.assertEqual(code, 0)
        text = (self.top / ".github" / "workflows" / "claimset-study-branches.yml").read_text()
        self.assertIn("--first-parent --max-parents=0", text)
        self.assertIn("^claimset/", text)


class TestRuns(StudyRepo):
    def test_the_run_pins_its_code_commit(self):
        lab = self.new_study()
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        git("checkout", "-q", "-b", "experiment", cwd=self.top)
        (self.top / "claimset-code").mkdir()
        (self.top / "claimset-code" / "s.py").write_text(SCRIPT, encoding="utf-8")
        git("add", "-A", cwd=self.top)
        git("commit", "-qm", "study script", cwd=self.top)
        code_commit = git("rev-parse", "HEAD", cwd=self.top)
        code, out, err = self.cli("lab", "run", "--", sys.executable, "claimset-code/s.py")
        self.assertEqual(code, 0, err)
        self.pushed()                   # an exploratory run is committed; the next push carries its code commit
        run = [e for e in lab.read() if e["type"] == "run"][0]
        self.assertEqual(run["body"]["code_version"], code_commit)
        self.assertFalse(run["body"]["dirty"])
        parents = git("rev-list", "--parents", "-n", "1", "refs/heads/claimset/alpha", cwd=self.top).split()[1:]
        self.assertIn(code_commit, parents)
        # the code branch goes away (a squash merge, a deleted branch): the remote still has the commit
        git("checkout", "-q", "master", cwd=self.top)
        git("branch", "-q", "-D", "experiment", cwd=self.top)
        out = subprocess.run(["git", "cat-file", "-e", f"{code_commit}^{{commit}}"], cwd=self.remote)
        self.assertEqual(out.returncode, 0)
        reach = subprocess.run(["git", "merge-base", "--is-ancestor", code_commit, "refs/heads/claimset/alpha"], cwd=self.remote)
        self.assertEqual(reach.returncode, 0)
        self.assertTrue(verify(lab, remote=True)["ok"], verify(lab, remote=True)["errors"])

    def test_runs_start_from_the_code_checkout(self):
        self.new_study()
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        os.chdir(self.top / "claimset" / "alpha")
        code, _, err = self.cli("lab", "run", "--", sys.executable, "-c", "print(1)")
        self.assertEqual(code, 1)
        self.assertIn("[L20]", err)



def _sha256_supported():
    with tempfile.TemporaryDirectory() as tmp:
        return subprocess.run(["git", "init", "-q", "--object-format=sha256", tmp], capture_output=True).returncode == 0


class Sha256(StudyRepo):
    """A repository in Git's SHA-256 object format (git 2.29 and later), whose hashes have 64 hexadecimal digits: the
    record is set up, committed, pushed, anchored and verified there as in a SHA-1 repository. Setting up a study
    failed there until 0.50.6, which wrote out the empty tree's SHA-1 hash instead of asking git for it."""

    def setUp(self):
        if not _sha256_supported():
            self.skipTest("this git cannot make SHA-256 repositories")
        self.old_hash = os.environ.get("GIT_DEFAULT_HASH")
        os.environ["GIT_DEFAULT_HASH"] = "sha256"           # every repository the test makes, the remote too
        super().setUp()
        self.assertEqual(git("rev-parse", "--show-object-format", cwd=self.top), "sha256")

    def tearDown(self):
        super().tearDown()
        if self.old_hash is None:
            os.environ.pop("GIT_DEFAULT_HASH", None)
        else:
            os.environ["GIT_DEFAULT_HASH"] = self.old_hash


class TestSetupSha256(Sha256, TestSetup):
    pass


class TestRunsSha256(Sha256, TestRuns):
    def test_the_run_pins_its_code_commit(self):
        super().test_the_run_pins_its_code_commit()
        lab = Lab(self.top / "claimset" / "alpha" / "lab")
        run = [e for e in lab.read() if e["type"] == "run"][0]
        self.assertEqual(len(run["body"]["code_version"]), 64)


class TestKeptApart(StudyRepo):
    def test_a_lab_in_the_code_checkout_is_not_written(self):
        lab = Lab.create(self.top / "claimset" / "gamma" / "lab", "G")
        lab.append("actor", {"kind": "human", "name": "R"}, by="AC1")
        code, _, err = self.cli("lab", "question", "Q?", "--stage", "confirmation", "--study", "gamma", "--by", "AC1")
        self.assertEqual(code, 1)
        self.assertIn("[L20]", err)
        self.assertIn("--adopt", err)
        self.assertEqual(self.cli("lab", "summary", "--study", "gamma")[0], 0)        # reading is fine

    def test_adopting_a_study_from_the_code_branch(self):
        lab = Lab.create(self.top / "claimset" / "gamma" / "lab", "G")
        human = lab.append("actor", {"kind": "human", "name": "R"}, by="AC1")["id"]
        lab.append("question", {"text": "Q?", "stage": "exploration"}, by=human)
        anchor_mod.save_config(lab, {"anchor": {"service": "git_remote", "remote": "origin"}})
        old_anchor = anchor_mod.anchor(lab)                                  # a record anchored the old way
        (self.top / "claimset" / "gamma" / "code").mkdir()
        (self.top / "claimset" / "gamma" / "code" / "proto.py").write_text("print(1)\n", encoding="utf-8")
        (self.top / "claimset" / "gamma" / "gamma.claimset.json").write_text("{}\n", encoding="utf-8")
        git("add", "-f", "-A", cwd=self.top)
        git("commit", "-qm", "study on the code branch (the old way)", cwd=self.top)
        code_commit = git("rev-parse", "HEAD", cwd=self.top)
        code, out, err = self.cli("setup", "--study", "gamma", "--adopt")
        self.assertEqual(code, 1)
        self.assertIn("--by", err)
        code, out, err = self.cli("setup", "--study", "gamma", "--adopt", "--by", human)
        self.assertEqual(code, 0, err)
        study = self.top / "claimset" / "gamma"
        self.assertEqual(record.branch_of(study), "claimset/gamma")
        self.assertTrue((study / "gamma.claimset.json").exists())
        self.assertFalse((study / "code").exists())
        self.assertTrue((self.top / "claimset-code" / "gamma" / "proto.py").exists())
        moved = Lab(study / "lab")
        last = moved.read()[-1]
        self.assertEqual(last["type"], "relocation")
        self.assertEqual(last["body"]["branch"], "claimset/gamma")
        self.assertEqual(last["body"]["moved"], [{"from": "claimset/gamma/code", "to": "claimset-code/gamma"}])
        reach = subprocess.run(["git", "merge-base", "--is-ancestor", code_commit, "refs/heads/claimset/gamma"], cwd=self.remote)
        self.assertEqual(reach.returncode, 0)
        staged = git("status", "--porcelain", cwd=self.top)
        self.assertIn("D  claimset/gamma/lab/lab.jsonl", staged)
        self.assertIn("R  claimset/gamma/code/proto.py -> claimset-code/gamma/proto.py", staged)
        # the record goes on; the old receipts are checked on their own branch
        self.assertEqual(self.cli("lab", "question", "Q2?", "--stage", "confirmation", "--study", "gamma", "--by", human)[0], 0)
        rep = verify(moved, remote=True)
        self.assertTrue(rep["ok"], rep["errors"])
        self.assertEqual(anchor_mod.read_anchors(moved)[0]["receipt"]["branch"], old_anchor["receipt"]["branch"])

    def test_adopting_a_paper_without_a_lab(self):
        folder = self.top / "claimset" / "delta"
        (folder / "code").mkdir(parents=True)
        (folder / "code" / "kl.py").write_text("print(1)\n", encoding="utf-8")
        (folder / "delta.claimset.json").write_text("{}\n", encoding="utf-8")
        git("add", "-f", "-A", cwd=self.top)
        git("commit", "-qm", "a paper written before any record", cwd=self.top)
        code, _, err = self.cli("setup", "--study", "delta", "--adopt")
        self.assertIn("--title", err)
        code, out, err = self.cli("setup", "--study", "delta", "--adopt", "--title", "Delta")
        self.assertEqual(code, 0, err)
        self.assertIn("began a lab record", out)
        lab = Lab(folder / "lab")
        self.assertEqual([e["type"] for e in lab.read()], ["init"])
        self.assertTrue((folder / "delta.claimset.json").exists())
        self.assertTrue((self.top / "claimset-code" / "delta" / "kl.py").exists())
        self.assertEqual([e["id"] for e in self.remote_log("delta")], ["INIT"])

    def test_guard_keeps_study_branches_and_code_apart(self):
        def bash(command):
            return guard.decide({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.top)})
        for command in ("git merge claimset/alpha", "git pull origin claimset/alpha", "git rebase claimset/alpha",
                        "git checkout claimset/alpha", "git switch origin/claimset/alpha",
                        "git push -f origin claimset/alpha", "git push origin --delete claimset/alpha",
                        "git push origin :claimset/alpha", "git branch -D claimset/alpha",
                        "git add -f claimset/alpha/lab"):
            self.assertIsNotNone(bash(command), command)
        for command in ("git merge feature", "git push origin master", "git checkout -b feature",
                        "git log claimset/alpha", "git diff master claimset/alpha -- lab"):
            self.assertIsNone(bash(command), command)

    def test_session_start_hook_shows_the_studies(self):
        cfg = guard.claude_code_config("claimset lab guard")
        self.assertEqual(cfg["hooks"]["SessionStart"][0]["hooks"][0]["command"], "claimset studies")


class TestAnchorPoints(StudyRepo):
    """Lab record §7.1 (v0.60): every command that writes is committed to the study branch; the branch is pushed at
    the points whose time matters: when the study is set up, when a plan is recorded, when a question moves to
    confirmation, before a deciding run, at export, and by `claimset anchor`."""

    def setUp(self):
        super().setUp()
        self.lab = self.new_study()                             # setup pushed; so did the helper
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        self.study = self.top / "claimset" / "alpha"

    def ids(self):
        return [e["id"] for e in self.remote_log("alpha")]

    def add(self, etype, body, by="AC1"):
        """One event, then what every command does after writing (record.save)."""
        before = len(self.lab.read())
        event = self.lab.append(etype, body, by=by)
        record.save(self.lab, before)
        return event["id"]

    def planned(self):
        q = self.add("question", {"text": "Q?", "stage": "confirmation"})
        h = self.add("hypothesis", {"statement": "X improves Y.", "question": q, "origin": "a_priori",
                                    "basis": {"kind": "brief"}, "about": dict(ATOM)})
        return q, h, {"kind": "confirmatory", "hypotheses": [h], "design": "d", "analysis": "a",
                      "decision": DECISION, "setup": {"studied": [self.add("term", dict(PART))]}}

    def test_setup_pushes_the_new_study(self):
        code, _, err = self.cli("setup", "--study", "beta", "--title", "B")
        self.assertEqual(code, 0, err)
        self.assertEqual([e["id"] for e in self.remote_log("beta")], ["INIT"])

    def test_a_note_is_committed_and_not_pushed(self):
        self.assertEqual(self.cli("lab", "note", "One.")[0], 0)
        self.assertEqual(git("status", "--porcelain", cwd=self.study), "")
        self.assertEqual(self.ids(), ["INIT", "AC1"])
        self.assertEqual(record.unpushed(self.lab), 1)
        self.assertTrue(verify(self.lab)["ok"])

    def test_a_plan_is_pushed_with_what_came_before_it(self):
        q, h, plan = self.planned()
        self.assertEqual(self.ids(), ["INIT", "AC1"])               # the question and the hypothesis wait
        pl = self.add("plan", plan)
        self.assertEqual(self.ids(), ["INIT", "AC1", q, h, plan["setup"]["studied"][0], pl])
        self.assertEqual(record.unpushed(self.lab), 0)
        self.assertTrue(anchor_mod.covered(self.lab, self.lab.read()[-1]))
        self.assertTrue(verify(self.lab, remote=True)["ok"], verify(self.lab, remote=True)["errors"])

    def test_a_move_to_confirmation_is_pushed(self):
        q = self.add("question", {"text": "Q?", "stage": "exploration"})
        self.assertNotIn(q, self.ids())
        sg = self.add("stage", {"question": q, "to": "confirmation", "summary": "Found a pattern."})
        self.assertEqual(self.ids()[-2:], [q, sg])

    def test_next_asks_for_an_anchor_only_when_a_plan_or_a_stage_is_not_covered(self):
        from claimset.lab import cli as lab_cli
        self.assertEqual(self.cli("lab", "note", "One.")[0], 0)
        self.assertTrue(lab_cli._anchored(self.lab, self.lab.read()))        # nothing that must be anchored
        q, h, plan = self.planned()
        self.lab.append("plan", plan, by="AC1")                              # written, and not yet saved
        self.assertFalse(lab_cli._anchored(self.lab, self.lab.read()))
        record.save(self.lab, len(self.lab.read()) - 1)
        self.assertTrue(lab_cli._anchored(self.lab, self.lab.read()))

    def test_a_push_that_failed_is_made_with_the_next_command(self):
        q, h, plan = self.planned()
        away = self.remote.with_name(self.remote.name + "-away")
        self.remote.rename(away)                                    # the host cannot be reached
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            pl = self.add("plan", plan)
        self.assertIn("not pushed", err.getvalue())
        away.rename(self.remote)
        self.assertNotIn(pl, self.ids())
        self.assertEqual(self.cli("lab", "note", "After.")[0], 0)   # not an anchor point: the push is owed
        self.assertEqual(self.ids()[-2], pl)
        self.assertEqual(record.unpushed(self.lab), 0)
        self.assertEqual(self.cli("lab", "note", "Later.")[0], 0)   # and nothing is owed after it
        self.assertEqual(record.unpushed(self.lab), 1)

    def test_a_long_stretch_without_a_push_is_nudged(self):
        self.assertIsNone(record.push_nudge(self.lab, always=True))
        hint = ""
        for i in range(record.NUDGE_AFTER):
            code, _, hint = self.cli("lab", "note", f"Note {i}.")
            self.assertEqual(code, 0)
            if i < record.NUDGE_AFTER - 1:
                self.assertNotIn("on this machine only", hint)
        self.assertIn(f"{record.NUDGE_AFTER} commits of this study are on this machine only", hint)
        self.assertIn("claimset anchor", hint)
        code, _, hint = self.cli("lab", "note", "One more.")                # said once per stretch of twenty
        self.assertNotIn("on this machine only", hint)
        self.assertIn("claimset anchor", self.cli("lab", "next")[1])        # and `next` lists it from then on
        self.assertEqual(self.cli("anchor")[0], 0)
        self.assertIsNone(record.push_nudge(self.lab, always=True))
        self.assertNotIn("on this machine only", self.cli("lab", "next")[1])

    def test_anchor_pushes_at_any_time(self):
        self.assertEqual(self.cli("lab", "note", "One.")[0], 0)
        self.assertEqual(self.cli("anchor")[0], 0)
        self.assertEqual(record.unpushed(self.lab), 0)
        self.assertEqual(len(self.ids()), 3)


DECISION = {"framework": "deterministic", "quantities": {"q": {"variable": "q"}},
            "supported": "q > 0", "not_supported": "q < 0"}


class TestCleanCheckout(StudyRepo):
    """Lab record v0.15 §7.1: a command leaves the study checkout clean. The receipt of push n is kept in the
    checkout's git directory and committed with push n+1; the newest one is derived from the remote."""

    def status(self, study="alpha"):
        return git("status", "--porcelain", "--ignored", cwd=self.top / "claimset" / study)

    def committed_receipts(self, rev="HEAD", study="alpha", cwd=None):
        out = subprocess.run(["git", "show", f"{rev}:lab/anchors.jsonl"], cwd=cwd or self.top / "claimset" / study,
                             capture_output=True, text=True)
        return [json.loads(l)["receipt"]["commit"] for l in out.stdout.splitlines() if l.strip()]

    def script(self):
        (self.top / "claimset-code").mkdir(exist_ok=True)
        (self.top / "claimset-code" / "s.py").write_text(SCRIPT, encoding="utf-8")
        git("add", "-A", cwd=self.top)
        git("commit", "-qm", "study script", cwd=self.top)

    def test_note_run_and_anchor_leave_the_checkout_clean(self):
        lab = self.new_study()
        self.assertEqual(self.status(), "")
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        self.script()
        for args in (("lab", "note", "An observation."),
                     ("lab", "run", "--", sys.executable, "claimset-code/s.py"),
                     ("lab", "anchor"),
                     ("lab", "anchor")):                         # nothing new: no commit, no second receipt
            code, _, err = self.cli(*args)
            self.assertEqual(code, 0, err)
            self.assertEqual(self.status(), "", args)
        self.assertTrue(verify(lab)["ok"], verify(lab)["errors"])
        self.assertTrue(verify(lab, remote=True)["ok"], verify(lab, remote=True)["errors"])

    def test_capture_leaves_the_checkout_clean(self):
        """Lab record v0.19 §5.20: a public source's files are committed with its event; a private source's
        files and the pseudonym salt are kept out of git, and the record holds their hashes."""
        self.new_study()
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        page = Path(self.tmp.name) / "thread.html"
        page.write_text("<p>Please add an Arrange for command.</p>", encoding="utf-8")
        own = Path(self.tmp.name) / "notes.txt"
        own.write_text("The study's own notes.", encoding="utf-8")
        code, _, err = self.cli("lab", "capture", str(page), "--uri", "https://musescore.org/en/node/42911",
                                "--author", "jojo")
        self.assertEqual(code, 0, err)
        code, _, err = self.cli("lab", "capture", str(own), "--own", "--licence", "CC-BY-4.0")
        self.assertEqual(code, 0, err)
        study = self.top / "claimset" / "alpha"
        self.assertEqual(git("status", "--porcelain", cwd=study), "")
        self.assertEqual(self.status(), "!! lab/private/")                 # ignored, not a change
        tracked = git("ls-files", "lab", cwd=study).split()
        self.assertEqual([t for t in tracked if "sources" in t or "private" in t or "salt" in t],
                         ["lab/sources/SR2/notes.txt"])
        self.assertTrue((study / "lab" / "private" / "sources" / "SR1" / "thread.html").is_file())
        self.assertTrue((study / "lab" / "private" / "pseudonym-salt").is_file())
        page_hash = git("show", "HEAD:lab/lab.jsonl", cwd=study)
        self.assertIn('"role":"original"', page_hash.replace(" ", ""))

    def test_a_repository_without_the_remote_is_told_so_plainly(self):
        git("remote", "remove", "origin", cwd=self.top)
        code, out, err = self.cli("setup", "--study", "pilot", "--title", "Pilot")
        self.assertEqual(code, 0, err)                      # the record is still created and committed
        self.assertIn("has no git remote named 'origin'", err)
        self.assertIn("git remote add origin <URL>", err)
        self.assertIn("--desk", err)
        self.assertNotIn("fatal:", err)                     # not git's own error, nor a guess about a sandbox
        self.assertNotIn("sandbox", err)
        self.assertIn("claimset: ask: Your project has no online git repository", err)   # the person decides

    def test_a_refusal_the_person_decides_carries_their_question(self):
        self.cli("setup", "--study", "pilot", "--title", "Pilot")
        self.cli("lab", "actor", "--kind", "agent", "--name", "Agent", "--label", "research",
                 "--model", "P|M|1|m-1", "--record-source", "self_reported")
        code, out, err = self.cli("lab", "actor", "--kind", "human", "--name", "A. Researcher", "--by", "AC1")
        self.assertEqual(code, 1)
        self.assertIn("ERROR [L28]", err)                   # for the agent: the rule and the command
        self.assertIn("claimset: ask: To add you to the study's record I need your name", err)
        code, out, err = self.cli("lab", "question", "Does A beat B?", "--stage", "confirmation", "--by", "AC9")
        self.assertIn("ERROR [L8]", err)                    # the agent's own slip: nothing to ask anyone
        self.assertNotIn("claimset: ask:", err)

    def test_the_receipt_of_each_push_is_in_the_next_commit(self):
        lab = self.new_study()
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        for text in ("One.", "Two."):
            self.assertEqual(self.cli("lab", "note", text)[0], 0)
            self.pushed()
        study = self.top / "claimset" / "alpha"
        head, previous = git("rev-parse", "HEAD", "HEAD^", cwd=study).split()
        self.assertIn(previous, self.committed_receipts())
        self.assertNotIn(head, self.committed_receipts())        # a commit cannot hold its own receipt
        pending = [json.loads(l) for l in record.pending(lab)]
        self.assertEqual([a["receipt"]["commit"] for a in pending], [head])
        anchors = anchor_mod.read_anchors(lab)
        self.assertEqual(anchors[-1]["receipt"]["commit"], head)
        self.assertEqual(anchors[-1]["seq"], lab.read()[-1]["seq"])
        self.assertNotIn("derived", anchors[-1])

    def test_a_fresh_clone_derives_the_newest_receipt(self):
        lab = self.new_study()
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        self.assertEqual(self.cli("lab", "note", "One.")[0], 0)
        self.pushed()
        head = git("rev-parse", "HEAD", cwd=self.top / "claimset" / "alpha")
        clone = Path(self.tmp.name) / "clone"
        git("clone", "-q", str(self.remote), str(clone), cwd=Path(self.tmp.name))
        os.chdir(clone)
        self.assertEqual(self.cli("setup")[0], 0)
        other = Lab(clone / "claimset" / "alpha" / "lab")
        newest = anchor_mod.read_anchors(other)[-1]
        self.assertEqual((newest["receipt"]["commit"], newest["seq"], newest["derived"]),
                         (head, lab.read()[-1]["seq"], True))
        self.assertTrue(verify(other)["ok"], verify(other)["errors"])
        self.assertTrue(verify(other, remote=True)["ok"], verify(other, remote=True)["errors"])
        self.assertEqual(self.cli("lab", "note", "From the clone.", "--study", "alpha")[0], 0)
        self.pushed()
        self.assertEqual(git("status", "--porcelain", "--ignored", cwd=clone / "claimset" / "alpha"), "")
        on_remote = self.committed_receipts("refs/heads/claimset/alpha", cwd=self.remote)
        self.assertIn(head, on_remote)                           # the derived receipt is committed by the clone
        self.assertEqual(len(on_remote), len(set(on_remote)))

    def test_export_anchors_the_plan_and_pins_the_record(self):
        from claimset.lab.export import export
        from claimset.lab.run import run_command
        code, _, err = self.cli("setup", "--study", "alpha", "--title", "A", "--repository", "https://github.com/o/r")
        self.assertEqual(code, 0, err)
        lab = Lab(self.top / "claimset" / "alpha" / "lab")

        def add(etype, body, by):
            before = len(lab.read())
            eid = lab.append(etype, body, by=by)["id"]
            record.save(lab, before, push_now=True)         # pushed each time, as `claimset anchor` would
            return eid
        human = add("actor", {"kind": "human", "name": "R", "orcid": "0000-0000-0000-0000"}, "AC1")
        agent = add("actor", {"kind": "agent", "name": "A", "models": [{"provider": "P", "name": "M",
                                                                       "version": "1"}]}, human)
        q = add("question", {"text": "Q?", "stage": "confirmation"}, agent)
        h = add("hypothesis", {"statement": "X improves Y.", "question": q, "origin": "a_priori",
                               "basis": {"kind": "brief"}, "about": dict(ATOM)}, agent)
        pl = add("plan", {"kind": "confirmatory", "hypotheses": [h], "design": "d", "analysis": "a",
                          "decision": DECISION, "setup": {"studied": [add("term", dict(PART), agent)]}}, agent)
        self.script()
        before = len(lab.read())
        out = run_command(lab, agent, [sys.executable, "claimset-code/s.py"], plan=pl, echo=False, cwd=self.top)
        record.save(lab, before, push_now=True)
        add("status", {"target": h, "to": "supported", "rationale": "r", "plan": pl,
                       "evidence": [r["id"] for r in out["results"]]}, agent)
        self.assertEqual(self.status(), "")
        draft = export(lab)["draft"]
        claim = next(c for c in with_plans(draft)["claims"] if c.get("hypothesis", {}).get("lab_event") == h)
        self.assertEqual(claim["planned_at_anchor"], "git_remote")
        head = git("rev-parse", "HEAD", cwd=self.top / "claimset" / "alpha")
        self.assertEqual(draft["artefacts"][-1]["uri"], f"https://github.com/o/r/blob/{head}/lab/lab.jsonl")

    def test_a_checkout_left_dirty_by_an_earlier_tool_is_migrated(self):
        lab = self.new_study()
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        self.assertEqual(self.cli("lab", "note", "One.")[0], 0)
        self.pushed()
        # as tools before v0.15 left it: the receipt of the last push written into anchors.jsonl, uncommitted
        pending = record.pending(lab)
        record._pending_path(lab).unlink()
        with open(lab.root / "anchors.jsonl", "a", encoding="utf-8") as fh:
            fh.write(pending[-1] + "\n")
        self.assertIn("anchors.jsonl", self.status())
        self.assertTrue(verify(lab)["ok"])
        code, _, err = self.cli("lab", "anchor")                 # nothing new to record: the migration alone
        self.assertEqual(code, 0, err)
        self.assertEqual(self.status(), "")
        self.assertEqual(git("log", "-1", "--format=%s", "HEAD", cwd=self.top / "claimset" / "alpha"),
                         "claimset lab: commit anchor receipts (lab record v0.15)")
        self.assertEqual(self.remote_log("alpha")[-1]["id"], lab.read()[-1]["id"])
        self.assertTrue(verify(lab, remote=True)["ok"], verify(lab, remote=True)["errors"])


class TestCommitMessages(StudyRepo):
    """A commit of the study branch says what changed: the events added, and every other file of the study folder by
    its path, never a bare "update" (a claimset completed beside the record was committed as "claimset lab: update",
    over and over, as it changed)."""

    def subject(self, name="alpha"):
        return git("log", "-1", "--format=%s", cwd=self.top / "claimset" / name)

    def test_events_and_other_files_are_named(self):
        lab = self.new_study()
        (self.top / "claimset" / "alpha" / "alpha.claimset.json").write_text("{}", encoding="utf-8")
        before = len(lab.read())
        lab.append("question", {"text": "Q?", "stage": "exploration"}, by="AC1")
        record.save(lab, before)
        self.assertRegex(self.subject(), r"^claimset lab: seq \d+-\d+ \(Q1\); alpha\.claimset\.json$")

    def test_a_file_alone_is_named(self):
        lab = self.new_study()
        (self.top / "claimset" / "alpha" / "files").mkdir()
        (self.top / "claimset" / "alpha" / "files" / "results.csv").write_text("a\n", encoding="utf-8")
        (self.top / "claimset" / "alpha" / "alpha.claimset.json").write_text("{}", encoding="utf-8")
        record.save(lab, len(lab.read()))
        self.assertEqual(self.subject(), "claimset lab: alpha.claimset.json, files/results.csv")

    def test_many_files_are_counted(self):
        from claimset.lab.record import described
        paths = ["lab/lab.jsonl", "lab/anchors.jsonl", "lab/runs/RN3/stdout.txt", "lab/runs/RN3/results.json",
                 "a.json", "b.txt", "c.csv", "d.md", "e.json"]
        self.assertEqual(described(paths), "lab/runs/RN3, a.json, b.txt, c.csv and 2 more")


class TestConcurrentWriters(StudyRepo):
    """Lab record v0.15 §7.1: a receipt names the heads of the commit it was pushed with, not of the working tree,
    where another writer may have appended meanwhile; receipts that earlier tools made in that race are reported
    as warnings by verify --remote, not as L14 errors."""

    def two_writers(self):
        lab = self.new_study()
        agent = lab.append("actor", {"kind": "agent", "name": "A",
                                     "models": [{"provider": "P", "name": "M", "version": "1"}]}, by="AC1")["id"]
        lab.start_agent(agent)
        lab.append("note", {"text": "The agent's first note."}, by=agent)
        record.save(lab, len(lab.read()) - 1)
        # writer 1 (the human) records a note and commits; writer 2 (the agent) appends before writer 1 pushes
        lab.append("note", {"text": "The human's note."}, by="AC1")
        c = record.commit(lab, "writer 1")
        lab.append("note", {"text": "The agent's second note, not in writer 1's commit."}, by=agent)
        return lab, agent, c

    def test_a_receipt_names_the_heads_of_its_commit(self):
        lab, agent, c = self.two_writers()
        entry = record.push(lab)                                 # writer 1 pushes
        self.assertEqual(entry["receipt"]["commit"], c)
        self.assertEqual(entry["agents"][agent]["seq"], 1)       # not 2: the second note is not in the commit
        self.assertEqual(len(lab.read_agent(agent)), 2)
        self.assertEqual(entry["seq"], lab.read()[-1]["seq"])
        record.save(lab, len(lab.read()))                        # writer 2 commits and pushes its note
        rep = verify(lab, remote=True)
        self.assertTrue(rep["ok"], rep["errors"])
        self.assertEqual(rep["warnings"], [])

    def test_a_receipt_made_in_the_race_is_a_warning(self):
        lab, agent, c = self.two_writers()
        record.push(lab)
        # the receipt as tools before this fix wrote it: the agent head read from the working tree
        p = record._pending_path(lab)
        raced = json.loads(record.pending(lab)[-1])
        raced["agents"][agent] = {"seq": 2, "head_hash": header_hash(lab.read_agent(agent)[-1])}
        p.write_text(json.dumps(raced, separators=(",", ":")) + "\n", encoding="utf-8")
        record.save(lab, len(lab.read()), push_now=True)         # writer 2 commits its note (and the receipt)
        rep = verify(lab, remote=True)
        self.assertTrue(rep["ok"], rep["errors"])
        self.assertEqual(len(rep["warnings"]), 1)
        w = rep["warnings"][0]
        self.assertEqual((w["rule"], w["log"], w["seq"]), ("L14", f"agents/{agent}.jsonl", 2))
        self.assertIn("another writer appended", w["message"])
        self.assertIn(c[:12], w["message"])
        code, out, _ = self.cli("lab", "verify", "--remote", "--study", "alpha")
        self.assertEqual(code, 0)
        self.assertIn("WARNING [L14]", out)

    def test_a_named_event_no_commit_holds_is_still_an_error(self):
        lab, agent, c = self.two_writers()
        record.push(lab)
        p = record._pending_path(lab)
        bad = json.loads(record.pending(lab)[-1])
        bad["agents"][agent] = {"seq": 3, "head_hash": "sha256:" + "0" * 64}
        p.write_text(json.dumps(bad, separators=(",", ":")) + "\n", encoding="utf-8")
        record.save(lab, len(lab.read()))
        rep = verify(lab, remote=True)
        self.assertFalse(rep["ok"])
        self.assertTrue(any(e["rule"] == "L14" and "events were removed" in e["message"] for e in rep["errors"]))
        self.assertEqual(rep["warnings"], [])


class TestDeskMode(StudyRepo):
    """Lab record v0.18 §7.1: desk mode keeps the hash chain and plan-before-test, commits every command on the
    study branch, pushes nothing, and says so in the export."""

    def desk_study(self):
        code, out, err = self.cli("setup", "--study", "desk", "--title", "Forum scan", "--desk")
        self.assertEqual(code, 0, err)
        code, out, err = self.cli("lab", "actor", "--kind", "human", "--name", "R", "--study", "desk")
        self.assertEqual(code, 0, err)
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        return Lab(self.top / "claimset" / "desk" / "lab")

    def on_remote(self):
        return subprocess.run(["git", "ls-remote", "--heads", str(self.remote), "claimset/desk"],
                              capture_output=True, text=True).stdout.strip()

    def test_commits_without_pushing_and_allows_confirmatory_runs(self):
        from claimset.lab.export import export
        from claimset.lab.run import run_command
        lab = self.desk_study()
        self.assertEqual(self.cli("lab", "note", "A note.", "--study", "desk")[0], 0)
        study = self.top / "claimset" / "desk"
        self.assertEqual(git("status", "--porcelain", "--ignored", cwd=study), "")
        self.assertEqual(self.on_remote(), "")                                     # nothing pushed
        self.assertGreaterEqual(int(git("rev-list", "--count", "HEAD", cwd=study)), 3)
        before = len(lab.read())
        q = lab.append("question", {"text": "Q?", "stage": "confirmation"}, by="AC1")["id"]
        h = lab.append("hypothesis", {"statement": "X.", "question": q, "origin": "a_priori",
                                      "basis": {"kind": "brief"}, "about": dict(ATOM)}, by="AC1")["id"]
        pl = lab.append("plan", {"kind": "confirmatory", "hypotheses": [h], "design": "d", "analysis": "a",
                                 "decision": {"framework": "qualitative", "supported": "s", "not_supported": "n"},
                                 "setup": studied(lab, "AC1")},
                        by="AC1")["id"]
        record.save(lab, before)
        (self.top / "noop.py").write_text("pass\n")
        out = run_command(lab, "AC1", [sys.executable, "noop.py"], plan=pl, echo=False, cwd=self.top)
        self.assertEqual(out["run"]["body"]["label"], "confirmatory")             # no anchor is required
        record.save(lab, before)
        self.assertEqual(git("status", "--porcelain", "--ignored", cwd=study), "")
        lab.append("status", {"target": h, "to": "inconclusive", "rationale": "r", "plan": pl, "rule": "neither",
                              "evidence": [out["run"]["id"]]}, by="AC1")
        draft = export(lab)["draft"]
        claim = next(c for c in with_plans(draft)["claims"] if c.get("hypothesis", {}).get("lab_event") == h)
        self.assertEqual(claim["planned_at_anchor"], "none")
        art = next(a for a in draft["artefacts"] if a["kind"] == "lab_record")
        self.assertIn("desk mode", art["description"])
        self.assertTrue(verify(lab)["ok"], verify(lab)["errors"])
        code, _, err = self.cli("lab", "anchor", "--study", "desk")
        self.assertNotEqual(code, 0)
        self.assertIn("desk mode", err)
        code, out, _ = self.cli("studies")
        self.assertIn("desk mode: committed, not pushed or anchored", out)

    def test_a_remote_given_later_starts_anchoring(self):
        lab = self.desk_study()
        self.assertEqual(self.cli("lab", "note", "A note.", "--study", "desk")[0], 0)
        code, out, err = self.cli("setup", "--study", "desk")                     # no --remote: stays in desk mode
        self.assertEqual((code, self.on_remote()), (0, ""), err)
        code, out, err = self.cli("setup", "--study", "desk", "--remote", "origin")
        self.assertEqual(code, 0, err)
        self.assertIn("now pushed to origin", out)
        self.assertNotEqual(self.on_remote(), "")
        self.assertFalse(record.desk(lab))
        self.assertEqual(self.cli("lab", "note", "Anchored now.", "--study", "desk")[0], 0)
        self.assertTrue(verify(lab, remote=True)["ok"], verify(lab, remote=True)["errors"])


if __name__ == "__main__":
    unittest.main()
