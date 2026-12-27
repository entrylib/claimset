"""EntryLib's good practice for planning a study, read from its repository: `claimset guide study-planning`, the
download of the guides and its cache. The tests read a small copy (tests/fixtures/study-planning), never the
network: the download is tested on an archive built here."""

import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import bundle  # noqa: E402

GUIDES = ROOT / "tests" / "fixtures" / "study-planning"
COMMIT = "f8f0323f93a7a8e4157b153b3e8a297ffe979146"


def run(*args, script=None, env=None):
    cmd = [sys.executable, str(script)] if script else [sys.executable, "-m", "claimset"]
    env = dict({"PYTHONPATH": str(ROOT / "src"), "CLAIMSET_STUDY_PLANNING": str(GUIDES)}, **(env or {}))
    return subprocess.run(cmd + list(args), capture_output=True, text=True, env=env)


def archive(folder, commit=COMMIT):
    """The repository as GitHub's archive of a branch gives it: under one top folder, the commit in its header."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", format=tarfile.PAX_FORMAT, pax_headers={"comment": commit}) as tar:
        for f in sorted(Path(folder).rglob("*")):
            info = tar.gettarinfo(str(f), arcname=f"study-planning-main/{f.relative_to(folder).as_posix()}")
            info.mtime = 1766275200                                  # 2025-12-21
            if f.is_file():
                with open(f, "rb") as fh:
                    tar.addfile(info, fh)
            else:
                tar.addfile(info)
        extra = tarfile.TarInfo("study-planning-main/.github/workflow.md")
        extra.size = 4
        tar.addfile(extra, io.BytesIO(b"skip"))                       # a hidden folder: not a guide
    return buf.getvalue()


class TestReading(unittest.TestCase):
    def test_list(self):
        text = bundle.study_planning(root=GUIDES)
        self.assertIn("Good practice for planning a study", text)
        self.assertEqual(bundle.study_planning("study-planning", root=GUIDES), text)
        guides = bundle.study_planning_guides(GUIDES)
        self.assertIn("prediction/evaluation", guides)
        self.assertNotIn("AGENTS", guides)                            # for those who work on the repository

    def test_a_field_gives_its_routes(self):
        text = bundle.study_planning("study-planning/prediction", root=GUIDES)
        self.assertIn("## Routes", text)
        self.assertIn("evaluation.md#mean-forecasts", text)
        self.assertIn("blob/main/prediction/README.md", text.split("\n")[0])

    def test_one_guide(self):
        text = bundle.study_planning("study-planning/prediction/evaluation", root=GUIDES)
        self.assertIn("## mean-forecasts", text)
        self.assertIn("## References", text)
        self.assertIn(f"from a checkout of {bundle.PLANNING_URL}.", text)     # a checkout records no commit

    def test_an_old_reference_is_followed_to_where_the_entry_is_now(self):
        text = bundle.study_planning("study-planning/prediction#mean-forecasts", root=GUIDES)
        self.assertIn("moved to study-planning/prediction/evaluation#mean-forecasts", text.split("\n")[0])
        self.assertIn("## mean-forecasts", text)
        self.assertNotIn("Moved to [", text)

    def test_an_entry_whatever_its_case(self):
        """`#Principle`, as old links write it, names `## principle`, and the stub's `## Principle` leads there."""
        for ref in ("prediction/evaluation#Principle", "prediction/evaluation#principle", "prediction#Principle",
                    "prediction#principle", "prediction/evaluation#MEAN-forecasts"):
            with self.subTest(ref=ref):
                text = bundle.study_planning(f"study-planning/{ref}", root=GUIDES)
                self.assertRegex(text, r"\n## (principle|mean-forecasts)\n")

    def test_one_entry_with_the_references_it_cites(self):
        text = bundle.study_planning("study-planning/prediction/evaluation#prediction-intervals", root=GUIDES)
        self.assertIn("## prediction-intervals", text)
        self.assertNotIn("## mean-forecasts", text)
        self.assertIn("Version ", text)
        self.assertIn("doi:10.1198/016214506000001437", text)       # Gneiting and Raftery 2007, cited
        self.assertNotIn("doi:10.1111/j.1467-9868.2007.00587.x", text)  # Gneiting, Balabdaoui and Raftery 2007
        self.assertNotIn("doi:10.1198/jasa.2011.r10138", text)       # Gneiting 2011, not cited here

    def test_unknown_references_name_what_exists(self):
        with self.assertRaisesRegex(ValueError, "the guides are .*prediction"):
            bundle.study_planning("study-planning/nothing", root=GUIDES)
        with self.assertRaisesRegex(ValueError, "the entries are .*mean-forecasts"):
            bundle.study_planning("study-planning/prediction/evaluation#nothing", root=GUIDES)
        with self.assertRaisesRegex(ValueError, "not a study-planning reference"):
            bundle.study_planning("methods/prediction", root=GUIDES)
        with self.assertRaisesRegex(ValueError, "name a guide"):
            bundle.study_planning("study-planning#mean-forecasts", root=GUIDES)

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


class TestDownload(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = mock.patch.dict(os.environ, {"CLAIMSET_CACHE": self.tmp.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        os.environ.pop("CLAIMSET_STUDY_PLANNING", None)
        self.url = Path(self.tmp.name) / "main.tar.gz"
        self.url.write_bytes(archive(GUIDES))

    def fetch(self, *args, **kwargs):
        return bundle.fetch_study_planning(*args, url=self.url.as_uri(), **kwargs)

    def test_the_guides_and_the_commit_read(self):
        dest = self.fetch(Path(self.tmp.name) / "guides")
        self.assertTrue((dest / "prediction" / "evaluation.md").is_file())
        self.assertFalse((dest / ".github").exists())
        source = json.loads((dest / "SOURCE.json").read_text(encoding="utf-8"))
        self.assertEqual((source["commit"], source["date"]), (COMMIT, "2025-12-21"))
        text = bundle.study_planning("study-planning/prediction/evaluation#mean-forecasts", root=dest)
        self.assertIn("at commit f8f0323 (2025-12-21)", text.split("\n")[0])

    def test_an_archive_without_guides_is_refused(self):
        empty = Path(self.tmp.name) / "empty"
        empty.mkdir()
        self.url.write_bytes(archive(empty))
        with self.assertRaisesRegex(ValueError, "no study-planning guides"):
            self.fetch(Path(self.tmp.name) / "guides")

    def test_downloaded_once_an_hour_and_read_offline(self):
        calls, real = [], bundle.fetch_study_planning

        def fetch(dest, **kw):
            calls.append(dest)
            return real(dest, url=self.url.as_uri())
        with mock.patch.object(bundle, "fetch_study_planning", fetch):
            first = bundle.study_planning_dir()
            self.assertEqual(first, Path(self.tmp.name) / "study-planning")
            bundle.study_planning_dir()
            self.assertEqual(len(calls), 1)                          # fresh: not asked again
            old = time.time() - 2 * bundle.PLANNING_FRESH
            os.utime(first / "SOURCE.json", (old, old))
            bundle.study_planning_dir()
            self.assertEqual(len(calls), 2)                          # over an hour old: asked again

        def offline(dest, **kw):
            raise OSError("no network")
        old = time.time() - 2 * bundle.PLANNING_FRESH
        os.utime(first / "SOURCE.json", (old, old))
        with mock.patch.object(bundle, "fetch_study_planning", offline):
            self.assertEqual(bundle.study_planning_dir(), first)          # the copy read last time
            self.assertIn("## mean-forecasts", bundle.study_planning("study-planning/prediction/evaluation"))
            (first / "SOURCE.json").unlink()
            with self.assertRaisesRegex(FileNotFoundError, "github.com/entrylib/study-planning"):
                bundle.study_planning_dir()


class TestCommand(unittest.TestCase):
    def test_guide_command(self):
        out = run("guide", "study-planning/qualitative/analysis#second-coder")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("## second-coder", out.stdout)
        out = run("guide", "study-planning/nothing")
        self.assertEqual(out.returncode, 1)
        self.assertIn("the guides are", out.stderr)

    def test_from_the_lab_skill(self):
        # the lab skill bundles no copy of the tool (v0.60): it uses the package's command
        self.assertFalse((ROOT / "skills" / "claimset-lab" / "scripts").exists())
        out = run("guide", "study-planning/prediction/evaluation#prediction-intervals")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("## prediction-intervals", out.stdout)

    def test_the_lab_skill_carries_no_copy(self):
        self.assertFalse(any(p.startswith("references/study-planning/") for p in bundle.files("claimset-lab")))


if __name__ == "__main__":
    unittest.main()
