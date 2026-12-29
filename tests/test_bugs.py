"""Bugs fixed in the validator (until v0.51 in every version's, current and frozen; from v0.60 there is one): a
value of the wrong type is reported, never a
crash (rule 86 as the last resort), a percentage in a statement matches a value recorded in percent, names with
digits are not numbers (warning 17), and warning 13 reads the assessment rationale (errata of 2026-11-12); a
recommendation alone is not a sign of more than one claim (warning 22, erratum of 2026-11-13); a table ID that is a
list is reported by its rule (warning 24); the skills' copy of a frozen validator finds the subfields (erratum of
2026-12-08); lab export gives a deviation's limitation the category `deviation` (lab record erratum of 2026-12-08);
the qualitative extension reports definitions and a count's codes of the wrong type by their rules (qualitative 0.1
erratum of 2026-12-08); warning 21 takes a SHA-256 commit hash for a full one (erratum of 2026-12-11); a reference
that only a review block's contested_by names is cited (rule 51, erratum of 2026-12-19)."""

import os
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import validate as current  # noqa: E402
from claimset.validate import validate  # noqa: E402

FILES = ROOT / "tests" / "files"
#: The versions with a validator: the current one. Files of earlier versions are read, not checked
#: (claimset.legacy, tests/test_legacy.py).
VERSIONS = [current.SCHEMA_VERSION]


def load(version, name="submission-native.json"):
    return json.loads((FILES / name).read_text(encoding="utf-8"))


def rules(report):
    return sorted({e["rule"] for e in report.errors})


class TestWrongTypes(unittest.TestCase):
    def test_a_list_of_mitigation_evidence_is_rule_11(self):
        for v in VERSIONS:
            d = load(v)
            lim = d["limitations"][0]
            lim["mitigation"], lim["mitigation_evidence"] = "partial", ["E1"]
            r = validate(d)
            self.assertEqual(rules(r), ["11"], v)
            self.assertIn("one ID", r.errors[0]["message"])

    def test_lists_and_objects_where_ids_belong_are_reported(self):
        for v in VERSIONS:
            for path, value in ((("definitions", 0, "id"), ["D1"]), (("evidence", 0, "id"), {"id": "E1"}),
                                (("claims", 0, "support", 0, "kind"), ["argument"]),
                                (("definitions", 0, "kind"), ["method"])):
                d = load(v)
                x = d
                for k in path[:-1]:
                    x = x[k]
                x[path[-1]] = value
                r = validate(d)
                self.assertTrue(r.errors, (v, path))
                self.assertNotIn("86", rules(r), (v, path))       # a rule of the field names it

    def test_assessments_that_are_not_a_list_do_not_stop_warning_13(self):
        """An exploratory principal claim whose assessments are not a list never makes the validator fail (rule 86);
        found by tools/fuzz_types.py once the examples' principal claim was exploratory."""
        for v in VERSIONS:
            d = load(v)
            c = principal(d)
            c["planning"], c["assessments"] = "exploratory", 7
            self.assertNotIn("86", rules(validate(d)), v)

    def test_a_table_id_that_is_a_list_is_reported_by_its_rule(self):
        """Warning 24 looked a table's ID up among the tables a support's results name, and failed on an ID that is a
        list (rule 86); found by tools/fuzz_types.py once an example's evidence held a table."""
        for v in VERSIONS:
            d = TestManyTableRows.tabled(TestManyTableRows("setUp"), v)
            e = next(e for e in d["evidence"] if e.get("tables"))
            e["tables"][0]["id"] = ["T1"]
            r = validate(d)
            self.assertTrue(r.errors, v)
            self.assertNotIn("86", rules(r), v)

    def test_a_model_id_that_is_a_list_in_a_published_file_is_reported_by_its_rule(self):
        """A published file whose model's ID was a list stopped the check of the platform's values (rule 86); found
        by tools/fuzz_types.py once it checked published files as published (v0.60)."""
        d = load(VERSIONS[-1], "published-native.json")
        d["models"][0]["id"] = ["E1"]
        found = rules(validate(d, published=True))
        self.assertNotIn("86", found)
        self.assertTrue(found)

    def test_rule_86_when_nothing_else_does(self):
        with mock.patch.object(current, "_validate", side_effect=TypeError("unhashable type: 'list'")):
            r = validate({})
        self.assertEqual(rules(r), ["86"])
        self.assertIn("unhashable type", r.errors[0]["message"])


class TestVersionsFromTheBaseline(unittest.TestCase):
    """Rule 79 (§2.6): a file of any version from the baseline to the validator's own is checked. The validator
    refused every version but its own, which the first version after the baseline would have turned into
    refusing every published file of v0.60."""

    def setUp(self):
        self.doc = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))

    def test_a_file_of_the_baseline_stays_valid_under_a_later_validator(self):
        self.assertGreater(current.schema_version_tuple(current.SCHEMA_VERSION),
                           current.schema_version_tuple(current.BASELINE_VERSION))
        doc = dict(self.doc, schema_version=current.BASELINE_VERSION)
        self.assertEqual([e for e in current.validate(doc).errors], [])

    def test_versions_outside_the_range_are_refused_by_rule_79(self):
        with mock.patch.object(current, "SCHEMA_VERSION", "0.61"):
            for version in ("0.51", "0.62", None, "x"):
                report = current.validate(dict(self.doc, schema_version=version))
                self.assertEqual([e["rule"] for e in report.errors], ["79"], version)
            self.assertIn("from 0.60", current.validate(dict(self.doc, schema_version="0.51")).errors[0]["message"])


class TestMigratedTablesKeepTheirOwnIds(unittest.TestCase):
    """`claimset migrate` makes tables of the result entries a table can hold (§3.4). It numbered them after the count
    of the evidence's own tables, so beside an own table called T2 the new table was T2 too: a citation of the new
    table's column read the own table, which may not have that column, and two long tables went to one CSV file."""

    def migrated(self, own_ids):
        from claimset.migrate import migrate
        doc = json.loads((ROOT / "tests" / "legacy" / "0.51" / "submission-native.json").read_text(encoding="utf-8"))
        ev = next(e for e in doc["evidence"] if e.get("profile") == "quant")
        ev["tables"] = [{"id": tid, "description": "Two measures by model.", "row_labels": ["model"],
                         "columns": ["a", "b"],
                         "rows": [{"id": f"r{i + 1}", "label": [f"x{i}"], "values": [i, i + 1]} for i in range(12)]}
                        for tid in own_ids]
        ev["results"] = [{"id": f"R{900 + 3 * m + k}", "variable": var, "value": 1.0 + m + k / 10,
                          "conditions": {"model": f"m{m}"}}
                         for m in range(12) for k, var in enumerate(("mase", "rmsse", "time"), 1)]
        claim = next(c for c in doc["claims"] if any(isinstance(s, dict) and s.get("evidence") == ev["id"]
                                                     for s in c.get("support") or []))
        support = next(s for s in claim["support"] if s.get("evidence") == ev["id"])
        support["results"] = [f"{ev['id']}.R903"]                    # the third variable of the first model
        files = {}
        out, _, _ = migrate(doc, files=files)
        ev = next(e for e in out["evidence"] if e["id"] == ev["id"])
        cited = next(s["results"] for c in out["claims"] if c["id"] == claim["id"] for s in c["support"]
                     if s.get("evidence") == ev["id"])
        return ev, cited, files

    def test_a_new_table_takes_no_id_of_a_table_that_was_there(self):
        for own in (["T2"], ["T1", "T3"], ["T1", "T2"], []):
            ev, cited, files = self.migrated(own)
            ids = [t["id"] for t in ev["tables"]]
            self.assertEqual(len(ids), len(set(ids)), own)
            self.assertEqual(ids[:len(own)], own)
            self.assertEqual(len(files), len(ids), own)             # each long table in its own file
            new = ev["tables"][-1]
            self.assertEqual(cited, [f"{ev['id']}.{new['id']}.r1", f"{ev['id']}.{new['id']}.c3"], own)
            self.assertEqual(len(new["columns"]), 3)                # the column the citation names is there


class TestPercentages(unittest.TestCase):
    def test_a_percentage_matches_a_value_in_percent_or_as_a_fraction(self):
        for v in VERSIONS:
            for value in (76.7, 0.767):
                d = load(v)
                c = principal(d)
                e = d["evidence"][0]
                e["results"] = [{"id": "R1", "variable": "D1", "value": value, "unit": "%" if value > 1 else "1"}]
                c["support"] = [{"evidence": e["id"], "results": [f"{e['id']}.R1"]}]
                c["statement"] = "[[D2:Method M]] improves [[D1:forecast skill]] by 76.7% over the [[D3:seasonal " \
                                 "naive method]] on the [[D4:UK monthly retail sales]]."
                report = validate(d)
                w = {x["rule"] for x in report.warnings}
                self.assertNotIn("12", {x["rule"] for x in report.advice}, (v, value))
                self.assertNotIn("W17", w, (v, value))

    def test_scientific_notation_is_read(self):
        for text in ("(6.5 ± 0.7) × 10^9", "6.5 × 10⁹ ± 0.7 × 10⁹", "6.5 x 10^9 and 0.7 x 10^9",
                     "6.5 \\times 10^{9} \\pm 0.7 \\times 10^{9}"):
            self.assertTrue(current.number_matches(6.5e9, text), text)
            self.assertTrue(current.number_matches(0.7e9, text), text)
        self.assertTrue(current.number_matches(1.2e-3, "1.2 × 10^−3"))
        self.assertFalse(current.number_matches(3e10, "3 x 10 matrices"))

    def test_a_different_number_still_warns(self):
        self.assertFalse(current.number_matches(7.67, "by 76.7%"))
        self.assertFalse(current.number_matches(0.77, "by 76.7%"))


def principal(d):
    return next(c for c in d["claims"] if current.claim_role(d, c) == "principal")


def warned(d, rule):
    """The warnings of one rule ("W17"), or the advice of one ("22": claimset §10.15, never among the warnings)."""
    report = validate(d)
    return [w for w in (report.warnings if rule.startswith("W") else report.advice) if w["rule"] == rule]


class TestNamesWithDigits(unittest.TestCase):
    def test_names_with_digits_are_not_numbers(self):
        for v in VERSIONS:
            for name in ("claimset-haiku-2", "GPT-4o", "M4", "COVID-19", "run_12"):
                d = load(v)
                principal(d)["statement"] = f"[[D2:Method M]] was scored by {name} on the [[D4:UK monthly retail sales]]."
                self.assertEqual(warned(d, "W17"), [], (v, name))

    def test_a_number_still_warns(self):
        for v in VERSIONS:
            for number in ("0.731", "1e-5"):
                d = load(v)
                principal(d)["statement"] = f"[[D2:Method M]] reached {number} on the [[D4:UK monthly retail sales]]."
                self.assertEqual(len(warned(d, "W17")), 1, (v, number))


class TestQualitativeWrongTypes(unittest.TestCase):
    """Qualitative 0.1, erratum of 2026-12-08: definitions that are not a list, and a count's codes that are not a list
    of texts, are reported by their rules; the check never stops (rule 86). Every version, with the version of the
    extension it may declare."""

    def test_definitions_that_are_not_a_list(self):
        from claimset import extensions
        for v in VERSIONS:
            for value in (7, {"D1": {}}, [{"id": ["D1"]}]):
                d = load(v)
                d["extensions"] = {"qualitative": extensions.current("qualitative", v)}
                d["definitions"] = value
                r = validate(d)
                self.assertTrue(r.errors, (v, value))
                self.assertNotIn("86", rules(r), (v, value))

    def test_codes_that_are_not_a_list_of_texts(self):
        from claimset import extensions
        for v in VERSIONS:
            for value in (7, [["D90"]], [{"id": "D90"}]):
                d = load(v, "submission-from-lab.json")
                d["extensions"] = {"qualitative": extensions.current("qualitative", v)}
                d["definitions"].append({"id": "D90", "term": "arranging", "kind": "concept", "definition": "d",
                                         "ext": {"qualitative": {"code": {"include": "asks for arranging"}}}})
                block = {"qualitative": {"counts": {"n": {"codes": value}}}}
                if d["extensions"]["qualitative"] == "0.2":          # on the plan of a test (qualitative 0.2 §1.3)
                    next(p for p in d["plans"] if isinstance(p.get("test"), dict))["ext"] = block
                else:                                                # on a claim with a test (0.1 §1.3)
                    next(c for c in d["claims"] if isinstance(c.get("test"), dict) or c.get("plan"))["ext"] = block
                r = validate(d)
                self.assertIn("qualitative.4", rules(r), (v, value))
                self.assertNotIn("86", rules(r), (v, value))


class TestNumbersInDisplayedFormulas(unittest.TestCase):
    """Erratum of 2026-11-24: a number inside a formula displayed with $$…$$ is not a number of the statement."""

    def test_a_displayed_formula_is_skipped_as_an_inline_one(self):
        for v in VERSIONS:
            for formula in ("$x^{-0.731}$", "$$x^{-0.731}$$", "$$\\begin{aligned} y &= 0.731 x \\\\ z &= 2.5 \\end{aligned}$$"):
                d = load(v)
                principal(d)["statement"] = f"[[D2:Method M]] gives {formula} on the [[D4:UK monthly retail sales]]."
                self.assertEqual(warned(d, "W17"), [], (v, formula))

    def test_a_number_beside_a_displayed_formula_still_warns(self):
        for v in VERSIONS:
            d = load(v)
            principal(d)["statement"] = "[[D2:Method M]] gives $$x^2$$ and reached 0.731 on the [[D4:UK monthly retail sales]]."
            self.assertEqual(len(warned(d, "W17")), 1, v)


class TestExploratoryRationale(unittest.TestCase):
    def test_w13_reads_the_rationale(self):
        for v in VERSIONS:
            if tuple(int(x) for x in v.split(".")) >= (0, 48):
                continue                        # W13 is dropped in v0.48: the reading view gives the planning first
            d = load(v)
            c = principal(d)
            c["planning"] = "exploratory"
            c["assessments"] = [{"by": "author", "strength": "moderate", "rationale": "One benchmark collection."}]
            self.assertEqual(len(warned(d, "W13")), 1, v)
            c["assessments"][0]["rationale"] = "Exploratory: found while comparing the methods, not planned."
            self.assertEqual(warned(d, "W13"), [], v)


class TestRecommendationSign(unittest.TestCase):
    def statement_warnings(self, v, text):
        d = load(v)
        c = principal(d)
        c["statement"] = text
        return [w for w in warned(d, "22") if w["where"].endswith(f"{c['id']}.statement")]

    def test_a_recommendation_alone_is_one_claim(self):
        for v in VERSIONS:
            for text in ("[[D2:Method M]] should be evaluated with the pinball loss.",
                         "For monthly series: [[D2:Method M]] is recommended."):
                self.assertEqual(self.statement_warnings(v, text), [], (v, text))

    def test_a_recommendation_with_its_reason_is_a_sign(self):
        for v in VERSIONS:
            for text, cue in (("[[D2:Method M]] should not be used: it rewards forecasts that are too high.",
                               "recommendation 'should'"),
                              ("[[D2:Method M]] should be used because it is consistent for the mean.",
                               "recommendation 'should'"),
                              ("[[D2:Method M]] is faster to fit, so practitioners should use it.",
                               "recommendation 'should'")):
                ws = self.statement_warnings(v, text)
                self.assertEqual(len(ws), 1, (v, text))
                self.assertIn(cue, ws[0]["message"], (v, text))


if __name__ == "__main__":
    unittest.main()


class TestManyTableRows(unittest.TestCase):
    """Validating a file whose support cites many rows of a large table took seconds: the IDs of a table's rows were
    found again for every reference to one (2026.000009 on EntryLib: 9 s). They are now found once per validation, in
    every version; what is checked is unchanged."""

    ROWS = 8000

    def tabled(self, v, missing=False):
        d = load(v)
        s = next(s for c in d["claims"] for s in c.get("support") or []
                 if current.support_kind(d, s) in ("empirical_quant", "empirical_qual"))
        e = next(e for e in d["evidence"] if e["id"] == s["evidence"])
        e["tables"] = [{"id": "T1", "description": "Many rows.", "row_labels": ["case"], "columns": ["value"],
                        "rows": [{"id": f"r{i}", "label": [f"case {i}"], "values": [i]}
                                 for i in range(1, self.ROWS + 1)]}]
        s["results"] = [f"{e['id']}.T1.r{i}" for i in range(1, self.ROWS + 1)]
        if missing:
            s["results"].append(f"{e['id']}.T1.r{self.ROWS + 1}")
        return d

    def test_rows_resolve_in_every_version(self):
        for v in VERSIONS:
            self.assertNotIn("38", rules(validate(self.tabled(v))), v)
            r = validate(self.tabled(v, missing=True))
            self.assertIn("38", rules(r), v)
            self.assertEqual(sum(1 for e in r.errors if e["rule"] == "38"), 1, v)

    def test_each_tables_rows_are_found_once(self):
        import time
        for v in VERSIONS:
            d = self.tabled(v)
            t = time.perf_counter()
            validate(d)
            self.assertLess(time.perf_counter() - t, 3.0, v)     # 8000 rows each cited: some 9 s before the fix

    def test_a_list_changed_between_validations_is_read_again(self):
        v = VERSIONS[-1]
        d = self.tabled(v)
        self.assertNotIn("38", rules(validate(d)))
        e = next(e for e in d["evidence"] if e.get("tables"))
        e["tables"][0]["rows"][-1]["id"] = "r0"                   # the same list, one row renamed
        self.assertIn("38", rules(validate(d)))


class TestSubfieldInTheSkillsCopy(unittest.TestCase):
    """The validator bundled with the skills stopped with an error on a claimset of a frozen version that gives a
    subfield: run from the skill's `versions/` folder, the frozen validator could not import the list of subfields
    (erratum of 2026-12-08, v0.44 to v0.47). It finds it beside the bundled validator, in every version."""

    def test_every_version_with_a_subfield_validates_in_the_skill(self):
        import subprocess
        import tempfile
        # the skills bundle no copy of the validator any more (v0.60): the package's command is checked
        script = ROOT / "src" / "claimset" / "validate.py"
        for v in VERSIONS:
            if tuple(map(int, v.split("."))) < (0, 44):
                continue
            d = load(v)
            head = d["study"] if "study" in d else d["paper"]
            head.setdefault("classification", {})["subfield"] = "openalex:subfields/2613"
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "paper.claimset.json"
                path.write_text(json.dumps(d), encoding="utf-8")
                out = subprocess.run([sys.executable, str(script), str(path)], capture_output=True, text=True)
            self.assertNotIn("Traceback", out.stderr, v)
            self.assertIn("Statistics and Probability", out.stdout + out.stderr, v)


class TestSha256CommitLinks(unittest.TestCase):
    """Warning 21 took only 40 hexadecimal digits, a SHA-1 hash, for a full commit hash: a link to a repository in
    Git's SHA-256 object format, whose hashes have 64, was warned as naming a branch (erratum of 2026-12-11)."""

    SHA1 = "72c889476f3488f384c13122a7185458553a9231"
    SHA256 = "19abc78052fc17713ac40f1ad7f9db1cb71dec6ba6ad018b8f98f10abea130f0"

    def w21(self, v, ref):
        d = load(v)
        a = next(a for a in d["artefacts"] if (a.get("availability") or {}).get("level") == "public")
        a["uri"] = f"https://github.com/org/repo/tree/{ref}/R"
        return [w for w in validate(d).warnings if w["rule"] == "W21"]

    def test_a_full_hash_of_either_length_is_a_commit_in_every_version(self):
        for v in VERSIONS:
            self.assertEqual(self.w21(v, self.SHA256), [], v)
            self.assertEqual(self.w21(v, self.SHA1), [], v)

    def test_a_branch_or_a_short_hash_is_still_warned(self):
        for v in VERSIONS:
            for ref in ("main", self.SHA256[:12], self.SHA256[:50], self.SHA256 + "0"):
                self.assertEqual(len(self.w21(v, ref)), 1, (v, ref))


class TestContestedByCites(unittest.TestCase):
    """Rule 51 refused a reference named only in a claim's review block (`contested_by`, which review.4 requires to
    name a reference of the file) as never cited (erratum of 2026-12-19), in every version that may declare the review
    extension (claimset v0.42 and later)."""

    def contested(self, v, reference="B77"):
        d = load(v)
        d["extensions"] = dict(d.get("extensions") or {},
                               review="0.1" if tuple(map(int, v.split("."))) < (0, 49) else "0.2")
        d.setdefault("references", []).append({"id": "B77", "target": "10.1/contra", "id_type": "doi"})
        c = next(c for c in d["claims"] if all(s.get("kind") != "assumption" for s in c["support"]))
        c["ext"] = {"review": {"kind": "summary", "contested_by": [{"reference": reference, "note": "Says otherwise."}]}}
        return rules(validate(d))

    def test_every_version_with_the_extension(self):
        for v in VERSIONS:
            if tuple(map(int, v.split("."))) < (0, 42):
                continue
            self.assertNotIn("51", self.contested(v), v)
            self.assertIn("51", self.contested(v, reference=None), v)      # listed, and named by nothing


LAB_VERSIONS = sorted((p.stem.split("-v")[1] for p in (ROOT / "spec").glob("lab-record-v*.md")),
                      key=lambda v: tuple(map(int, v.split("."))))


def _deviation_test(version):
    def test(self):
        from test_lab_export import rule
        pl = self.plan(hypotheses=[self.h], decision=rule("weekly"))
        rn, rs = self.run_(-0.004, "weekly", plan=pl)
        self.add("deviation", {"plan": pl, "run": rn, "text": "Used 900 series.", "reason": "Data gap."})
        self.status(self.h, "not_supported", rs, plan=pl)
        draft = export(self.lab)["draft"]
        c = self.claim({"draft": draft}, self.h)
        lims = [x for x in draft["limitations"] if c["id"] in x["affects"]]
        self.assertEqual([x["category"] for x in lims], ["deviation"], version)
        self.assertNotIn("34", {w["rule"] for w in validate(draft).warnings}, version)
    test.lab_spec_version = version
    return test


try:
    from test_lab_export import ExportCase
    from claimset.lab.export import export
except ImportError:                                    # run alone, outside the tests folder
    ExportCase = None

if ExportCase is not None:
    class TestDeviationLimitationCategory(ExportCase):
        """Lab export wrote the limitation a deviation gives with category `analytic_flexibility`, so every exported
        claim with a deviation drew warning 34 (lab record erratum of 2026-12-08). It writes `deviation`, for records
        of every lab record version."""

    for _v in LAB_VERSIONS:
        setattr(TestDeviationLimitationCategory, f"test_v{_v.replace('.', '_')}", _deviation_test(_v))
