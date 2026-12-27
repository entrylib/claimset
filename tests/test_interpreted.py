"""Every evidence table, and every figure that shows data, is interpreted by a claim (claimset v0.45 as amended on
2026-11-30: §3.4, Tables and claims; warning 70). Agents completing claimsets left a 96-row table with one claim that
read "bias was obtained as a table of 96 values, from -0.155 to 0.014"."""

import os
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset.validate import validate  # noqa: E402
from shapes import inlined, old_shape, planned  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples" / "submission-from-lab.json").read_text(encoding="utf-8"))


def lab():
    return copy.deepcopy(EXAMPLE)


def claim(d, cid):
    return next(c for c in d["claims"] if c["id"] == cid)


def w70(d):
    return [w for w in validate(d).warnings if w["rule"] == "W70"]


def figure(**kw):
    a = {"id": "A9", "kind": "figure", "function": "data_plot", "uri": "figure.png", "licence": "CC-BY-4.0",
         "availability": {"level": "public"}, "description": "Mean MASE by horizon for the two methods."}
    a.update(kw)
    return a


class TestInterpreted(unittest.TestCase):
    def test_example_is_not_warned(self):
        self.assertEqual(w70(lab()), [])

    def test_table_cited_by_no_claim(self):
        d = lab()
        claim(d, "C2")["support"][0]["results"] = ["E1.T2.r1"]
        got = w70(d)
        self.assertEqual(len(got), 1)
        self.assertIn("E1.T1", got[0]["message"])
        self.assertEqual(validate(d).errors, validate(lab()).errors)     # a warning: the file stays valid

    def test_a_row_cites_its_table(self):
        d = lab()
        claim(d, "C2")["support"][0]["results"] = ["E1.T2.r1", "E1.T1.r2"]
        self.assertEqual(w70(d), [])

    def test_evidence_cited_without_results_covers_its_tables(self):
        d = lab()
        del claim(d, "C2")["support"][0]["results"]
        self.assertEqual(w70(d), [])

    def test_data_figure_cited_by_no_claim(self):
        d = lab()
        d["artefacts"].append(figure(shows=["E1.T2.r1"]))
        claim(d, "C2")["support"][0]["results"] = ["E1.T1"]
        got = w70(d)
        self.assertEqual(len(got), 1)
        self.assertIn("A9", got[0]["message"])

    def test_figure_cited_directly_or_through_what_it_shows(self):
        d = lab()
        d["artefacts"].append(figure(shows=["E1.T1"]))
        self.assertEqual(w70(d), [])
        d = lab()
        d["artefacts"].append(figure(shows=["E1.T2.r1"]))
        claim(d, "C2")["support"][0]["artefacts"] = ["A2", "A9"]
        claim(d, "C2")["support"][0]["results"] = ["E1.T1", "E1.T2"]
        self.assertEqual(w70(d), [])

    def test_diagram_is_not_warned(self):
        d = lab()
        d["artefacts"].append(figure(function="diagram"))
        self.assertEqual(w70(d), [])

    def test_files_of_v0_44_are_not_warned(self):
        d = lab()
        old_shape(d, "0.44")
        for x in d["definitions"]:
            x.pop("short", None)
        claim(d, "C2")["support"][0]["results"] = ["E1.T2.r1"]
        self.assertEqual(w70(d), [])


class TestDraftEstimate(unittest.TestCase):
    """Warning 71 (§3.3.3, from v0.45 as amended on 2026-11-30): a planned estimate still in the export's words."""

    def estimate_claim(self, statement):
        d = inlined(lab())                  # C4's estimate on the claim; `planned` writes it in plans (§3.3.3)
        c = claim(d, "C4")
        c.update({"statement": statement, "planning": "planned_estimate", "planned_at": "2026-11-12T10:00:00Z",
                  "planned_at_anchor": "git_remote",
                  "estimate": {"estimands": {"d": {"variable": "D1", "conditions": {"horizon": "1-12"}}}, "runs": 1,
                               "lab_plan": "PL2"}})
        for k in ("hypothesis", "test"):
            c.pop(k, None)
        return d

    def test_export_draft_is_warned(self):
        d = self.estimate_claim("Under plan PL2, D1 (horizon 1-12) was 0.02.")
        self.assertEqual([w["where"] for w in validate(planned(d)).warnings if w["rule"] == "W71"],
                         ["claims:C4.statement"])

    def test_rewritten_statement_is_not_warned(self):
        d = self.estimate_claim("[[D2:Method M]] reduces the error on weekly series by 0.02.")
        self.assertEqual([w for w in validate(planned(d)).warnings if w["rule"] == "W71"], [])


if __name__ == "__main__":
    unittest.main()


class TestTitleByGuarantor(unittest.TestCase):
    """Spec §3.1 (as amended on 2026-11-30): the export asks for the title to be chosen by the guarantor, since the
    record's working title is a placeholder."""

    def test_export_lists_the_title_first(self):
        import tempfile
        from pathlib import Path
        from claimset.lab.core import Lab
        from claimset.lab.export import export
        with tempfile.TemporaryDirectory() as tmp:
            lab = Lab.create(Path(tmp) / "lab", "A working title")
            out = export(lab)
            doc, completion = out["draft"], out["completion"]
            self.assertEqual(doc["study"]["title"], "A working title")
            self.assertEqual(completion[0]["where"], "study.title")
            self.assertIn("three titles", completion[0]["what"])
            self.assertIn("guarantor", completion[0]["what"])
