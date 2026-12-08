"""`claimset preview`: the paper as EntryLib will show it, drawn by entrylib-pages before submitting, and recorded so
that `claimset submit` can require it."""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from importlib import resources
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests
from claimset import preview  # noqa: E402
from claimset.cli import main  # noqa: E402
from claimset.lab import nextstep  # noqa: E402

EXAMPLE = json.loads((resources.files("claimset") / "data" / "examples" / "submission-native.json").read_text())
try:
    import entrylib_pages  # noqa: F401
    PAGES = True
except ImportError:
    PAGES = False


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class TestPreview(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        cwd = os.getcwd()
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, cwd)
        self.file = self.tmp / "paper.claimset.json"
        self.file.write_text(json.dumps(EXAMPLE))

    def test_the_fingerprint_ignores_the_checksums_packaging_writes(self):
        d = json.loads(json.dumps(EXAMPLE))
        d["artefacts"].append({"id": "A9", "kind": "figure", "uri": "files/fig.png"})
        packed = json.loads(json.dumps(d))
        packed["artefacts"][-1]["version"] = "sha256:" + "0" * 64
        self.assertEqual(preview.fingerprint(d), preview.fingerprint(packed))
        other = json.loads(json.dumps(d))
        other["claims"][0]["statement"] += " Changed."
        self.assertNotEqual(preview.fingerprint(d), preview.fingerprint(other))

    def test_without_entrylib_pages_it_says_how_to_install_them(self):
        with mock.patch.dict(sys.modules, {"entrylib_pages": None}):
            code, _, err = run("preview", str(self.file), "--no-open")
        self.assertEqual(code, 2)
        self.assertIn("pip install entrylib-pages", err)
        self.assertFalse(preview.previewed(EXAMPLE))                       # nothing recorded

    def test_a_claimset_with_errors_is_not_previewed(self):
        bad = dict(EXAMPLE, study={k: v for k, v in EXAMPLE["study"].items() if k != "title"})
        self.file.write_text(json.dumps(bad))
        code, _, err = run("preview", str(self.file), "--no-open")
        self.assertEqual(code, 2)
        self.assertIn("validation error", err)

    @unittest.skipUnless(PAGES, "entrylib-pages is not installed")
    def test_one_page_beside_the_file_and_the_record(self):
        (self.tmp / "paper.preview-record.html").write_text("an earlier version's second page")
        code, out, err = run("preview", str(self.file), "--no-open", "--json")
        self.assertEqual(code, 0, err)
        page = Path(json.loads(out)["page"])
        self.assertEqual(page.name, "paper.preview.html")
        html = page.read_text()
        self.assertIn('<iframe id="write-up"', html)                              # both views, with a switch
        self.assertIn('<iframe id="record"', html)
        self.assertIn("Preview, not submitted.", html)
        self.assertFalse((self.tmp / "paper.preview-record.html").exists())
        self.assertTrue(preview.previewed(EXAMPLE))
        self.assertEqual((self.tmp / ".claimset" / ".gitignore").read_text().splitlines()[-1], "*")

    @unittest.skipUnless(PAGES, "entrylib-pages is not installed")
    def test_a_package_is_unpacked_beside_it_so_its_figures_show(self):
        bag = self.tmp / "paper.zip"
        self.assertEqual(run("package", str(self.file), "-o", str(bag))[0], 0)
        code, out, err = run("preview", str(bag), "--no-open", "--json")
        self.assertEqual(code, 0, err)
        self.assertEqual(Path(json.loads(out)["page"]).parent.name, "paper.preview")
        self.assertTrue((self.tmp / "paper.preview" / "paper.claimset.json").exists())
        self.assertTrue(preview.previewed(EXAMPLE))                        # the file and its package alike


    def test_a_check_needs_a_preview_of_the_claimset_as_it_is_and_the_persons_words(self):
        code, _, err = run("preview", str(self.file), "--checked", "Looks right.")
        self.assertEqual(code, 2)                                          # not drawn yet
        self.assertIn("has not been previewed", err)
        preview._record(preview.fingerprint(EXAMPLE), str(self.file), {"paper": "p.html", "record": "r.html"}, None)
        self.assertFalse(preview.checked(EXAMPLE))
        self.assertEqual(run("preview", str(self.file), "--checked", "")[0], 2)
        self.assertEqual(run("preview", str(self.file), "--checked", "Looks right.")[0], 0)
        self.assertTrue(preview.checked(EXAMPLE))
        rec = json.loads((self.tmp / ".claimset" / "previews" / f"{preview.fingerprint(EXAMPLE)}.json").read_text())
        self.assertEqual(rec["checked"]["said"], "Looks right.")
        preview._record(preview.fingerprint(EXAMPLE), str(self.file), {"paper": "p.html", "record": "r.html"}, None)
        self.assertFalse(preview.checked(EXAMPLE))                         # drawn again: checked again

    @unittest.skipUnless(PAGES, "entrylib-pages is not installed")
    def test_figures_are_embedded_so_the_page_shows_them_alone(self):
        d = json.loads(json.dumps(EXAMPLE))
        d["artefacts"].append({"id": "A9", "kind": "figure", "function": "specimen", "uri": "files/figures/f.png",
                               "description": "A figure.", "availability": {"level": "public"}})
        support = next(s for c in d["claims"] for s in c.get("support") or [] if s.get("evidence"))
        support["artefacts"] = ["A9"]
        (self.tmp / "files" / "figures").mkdir(parents=True)
        (self.tmp / "files" / "figures" / "f.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        self.file.write_text(json.dumps(d))
        code, out, err = run("preview", str(self.file), "--no-open", "--json")
        self.assertEqual(code, 0, err)
        html = Path(json.loads(out)["page"]).read_text()
        self.assertIn("data:image/png;base64,iVBORw0KGgo=", html)              # embedded, so it shows alone
        self.assertNotIn("files/figures/f.png", html)


class TestFormat(unittest.TestCase):
    def test_the_format_gives_what_a_page_needs(self):
        """claimset.pages.FORMAT is all a page takes from claimset (entrylib-pages imports no claimset code)."""
        from claimset import render
        from claimset.pages import FORMAT
        self.assertIs(FORMAT.number, render.number)
        self.assertIs(FORMAT.DIGITS, render.DIGITS)
        self.assertEqual(FORMAT.subfield_name("openalex:subfields/2613"), "Statistics and Probability")
        self.assertIsNone(FORMAT.subfield_name("openalex:subfields/0"))
        computed = FORMAT.verifiability(EXAMPLE)                    # the lights of a paper not yet published
        self.assertTrue(computed)
        self.assertLessEqual(set(computed), {c["id"] for c in EXAMPLE["claims"]})
        self.assertTrue(all(isinstance(v, str) for v in computed.values()))
        if PAGES:
            from entrylib_pages import format as page_format
            self.assertEqual([n for n in page_format.NEEDED if not hasattr(FORMAT, n)], [])


class TestNextStep(unittest.TestCase):
    def test_export_asks_how_the_evidence_is_shown_and_to_preview(self):
        with mock.patch.object(nextstep, "steps", return_value=[]):
            text = nextstep.line([])
        self.assertIn("a figure wherever one fits", text)
        self.assertIn("claimset preview", text)
        self.assertIn("--checked", text)


if __name__ == "__main__":
    unittest.main()
