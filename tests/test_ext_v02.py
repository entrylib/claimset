"""Version 0.2 of the review and qualitative extensions (spec/extensions/review-v0.2.md, qualitative-v0.2.md) and what
claimset v0.49 adds for them: blocks on plans and support entries (§2.7, rule 80), the retirement of 0.1 for new files
(rule 129), the readers' accessors (validate.review_*, qualitative_counts, test_quantities), the reader's view
(with_derived_values) and `claimset migrate`."""

import copy
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"

from claimset import extensions as ext  # noqa: E402
from claimset.migrate import migrate  # noqa: E402
from claimset.render import render  # noqa: E402
from claimset.validate import (claim_test, qualitative_counts, review_artefact, review_contested_by,  # noqa: E402
                               review_extracts, review_flow, test_quantities, validate, with_derived_values, SCHEMA_VERSION)

from test_ext_review import reviewed  # noqa: E402

NATIVE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))
LAB = json.loads((ROOT / "examples" / "submission-from-lab.json").read_text(encoding="utf-8"))
QUOTE = "the squared error scoring function is consistent"


def target(d):
    """The claim the review blocks are on: the example's first claim that is not an assumption."""
    return next(c for c in d["claims"] if all(s.get("kind") != "assumption" for s in c["support"]))


def cited(d):
    """The target claim's cited support entry of B90."""
    return next(s for s in target(d)["support"] if s.get("reference") == "B90")


def review02():
    """The native example as a review of version 0.2: a reference read in full, the artefact holding the copy that
    was read naming it, a cited support entry with its extract, a work that disagrees with the claim, a protocol, a
    search and a flow without identified."""
    d = copy.deepcopy(NATIVE)
    d["extensions"] = {"review": "0.2"}
    d.setdefault("references", []).append({"id": "B90", "target": "10.1198/jasa.2011.r10138", "id_type": "doi",
                                          "ext": {"review": {"read": "full_text", "version": "preprint",
                                                             "checked_on": "2026-11-13"}}})
    d["artefacts"].append({"id": "A90", "kind": "data", "version": "sha256:1111", "reference": "B90",
                           "description": "The preprint of B90 that was read, captured on 2026-11-13.",
                           "uri": "https://arxiv.org/abs/0912.0902",
                           "availability": {"level": "author_only", "reason": "legal", "content_hash": "sha256:1111"}})
    c = target(d)
    c["support"].append({"kind": "cited", "reference": "B90", "locator": "Section 5",
                         "ext": {"review": {"extracts": [{"exact": QUOTE, "artefact": "A90"}]}}})
    c["ext"] = {"review": {"kind": "summary", "contested_by": [{"reference": "B1", "note": "Prefers a scale-dependent "
                                                                                     "measure for this comparison."}]}}
    d["study"]["ext"] = {"review": {
        "protocol": {"sources": ["Google Scholar"], "include": ["methodological papers"]},
        "searches": [{"source": "Google Scholar", "query": "consistent scoring", "date": "2026-11-13", "results": 7},
                     {"source": "Scopus", "query": "consistent scoring function", "date": "2026-11-13", "results": 5}],
        "flow": {"screened": 12, "excluded_screening": 10, "assessed": 2, "included": 1}}}
    return d


def qual02():
    """The lab example as a qualitative study of version 0.2: a code, and on plan G1 a count of it, which gives G1's
    test the quantity n; the claim of G1 with a test flag."""
    d = copy.deepcopy(LAB)
    d["extensions"] = {"qualitative": "0.2"}
    d["definitions"].append({"id": "D90", "term": "arrange for ensemble", "kind": "concept",
                             "definition": "A request to arrange music for named instruments.",
                             "ext": {"qualitative": {"code": {"include": "asks for automatic arranging"}}}})
    plan(d)["ext"] = {"qualitative": {"counts": {"n": {"codes": ["D90"], "distinct_by": "year"}}}}
    claim(d)["ext"] = {"qualitative": {"test_flags": ["coded_before_plan"]}}
    return d


def plan(d, pid="G1"):
    return next(p for p in d["plans"] if p["id"] == pid)


def claim(d, pid="G1"):
    return next(c for c in d["claims"] if c.get("plan") == pid)


def rules(report):
    return sorted({e["rule"] for e in report.errors})


def warnings(report, prefix="review."):
    return sorted({w["rule"] for w in report.warnings if w["rule"].startswith(prefix)})


def v048(d):
    d["schema_version"] = "0.48"
    return d


class TestReview(unittest.TestCase):
    """Review 0.2 in a claimset (review-v0.2.md §1)."""

    def test_a_review_is_valid_and_quiet(self):
        r = validate(review02())
        self.assertEqual(r.errors, [])
        self.assertEqual(warnings(r), [])

    def test_rule_1_where_blocks_are_and_their_fields(self):
        d = review02()
        cited(d)["ext"]["review"]["notes"] = "x"
        self.assertEqual(rules(validate(d)), ["review.1"])
        d = review02()
        s = next(s for s in target(d)["support"] if s.get("kind") != "cited")
        s["ext"] = {"review": {"extracts": [{"text": "a passage"}]}}           # on a support entry not of kind cited
        self.assertEqual(rules(validate(d)), ["review.1"])

    def test_rule_2_how_a_reference_was_read(self):
        d = review02()
        d["references"][-1]["ext"]["review"]["read"] = "skimmed"
        self.assertEqual(rules(validate(d)), ["review.2"])

    def test_rule_3_extracts(self):
        for broken in ({"artefact": "A90"}, {"exact": QUOTE, "artefact": "A99"}, {"exact": QUOTE, "start": 5, "end": 2},
                       {"exact": QUOTE, "page": 3}):
            d = review02()
            cited(d)["ext"]["review"]["extracts"] = [broken]
            self.assertEqual(rules(validate(d)), ["review.3"], broken)
        d = review02()
        cited(d)["ext"]["review"]["extracts"] = []
        self.assertEqual(rules(validate(d)), ["review.3"])
        d = review02()
        cited(d)["ext"]["review"]["extracts"] = [{"text": "Squared error is consistent for the mean."}]
        self.assertEqual(rules(validate(d)), [])

    def test_rule_4_kind_and_contested_by(self):
        d = review02()
        target(d)["ext"]["review"]["kind"] = "opinion"
        self.assertEqual(rules(validate(d)), ["review.4"])
        for broken in ([], [{"reference": "B99", "note": "n"}], [{"reference": "B1"}], [{"reference": "B1", "note": " "}],
                       {"reference": "B1", "note": "n"}):
            d = review02()
            target(d)["ext"]["review"]["contested_by"] = broken
            self.assertEqual(rules(validate(d)), ["review.4"], broken)

    def test_rule_5_protocol_searches_flow_flags(self):
        d = review02()
        d["study"]["ext"]["review"]["searches"][0]["date"] = "13/11/2026"
        self.assertEqual(rules(validate(d)), ["review.5"])
        d = review02()
        d["study"]["ext"]["review"]["flow"]["included"] = 3
        self.assertEqual(rules(validate(d)), ["review.5"])

    def test_rule_6_what_0_1_wrote_twice(self):
        cases = [
            lambda d: target(d)["ext"]["review"].update(extracts=[{"reference": "B90", "exact": QUOTE}]),
            lambda d: d["references"][-1]["ext"]["review"].update(artefact="A90"),
            lambda d: cited(d)["ext"]["review"]["extracts"][0].update(reference="B90"),
            lambda d: cited(d)["ext"]["review"]["extracts"][0].update(locator="Section 5"),
            lambda d: d["study"]["ext"]["review"]["flow"].update(identified=12),
        ]
        for change in cases:
            d = review02()
            change(d)
            r = validate(d)
            self.assertEqual(rules(r), ["review.6"])
            self.assertTrue(any("claimset migrate" in e["message"] for e in r.errors), r.errors)
        d = review02()                          # without searches, identified is the flow's own count
        del d["study"]["ext"]["review"]["searches"]
        d["study"]["ext"]["review"]["flow"]["identified"] = 12
        self.assertEqual(rules(validate(d)), [])

    def test_rule_7_a_claimset_of_v0_49_or_later(self):
        d = v048(copy.deepcopy(NATIVE))
        d["extensions"] = {"review": "0.2"}
        d["study"]["ext"] = {"review": {"protocol": {"sources": ["Google Scholar"], "include": ["any"]}}}
        self.assertEqual(rules(validate(d)), ["review.7"])
        d["extensions"] = {"review": "0.1"}
        self.assertEqual(rules(validate(d)), [])

    def test_warning_2_no_extract_on_the_cited_entries(self):
        d = review02()
        del cited(d)["ext"]
        self.assertEqual(warnings(validate(d)), ["review.w2"])

    def test_warning_3_no_searches(self):
        d = review02()
        del d["study"]["ext"]["review"]["searches"]
        target(d)["role"] = "principal"
        self.assertIn("review.w3", warnings(validate(d)))
        d = review02()
        target(d)["role"] = "principal"
        self.assertNotIn("review.w3", warnings(validate(d)))

    def test_contested_by_is_not_a_relation(self):
        """Review 0.2 keeps contested_by (§1.2): it gives the claim no relation, so no novelty."""
        d = review02()
        c = target(d)
        self.assertNotIn("relations", c)
        view = with_derived_values(d)["claims"][d["claims"].index(c)]
        self.assertNotEqual(view.get("novelty"), "refutation")
        self.assertEqual(view["ext"]["review"]["contested_by"], c["ext"]["review"]["contested_by"])


class TestQualitative(unittest.TestCase):
    """Qualitative 0.2 in a claimset (qualitative-v0.2.md §1)."""

    def test_valid(self):
        self.assertEqual(validate(qual02()).errors, [])

    def test_a_count_gives_its_plan_s_test_a_quantity(self):
        d = qual02()
        c = claim(d)
        self.assertEqual(test_quantities(d, c)["n"], {"variable": "count: n"})
        self.assertEqual(claim_test(d, c)["quantities"]["n"], {"variable": "count: n"})
        self.assertIn("lower", test_quantities(d, c))
        self.assertNotIn("n", plan(d)["test"]["quantities"])               # derived, not written
        self.assertEqual(test_quantities(d, claim(d, "G2")).get("n"), None)  # another plan's claim
        self.assertEqual(with_derived_values(d)["claims"][d["claims"].index(c)]["test"]["quantities"]["n"],
                         {"variable": "count: n"})

    def test_a_test_decided_by_counts_alone_is_computed(self):
        d = qual02()
        plan(d)["test"].update(quantities={}, supported="n >= 3", not_supported="n < 3")
        del plan(d)["test"]["quantities"]
        c = claim(d)
        self.assertEqual(test_quantities(d, c), {"n": {"variable": "count: n"}})
        view = with_derived_values(d)["claims"][d["claims"].index(c)]
        self.assertEqual(view["test"]["verdict"], "computed")
        self.assertFalse({"47", "66", "qualitative.4"} & set(rules(validate(d))), validate(d).errors)

    def test_rule_1_fields(self):
        d = qual02()
        plan(d)["ext"]["qualitative"]["theme"] = "x"
        self.assertEqual(rules(validate(d)), ["qualitative.1"])

    def test_rule_2_codes(self):
        d = qual02()
        d["definitions"][-1]["kind"] = "variable"
        self.assertIn("qualitative.2", rules(validate(d)))

    def test_rule_3_test_flags(self):
        d = qual02()
        claim(d)["ext"]["qualitative"]["test_flags"] = ["code_changed_after_plan"]
        self.assertEqual(rules(validate(d)), ["qualitative.3"])

    def test_rule_4_counts(self):
        cases = [
            lambda d: plan(d)["ext"]["qualitative"]["counts"]["n"].update(codes=["D1"]),        # not a code
            lambda d: plan(d)["ext"]["qualitative"]["counts"]["n"].update(unit="page"),
            lambda d: plan(d)["ext"]["qualitative"].update(counts={}),
            lambda d: plan(d)["ext"]["qualitative"].update(counts={"n-1": {"codes": ["D90"]}}),
            lambda d: plan(d)["ext"]["qualitative"].update(counts={"alpha": {"codes": ["D90"]}}),  # a parameter
            lambda d: plan(d)["ext"]["qualitative"].update(counts={"lower": {"codes": ["D90"]}}),  # a quantity
        ]
        for i, change in enumerate(cases):
            d = qual02()
            change(d)
            self.assertIn("qualitative.4", rules(validate(d)), i)
            self.assertEqual(set(rules(validate(d))) - {"qualitative.4", "47", "66", "91"}, set(), i)

    def test_rule_4_counts_on_a_plan_without_a_test(self):
        d = qual02()
        g = plan(d)
        g["estimate"] = {"estimands": {"m": {"variable": "x"}}}
        del g["test"]
        self.assertIn("qualitative.4", rules(validate(d)))

    def test_rule_5_what_0_1_wrote_twice(self):
        d = qual02()
        claim(d)["ext"]["qualitative"]["counts"] = {"n": {"codes": ["D90"]}}
        self.assertEqual(rules(validate(d)), ["qualitative.5"])
        d = qual02()
        plan(d)["test"]["quantities"]["n"] = {"variable": "count: n"}
        r = validate(d)
        self.assertEqual(rules(r), ["qualitative.5"])
        self.assertIn("plans:G1.test.quantities.n", [e["where"] for e in r.errors])

    def test_rule_6_a_claimset_of_v0_49_or_later(self):
        d = v048(copy.deepcopy(LAB))
        d["extensions"] = {"qualitative": "0.2"}
        d["definitions"].append({"id": "D90", "term": "arrange for ensemble", "kind": "concept",
                                 "definition": "A request to arrange music for named instruments.",
                                 "ext": {"qualitative": {"code": {"include": "asks for automatic arranging"}}}})
        self.assertEqual(rules(validate(d)), ["qualitative.6"])
        d["extensions"] = {"qualitative": "0.1"}
        self.assertEqual(rules(validate(d)), [])

    def test_counts_accessor(self):
        d = qual02()
        self.assertEqual(qualitative_counts(d, claim(d)), {"n": {"codes": ["D90"], "distinct_by": "year"}})
        self.assertEqual(qualitative_counts(d, claim(d, "G2")), {})
        view = with_derived_values(d)
        self.assertEqual(view["claims"][d["claims"].index(claim(d))]["ext"]["qualitative"]["counts"],
                         {"n": {"codes": ["D90"], "distinct_by": "year"}})
        self.assertNotIn("counts", with_derived_values(d, validating=True)["claims"][d["claims"].index(claim(d))]
                         ["ext"]["qualitative"])
        old = v048(copy.deepcopy(d))                                 # version 0.1: on the claim, as written
        old["extensions"] = {"qualitative": "0.1"}
        del plan(old)["ext"]
        claim(old)["ext"]["qualitative"]["counts"] = {"n": {"codes": ["D90"]}}
        self.assertEqual(qualitative_counts(old, claim(old)), {"n": {"codes": ["D90"]}})


class TestCore(unittest.TestCase):
    """Claimset v0.49: blocks on plans and support entries (§2.7, rule 80), and rule 129."""

    def test_rule_80_blocks_on_plans_and_support_entries_need_a_declared_extension(self):
        d = qual02()
        del d["extensions"]
        self.assertIn("80", rules(validate(d)))
        d = review02()
        del d["extensions"]
        self.assertIn("80", rules(validate(d)))

    def test_rule_80_a_v0_48_file_has_no_blocks_on_plans(self):
        d = v048(qual02())
        d["extensions"] = {"qualitative": "0.1"}
        claim(d)["ext"]["qualitative"].pop("test_flags")
        self.assertIn("80", rules(validate(d)))

    def test_rule_129_a_retired_version(self):
        for name in ("review", "qualitative"):
            d = copy.deepcopy(NATIVE)
            d["extensions"] = {name: "0.1"}
            r = validate(d)
            self.assertEqual(rules(r), ["129"], name)
            message = next(e["message"] for e in r.errors if e["rule"] == "129")
            self.assertIn("claimset migrate", message)
            self.assertIn(ext.current(name, "0.49"), message)             # the version to declare now
            self.assertEqual(rules(validate(v048(d))), [], name)      # a file of v0.48 keeps it
        self.assertEqual(rules(validate(reviewed())), [])

    def test_registry(self):
        self.assertEqual(ext.retired("review", "0.1", "0.49"), "0.49")
        self.assertIsNone(ext.retired("review", "0.1", "0.48"))
        self.assertIsNone(ext.retired("review", "0.2", "0.49"))
        self.assertEqual(ext.current("review", "0.49"), "0.3")          # 0.3 too (review 0.3, review.7)
        self.assertIsNone(ext.retired("review", "0.2", "0.51"))         # 0.2 stays valid
        self.assertEqual(ext.current("linguistics", "0.49"), "0.1")
        self.assertEqual(ext.current("review", "0.48"), "0.1")          # 0.2 is for claimsets of v0.49 and later


class TestAccessors(unittest.TestCase):
    """The readers' accessors give the values of 0.1 from files of either version (validate.py)."""

    def test_review_0_2(self):
        d = review02()
        c = target(d)
        self.assertEqual(review_extracts(d, c), [{"reference": "B90", "locator": "Section 5", "exact": QUOTE,
                                                  "artefact": "A90"}])
        self.assertEqual(review_contested_by(d, c), c["ext"]["review"]["contested_by"])
        self.assertEqual(review_contested_by(d, d["claims"][0]), [])                   # an assumption, no block
        self.assertEqual(review_artefact(d, "B90"), "A90")
        self.assertIsNone(review_artefact(d, "B1"))
        self.assertEqual(review_flow(d), {"identified": 12, "screened": 12, "excluded_screening": 10, "assessed": 2,
                                          "included": 1})

    def test_review_0_1(self):
        d = reviewed()
        c = target(d)
        c["ext"]["review"]["contested_by"] = [{"reference": "B1", "note": "n"}]
        d["references"][-1]["ext"]["review"]["artefact"] = "A1"
        self.assertEqual(review_extracts(d, c), c["ext"]["review"]["extracts"])
        self.assertEqual(review_contested_by(d, c), [{"reference": "B1", "note": "n"}])
        self.assertEqual(review_artefact(d, "B90"), "A1")
        self.assertEqual(review_flow(d)["identified"], 12)

    def test_the_reader_s_view_of_0_2_is_shaped_as_0_1(self):
        d = review02()
        view = with_derived_values(d)
        c = target(view)
        self.assertEqual(c["ext"]["review"]["extracts"], review_extracts(d, target(d)))
        self.assertEqual(next(r for r in view["references"] if r["id"] == "B90")["ext"]["review"]["artefact"], "A90")
        self.assertEqual(view["study"]["ext"]["review"]["flow"]["identified"], 12)
        self.assertEqual(d, review02())                               # the file is not changed
        checked = with_derived_values(d, validating=True)             # the validator reads the file as written
        self.assertNotIn("extracts", target(checked)["ext"]["review"])
        self.assertNotIn("identified", checked["study"]["ext"]["review"]["flow"])
        self.assertIn(QUOTE, render(d))


class TestMigrate(unittest.TestCase):
    """`claimset migrate` brings blocks of 0.1 to 0.2 (claimset v0.49, review-v0.2.md, qualitative-v0.2.md)."""

    def test_review(self):
        d = reviewed()
        d["artefacts"].append({"id": "A90", "kind": "data", "version": "sha256:1111",
                               "description": "The preprint of B90 that was read.", "uri": "https://arxiv.org/abs/0912.0902",
                               "availability": {"level": "author_only", "reason": "legal", "content_hash": "sha256:1111"}})
        d["references"][-1]["ext"]["review"]["artefact"] = "A90"
        d["references"].append({"id": "B91", "target": "10.1/other", "id_type": "doi"})
        target(d)["ext"]["review"]["contested_by"] = [{"reference": "B91", "note": "finds the opposite"}]
        before = {"extracts": review_extracts(d, target(d)), "contested_by": review_contested_by(d, target(d)),
                  "artefact": review_artefact(d, "B90"), "flow": review_flow(d)}
        out, done, todo = migrate(d)
        self.assertEqual((out["schema_version"], out["extensions"]["review"]), (SCHEMA_VERSION, "0.2"))
        c = target(out)
        self.assertEqual(cited(out)["ext"]["review"]["extracts"], [{"exact": QUOTE}])
        self.assertNotIn("extracts", c["ext"]["review"])
        self.assertEqual(c["ext"]["review"]["contested_by"], [{"reference": "B91", "note": "finds the opposite"}])
        self.assertNotIn("relations", c)                              # kept as written: no relation is added
        self.assertNotIn("artefact", out["references"][-2]["ext"]["review"])
        self.assertEqual(next(a for a in out["artefacts"] if a["id"] == "A90")["reference"], "B90")
        self.assertNotIn("identified", out["study"]["ext"]["review"]["flow"])
        after = {"extracts": review_extracts(out, c), "contested_by": review_contested_by(out, c),
                 "artefact": review_artefact(out, "B90"), "flow": review_flow(out)}
        self.assertEqual(after, before)                              # the same facts, each written once
        self.assertFalse([t for t in todo if "contested_by" in t or "B91" in t], todo)
        self.assertFalse([x for x in done if "contested_by" in x], done)
        self.assertTrue(any("extensions.review: 0.1 -> 0.2" in x for x in done), done)
        self.assertFalse([e for e in validate(out).errors if e["rule"].startswith(("review.", "129", "80"))],
                         validate(out).errors)

    def test_review_what_it_cannot_tell(self):
        d = reviewed()
        target(d)["ext"]["review"]["extracts"].append({"reference": "B90", "locator": "Section 7", "text": "t"})
        d["references"][-1]["ext"]["review"]["artefact"] = "A1"         # A1 names no reference: it is set
        d["artefacts"][0]["reference"] = "B1"                           # ...unless it names another
        d["study"]["ext"]["review"]["flow"]["identified"] = 13
        out, done, todo = migrate(d)
        self.assertTrue(any("Section 7" in t and "support entry was added" in t for t in todo), todo)
        self.assertIn({"kind": "cited", "reference": "B90", "locator": "Section 7",
                       "ext": {"review": {"extracts": [{"text": "t"}]}}}, target(out)["support"])
        self.assertTrue(any("ext.review.artefact" in t and "B1" in t for t in todo), todo)
        self.assertTrue(any("identified is 13" in t for t in todo), todo)
        self.assertEqual(out["study"]["ext"]["review"]["flow"]["identified"], 13)
        self.assertIn("review.6", rules(validate(out)))                # left for the writer, and the rule says so

    def test_qualitative(self):
        d = v048(qual02())
        d["extensions"] = {"qualitative": "0.1"}
        counts = plan(d)["ext"].pop("qualitative")["counts"]
        del plan(d)["ext"]
        claim(d)["ext"]["qualitative"]["counts"] = counts
        plan(d)["test"]["quantities"]["n"] = {"variable": "count: n"}
        self.assertEqual(rules(validate(d)), [])
        out, done, todo = migrate(d)
        self.assertEqual(out["extensions"], {"qualitative": "0.2"})
        self.assertEqual(plan(out)["ext"]["qualitative"]["counts"], counts)
        self.assertEqual(claim(out)["ext"]["qualitative"], {"test_flags": ["coded_before_plan"]})
        self.assertNotIn("n", plan(out)["test"]["quantities"])
        self.assertEqual(test_quantities(out, claim(out))["n"], {"variable": "count: n"})
        self.assertEqual(validate(out).errors, [])
        self.assertEqual(todo, [])
        self.assertEqual(out, qual02())

    def test_qualitative_what_it_cannot_tell(self):
        d = v048(qual02())
        d["extensions"] = {"qualitative": "0.1"}
        del plan(d)["ext"]
        claim(d)["ext"]["qualitative"]["counts"] = {"n": {"codes": ["D90"]}}
        plan(d)["test"]["quantities"]["n"] = {"variable": "a coded share"}        # not the count's quantity
        out, done, todo = migrate(d)
        self.assertTrue(any("plans:G1.test.quantities.n" in t and "rename the count" in t for t in todo), todo)
        self.assertIn("qualitative.4", rules(validate(out)))


if __name__ == "__main__":
    unittest.main()
