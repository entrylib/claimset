"""EntryLib's good practice for planning a study: the copy the package carries, and `claimset guide study-planning`."""

import os
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import bundle  # noqa: E402

_spec = importlib.util.spec_from_file_location("sync_study_planning", ROOT / "tools" / "sync_study_planning.py")
sync = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sync)


def run(*args, script=None):
    cmd = [sys.executable, str(script)] if script else [sys.executable, "-m", "claimset"]
    env = {"PYTHONPATH": str(ROOT / "src")}
    return subprocess.run(cmd + list(args), capture_output=True, text=True, env=env)


class TestCopy(unittest.TestCase):
    def test_copy_matches_its_source_record(self):
        self.assertEqual(sync.check(), [], msg="edit the guides in entrylib/study-planning and copy them again with "
                                               "tools/sync_study_planning.py")

    def test_source_names_a_commit_and_the_licence_is_carried(self):
        source = json.loads((sync.DEST / "SOURCE.json").read_text(encoding="utf-8"))
        self.assertRegex(source["commit"], r"^[0-9a-f]{40}$")
        self.assertIn("LICENSE", source["files"])
        self.assertIn("README.md", source["files"])
        self.assertIn("prediction/README.md", source["files"])          # a field's routes, in its folder

    def test_a_changed_copy_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "study-planning"
            dest.mkdir()
            for f in sync.DEST.rglob("*"):
                if f.is_file():
                    (dest / f.relative_to(sync.DEST)).parent.mkdir(parents=True, exist_ok=True)
                    (dest / f.relative_to(sync.DEST)).write_bytes(f.read_bytes())
            (dest / "prediction.md").write_text("edited here", encoding="utf-8")
            (dest / "prediction" / "evaluation.md").write_text("edited here", encoding="utf-8")
            (dest / "extra.md").write_text("not copied", encoding="utf-8")
            old, sync.DEST = sync.DEST, dest
            try:
                diff = sync.check()
            finally:
                sync.DEST = old
        self.assertTrue(any(d.startswith("prediction.md: changed") for d in diff), diff)
        self.assertTrue(any(d.startswith("extra.md: not listed") for d in diff), diff)
        self.assertTrue(any(d.startswith("prediction/evaluation.md: changed") for d in diff), diff)

    def test_the_lab_skill_installs_the_guides(self):
        files = bundle.files("claimset-lab")
        self.assertIn("references/study-planning/prediction/evaluation.md", files)
        self.assertIn("references/study-planning/prediction/README.md", files)
        self.assertIn("references/study-planning/SOURCE.json", files)
        self.assertNotIn("references/study-planning/prediction.md", bundle.files("claimset-submit"))


class TestReading(unittest.TestCase):
    def test_list(self):
        text = bundle.study_planning()
        self.assertIn("Good practice for planning a study", text)
        self.assertIn("commit", text.split("\n")[0])
        self.assertEqual(bundle.study_planning("study-planning"), text)
        self.assertIn("prediction/evaluation", bundle.study_planning_guides())

    def test_a_field_gives_its_routes(self):
        text = bundle.study_planning("study-planning/prediction")
        self.assertIn("## Routes", text)
        self.assertIn("evaluation.md#mean-forecasts", text)
        self.assertIn("blob/main/prediction/README.md", text.split("\n")[0])

    def test_one_guide(self):
        text = bundle.study_planning("study-planning/prediction/evaluation")
        self.assertIn("## mean-forecasts", text)
        self.assertIn("## References", text)

    def test_an_old_reference_is_followed_to_where_the_entry_is_now(self):
        for old, new in (("prediction#mean-forecasts", "prediction/evaluation#mean-forecasts"),
                         ("experiments#multiple-tests", "inference/analysis#multiple-tests"),
                         ("qualitative#second-coder", "qualitative/analysis#second-coder")):
            text = bundle.study_planning(f"study-planning/{old}")
            self.assertIn(f"moved to study-planning/{new}", text.split("\n")[0])
            self.assertIn("## " + new.split("#")[1], text)
            self.assertNotIn("Moved to [", text)

    def test_one_entry_with_the_references_it_cites(self):
        text = bundle.study_planning("study-planning/prediction/evaluation#prediction-intervals")
        self.assertIn("## prediction-intervals", text)
        self.assertNotIn("## mean-forecasts", text)
        self.assertIn("Version ", text)
        self.assertIn("doi:10.1198/016214506000001437", text)       # Gneiting and Raftery 2007, cited
        self.assertNotIn("doi:10.1111/j.1467-9868.2007.00587.x", text)  # Gneiting, Balabdaoui and Raftery 2007
        self.assertNotIn("doi:10.1198/jasa.2011.r10138", text)       # Gneiting 2011, not cited here

    def test_unknown_references_name_what_exists(self):
        with self.assertRaisesRegex(ValueError, "the guides are .*prediction"):
            bundle.study_planning("study-planning/nothing")
        with self.assertRaisesRegex(ValueError, "the entries are .*mean-forecasts"):
            bundle.study_planning("study-planning/prediction/evaluation#nothing")
        with self.assertRaisesRegex(ValueError, "not a study-planning reference"):
            bundle.study_planning("methods/prediction")
        with self.assertRaisesRegex(ValueError, "name a guide"):
            bundle.study_planning("study-planning#mean-forecasts")

    def test_cited_forms(self):
        refs = ("## References\n\n"
                "- One, A. (2001). Title.\n"
                "- Two, B., and Three, C. (2002). Title\n  continued.\n"
                "- Four, D., Five, E., and Six, F. (2003). Title.\n"
                "- Seven, G., Eight, H., Nine, I., and Ten, J. (2004). Title.\n")
        names = lambda entry: [i.split(",")[0][2:] for i in bundle._cited(entry, refs)]  # noqa: E731
        self.assertEqual(names("One 2001"), ["One"])
        self.assertEqual(names("Two and Three 2002"), ["Two"])
        self.assertEqual(names("Four, Five and Six 2003; Four et al. 2003"), ["Four"])
        self.assertEqual(names("Seven et al. 2004"), ["Seven"])
        one = "## References\n\n- M4 repository (2018). A data set and its code.\n"
        self.assertEqual(len(bundle._cited("the split as M4 gives it (M4 repository 2018)", one)), 1)  # a label, no initials
        self.assertEqual(names("One 2002; Three 2002; Five et al. 2003"), [])
        two = ("## References\n\n- Same, A., One, B., and Two, C. (2022a). First.\n"
               "- Same, A., One, B., Two, C., and Three, D. (2022b). Second.\n")
        self.assertEqual([i.split(". ")[-1] for i in bundle._cited("Same et al. 2022b", two)], ["Second."])
        self.assertEqual([i.split(". ")[-1] for i in bundle._cited("Same, One and Two 2022a", two)], ["First."])


class TestCommand(unittest.TestCase):
    def test_guide_command(self):
        out = run("guide", "study-planning/qualitative/analysis#second-coder")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("## second-coder", out.stdout)
        out = run("guide", "study-planning/nothing")
        self.assertEqual(out.returncode, 1)
        self.assertIn("the guides are", out.stderr)

    def test_from_the_lab_skill(self):
        script = ROOT / "skills" / "claimset-lab" / "scripts" / "claimset"
        out = run("guide", "study-planning/prediction/evaluation#same-target", script=script)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("## same-target", out.stdout)


if __name__ == "__main__":
    unittest.main()
