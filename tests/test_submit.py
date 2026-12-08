"""`claimset submit` and `claimset status`, against a fake portal on localhost that answers as EntryLib does."""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import submit as sm  # noqa: E402
from claimset.validate import standalone_problems  # noqa: E402
from claimset.cli import main  # noqa: E402

EXAMPLE = json.loads((resources.files("claimset") / "data" / "examples" / "submission-native.json")
                     .read_text(encoding="utf-8"))


class FakePortal(BaseHTTPRequestHandler):
    received = []

    def log_message(self, *args):
        pass

    def _answer(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        FakePortal.received.append((self.path, self.headers["Content-Type"], body))
        if self.path.startswith("/api/submissions/from-url"):
            url = json.loads(body)["url"]
            if "private" in url:
                return self._answer(422, {"error": "cannot fetch the URL: 10.0.0.1 is not a public address",
                                          "errors": [], "warnings": []})
        elif b"Duplicate" in body:
            return self._answer(409, {"error": "this looks like a claimset already on EntryLib: entrylib:2026.000001",
                                      "errors": [], "warnings": []})
        self._answer(201, {"id": "sub_abc", "state": "pending", "kind": "new", "expires": "2026-11-11T12:00:00+00:00",
                           "status_url": "http://127.0.0.1/api/submissions/sub_abc",
                           "confirm_url": "http://127.0.0.1/confirm",
                           "guarantors": [{"orcid": "0000-0000-0000-0000", "confirmed": False}],
                           "consent": [{"orcid": "0000-0000-0000-0000", "name": "A. Researcher",
                                        "consent_url": "http://127.0.0.1/consent/token"}],
                           "report": {"valid": True, "errors": [],
                                      "warnings": [{"rule": "W21", "where": "artefacts[0]", "message": "a branch"}]}})

    def do_GET(self):
        FakePortal.received.append((self.path, None, b""))
        if self.path == "/api/submissions/sub_new":
            return self._answer(200, {"id": "sub_new", "state": "pending", "kind": "new",
                                      "expires": "2026-11-11T12:00:00+00:00", "confirm_url": "http://127.0.0.1/confirm",
                                      "guarantors": [{"orcid": "0000-0000-0000-0000", "confirmed": False}]})
        if self.path == "/api/submissions/sub_abc":
            return self._answer(200, {"id": "sub_abc", "state": "published", "kind": "new",
                                      "expires": "2026-11-11T12:00:00+00:00",
                                      "guarantors": [{"orcid": "0000-0000-0000-0000", "confirmed": True}],
                                      "published": "entrylib:2026.000001@v1"})
        self._answer(404, {"error": "no such submission (submissions are forgotten 14 days after they close)"})


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TestSubmit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakePortal)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.portal = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        FakePortal.received.clear()
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        cwd = os.getcwd()
        os.chdir(self.tmp)                                  # submit keeps its answer in .claimset/ here
        self.addCleanup(os.chdir, cwd)
        self.file = self.tmp / "paper.claimset.json"
        self.file.write_text(json.dumps(EXAMPLE))
        self.previewed = mock.patch("claimset.preview.previewed", return_value=True)   # the gate: its own tests
        self.previewed.start()
        self.checked = mock.patch("claimset.preview.checked", return_value=True)
        self.checked.start()
        self.addCleanup(mock.patch.stopall)

    def test_submit_refuses_a_claimset_not_previewed(self):
        """`claimset submit` sends only a claimset previewed in this folder, as it is now (claimset preview)."""
        from claimset import preview
        self.previewed.stop()
        self.checked.stop()
        code, _, err = run("submit", str(self.file), "--portal", self.portal)
        self.assertEqual(code, 1)
        self.assertIn("claimset preview", err)
        self.assertEqual(FakePortal.received, [])                          # nothing sent
        preview._record(preview.fingerprint(EXAMPLE), str(self.file), {"paper": "p.html", "record": "r.html"}, None)
        code, _, err = run("submit", str(self.file), "--portal", self.portal)
        self.assertEqual(code, 1)                                          # drawn, but not checked
        self.assertIn("--checked", err)
        self.assertEqual(FakePortal.received, [])
        self.assertEqual(run("preview", str(self.file), "--checked", "  ")[0], 2)          # nothing said
        self.assertEqual(run("preview", str(self.file), "--checked", "Checked, all fine.")[0], 0)
        self.assertEqual(run("submit", str(self.file), "--portal", self.portal)[0], 0)
        changed = json.loads(json.dumps(EXAMPLE))
        changed["study"]["title"] += " (revised)"
        self.file.write_text(json.dumps(changed))
        code, _, err = run("submit", str(self.file), "--portal", self.portal)
        self.assertEqual(code, 1)                                          # changed since: a new preview
        self.assertIn("claimset preview", err)

    def test_a_claimset_file(self):
        code, out, _ = run("submit", str(self.file), "--portal", self.portal)
        self.assertEqual(code, 0)
        self.assertIn("http://127.0.0.1/consent/token", out)
        self.assertTrue(out.rstrip().splitlines()[-2].startswith("Consent link (again): http://127.0.0.1/consent/token"))
        self.assertIn("confirms at http://127.0.0.1/confirm", out)
        kept = json.loads((self.tmp / ".claimset" / "submissions" / "sub_abc.json").read_text())
        self.assertEqual(kept["consent"][0]["consent_url"], "http://127.0.0.1/consent/token")
        self.assertEqual((self.tmp / ".claimset" / ".gitignore").read_text().splitlines()[-1], "*")
        self.assertIn("claimset status sub_abc", out)
        self.assertIn("W21 artefacts[0]", out)
        path, kind, body = FakePortal.received[0]
        self.assertEqual((path, kind), ("/api/submissions", "application/json"))
        self.assertEqual(json.loads(body), EXAMPLE)

    def with_packaged_file(self, present=True):
        """The claimset with an artefact that names a file beside it by relative path (§2.5)."""
        d = json.loads(json.dumps(EXAMPLE))
        d["artefacts"].append({"id": "A9", "kind": "data", "uri": "files/results.csv", "licence": "CC-BY-4.0",
                               "availability": {"level": "public"}, "description": "Every result, at full precision."})
        self.file.write_text(json.dumps(d))
        if present:
            (self.tmp / "files").mkdir()
            (self.tmp / "files" / "results.csv").write_text("lab_result,value\nRS1,0.5\n")
        return d

    def test_a_claimset_that_names_packaged_files_is_sent_as_its_package(self):
        self.with_packaged_file()
        self.assertEqual([p["where"] for p in standalone_problems(json.loads(self.file.read_text()))],
                         ["artefacts:A9.uri"])
        code, out, err = run("submit", str(self.file), "--portal", self.portal)
        self.assertEqual(code, 0, err)
        self.assertIn("Sent as a package with the 1 file(s) its artefacts name: files/results.csv.", out)
        path, kind, body = FakePortal.received[0]
        self.assertEqual(kind, "application/zip")
        names = zipfile.ZipFile(io.BytesIO(body)).namelist()
        self.assertTrue(any(n.endswith("data/files/results.csv") for n in names), names)

    def test_a_missing_packaged_file_stops_the_submission(self):
        self.with_packaged_file(present=False)
        code, _, err = run("submit", str(self.file), "--portal", self.portal)
        self.assertEqual(code, 1)
        self.assertIn("names files by relative path", err)
        self.assertEqual(FakePortal.received, [])                          # nothing sent

    def test_a_claimset_with_no_packaged_files_goes_alone(self):
        self.assertEqual(standalone_problems(EXAMPLE), [])

    def test_a_package_folder_is_sent_as_a_zip(self):
        bag = self.tmp / "bag"
        self.assertEqual(run("package", str(self.file), "-o", str(bag))[0], 0)
        self.assertEqual(run("submit", str(bag), "--portal", self.portal, "--new-entry")[0], 0)
        path, kind, body = FakePortal.received[0]
        self.assertEqual((path, kind), ("/api/submissions?new_entry=true", "application/zip"))
        self.assertIn("data/paper.claimset.json", zipfile.ZipFile(io.BytesIO(body)).namelist())

    def test_by_url(self):
        url = "https://zenodo.org/records/1/files/paper.zip"
        code, out, _ = run("submit", url, "--portal", self.portal, "--json")
        self.assertEqual((code, json.loads(out)["id"]), (0, "sub_abc"))
        self.assertEqual(json.loads(FakePortal.received[0][2]), {"url": url})
        code, _, err = run("submit", "https://private.example/p.zip", "--portal", self.portal)
        self.assertEqual(code, 1)
        self.assertIn("not a public address", err)
        self.assertEqual(run("submit", "http://e.org/p.zip", "--portal", self.portal)[0], 1)

    def test_refusals(self):
        bad = dict(EXAMPLE, study={k: v for k, v in EXAMPLE["study"].items() if k != "title"})
        self.file.write_text(json.dumps(bad))
        code, _, err = run("submit", str(self.file), "--portal", self.portal)
        self.assertEqual(code, 1)
        self.assertIn("validation error", err)
        self.assertIn("rule", err)
        self.assertEqual(FakePortal.received, [])          # not sent
        dup = json.loads(json.dumps(EXAMPLE))
        dup["study"]["title"] = "Duplicate " + dup["study"]["title"]
        self.file.write_text(json.dumps(dup))
        code, _, err = run("submit", str(self.file), "--portal", self.portal)
        self.assertEqual(code, 1)
        self.assertIn("entrylib:2026.000001", err)
        self.assertEqual(run("submit", str(self.tmp / "missing.json"), "--portal", self.portal)[0], 1)

    def test_status(self):
        code, out, _ = run("status", "sub_abc", "--portal", self.portal)
        self.assertEqual(code, 0)
        self.assertIn("sub_abc: published", out)
        self.assertIn("published as entrylib:2026.000001@v1", out)
        code, _, err = run("status", "sub_nothing", "--portal", self.portal)
        self.assertEqual(code, 1)
        self.assertIn("no such submission", err)
        self.assertEqual(run("status", "../etc", "--portal", self.portal)[0], 1)

    def test_status_shows_the_kept_consent_link(self):
        sm.save_record({"id": "sub_new", "consent": [{"orcid": "0000-0000-0000-0000",
                                                     "consent_url": "http://127.0.0.1/consent/kept"}]})
        code, out, _ = run("status", "--portal", self.portal)                  # no id: the latest kept
        self.assertEqual(code, 0)
        self.assertIn("sub_new: pending", out)
        self.assertIn("http://127.0.0.1/consent/kept", out)
        self.assertIn("confirms at http://127.0.0.1/confirm", out)
        code, out, _ = run("status", "sub_new", "--portal", self.portal, "--json")
        self.assertEqual(json.loads(out)["consent"][0]["consent_url"], "http://127.0.0.1/consent/kept")
        self.assertIsNone(sm.load_record("../etc"))
        self.assertIsNone(sm.save_record({"id": "../x"}))

    def test_status_without_an_id_or_record(self):
        code, _, err = run("status", "--portal", self.portal)
        self.assertEqual(code, 1)
        self.assertIn("give the submission's id", err)

    def test_portal_address(self):
        with self.assertRaises(sm.SubmitError):
            sm.portal_url("http://entrylib.org")             # https only, except localhost
        self.assertEqual(sm.portal_url("https://entrylib.org/"), "https://entrylib.org")
        code, _, err = run("status", "sub_abc", "--portal", "https://127.0.0.1:1")
        self.assertEqual(code, 1)
        self.assertIn("cannot reach", err)
        self.assertIn("sandbox", err)                       # an agent's sandbox may withhold the network


if __name__ == "__main__":
    unittest.main()
