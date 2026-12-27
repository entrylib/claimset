import os
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import validate as _cv  # noqa: E402
from claimset.renumber import default_order, published, renumber  # noqa: E402
from claimset.validate import validate  # noqa: E402
from shapes import entries_allowed  # noqa: E402

validate = entries_allowed(validate)          # these tests write observations as result entries


def load(name):
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


class TestRenumber(unittest.TestCase):
    """Spec §9, Order and IDs: renumbering in reading order before the first submission."""

    def setUp(self):
        self.d = load("submission-native.json")

    def scrambled(self):
        d = copy.deepcopy(self.d)
        names = {c["id"]: f"C{n}" for c, n in zip(d["claims"], (41, 17, 9))}
        text = json.dumps(d)
        for old, new in names.items():
            text = text.replace(f'"{old}"', f'"__{new}"')
        return json.loads(text.replace('"__C', '"C'))

    def test_ids_are_gapless_and_in_reading_order(self):
        out, mapping = renumber(self.scrambled())
        ids = [c["id"] for c in out["claims"]]
        self.assertEqual(ids, [f"C{n}" for n in range(1, len(ids) + 1)])
        kinds = [0 if _cv.claim_role(out, c) == "principal" else 3 if any(s.get("kind") == "assumption" for s in c["support"])
                 else 1 for c in out["claims"]]
        self.assertEqual(kinds, sorted(kinds))

    def test_renumbered_file_still_validates(self):
        d = self.scrambled()
        before = validate(d)
        out, _ = renumber(d)
        after = validate(out)
        self.assertEqual(len(after.errors), len(before.errors))

    def test_observations_and_local_relations_are_rewritten(self):
        d = json.loads(json.dumps(self.scrambled()).replace('"D5"', '"D9"').replace("[[D5:", "[[D9:"))
        e1 = d["evidence"][0]
        e1["tables"] = [{"id": "T1", "description": "Forecast skill by design.", "row_labels": ["D2"],
                         "columns": [{"variable": "D1", "conditions": {"D9": "origin 1"}}],
                         "rows": [{"id": "r1", "label": ["D2"], "values": [0.08]}]}]
        e1["results"] = [{"id": "R1", "variable": "D1", "value": "D9", "conditions": {"D9": "D9"}}]
        principal = next(c for c in d["claims"] if _cv.claim_role(d, c) == "principal")
        other = next(c for c in d["claims"] if c is not principal)
        principal["relations"] = [{"type": "refines", "target": other["id"], "id_type": "local"}]
        out, mapping = renumber(d)
        self.assertEqual(validate(out).errors, [])
        e1 = out["evidence"][0]
        self.assertEqual(e1["tables"][0]["columns"][0]["conditions"], {"D5": "origin 1"})
        self.assertEqual(e1["results"][0]["conditions"], {"D5": "D5"})
        self.assertEqual(e1["results"][0]["value"], "D5")
        rel = next(c for c in out["claims"] if _cv.claim_role(out, c) == "principal")["relations"][0]
        self.assertEqual(rel["target"], mapping[other["id"]])

    def test_ids_named_in_texts_are_rewritten(self):
        d = self.scrambled()                                   # spec §8 rule 13: a text names an item by its ID
        old = d["claims"][0]["id"]
        d["limitations"][0]["statement"] = f"As {old} shows, $C9 = 1$ stays and `{old}()` stays."
        out, mapping = renumber(d)
        new = mapping[old]
        self.assertEqual(out["limitations"][0]["statement"], f"As {new} shows, $C9 = 1$ stays and `{old}()` stays.")

    def test_lab_event_ids_are_left_alone(self):
        d = load("submission-from-lab.json")
        events = [c.get("hypothesis", {}).get("lab_event") for c in d["claims"]]
        out, _ = renumber(d)
        self.assertEqual(sorted(filter(None, events)),
                         sorted(filter(None, (c.get("hypothesis", {}).get("lab_event") for c in out["claims"]))))

    def test_published_files_are_refused(self):
        self.assertTrue(published(load("published-native.json")))
        self.assertFalse(published(self.d))
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "p.json"
            f.write_text(json.dumps(load("published-native.json")), encoding="utf-8")
            res = subprocess.run([sys.executable, "-m", "claimset", "renumber", str(f)], capture_output=True,
                                 text=True, cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src")})
            self.assertEqual(res.returncode, 1)
            self.assertIn("IDs never change", res.stderr)


class TestOrders(unittest.TestCase):
    """Spec §9, Order and IDs (v0.47 as amended on 2026-12-08): `--order sections` numbers claims as the write-up
    shows them, and definitions as it first uses them; `--order role` as before."""

    def setUp(self):
        self.d = load("submission-from-lab.json")      # C2 principal, C4 secondary; C1, C3 assumptions
        self.d["study"]["sections"] = [{"title": "What else was found", "claims": ["C4"]},
                                       {"title": "The comparison", "claims": ["C2"]}]

    def test_sections_order_follows_the_sections(self):
        out, mapping = renumber(self.d, "sections")
        self.assertEqual(mapping["C4"], "C1")
        self.assertEqual(mapping["C2"], "C2")
        self.assertEqual([mapping["C1"], mapping["C3"]], ["C3", "C4"])          # assumptions after, by role
        self.assertEqual([s["claims"] for s in out["study"]["sections"]], [["C1"], ["C2"]])
        self.assertEqual(validate(out).errors, [])

    def test_sections_order_numbers_definitions_by_first_use(self):
        out, mapping = renumber(self.d, "sections")
        # C4 (now C1) names D2, D1, D3, D5 in that order; D4 and D6 come after
        self.assertEqual([mapping[x] for x in ("D2", "D1", "D3", "D5", "D4", "D6")],
                         ["D1", "D2", "D3", "D4", "D5", "D6"])
        self.assertEqual([x["id"] for x in out["definitions"]], ["D1", "D2", "D3", "D4", "D5", "D6"])
        self.assertTrue(out["claims"][0]["statement"].startswith("[[D1:Method M]] does not reduce the [[D2:"))
        self.assertEqual(validate(out).errors, [])

    def test_a_definition_comes_after_those_it_names(self):
        d = copy.deepcopy(self.d)
        d["definitions"][1]["definition"] += " Compared by [[D6:rolling-origin evaluation]]."   # D2 names D6
        out, mapping = renumber(d, "sections")
        self.assertLess(int(mapping["D6"][1:]), int(mapping["D2"][1:]))
        self.assertEqual([w for w in validate(out).warnings if w["rule"] == "W58"], [])

    def test_role_order_is_as_before(self):
        out, mapping = renumber(self.d, "role")
        self.assertEqual(mapping["C2"], "C1")                                   # principal first
        self.assertEqual(mapping["C4"], "C2")
        self.assertEqual([mapping[f"D{n}"] for n in range(1, 7)], [f"D{n}" for n in range(1, 7)])

    def test_the_default_is_sections_when_there_are_sections(self):
        self.assertEqual(default_order(self.d), "sections")
        self.assertEqual(renumber(self.d)[1], renumber(self.d, "sections")[1])
        plain = load("submission-from-lab.json")
        self.assertEqual(default_order(plain), "role")
        self.assertEqual(renumber(plain)[1], renumber(plain, "role")[1])

    def test_the_command_takes_the_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "c.json"
            f.write_text(json.dumps(self.d), encoding="utf-8")
            env = {"PYTHONPATH": str(ROOT / "src")}
            res = subprocess.run([sys.executable, "-m", "claimset", "renumber", str(f)], capture_output=True,
                                 text=True, cwd=ROOT, env=env)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("order: sections (the default for a claimset with sections)", res.stdout)
            got = json.loads(f.read_text())
            self.assertEqual(_cv.claim_role(got, got["claims"][0]), "secondary")
            f.write_text(json.dumps(self.d), encoding="utf-8")
            res = subprocess.run([sys.executable, "-m", "claimset", "renumber", "--order", "role", str(f)],
                                 capture_output=True, text=True, cwd=ROOT, env=env)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("order: role\n", res.stdout)
            got = json.loads(f.read_text())
            self.assertEqual(_cv.claim_role(got, got["claims"][0]), "principal")


if __name__ == "__main__":
    unittest.main()
