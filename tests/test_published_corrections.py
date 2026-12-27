"""Departures from a source (claimset spec §3.1, rule 119): the one list `study.departures`, of the corrections of
the published paper a native claimset restates, and of a conversion's corrections of misprints and the fields it
inferred; and departures in the reading view. From a claimset whose authors corrected conditions their published
paper had left out."""

import os
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset.render import render  # noqa: E402
from claimset.validate import corrections, departures, inferred_fields, validate  # noqa: E402
from shapes import v047  # noqa: E402

NATIVE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))
CLAIM = NATIVE["claims"][0]["id"]
PERSON = NATIVE["contributors"][0]["id"]


def corrected(*entries):
    """The native example restating its published paper, with these departures from it (study.departures)."""
    d = copy.deepcopy(NATIVE)
    d["study"]["published_as"] = {"id_type": "doi", "id": "10.1002/nav.22074"}
    d["study"]["departures"] = list(entries)
    return d


def corrected_v047(*entries):
    d = v047(copy.deepcopy(NATIVE))
    d["study"]["published_as"] = {"id_type": "doi", "id": "10.1002/nav.22074", "corrections": list(entries)}
    return d


def entry(**over):
    e = {"kind": "correction", "field": f"{CLAIM}.statement", "where": "Section 3.3",
         "printed": "alpha1 > 1 gives exponential growth", "recorded": "alpha1 > 1 and alpha0 < 2",
         "reason": "At alpha0 = 2.2, alpha1 = 1.2 the dominant eigenvalue is -1.287.", "found_by": PERSON}
    e.update(over)
    return e


def r99(d, rule="100"):
    return [e for e in validate(d).errors if e["rule"] == rule]


class TestRule99(unittest.TestCase):
    def test_valid_corrections_pass(self):
        ok = corrected_v047(entry(), entry(kind="misprint", field="E1", where="Equation (E9), Appendix E"),
                            {k: v for k, v in entry().items() if k != "found_by"})
        self.assertEqual(r99(ok), [])
        self.assertEqual(r99(NATIVE), [])

class TestRule119(unittest.TestCase):
    """One list, `study.departures`, for a converted claimset's source and for the published paper a native one
    restates."""

    def test_valid_corrections_pass(self):
        ok = corrected(entry(), entry(kind="misprint", field="E1", where="Equation (E9), Appendix E"),
                       {k: v for k, v in entry().items() if k != "found_by"})
        self.assertEqual(validate(ok).errors, [])
        self.assertEqual([x["against"] for x in departures(ok)], ["published"] * 3)
        self.assertEqual(corrections(ok), departures(ok))             # each of them corrects the paper

    def test_broken_corrections_fail(self):
        for bad, where in ((entry(kind="typo"), "kind"), (entry(where=" "), "where"),
                           (entry(field="Z9.statement"), "field"), (entry(found_by="P99"), "found_by"),
                           (entry(found_by=["P1"]), "found_by"), (dict(entry(), page=3), "page"), ("text", "]")):
            found = r99(corrected(bad), "119")
            self.assertTrue(found and found[0]["where"].endswith(where), (bad, found))
        d = corrected()
        self.assertEqual(len(r99(d, "119")), 1)                       # an empty list
        d = corrected(entry())
        del d["study"]["published_as"]
        self.assertEqual(len(r99(d, "119")), 1)                       # nothing to correct

    def test_the_lists_of_earlier_versions_are_removed(self):
        d = corrected(entry())
        d["study"]["published_as"]["corrections"] = [entry()]
        self.assertEqual({e["rule"] for e in validate(d).errors}, {"118"})
        d = corrected(entry())
        d["study"]["corrections"] = d["study"].pop("departures")       # its name until v0.51
        self.assertEqual({e["rule"] for e in validate(d).errors}, {"118"})
        for field in ("provenance", "field_provenance"):              # a claim says nothing of its provenance
            d = copy.deepcopy(NATIVE)
            d["claims"][0][field] = "author_stated" if field == "provenance" else {"statement": "inferred"}
            self.assertEqual({e["rule"] for e in validate(d).errors}, {"118"}, field)

    def test_a_conversion_corrects_only_misprints(self):
        d = copy.deepcopy(NATIVE)
        d["study"]["converted_from"] = {}
        d["study"]["departures"] = [entry(kind="misprint")]
        self.assertEqual(r99(d, "119"), [])
        self.assertEqual([x["against"] for x in corrections(d)], ["source"])
        d["study"]["departures"] = [entry()]
        self.assertTrue(r99(d, "119")[0]["where"].endswith("kind"))

    def test_a_conversion_says_what_it_inferred(self):
        d = copy.deepcopy(NATIVE)
        d["study"]["converted_from"] = {}
        inferred = {"kind": "inferred", "field": f"{CLAIM}.scope", "where": "Section 2",
                    "reason": "The paper gives the data only in its Table 1."}
        d["study"]["departures"] = [entry(kind="misprint"), inferred]
        self.assertEqual(r99(d, "119"), [])
        self.assertEqual(corrections(d), departures(d)[:1])            # an inferred field corrects nothing
        self.assertEqual(inferred_fields(d, d["claims"][0]), ["statement", "scope"])
        d["study"]["departures"] = [dict(inferred, printed="x")]       # the source does not state it
        self.assertTrue(r99(d, "119")[0]["where"].endswith("printed"))
        d["study"]["departures"] = [{k: v for k, v in inferred.items() if k != "reason"}]
        self.assertTrue(r99(d, "119")[0]["where"].endswith("reason"))
        native = corrected(inferred)                                   # a native claimset infers nothing
        self.assertTrue(r99(native, "119")[0]["where"].endswith("kind"))


class TestReadingView(unittest.TestCase):
    def test_a_corrected_claim_is_marked_and_listed(self):
        text = render(corrected(entry()))
        self.assertIn("departs from the published paper in 1 place (DEPARTURES)", text)
        self.assertIn("  corrected from the published paper (correction; Section 3.3): printed alpha1 > 1 gives "
                      "exponential growth", text)
        section = text.split("\nDEPARTURES\n", 1)[1]
        self.assertTrue(section.startswith(f"{CLAIM}.statement [correction; Section 3.3; found by {PERSON}] printed "))

    def test_a_converted_source_s_corrections_are_shown_too(self):
        d = copy.deepcopy(NATIVE)
        d["study"]["converted_from"] = {}
        d["study"]["departures"] = [{"kind": "misprint", "field": f"{CLAIM}.statement", "where": "p6.4",
                                     "printed": "x", "recorded": "y", "reason": "z"},
                                    {"kind": "inferred", "field": f"{CLAIM}.scope", "where": "p2.1",
                                     "reason": "Only Table 1 names the data."}]
        text = render(d)
        self.assertIn("departs from the source in 2 places", text)
        self.assertIn("  corrected from the source (misprint; p6.4): printed x", text)
        self.assertIn("  inferred, not stated by the source (scope; p2.1)", text)
        self.assertIn(f"{CLAIM}.scope [inferred; p2.1] Only Table 1 names the data.", text)

    def test_nothing_without_corrections(self):
        self.assertNotIn("DEPARTURES", render(NATIVE))


if __name__ == "__main__":
    unittest.main()
