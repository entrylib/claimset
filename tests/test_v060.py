"""What v0.60 changed in the claimset format: a claim's one `strength` (rules 139, 23, 35); a support entry's `kind`
derived where what it points to gives it (rules 137, 27, 13; §4); the fields that are not written (rule 118);
advice kept apart from warnings (§10.15); `claimset migrate` from v0.51; and the view pages written for earlier
versions read."""

import copy
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import lean  # noqa: E402
from claimset import validate as V  # noqa: E402
from claimset.migrate import migrate  # noqa: E402
from claimset.render import render  # noqa: E402

NATIVE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))
PUBLISHED = json.loads((ROOT / "examples" / "published-native.json").read_text(encoding="utf-8"))
LAB = json.loads((ROOT / "examples" / "submission-from-lab.json").read_text(encoding="utf-8"))
V051 = ROOT / "tests" / "legacy" / "0.51"


def rules(d, published=False):
    return sorted({e["rule"] for e in V.validate(d, published=published).errors})


def where(d, rule, published=False):
    return [e["where"] for e in V.validate(d, published=published).errors if e["rule"] == rule]


def claim(d, cid="C2"):
    return next(c for c in d["claims"] if c["id"] == cid)


def converted():
    d = copy.deepcopy(NATIVE)
    d["study"].pop("autonomy")
    d["study"]["converted_from"] = {"source_id": "arXiv:2601.00000", "id_type": "arxiv", "source_version": "v2",
                                    "source_licence": "CC-BY-4.0", "source_authors": [{"name": "B. Scholar"}],
                                    "source_status_at_conversion": "active", "date": "2026-10-14"}
    d["contributors"] = [
        {"id": "P1", "type": "agent", "name": "Converter", "positions": ["converter"],
         "models": [{"model": "M1", "role": "sole"}], "credit_roles": ["data_curation"],
         "ai_tasks": [{"task": "json_preparation", "extent": "full"}], "tools": ["file_access"],
         "record_source": "harness"},
        {"id": "P3", "type": "organisation", "name": "Example Ltd", "registration": "00000000",
         "positions": ["conversion_guarantor"], "credit_roles": ["validation"]}]
    for c in d["claims"]:
        c["source_spans"] = ["sec1:p1"]
        c.pop("strength", None)
    return d


class TestStrength(unittest.TestCase):
    def test_the_example_gives_one_strength_with_its_rationale(self):
        self.assertEqual(sorted(claim(NATIVE)["strength"]), ["level", "rationale"])
        self.assertEqual(rules(NATIVE), [])

    def test_a_claim_without_one_is_valid(self):
        d = copy.deepcopy(NATIVE)
        del claim(d)["strength"]
        self.assertEqual(rules(d), [])

    def test_rule_139_its_form(self):
        for bad, at in (("moderate", "strength"), ({"level": "strong", "rationale": "x"}, "level"),
                        ({"level": "low"}, "rationale"), ({"level": "low", "rationale": " "}, "rationale"),
                        ({"level": "low", "rationale": "x", "by": "author"}, "by"),
                        ({"level": "low", "rationale": "x", "source_span": "p. 3"}, "source_span"),
                        ({"level": ["low"], "rationale": "x"}, "level")):
            d = copy.deepcopy(NATIVE)
            claim(d)["strength"] = bad
            found = where(d, "139")
            self.assertTrue(found and found[0].endswith(at), (bad, found))

    def test_rule_139_no_assumption_has_one(self):
        d = copy.deepcopy(NATIVE)
        claim(d, "C1")["strength"] = {"level": "high", "rationale": "Well known."}
        self.assertEqual(where(d, "139"), ["claims:C1.strength"])

    def test_rule_35_no_formal_claim_has_one(self):
        d = copy.deepcopy(NATIVE)
        d["evidence"].append({"id": "E2", "profile": "formal", "availability": {"level": "public"},
                              "description": "Derivation.", "foundation": "ZFC",
                              "steps": [{"id": "S1", "statement": "$x=x$", "by": [], "rule": "identity"}]})
        d["claims"].append({"id": "C4", "statement": "Identity holds for every real $x$.", "type": "formal",
                            "novelty": "no_prior_found", "support": [{"evidence": "E2"}]})
        self.assertEqual(rules(d), [])
        claim(d, "C4")["strength"] = {"level": "high", "rationale": "Proved."}
        self.assertEqual(where(d, "35"), ["claims:C4.strength"])

    def test_rule_23_a_conversion_records_only_a_strength_its_source_states(self):
        d = converted()
        self.assertEqual(rules(d), [])
        claim(d)["strength"] = {"level": "moderate", "rationale": "The authors call the evidence moderate."}
        self.assertEqual(where(d, "23"), ["claims:C2.strength"])
        claim(d)["strength"]["source_span"] = "sec5:p2"
        self.assertEqual(rules(d), [])

    def test_rule_118_assessments_are_not_written(self):
        d = copy.deepcopy(NATIVE)
        c = claim(d)
        c["assessments"] = [{"by": "author", "strength": "moderate", "rationale": "x"}]
        self.assertEqual(where(d, "118"), ["claims:C2.assessments"])

    def test_the_reading_view_names_the_level(self):
        self.assertIn("strength moderate]", render(NATIVE))
        self.assertNotIn("(author)", render(NATIVE))


class TestSupportKind(unittest.TestCase):
    def test_what_an_entry_points_to_gives_its_kind(self):
        d = copy.deepcopy(LAB)
        kinds = {V.support_kind(d, s) for c in d["claims"] for s in c["support"]}
        self.assertLessEqual({"empirical_quant", "assumption"}, kinds)
        self.assertEqual(V.support_kind(d, {"warrant": "W1"}), "argument")
        self.assertEqual(V.support_kind(d, {"reference": "B1"}), "cited")
        self.assertEqual(V.support_kind(d, {"target": "10.1/x", "id_type": "doi"}), "cited")
        self.assertIsNone(V.support_kind(d, {}))
        self.assertEqual(V.support_kind(d, {"kind": "consensus"}), "consensus")

    def test_rule_137_a_submission_does_not_write_it(self):
        d = copy.deepcopy(NATIVE)
        self.assertNotIn("kind", claim(d)["support"][0])
        claim(d)["support"][0]["kind"] = "empirical_quant"
        self.assertEqual(where(d, "137"), ["claims:C2.support[0].kind"])
        d = copy.deepcopy(NATIVE)
        claim(d)["support"].append({"kind": "cited", "reference": "B1"})
        self.assertEqual(where(d, "137"), ["claims:C2.support[1].kind"])

    def test_the_kinds_nothing_gives_are_written(self):
        d = copy.deepcopy(NATIVE)
        self.assertEqual(claim(d, "C1")["support"], [{"kind": "assumption"}])
        self.assertEqual(rules(d), [])
        del claim(d, "C1")["support"][0]["kind"]
        self.assertIn("10", rules(d))

    def test_rules_27_and_13_the_published_file_carries_it(self):
        d = copy.deepcopy(PUBLISHED)
        self.assertEqual(claim(d)["support"][0]["kind"], "empirical_quant")
        self.assertEqual(rules(d, published=True), [])
        del claim(d)["support"][0]["kind"]
        self.assertEqual(where(d, "27", published=True), ["claims:C2.support[0].kind"])
        claim(d)["support"][0]["kind"] = "simulation"
        self.assertEqual(where(d, "13", published=True), ["claims:C2.support[0].kind"])

    def test_publication_writes_it_and_a_correction_starts_without_it(self):
        out = V.with_platform_values(NATIVE)
        self.assertEqual(claim(out)["support"][0]["kind"], "empirical_quant")
        back = V.without_platform_values(PUBLISHED)
        self.assertNotIn("kind", claim(back)["support"][0])
        self.assertEqual(claim(back, "C1")["support"], [{"kind": "assumption"}])


class TestAdvice(unittest.TestCase):
    """§10.15: checks that judge by wording are advice, shown by `claimset lean` and never among the warnings."""

    def doc(self):
        d = copy.deepcopy(NATIVE)
        claim(d)["statement"] = ("[[D2:Method M]] improves [[D1:forecast skill]] over the [[D3:seasonal naive "
                                 "method]] on the [[D4:UK monthly retail sales]]; however, it is slower, which "
                                 "matters in practice.")
        return d

    def test_a_statement_that_may_hold_two_claims_is_advised_not_warned(self):
        report = V.validate(self.doc())
        self.assertEqual(report.errors, [])
        self.assertIn("22", {a["rule"] for a in report.advice})
        self.assertFalse({w["rule"] for w in report.warnings} & {"W12", "W22", "W24"})

    def test_the_example_has_no_advice(self):
        self.assertEqual(V.validate(NATIVE).advice, [])

    def test_lean_shows_it(self):
        found = [c for c in lean.candidates(self.doc()) if c["category"] == "wording"]
        self.assertEqual([(c["where"], c["detail"]) for c in found], [("claims:C2.statement", "advice 22")])
        self.assertEqual([c for c in lean.candidates(NATIVE) if c["category"] == "wording"], [])


class TestMigrateFromV051(unittest.TestCase):
    def old(self, name="submission-native.json"):
        return json.loads((V051 / name).read_text(encoding="utf-8"))

    def test_every_file_of_v051_becomes_a_valid_one(self):
        for f in sorted(V051.glob("submission-*.json")):
            out, done, todo = migrate(json.loads(f.read_text(encoding="utf-8")))
            self.assertEqual(out["schema_version"], V.SCHEMA_VERSION)
            self.assertEqual(V.validate(out).errors, [], f.name)

    def test_assessments_become_the_strength(self):
        d = self.old()
        was = claim(d)["assessments"][0]
        out, done, todo = migrate(d)
        self.assertEqual(claim(out)["strength"], {"level": was["strength"], "rationale": was["rationale"]})
        self.assertNotIn("assessments", claim(out))
        d = self.old()
        claim(d)["assessments"].append({"by": "reviewer", "reviewer_type": "ai", "strength": "low", "rationale": "x"})
        out, done, todo = migrate(d)
        self.assertEqual(claim(out)["strength"]["level"], was["strength"])
        self.assertTrue(any("claims:C2" in t and "review" in t for t in todo), todo)

    def test_a_scope_becomes_two_lists_with_what_about_held(self):
        d = self.old()
        c = claim(d)
        c["about"]["conditions"] = ["D4"]
        c["scope"] = {"population": "UK monthly retail sales", "period": "2010-2024",
                      "conditions": ["horizons of 1 to 12 months"], "excludes": "series shorter than 36 observations"}
        out, done, todo = migrate(d)
        self.assertEqual(claim(out)["scope"], {"conditions": ["D4", "period: 2010-2024", "horizons of 1 to 12 months"],
                                               "excludes": ["series shorter than 36 observations"]})
        self.assertNotIn("conditions", claim(out)["about"])
        self.assertTrue(any("period" in t and "scope" in t for t in todo), todo)      # still text: name a definition

    def test_support_kinds_that_are_derived_are_dropped(self):
        d = self.old()
        self.assertEqual(claim(d)["support"][0]["kind"], "empirical_quant")
        out, done, todo = migrate(d)
        self.assertNotIn("kind", claim(out)["support"][0])
        self.assertEqual(claim(out, "C1")["support"], [{"kind": "assumption"}])

    def test_a_number_becomes_a_cell_and_what_cites_it_follows(self):
        d = self.old("submission-from-lab.json")
        self.assertTrue(d["evidence"][1]["results"])
        out, done, todo = migrate(d)
        ev = out["evidence"][1]
        self.assertNotIn("results", ev)
        self.assertEqual(ev["tables"][0]["rows"][0]["values"][0], d["evidence"][1]["results"][0]["value"])
        cited = [x for c in out["claims"] for s in c["support"] if s.get("evidence") == ev["id"]
                 for x in s.get("results") or []]
        self.assertTrue(cited and all(x.startswith(f"{ev['id']}.T1") for x in cited), cited)

    def test_an_entry_no_table_holds_keeps_its_id(self):
        out, done, todo = migrate(self.old("submission-linguistics.json"))
        self.assertEqual([r["id"] for r in out["evidence"][0]["results"]], ["R9"])

    def test_what_a_conversion_inferred_becomes_departures(self):
        d = self.old()
        d["study"]["converted_from"] = {"source_id": "arXiv:2601.00000"}
        d["study"]["corrections"] = [{"kind": "misprint", "field": "C2.statement", "where": "p. 3", "printed": "a",
                                      "recorded": "b", "reason": "c"}]
        c = claim(d)
        c["provenance"], c["source_spans"] = "extracted", ["sec4:p2"]
        c["field_provenance"] = {"scope": "inferred"}
        claim(d, "C1")["provenance"] = "inferred"
        out, done, todo = migrate(d)
        self.assertNotIn("corrections", out["study"])
        self.assertEqual([(x["kind"], x["field"], x["where"]) for x in out["study"]["departures"]],
                         [("misprint", "C2.statement", "p. 3"), ("inferred", "C1.statement", "not stated in the source"),
                          ("inferred", "C2.scope", "sec4:p2")])
        for x in out["claims"]:
            self.assertFalse({"provenance", "field_provenance"} & set(x))
        self.assertFalse(where(out, "119"))


class TestTheViewForEarlierPages(unittest.TestCase):
    """`with_derived_values`: what pages written for files before v0.60 read, where those files gave it."""

    def test_the_strength_as_one_assessment_by_the_authors(self):
        view = V.with_derived_values(NATIVE)
        st = claim(NATIVE)["strength"]
        self.assertEqual(claim(view)["assessments"],
                         [{"by": "author", "strength": st["level"], "rationale": st["rationale"]}])
        self.assertNotIn("assessments", claim(V.with_derived_values(NATIVE, validating=True)))

    def test_each_support_entry_with_its_kind(self):
        view = V.with_derived_values(NATIVE)
        self.assertEqual(claim(view)["support"][0]["kind"], "empirical_quant")
        self.assertNotIn("kind", claim(NATIVE)["support"][0])                # the file is not changed

    def test_the_corrections_where_they_were(self):
        d = copy.deepcopy(NATIVE)
        d["study"]["published_as"] = {"id_type": "doi", "id": "10.1002/nav.22074"}
        d["study"]["departures"] = [{"kind": "correction", "field": "C2.statement", "where": "Section 3",
                                     "printed": "a", "recorded": "b", "reason": "c"}]
        view = V.with_derived_values(d)
        self.assertEqual(view["study"]["published_as"]["corrections"][0]["printed"], "a")



class TestPlanning(unittest.TestCase):
    """A planning has two values (§3.3.3): what the plan fixed and whether it was followed are recorded elsewhere."""

    @staticmethod
    def file():
        """The lab example with one of its two tested claims reporting a planned estimate instead."""
        from shapes import inlined, planned
        d = inlined(copy.deepcopy(LAB))
        c4 = next(c for c in d["claims"] if c["id"] == "C4")
        for f in ("hypothesis", "test"):
            del c4[f]
        c4["estimate"] = {"estimands": {"d": {"variable": "mean relative MASE reduction, method M vs seasonal naive",
                                              "conditions": {"frequency": "weekly"}}}, "runs": 1, "lab_plan": "PL4"}
        return planned(d)

    def test_a_planned_estimate_and_a_deviated_test_are_confirmatory(self):
        d = self.file()
        self.assertEqual(V.validate(d).errors, [])
        estimated = next(c for c in d["claims"] if V.claim_estimate(d, c) is not None)
        tested = next(c for c in d["claims"] if V.claim_test(d, c) is not None)
        self.assertEqual(V.claim_planning(d, estimated), "confirmatory")
        self.assertEqual(V.planning_words(d, estimated), "confirmatory estimate")
        self.assertEqual(V.planning_words(d, tested), "confirmatory")
        d["limitations"].append({"id": "L98", "category": "deviation", "statement": "A run differed from the plan.",
                                 "affects": [tested["id"], estimated["id"]], "impact": "could_bias_magnitude",
                                 "mitigation": "none"})
        self.assertEqual(V.claim_planning(d, tested), "confirmatory")
        self.assertEqual(V.planning_words(d, tested), "confirmatory with deviations")
        self.assertEqual(V.planning_words(d, estimated), "confirmatory estimate with deviations")
        view = render(d)
        self.assertIn(f"{tested['id']} ", view)
        self.assertIn("[confirmatory with deviations; ", view)
        self.assertIn("[confirmatory estimate with deviations; ", view)

    def test_pages_are_given_the_words(self):
        """What a page needs to tell a planned estimate and a deviated test from a test is the format's to give
        (`claimset.pages.FORMAT`), for a file of any version."""
        from claimset.pages import FORMAT
        d = self.file()
        estimated = next(c for c in d["claims"] if V.claim_estimate(d, c) is not None)
        self.assertEqual(FORMAT.planning_words(d, estimated), "confirmatory estimate")
        view = FORMAT.with_derived_values(d)
        seen = next(c for c in view["claims"] if c["id"] == estimated["id"])
        self.assertEqual(seen["planning"], "confirmatory")                  # the file's value, as it is
        self.assertEqual(FORMAT.planning_words(view, seen), "confirmatory estimate")
        for old, words in (("planned_estimate", "confirmatory estimate"),
                           ("confirmatory_with_deviations", "confirmatory with deviations")):
            legacy = {"schema_version": "0.46", "claims": [{"id": "C1", "type": "descriptive", "planning": old}]}
            self.assertEqual(V.planning_words(legacy, legacy["claims"][0]), words)

    def test_an_earlier_files_planning_is_what_it_wrote(self):
        """A file published before v0.60 keeps the planning it was published with: it is not derived again from its
        limitations, so that a page shows the entry as it was shown."""
        old = {"schema_version": "0.50", "entry": {"id": "entrylib:2026.000001", "version": 1},
               "claims": [{"id": "C1", "type": "descriptive", "planning": "confirmatory", "limitations": ["L1"],
                           "test": {"framework": "deterministic"}}],
               "limitations": [{"id": "L1", "category": "deviation", "affects": ["C1"], "statement": "A run differed."}]}
        self.assertEqual(V.planning_words(old, old["claims"][0]), "confirmatory")
        new = dict(old, schema_version="0.60")
        self.assertEqual(V.planning_words(new, new["claims"][0]), "confirmatory with deviations")

    def test_the_values_of_earlier_versions_are_not_plannings(self):
        self.assertEqual(V.ENUM["planning"], {"confirmatory", "exploratory"})
        d = self.file()
        estimated = next(c for c in d["claims"] if V.claim_estimate(d, c) is not None)
        for old in ("planned_estimate", "confirmatory_with_deviations"):
            bad = copy.deepcopy(d)
            next(c for c in bad["claims"] if c["id"] == estimated["id"])["planning"] = old
            self.assertTrue(V.validate(bad).errors, old)            # refused in a submission as any derived value
            self.assertIsNone(V.claim_planning(bad, {"id": "X", "type": "formal"}))

    def test_migrate_maps_them(self):
        from claimset.migrate import _two_plannings
        for old in ("planned_estimate", "confirmatory_with_deviations"):
            c, done = {"id": "C1", "planning": old, "planning_changed": {"from": old, "reason": "x"}}, []
            _two_plannings(c, "claims:C1", done)
            self.assertEqual((c["planning"], c["planning_changed"]["from"]), ("confirmatory", "confirmatory"))
            self.assertEqual(len(done), 2)
        c = {"id": "C1", "planning": "exploratory"}
        _two_plannings(c, "claims:C1", [])
        self.assertEqual(c, {"id": "C1", "planning": "exploratory"})

if __name__ == "__main__":
    unittest.main()
