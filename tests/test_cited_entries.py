"""v0.48: the claims and definitions of entries a claimset uses (claimset spec §3.15). Rules 122 to 125, warning 73,
the verifiability flag `support_material_withheld` (§5), and how the reading view, split views, claim bundles,
renumbering, scoring and `claimset migrate` treat cited claims and definitions."""

import os
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import validate as V  # noqa: E402
from claimset.claim import claim_bundle  # noqa: E402
from claimset.migrate import migrate  # noqa: E402
from claimset.render import render  # noqa: E402
from claimset.renumber import renumber  # noqa: E402
from claimset.score import cited_claims  # noqa: E402
from claimset.views import claim_view, overview  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))
CLAIM = "entrylib:2026.000013@v6#C4"
TERM = "entrylib:2026.000013@v6#D5"
CITED_CLAIM = {"target": CLAIM, "name": "Scaled errors are scale-free",
               "statement": "The [[D2:mean absolute scaled error]] of a forecast does not change when the series is "
                            "multiplied by a positive constant."}
CITED_TERM = {"target": TERM, "term": "weight", "symbol": "$w(y,f)$",
              "definition": "The weight given to a forecast $f$ of a value $y$."}


def citing():
    """The example, its principal claim resting on a cited claim and its first definition naming a cited one."""
    d = copy.deepcopy(EXAMPLE)
    d["cited_claims"] = [copy.deepcopy(CITED_CLAIM)]
    d["cited_definitions"] = [copy.deepcopy(CITED_TERM)]
    c2 = claim(d, "C2")
    c2["depends_on"] = [CLAIM]
    d["definitions"][0]["definition"] += " Each error is multiplied by its [[2026.000013@v6#D5:weight]]."
    return d


def claim(d, cid):
    return next(c for c in d["claims"] if c["id"] == cid)


def errors(d, rule, published=False):
    return [e["where"] for e in V.validate(d, published=published).errors if e["rule"] == rule]


def warned(d, rule):
    return [w["where"] for w in V.validate(d).warnings if w["rule"] == rule]


class TestRules(unittest.TestCase):
    def test_a_claimset_citing_a_claim_and_a_definition_is_valid(self):
        d = citing()
        r = V.validate(d)
        self.assertEqual(r.errors, [])
        self.assertNotIn("W73", [w["rule"] for w in r.warnings])

    def test_rule_122_form_of_cited_claims(self):
        for bad, where in (([], "cited_claims"), ([{"target": CLAIM, "score": 92}], "cited_claims[0].score"),
                           ([{"target": "entrylib:2026.000013#C4"}], "cited_claims[0].target"),
                           ([{"target": TERM}], "cited_claims[0].target"),
                           ([{"target": CLAIM}, {"target": CLAIM}], "cited_claims[1].target"),
                           ([{"target": CLAIM, "name": " "}], "cited_claims[0].name")):
            d = citing()
            d["cited_claims"] = bad
            self.assertIn(where, errors(d, "122"), bad)
        d = citing()
        msg = [e["message"] for e in V.validate(dict(d, cited_claims=[{"target": "entrylib:2026.000013#C4"}])).errors
               if e["rule"] == "122"]
        self.assertIn("names no version", msg[0])

    def test_rule_122_a_published_file_gives_the_words(self):
        d = citing()
        d["cited_claims"] = [{"target": CLAIM}]
        self.assertEqual(errors(d, "122"), [])                                  # the platform fills them
        self.assertIn("cited_claims[0].statement", errors(d, "122", published=True))
        # a claim without a name (850 of the 1,869 claims EntryLib published by December 2026) is cited without one
        self.assertNotIn("cited_claims[0].name", errors(d, "122", published=True))
        d["cited_claims"] = [{"target": CLAIM, "statement": CITED_CLAIM["statement"]}]
        self.assertEqual(errors(d, "122", published=True), [])
        d["cited_claims"] = [{"target": CLAIM, "name": " ", "statement": CITED_CLAIM["statement"]}]
        self.assertIn("cited_claims[0].name", errors(d, "122", published=True))

    def test_rule_123_form_of_cited_definitions(self):
        for bad, where in (([{"target": CLAIM}], "cited_definitions[0].target"),
                           ([{"target": "entrylib:2026.000013#D5", "term": "w", "definition": "x"}],
                            "cited_definitions[0].target"),
                           ([dict(CITED_TERM, symbol="w(y,f)")], "cited_definitions[0].symbol"),
                           ([dict(CITED_TERM, short="x" * 31)], "cited_definitions[0].short"),
                           ([dict(CITED_TERM, kind="variable")], "cited_definitions[0].kind")):
            d = citing()
            d["cited_definitions"] = bad
            self.assertIn(where, errors(d, "123"), bad)
        self.assertEqual(errors(citing(), "123"), [])

    def test_rule_124_depends_on_names_a_cited_claim_with_its_version(self):
        d = citing()
        claim(d, "C2")["depends_on"] = ["entrylib:2026.000013@v6#C9"]
        self.assertEqual(errors(d, "124"), ["claims:C2.depends_on"])
        claim(d, "C2")["depends_on"] = ["entrylib:2026.000013#C4"]
        self.assertEqual(errors(d, "124"), ["claims:C2.depends_on"])
        self.assertEqual(errors(d, "1"), [])                       # not reported again as an unknown claim

    def test_rule_124_markers_and_about_name_cited_definitions(self):
        d = citing()
        d["definitions"][0]["definition"] += " See [[2026.000013@v6#D9:other]]."
        self.assertEqual(errors(d, "124"), ["definitions:D1.definition"])
        d = citing()
        claim(d, "C2")["about"]["conditions"].append(TERM)
        self.assertEqual(errors(d, "124"), ["claims:C2.about.conditions"])
        claim(d, "C2")["statement"] = claim(d, "C2")["statement"][:-1] + " by [[2026.000013@v6#D5:weight]]."
        self.assertEqual(errors(d, "124"), [])

    def test_rule_124_basis_names_a_cited_claim(self):
        d = citing()
        claim(d, "C2")["hypothesis"] = {"outcome": "supported", "basis": {"kind": "literature",
                                                                           "ref": "entrylib:2026.000014@v2#C3"}}
        self.assertIn("claims:C2.hypothesis.basis.ref", errors(d, "124"))
        claim(d, "C2")["hypothesis"]["basis"]["ref"] = CLAIM
        self.assertEqual(errors(d, "124"), [])

    def test_rule_125_a_claim_of_an_entry_is_not_cited_support(self):
        d = citing()
        claim(d, "C2")["support"].append({"kind": "cited", "target": CLAIM, "id_type": "claimset"})
        self.assertEqual(errors(d, "125"), ["claims:C2.support[1]"])
        d = citing()
        d["references"].append({"id": "B2", "target": "entrylib:2026.000014#C3", "id_type": "claimset"})
        claim(d, "C2")["support"].append({"kind": "cited", "reference": "B2"})
        self.assertEqual(errors(d, "125"), ["claims:C2.support[1]"])
        d = citing()                         # a whole claimset, and a relation to a claim of an entry, stay as they are
        d["references"].append({"id": "B2", "target": "entrylib:2026.000014@v2", "id_type": "claimset"})
        claim(d, "C2")["support"].append({"kind": "cited", "reference": "B2"})
        claim(d, "C2")["relations"] = [{"type": "refines", "target": "entrylib:2026.000014@v2#C3",
                                        "id_type": "claimset", "note": "It states the result for one horizon."}]
        self.assertEqual(errors(d, "125"), [])

    def test_rule_98_a_synthesis_may_rest_on_a_cited_claim(self):
        d = citing()
        claim(d, "C2")["novelty"] = "synthesis"
        self.assertEqual(errors(d, "98"), [])
        claim(d, "C2")["depends_on"] = []
        self.assertEqual(errors(d, "98"), ["claims:C2.novelty"])

    def test_warning_73_a_cited_item_named_nowhere(self):
        d = citing()
        claim(d, "C2")["depends_on"] = []
        self.assertEqual(warned(d, "W73"), ["cited_claims"])
        d = citing()
        d["definitions"][0]["definition"] = EXAMPLE["definitions"][0]["definition"]
        self.assertEqual(warned(d, "W73"), ["cited_definitions"])

    def test_cited_markers_are_not_prose_or_numbers(self):
        d = citing()
        claim(d, "C2")["statement"] = claim(d, "C2")["statement"][:-1] + " by [[2026.000013@v6#D5:weight]]."
        rules = {w["rule"] for w in V.validate(d).warnings}
        self.assertFalse(rules & {"W17", "W64", "W65", "W66"}, rules)


class TestWithheldFlag(unittest.TestCase):
    def flags(self, level, reason="personal_data"):
        d = copy.deepcopy(EXAMPLE)
        d["evidence"][0]["availability"] = {"level": level, "reason": reason, "content_hash": "sha256:" + "0" * 64}
        return V.validate(d).computed["C2"]

    def test_withheld_material_is_flagged(self):
        for level, verif in (("audit", "audit_only"), ("author_only", "audit_only"), ("unavailable", "unverifiable")):
            got = self.flags(level)
            self.assertEqual(got["verifiability"], verif)
            self.assertIn("support_material_withheld", got["verifiability_flags"], level)

    def test_open_material_is_not(self):
        d = copy.deepcopy(EXAMPLE)
        self.assertNotIn("support_material_withheld", V.validate(d).computed["C2"]["verifiability_flags"])

    def test_an_earlier_version_keeps_its_own_flags(self):
        d = json.loads((ROOT / "tests" / "compat" / "0.47" / "submission-native.json").read_text(encoding="utf-8"))
        d["evidence"][0]["availability"] = {"level": "audit", "reason": "personal_data",
                                            "content_hash": "sha256:" + "0" * 64}
        cid = next(c["id"] for c in d["claims"] if c.get("support", [{}])[0].get("kind") != "assumption")
        self.assertNotIn("support_material_withheld", V.validate(d).computed[cid]["verifiability_flags"])


class TestReaders(unittest.TestCase):
    def test_reading_view(self):
        text = render(citing())
        self.assertIn("\nCITED DEFINITIONS\n2026.000013@v6#D5 weight $w(y,f)$: The weight given to", text)
        self.assertIn('\nCITED CLAIMS\n2026.000013@v6#C4 "Scaled errors are scale-free" The [[D2:mean', text)
        self.assertIn("uses 2026.000013@v6#C4", text)
        self.assertLess(text.index("CITED DEFINITIONS"), text.index("ASSUMPTIONS"))
        self.assertLess(text.index("ASSUMPTIONS"), text.index("CITED CLAIMS"))
        self.assertLess(text.index("CITED CLAIMS"), text.index("\nCLAIMS"))
        self.assertNotIn("CITED", render(EXAMPLE))

    def test_split_views(self):
        d = citing()
        claim(d, "C2")["statement"] = claim(d, "C2")["statement"][:-1] + " by [[2026.000013@v6#D5:weight]]."
        view = claim_view(d, "C2")
        self.assertIn("CITED (claims and definitions of other entries", view)
        self.assertIn('2026.000013@v6#C4 "Scaled errors are scale-free"', view)
        self.assertIn("2026.000013@v6#D5 weight", view)
        self.assertIn("1 cited claim of other entries", overview(d))
        self.assertNotIn("CITED", claim_view(d, "C1"))

    def test_claim_bundle(self):
        b = claim_bundle(citing(), "C2")
        self.assertEqual([x["target"] for x in b["cited_claims"]], [CLAIM])
        self.assertEqual([x["target"] for x in b["cited_definitions"]], [TERM])     # D1 names it
        self.assertNotIn("cited_claims", claim_bundle(citing(), "C1"))

    def test_renumber_leaves_them_alone(self):
        d = citing()
        d["claims"] = list(reversed(d["claims"]))
        out, mapping = renumber(d)
        self.assertEqual(out["cited_claims"], [CITED_CLAIM])
        c = next(c for c in out["claims"] if CLAIM in (c.get("depends_on") or []))
        self.assertEqual(c["depends_on"], [CLAIM])
        self.assertIn("[[2026.000013@v6#D5:weight]]", json.dumps(out["definitions"]))

    def test_scoring_reads_them(self):
        self.assertEqual(cited_claims(citing()), [CLAIM])


class TestMigrate(unittest.TestCase):
    def v047(self):
        d = json.loads((ROOT / "tests" / "compat" / "0.47" / "submission-native.json").read_text(encoding="utf-8"))
        cid = next(c["id"] for c in d["claims"] if (c.get("role") == "principal"))
        return d, cid

    def test_cited_support_becomes_depends_on(self):
        d, cid = self.v047()
        claim(d, cid)["support"].append({"kind": "cited", "target": CLAIM, "id_type": "claimset", "locator": "C4"})
        d.setdefault("references", []).append({"id": "B9", "target": "entrylib:2026.000014@v2#C3",
                                               "id_type": "claimset"})
        claim(d, cid)["support"].append({"kind": "cited", "reference": "B9"})
        out, done, todo = migrate(d)
        c = claim(out, cid)
        self.assertEqual(c["depends_on"][-2:], [CLAIM, "entrylib:2026.000014@v2#C3"])
        self.assertEqual([s["kind"] for s in c["support"]], ["empirical_quant"])
        self.assertEqual([x["target"] for x in out["cited_claims"]], [CLAIM, "entrylib:2026.000014@v2#C3"])
        self.assertNotIn("B9", [b["id"] for b in out.get("references", [])])
        self.assertEqual(errors(out, "125") + errors(out, "124") + errors(out, "122"), [])
        self.assertTrue(any("cited_claims" in x for x in done))

    def test_unversioned_and_unsupported_are_listed(self):
        d, cid = self.v047()
        claim(d, cid)["support"].append({"kind": "cited", "target": "entrylib:2026.000013#C4", "id_type": "claimset"})
        out, done, todo = migrate(d)
        self.assertTrue(any("without the version you read" in x for x in todo))
        self.assertEqual(len(claim(out, cid)["support"]), 2)
        d, cid = self.v047()
        claim(d, cid)["support"] = [{"kind": "cited", "target": CLAIM, "id_type": "claimset"}]
        out, done, todo = migrate(d)
        self.assertTrue(any("give it support of its own" in x for x in todo))

    def test_the_estimate_cited_becomes_its_one_result(self):
        d, cid = self.v047()
        ev = d["evidence"][0]
        ev.pop("results", None)
        ev.pop("tables", None)
        ev.update({"estimand": "mean relative MASE reduction", "estimate": 0.08,
                   "interval": {"lower": 0.05, "upper": 0.11, "level": 0.95, "kind": "confidence"}})
        sp = next(s for s in claim(d, cid)["support"] if s.get("evidence") == ev["id"])
        sp.pop("results", None)
        out, done, todo = migrate(d)
        sp = next(s for s in claim(out, cid)["support"] if s.get("evidence") == ev["id"])
        self.assertEqual(sp["results"], [f"{ev['id']}.R1"])


if __name__ == "__main__":
    unittest.main()

