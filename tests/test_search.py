"""`claimset search`: the claims published on EntryLib that match some words, each by its versioned ID, and the
cited_claims or cited_definitions entry of one ID (claimset spec §3.15). HTTP is stubbed: no test reaches the network."""

import os
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import search as S  # noqa: E402
from claimset.cli import main  # noqa: E402
from claimset.submit import SubmitError  # noqa: E402

BASE = "https://entrylib.org"
FOUND = {"results": [{"id": "entrylib:2026.000013@v6#C4", "claim": "C4", "statement": "Scaled errors are scale-free.",
                      "entry_title": "Scaled errors", "bundle": f"{BASE}/p/2026.000013/C4.txt",
                      "bundle_json": f"{BASE}/p/2026.000013/C4.json"}]}
PAGES = {
    f"{BASE}/p/2026.000013/C4.json": {"claims": [{"id": "C4", "name": "Scale-free errors"}]},
    f"{BASE}/p/2026.000013@v6.score.json": {"claims": {"C4": {"score": 88}}},
    f"{BASE}/p/2026.000013@v6.json": {
        "claims": [{"id": "C4", "name": "Scale-free errors", "statement": "Scaled errors are scale-free."}],
        "definitions": [{"id": "D5", "term": "weight", "definition": "The weight of a forecast.",
                         "symbol": "$w$", "kind": "variable"}]},
}


ENTRIES = {"query": "scaled", "results": [{
    "id": "entrylib:2026.000013", "version": 6, "status": "corrected", "date": "2026-12-04", "title": "Scaled errors",
    "url": f"{BASE}/p/2026.000013@v6.json", "principal_claims": [{"id": "C4", "statement": "Scaled errors are scale-free."}]}]}
DEFINITIONS = {"query": "weight", "results": [{
    "id": "entrylib:2026.000013@v6#D5", "definition_id": "D5", "term": "weight", "symbol": "$w$",
    "definition": "The weight of a forecast.", "entry_title": "Scaled errors", "rank": 0.5,
    "page": f"{BASE}/p/2026.000013@v6#D5"}]}


def stub(sent, definitions=False):
    def request(method, url, data=None, headers=None):
        sent.append(url)
        if url.startswith(f"{BASE}/api/search/claims?"):
            return FOUND
        if url.startswith(f"{BASE}/api/search/entries?"):
            return ENTRIES
        if definitions and url.startswith(f"{BASE}/api/search/definitions?"):
            return DEFINITIONS
        if url in PAGES:
            return PAGES[url]
        raise SubmitError("the portal answered 404 Not Found", {}, 404)
    return request


def offline(method, url, data=None, headers=None):
    raise SubmitError("cannot reach entrylib.org: [Errno 101] Network is unreachable. The agent's sandbox may be "
                      "withholding the network.")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TestSearch(unittest.TestCase):
    def setUp(self):
        self.sent = []
        for target in ("claimset.search._request", "claimset.score._request"):
            p = mock.patch(target, stub(self.sent))
            p.start()
            self.addCleanup(p.stop)

    def test_results_carry_versioned_ids_names_and_scores(self):
        got = S.search("scaled errors", BASE)
        self.assertEqual(got, [{"target": "entrylib:2026.000013@v6#C4", "name": "Scale-free errors",
                                "statement": "Scaled errors are scale-free.", "entry_title": "Scaled errors",
                                "score": 88, "url": f"{BASE}/p/2026.000013/C4.txt"}])
        self.assertIn("q=scaled+errors", self.sent[0])

    def test_command_prints_them(self):
        code, out, _ = run("search", "scaled", "errors", "--portal", BASE)
        self.assertEqual(code, 0)
        self.assertIn('entrylib:2026.000013@v6#C4 "Scale-free errors" (Support 88)', out)
        self.assertIn("never restate it", out)
        code, out, _ = run("search", "scaled errors", "--json", "--no-scores", "--portal", BASE)
        data = json.loads(out)
        self.assertEqual((data["query"], data["results"][0]["score"]), ("scaled errors", None))
        self.assertFalse(any(u.endswith(".score.json") for u in self.sent[-2:]))

    def test_cite_copies_a_claim_or_definition(self):
        self.assertEqual(S.fetch_cited("entrylib:2026.000013@v6#C4", BASE),
                         {"target": "entrylib:2026.000013@v6#C4", "name": "Scale-free errors",
                          "statement": "Scaled errors are scale-free."})
        self.assertEqual(S.fetch_cited("entrylib:2026.000013@v6#D5", BASE),
                         {"target": "entrylib:2026.000013@v6#D5", "term": "weight",
                          "definition": "The weight of a forecast.", "symbol": "$w$"})
        code, out, _ = run("search", "--cite", "entrylib:2026.000013@v6#D5", "--portal", BASE)
        self.assertEqual(code, 0)
        self.assertIn("Add to cited_definitions", out)

    def test_cite_refuses_an_id_without_version_or_unknown(self):
        for bad in ("entrylib:2026.000013#C4", "entrylib:2026.000013@v6#C9", "entrylib:2026.000013@v7#C4"):
            with self.assertRaises(S.SearchError, msg=bad):
                S.fetch_cited(bad, BASE)
        code, _, err = run("search", "--cite", "entrylib:2026.000013#C4", "--portal", BASE)
        self.assertEqual(code, 2)
        self.assertIn("give the version you read", err)


    def test_entries_by_their_versioned_ids(self):
        self.assertEqual(S.search_entries("scaled", BASE), [{
            "target": "entrylib:2026.000013@v6", "title": "Scaled errors", "status": "corrected", "date": "2026-12-04",
            "principal_claims": [{"id": "C4", "statement": "Scaled errors are scale-free."}],
            "url": f"{BASE}/p/2026.000013@v6.json"}])
        code, out, _ = run("search", "scaled", "--entries", "--portal", BASE)
        self.assertEqual(code, 0)
        self.assertIn("entrylib:2026.000013@v6 (corrected)", out)
        self.assertIn("C4: Scaled errors are scale-free.", out)
        err = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):   # one kind of result at a time
            main(["search", "scaled", "--entries", "--definitions", "--portal", BASE])
        self.assertIn("not allowed with", err.getvalue())

    def test_definitions_by_their_versioned_ids(self):
        with mock.patch("claimset.search._request", stub(self.sent, definitions=True)):
            self.assertEqual(S.search_definitions("weight", BASE), [{
                "target": "entrylib:2026.000013@v6#D5", "term": "weight", "definition": "The weight of a forecast.",
                "symbol": "$w$", "entry_title": "Scaled errors", "url": f"{BASE}/p/2026.000013@v6#D5"}])
            code, out, _ = run("search", "weight", "--definitions", "--portal", BASE)
            self.assertEqual(code, 0)
            self.assertIn('entrylib:2026.000013@v6#D5 "weight" $w$', out)
            self.assertIn("cited_definitions", out)
            self.assertEqual(S.definitions_of("Weight", BASE)[0],     # the definition search, no bundles read
                             [{"target": "entrylib:2026.000013@v6#D5", "term": "weight",
                               "definition": "The weight of a forecast."}])
        self.assertFalse(any("C4.json" in u for u in self.sent))

    def test_a_platform_without_definition_search(self):
        code, _, err = run("search", "weight", "--definitions", "--portal", BASE)
        self.assertEqual(code, 2)
        self.assertIn("could not search EntryLib", err)
        found, _query, why = S.definitions_of("anything", BASE)    # through the claims' bundles instead
        self.assertIsNone(why)
        self.assertTrue(any("/api/search/claims?" in u for u in self.sent))


class TestOffline(unittest.TestCase):
    def test_a_clear_message_and_a_way_by_hand(self):
        with mock.patch("claimset.search._request", offline):
            code, _, err = run("search", "scaled errors", "--portal", BASE)
            self.assertEqual(code, 2)
            self.assertIn("could not search EntryLib", err)
            self.assertIn("sandbox", err)
            self.assertIn("search EntryLib by hand", err)
            results, why = S.try_search("scaled errors", BASE)
        self.assertEqual(results, [])
        self.assertIn("could not search", why)

    def test_words_of_a_statement(self):
        self.assertEqual(S.words_of("The [[D2:mean absolute scaled error]] of $x_t$ is `f()` scale-free"),
                         ["the", "mean", "absolute", "scaled", "error", "scale-free"])


if __name__ == "__main__":
    unittest.main()
