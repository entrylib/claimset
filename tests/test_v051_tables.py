"""Claimset v0.51 (§3.4, §2.5, §3.1): results in tables (rule 131), long tables in files (rule 132), parts of an
observation in columns with field (rule 133), column citations (rule 38), the size warning (warning 80), and
entry.changes without values."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from claimset.validate import (bind_quantity, bindable, read_field, shares_observation, validate)
from claimset.render import render
from claimset.revision import raw_patch, recorded_changes
from claimset.views import claim_view

ROOT = Path(__file__).resolve().parent.parent
NATIVE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))


def rules(report, kind="errors"):
    return [x["rule"] for x in getattr(report, kind)]


def doc_with(results=None, tables=None):
    d = copy.deepcopy(NATIVE)
    e = d["evidence"][0]
    if results is not None:
        e["results"] = results
    if tables is not None:
        e["tables"] = tables
    return d


def result(i, value=0.5, **kw):
    return dict({"id": f"R{i}", "variable": "D1", "value": value, "conditions": {"horizon": i}}, **kw)


def table(n_rows, columns=None, values=None):
    columns = columns or ["D1"]
    return {"id": "T1", "description": "MASE by horizon", "row_labels": ["horizon"], "columns": columns,
            "rows": [{"id": f"r{k + 1}", "label": [k + 1], "values": values(k) if values else [0.1 * k]}
                     for k in range(n_rows)]}


INTERVAL = [{"variable": "D1", "interval": {"level": 0.95, "kind": "confidence"}},
            {"variable": "D1", "field": "interval.lower"}, {"variable": "D1", "field": "interval.upper"}]


class TestResultsInTables(unittest.TestCase):
    def test_a_result_a_table_can_hold_is_refused(self):
        # a number, a category or a boolean is a cell of a table (v0.60); a single one is a table of one row
        for value in (0.5, "majority", True):
            r = validate(doc_with([result(1, value=value)]))
            self.assertIn("131", rules(r), value)
            self.assertIn("R1", next(e["message"] for e in r.errors if e["rule"] == "131"))
        self.assertNotIn("131", rules(validate(doc_with(tables=[table(1)]))))

    def test_six_results_a_table_can_hold_are_refused(self):
        r = validate(doc_with([result(i) for i in range(1, 7)]))
        self.assertIn("131", rules(r))

    def test_results_with_an_interval_count(self):
        iv = {"level": 0.95, "lower": 0.1, "upper": 0.9, "kind": "confidence"}
        self.assertIn("131", rules(validate(doc_with([result(i, interval=iv, n=40) for i in range(1, 7)]))))

    def test_results_a_table_cannot_hold_do_not_count(self):
        ranges = [result(i, value={"min": 0.1, "max": 0.4}) for i in range(1, 4)]
        labelled = [result(i, uncertainty=[{"kind": "sys", "value": 0.1, "label": "luminosity"}])
                    for i in range(4, 7)]
        excerpt = [result(7, value={"text": "M wins", "locator": "log line 4", "language": "en"})]
        r = validate(doc_with(ranges + labelled + excerpt))
        self.assertNotIn("131", rules(r), r.errors)


class TestLongTables(unittest.TestCase):
    def test_ten_rows_stay_inline(self):
        self.assertNotIn("132", rules(validate(doc_with(tables=[table(10)]))))

    def test_eleven_rows_are_refused_inline(self):
        self.assertIn("132", rules(validate(doc_with(tables=[table(11)]))))

    def test_a_cell_a_csv_field_cannot_hold_keeps_the_table_inline(self):
        t = table(11, values=lambda k: [{"min": 0, "max": k} if k == 3 else 0.1 * k])
        self.assertNotIn("132", rules(validate(doc_with(tables=[t]))))

    def test_eleven_rows_held_in_a_file_are_valid(self):
        d = doc_with(tables=[table(11)])
        t = d["evidence"][0]["tables"][0]
        rows = t.pop("rows")
        t["rows_file"], t["n_rows"] = "A9", len(rows)
        d["artefacts"].append({"id": "A9", "kind": "data", "uri": "files/t1.csv", "description": "MASE by horizon",
                               "availability": {"level": "public"}})
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "files").mkdir()
            lines = ["horizon,D1"] + [f"{k + 1},{0.1 * k}" for k in range(11)]
            (Path(tmp) / "files" / "t1.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
            r = validate(d, files_root=tmp)
        self.assertFalse({"132", "106"} & set(rules(r)), r.errors)


class TestPartsOfAnObservation(unittest.TestCase):
    def interval_table(self):
        return table(3, INTERVAL, values=lambda k: [0.5 + k, 0.4 + k, 0.6 + k])

    def test_an_interval_in_columns_is_valid(self):
        r = validate(doc_with(tables=[self.interval_table()]))
        self.assertNotIn("133", rules(r), r.errors)
        self.assertNotIn("48", rules(r), r.errors)

    def test_a_field_without_its_value_column_is_refused(self):
        t = table(3, ["D1", {"variable": "D9 other", "field": "n"}], values=lambda k: [0.5, 40])
        self.assertIn("133", rules(validate(doc_with(tables=[t]))))

    def test_an_unknown_field_is_refused(self):
        t = table(3, ["D1", {"variable": "D1", "field": "interval.middle"}], values=lambda k: [0.5, 1])
        self.assertIn("133", rules(validate(doc_with(tables=[t]))))

    def test_bounds_without_the_interval_level_are_refused(self):
        cols = ["D1", {"variable": "D1", "field": "interval.lower"}, {"variable": "D1", "field": "interval.upper"}]
        t = table(3, cols, values=lambda k: [0.5, 0.4, 0.6])
        self.assertIn("133", rules(validate(doc_with(tables=[t]))))

    def test_one_bound_alone_is_refused(self):
        cols = [{"variable": "D1", "interval": {"level": 0.95, "kind": "confidence"}},
                {"variable": "D1", "field": "interval.lower"}]
        t = table(3, cols, values=lambda k: [0.5, 0.4])
        self.assertIn("133", rules(validate(doc_with(tables=[t]))))

    def test_the_uncertainty_condition_of_earlier_versions_is_refused(self):
        cols = ["D1", {"variable": "D1", "conditions": {"uncertainty": "sd"}}]
        t = table(3, cols, values=lambda k: [0.5, 0.1])
        self.assertIn("133", rules(validate(doc_with(tables=[t]))))

    def test_a_quantity_binds_the_value_with_its_parts(self):
        cols = INTERVAL + [{"variable": "D1", "field": "uncertainty.se"}, {"variable": "D1", "field": "n"}]
        e = {"id": "E1", "tables": [table(3, cols, values=lambda k: [0.5 + k, 0.4 + k, 0.6 + k, 0.05, 40])]}
        hits = bind_quantity({"variable": "D1", "conditions": {"horizon": 2}}, bindable(e))
        self.assertEqual(len(hits), 1)                  # the parts are not observations of their own
        obs = hits[0]["observation"]
        self.assertEqual(read_field(obs, "value"), 1.5)
        self.assertEqual(read_field(obs, "interval.lower"), 1.4)
        self.assertEqual(read_field(obs, "interval.upper"), 1.6)
        self.assertEqual(read_field(obs, "uncertainty.se"), 0.05)
        self.assertEqual(obs["n"], 40)
        self.assertEqual(obs["interval"]["level"], 0.95)

    def test_the_reading_view_heads_a_part_by_its_value_column(self):
        text = render(doc_with(tables=[self.interval_table()]))
        self.assertIn("D1, 95% confidence interval, lower", text)
        self.assertIn("D1, 95% confidence interval, upper", text)


class TestColumnCitations(unittest.TestCase):
    def cite(self, *refs):
        d = doc_with(tables=[table(3, INTERVAL, values=lambda k: [0.5, 0.4, 0.6])])
        s = next(s for c in d["claims"] for s in c.get("support", []) if s.get("evidence") == "E1")
        s["results"] = list(refs)
        return d

    def test_a_column_resolves(self):
        r = validate(self.cite("E1.T1.c1", "E1.T1.r2"))
        self.assertNotIn("38", rules(r), r.errors)

    def test_a_column_beyond_the_table_does_not_resolve(self):
        self.assertIn("38", rules(validate(self.cite("E1.T1.c4"))))

    def test_a_row_and_a_column_of_one_table_cross(self):
        self.assertTrue(shares_observation("E1.T1.r2", "E1.T1.c1"))
        self.assertFalse(shares_observation("E1.T1.r2", "E1.T2.c1"))
        self.assertFalse(shares_observation("E1.T1.c2", "E1.T1.c1"))

    def test_the_claim_view_names_the_columns_it_cites(self):
        d = self.cite("E1.T1.c1", "E1.T1.r2")
        cid = next(c["id"] for c in d["claims"] if any(s.get("evidence") == "E1" for s in c.get("support", [])))
        text = claim_view(d, cid)
        self.assertIn("rows r2 of 3, columns c1 D1", text)


class TestSize(unittest.TestCase):
    def test_a_file_over_one_megabyte_is_warned(self):
        d = copy.deepcopy(NATIVE)
        d["evidence"][0]["description"] += " " + "x" * 1_000_001
        self.assertIn("W80", rules(validate(d), "warnings"))

    def test_entry_changes_do_not_count(self):
        d = copy.deepcopy(NATIVE)
        d["entry"] = {"changes": [{"op": "add", "path": "/claims/0", "value": "x" * 1_000_001, "reason": "r"}]}
        self.assertNotIn("W80", rules(validate(d), "warnings"))

    def test_a_small_file_is_not_warned(self):
        self.assertNotIn("W80", rules(validate(NATIVE), "warnings"))


class TestChangesWithoutValues(unittest.TestCase):
    def test_from_v051_operations_carry_no_value(self):
        a, b = copy.deepcopy(NATIVE), copy.deepcopy(NATIVE)
        b["claims"][0]["statement"] = "Changed."
        ops = recorded_changes(raw_patch(a, b), b)
        self.assertTrue(ops)
        self.assertTrue(all("value" not in op and op.get("path") for op in ops))

    def test_earlier_versions_keep_the_values(self):
        a, b = copy.deepcopy(NATIVE), copy.deepcopy(NATIVE)
        b["claims"][0]["statement"] = "Changed."
        b["schema_version"] = "0.50"
        self.assertTrue(any("value" in op for op in recorded_changes(raw_patch(a, b), b)))


if __name__ == "__main__":
    unittest.main()
