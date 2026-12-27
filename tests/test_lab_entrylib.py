"""The lab record and EntryLib (lab record v0.25): a claim or definition of an entry captured and cited by its versioned
ID (§5.20, L42), the search of EntryLib recorded on a hypothesis or term (§5.4, §5.19, L43), what export makes of them
(§9) and the search export and `claimset preview` run, and the step that asks who searches the wider literature."""

import io
import json
import os
import contextlib
import unittest
from unittest import mock

os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests
from claimset import search as _search
from claimset.lab import cli as lab_cli
from claimset.lab import nextstep, sources
from claimset.lab.core import LabError
from claimset.lab.export import export

from test_lab import LabCase, TestCli
from test_lab_export import ExportCase, validate

CLAIM = "entrylib:2026.000013@v6#C4"
DEFINITION = "entrylib:2026.000013@v6#D5"
WORDS_C = {"name": "seasonal naive baseline", "statement": "The seasonal naive forecast is hard to beat on monthly data."}
WORDS_D = {"term": "MASE", "definition": "The mean absolute scaled error of a forecast."}
AT = "2026-12-01T10:00:00Z"


def searching():
    """Automatic searches on, for one test (the module turns them off)."""
    return mock.patch.dict(os.environ, {"CLAIMSET_SEARCH": "on"})


class TestCite(ExportCase):
    def cite(self, target=CLAIM, words=None):
        return sources.cite(self.lab, self.agent, target, words=words or (WORDS_C if "#C" in target else WORDS_D))["id"]

    def test_capture_offline_keeps_the_words_as_published(self):
        sr = self.cite()
        item = sources.cited_item(self.lab, self.lab.state().get(sr))
        self.assertEqual(item, {"target": CLAIM, **WORDS_C})
        body = self.lab.state().get(sr)["body"]
        self.assertEqual((body["uri"], body["method"], body["visibility"]), (CLAIM, "saved", "public"))

    def test_capture_fetches_the_cited_version(self):
        with mock.patch.object(_search, "fetch_cited", return_value={"target": CLAIM, **WORDS_C}) as f:
            ev = sources.cite(self.lab, self.agent, CLAIM)
        f.assert_called_once()
        self.assertEqual(ev["body"]["method"], "fetched")

    def test_an_id_without_its_version_is_refused(self):
        with self.assertRaises(LabError) as cm:
            sources.cite(self.lab, self.agent, "entrylib:2026.000013#C4", words=WORDS_C)
        self.assertEqual(cm.exception.rule, "L42")

    def test_offline_words_must_be_complete(self):
        with self.assertRaises(LabError):
            sources.cite(self.lab, self.agent, CLAIM, words={"name": "n"})

    def test_a_premise_on_an_entry_claim_is_exported_as_cited(self):
        sr = self.cite()
        self.status(self.h, "supported", sr)
        out = export(self.lab)
        draft = out["draft"]
        self.assertEqual(draft["cited_claims"], [{"target": CLAIM, **WORDS_C}])
        c = self.claim(out, self.h)
        self.assertIn(CLAIM, c["depends_on"])
        self.assertEqual([sorted(s) for s in c["support"]], [["warrant"]])     # an argument: its warrant says so
        self.assertNotIn(sr, out["mapping"].values())          # cited, not data: no artefact, no reference
        errors = [e for e in validate(draft).errors if e["rule"] not in ("16", "19")]
        self.assertFalse([e for e in errors if e["rule"] in ("122", "123", "124", "125")], errors)

    def test_basis_ref_without_a_version_is_refused(self):
        self.assertRefused("L42", "hypothesis", {"statement": "Y.", "question": self.q, "origin": "a_priori",
                                                 "basis": {"kind": "literature", "ref": "entrylib:2026.000013#C4"}})

    def test_basis_ref_naming_a_captured_claim_is_exported_by_its_id(self):
        sr = self.cite()
        self.status(self.h, "abandoned")
        h = self.hyp("Z improves Y.", basis={"kind": "literature", "ref": sr})
        rn, rs = self.run_(0.1, "m")
        self.status(h, "inconclusive", rs)
        out = export(self.lab)
        self.assertEqual(self.claim(out, h)["hypothesis"]["basis"]["ref"], CLAIM)
        self.assertEqual(out["draft"]["cited_claims"], [{"target": CLAIM, **WORDS_C}])

    def test_basis_ref_naming_an_entry_claim_by_its_id_asks_for_its_words(self):
        self.status(self.h, "abandoned")
        h = self.hyp("Z improves Y.", basis={"kind": "literature", "ref": CLAIM})
        rn, rs = self.run_(0.1, "m")
        self.status(h, "inconclusive", rs)
        out = export(self.lab)
        self.assertEqual(out["draft"]["cited_claims"], [{"target": CLAIM}])
        self.assertIn(f"claimset search --cite {CLAIM}", self.todo(out))


class TestCitedDefinition(ExportCase):
    def test_a_term_defined_by_an_entry_is_cited(self):
        sr = sources.cite(self.lab, self.agent, DEFINITION, words=WORDS_D)["id"]
        tm = self.add("term", {"term": "MASE", "kind": "variable", "source": sr})
        h = self.hyp(f"X lowers [[{tm}:MASE]].")
        self.status(h, "abandoned")
        self.status(self.h, "abandoned")
        out = export(self.lab)
        draft = out["draft"]
        self.assertEqual(draft["cited_definitions"], [{"target": DEFINITION, **WORDS_D}])
        self.assertFalse(any(d["term"] == "MASE" for d in draft["definitions"]))
        self.assertEqual(out["mapping"]["2026.000013@v6#D5"], tm)

    def test_a_cited_definition_takes_no_definition_of_its_own(self):
        sr = sources.cite(self.lab, self.agent, DEFINITION, words=WORDS_D)["id"]
        self.assertRefused("L42", "term", {"term": "MASE", "kind": "variable", "source": sr, "definition": "Mine."})

    def test_any_other_term_still_needs_its_definition(self):
        self.assertRefused("schema", "term", {"term": "MASE", "kind": "variable"})


class TestSearchRecord(LabCase):
    def test_a_search_is_recorded_in_its_form(self):
        for search in ({"by": "tool", "at": AT, "query": "x or y", "matches": [CLAIM]},
                       {"by": "tool", "at": AT, "query": "x", "unreachable": "no network"},
                       {"by": "person", "at": AT, "query": "x helps", "matches": []}):
            self.add("hypothesis", {"statement": "X helps.", "question": self.q, "origin": "a_priori",
                                    "search": search})

    def test_a_malformed_search_is_refused(self):
        base = {"statement": "X helps.", "question": self.q, "origin": "a_priori", "basis": {"kind": "brief"}}
        for search in ({"by": "agent", "at": AT, "query": "x"},
                       {"by": "tool", "at": "yesterday", "query": "x"},
                       {"by": "tool", "at": AT, "query": ""},
                       {"by": "person", "at": AT, "query": "x", "unreachable": "no network"},
                       {"by": "tool", "at": AT, "query": "x", "matches": ["entrylib:2026.000013#C4"]},
                       {"by": "tool", "at": AT, "query": "x", "found": []}):
            self.assertRefused("L43", "hypothesis", {**base, "search": search})


class TestNovelty(ExportCase):
    def test_no_prior_found_needs_a_search(self):
        self.status(self.h, "abandoned")
        h = self.hyp("Y improves Z.")
        rn, rs = self.run_(0.1, "m")
        self.status(h, "inconclusive", rs)
        out = export(self.lab)
        c = self.claim(out, h)
        self.assertNotIn("novelty", c)
        self.assertIn(c["id"], out["unsearched"])
        self.assertIn("rule L43", " ".join(t["what"] for t in out["completion"]))

    def test_a_searched_hypothesis_is_no_prior_found(self):
        self.status(self.h, "abandoned")
        h = self.hyp("Y improves Z.", search={"by": "person", "at": AT, "query": "y z", "matches": []})
        rn, rs = self.run_(0.1, "m")
        self.status(h, "inconclusive", rs)
        out = export(self.lab)
        self.assertEqual(self.claim(out, h)["novelty"], "no_prior_found")
        self.assertEqual(out["unsearched"], [])

    def test_a_search_that_could_not_reach_entrylib_is_no_search(self):
        self.status(self.h, "abandoned")
        h = self.hyp("Y improves Z.", search={"by": "tool", "at": AT, "query": "y z", "unreachable": "offline"})
        rn, rs = self.run_(0.1, "m")
        self.status(h, "inconclusive", rs)
        self.assertNotIn("novelty", self.claim(export(self.lab), h))

    def test_records_before_v025_keep_their_default(self):
        self.status(self.h, "abandoned")
        h = self.hyp("Y improves Z.")
        rn, rs = self.run_(0.1, "m")
        self.status(h, "inconclusive", rs)
        self.assertEqual(self.claim(export(self.lab), h)["novelty"], "no_prior_found")
    test_records_before_v025_keep_their_default.lab_spec_version = "0.24"


class TestCommandLine(TestCli):
    def start(self):
        self.run_cli("lab", "init", "--title", "Study")
        self.run_cli("lab", "actor", "--kind", "agent", "--name", "A", "--model", "P|M|1",
                     "--record-source", "self_reported")
        self.run_cli("lab", "actor", "--kind", "human", "--name", "R", "--words", "I am R.",
                     "--given-at", "2026-11-12T10:00:00Z", "--by", "AC1")
        self.run_cli("lab", "question", "Does X help?", "--stage", "confirmation", "--by", "AC1")

    def last(self, etype):
        from claimset.lab.core import Lab
        return [e for e in Lab(os.environ["CLAIMSET_LAB"]).read() if e["type"] == etype][-1]

    def test_the_tool_searches_and_shows_what_it_found(self):
        self.start()
        found = [{"target": CLAIM, "statement": "X helps on monthly data."}]
        with searching(), mock.patch.object(_search, "try_search", return_value=(found, None)):
            code, out, err = self.run_cli("lab", "hypothesis", "X helps on monthly data.", "--question", "Q1",
                                          "--basis", "brief", "--by", "AC1")
        self.assertEqual(code, 0, err)
        self.assertIn(CLAIM, err)
        self.assertIn("capture --cite", err)
        s = self.last("hypothesis")["body"]["search"]
        self.assertEqual((s["by"], s["matches"]), ("tool", [CLAIM]))

    def test_far_results_are_not_matches(self):
        self.start()
        found = [{"target": CLAIM, "statement": "Bananas ripen faster in paper bags."}]
        with searching(), mock.patch.object(_search, "try_search", return_value=(found, None)):
            self.run_cli("lab", "hypothesis", "X helps on monthly data.", "--question", "Q1", "--basis", "brief",
                         "--by", "AC1")
        self.assertEqual(self.last("hypothesis")["body"]["search"]["matches"], [])

    def test_an_unreachable_entrylib_never_stops_the_work(self):
        self.start()
        with searching(), mock.patch.object(_search, "try_search", return_value=([], "could not search. More.")):
            code, out, err = self.run_cli("lab", "hypothesis", "X helps.", "--question", "Q1", "--basis", "brief",
                                          "--by", "AC1")
        self.assertEqual(code, 0)
        self.assertIn("--searched-by-hand", err)
        self.assertEqual(self.last("hypothesis")["body"]["search"]["unreachable"], "could not search")

    def test_a_search_by_hand(self):
        self.start()
        code, _, err = self.run_cli("lab", "hypothesis", "X helps.", "--question", "Q1", "--basis", "brief",
                                    "--searched-by-hand", "x helps forecasting", "--found", CLAIM, "--by", "AC1")
        self.assertEqual(code, 0, err)
        s = self.last("hypothesis")["body"]["search"]
        self.assertEqual((s["by"], s["query"], s["matches"]), ("person", "x helps forecasting", [CLAIM]))
        code, _, err = self.run_cli("lab", "hypothesis", "X helps.", "--question", "Q1", "--basis", "brief",
                                    "--found", CLAIM, "--by", "AC1")
        self.assertNotEqual(code, 0)

    def test_a_term_is_searched_among_published_definitions(self):
        self.start()
        found = ([{"target": DEFINITION, "term": "MASE", "definition": "d"}], '"MASE"', None)
        with searching(), mock.patch.object(_search, "definitions_of", return_value=found):
            code, _, err = self.run_cli("lab", "term", "MASE", "--kind", "variable", "--definition", "Mine.",
                                        "--by", "AC1")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.last("term")["body"]["search"]["matches"], [DEFINITION])

    def test_capture_cite_on_the_command_line(self):
        self.start()
        code, out, err = self.run_cli("lab", "capture", "--cite", CLAIM, "--name", WORDS_C["name"],
                                      "--statement", WORDS_C["statement"], "--by", "AC1")
        self.assertEqual((code, out), (0, "SR1"), err)
        code, _, err = self.run_cli("lab", "capture", "--name", "n", "--by", "AC1")
        self.assertNotEqual(code, 0)


class TestCompare(unittest.TestCase):
    def doc(self):
        return {"entry": {"id": "entrylib:2026.000099@v1"},
                "claims": [{"id": "C1", "statement": "X helps on monthly data.", "support": [{"kind": "argument"}]},
                           {"id": "C2", "statement": "Y helps.", "support": [{"kind": "argument"}]},
                           {"id": "C3", "statement": "Z holds.", "support": [{"kind": "assumption"}]}],
                "definitions": [{"id": "D1", "term": "MASE", "definition": "d"}],
                "cited_claims": [{"target": "entrylib:2026.000013@v6#C9"}]}

    def test_close_claims_and_definitions_are_listed(self):
        def nearby(text, portal=None, limit=5):
            if text.startswith("X"):
                return [{"target": CLAIM, "statement": "X helps."},
                        {"target": "entrylib:2026.000013@v6#C9", "statement": "cited already"},
                        {"target": "entrylib:2026.000099@v1#C1", "statement": "its own entry"}], "q", None
            return [], "q", None
        defs = ([{"target": DEFINITION, "term": "MASE", "definition": "theirs"}], '"MASE"', None)
        doc = self.doc()
        with searching(), mock.patch.object(_search, "nearby", side_effect=nearby), \
                mock.patch.object(_search, "definitions_of", return_value=defs):
            items, why = _search.compare(doc, unsearched=["C1", "C2"])
        self.assertIsNone(why)
        self.assertEqual([i["where"] for i in items], ["claims.C1", "definitions.D1"])
        self.assertIn(CLAIM, items[0]["what"])
        self.assertNotIn("C9", items[0]["what"])
        self.assertNotIn("2026.000099", items[0]["what"])
        self.assertNotIn("novelty", doc["claims"][0])            # something close: the writer decides
        self.assertEqual(doc["claims"][1]["novelty"], "no_prior_found")    # searched now, nothing close
        self.assertNotIn("novelty", doc["claims"][2])            # an assumption has none

    def test_unreachable_changes_nothing(self):
        doc = self.doc()
        with searching(), mock.patch.object(_search, "nearby", return_value=([], "q", "could not search")):
            self.assertEqual(_search.compare(doc, ["C2"]), ([], "could not search"))
        self.assertNotIn("novelty", doc["claims"][1])

    def test_off_searches_nothing(self):
        with mock.patch.object(_search, "nearby") as n:
            items, why = _search.compare(self.doc())
        n.assert_not_called()
        self.assertEqual(items, [])

    def test_export_lists_them_and_settles_novelty(self):
        out = {"draft": {"claims": [{"id": "C1", "statement": "Y helps.", "support": []}]},
               "unsearched": ["C1"],
               "completion": [{"where": "claims.C1.novelty", "what": "search (rule L43)"}]}
        with searching(), mock.patch.object(_search, "nearby", return_value=([], "q", None)):
            lab_cli._compare_with_entrylib(out)
        self.assertEqual(out["draft"]["claims"][0]["novelty"], "no_prior_found")
        self.assertEqual(out["completion"], [])
        with searching(), mock.patch.object(_search, "nearby", return_value=([], "q", "could not search")):
            out["unsearched"], out["draft"]["claims"][0] = ["C1"], {"id": "C1", "statement": "Y helps."}
            lab_cli._compare_with_entrylib(out)
        self.assertIn("by hand", out["completion"][-1]["what"])

    def test_preview_prints_them(self):
        from claimset import preview
        text = preview.entrylib({"entrylib": [{"where": "claims.C1", "what": "EntryLib publishes …"}]})
        self.assertIn("claims.C1", text)
        self.assertIn("could not be searched", preview.entrylib({"entrylib": [], "entrylib_note": "down. x"}))
        self.assertEqual(preview.entrylib({"entrylib": [], "entrylib_note": "automatic searches are off "
                                                                             "($CLAIMSET_SEARCH)"}), "")

    def test_close(self):
        self.assertTrue(_search.close("X helps on monthly data.", "On monthly data, X helps forecasts."))
        self.assertFalse(_search.close("X helps on monthly data.", "Bananas ripen in paper bags."))

    def test_definitions_are_read_from_the_bundles(self):
        from claimset.submit import SubmitError

        def request(method, url, *a, **k):
            if "/api/search/definitions" in url:            # a platform without definition search
                raise SubmitError("the portal answered 404 Not Found", {}, 404)
            if "/api/search/claims" in url:
                return {"results": [{"id": CLAIM, "bundle_json": "https://entrylib.org/p/2026.000013/C4.json"}]}
            return {"definitions": [{"id": "D5", "term": "mase", "definition": "theirs"},
                                    {"id": "D6", "term": "RMSE", "definition": "other"}]}
        with mock.patch.object(_search, "_request", side_effect=request):
            found, query, why = _search.definitions_of("MASE")
        self.assertEqual(found, [{"target": DEFINITION, "term": "mase", "definition": "theirs"}])
        self.assertEqual((query, why), ('"MASE"', None))


class TestLiteratureStep(LabCase):
    def test_asked_once_before_exploring(self):
        self.lab.append("actor", {"kind": "human", "name": "S", "words": "I am S.", "given_at": AT}, by=self.agent)
        q = self.add("question", {"text": "What drives Y?", "stage": "exploration"})
        steps = [w for w, _ in nextstep.steps(self.lab.read())]
        self.assertTrue(any(w.startswith(f"before exploring {q}, ask") and "wider literature" in w for w in steps),
                        steps)
        self.add("extension", {"name": "review", "version": "0.1"})
        self.add("protocol", {"question": q, "sources": ["EntryLib (by the tool)", "Scopus (by AC1)"],
                              "include": ["studies of Y"]})
        steps = [w for w, _ in nextstep.steps(self.lab.read())]
        self.assertFalse(any("wider literature" in w for w in steps), steps)


if __name__ == "__main__":
    unittest.main()
