"""`claimset migrate` reports what the new version requires: the file under the version it declared against the
migrated file under the current one (spec §2.6). Errors new to the current version must change, new warnings should
change, problems the file already had are listed as such, and judgement no rule checks is left to decide."""

import os
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset.cli import main  # noqa: E402
from claimset.migrate import migrate, report  # noqa: E402
from claimset.validate import SCHEMA_VERSION as NOW  # noqa: E402
from claimset.validate import validate  # noqa: E402

COMPAT = ROOT / "tests" / "legacy"


def load(version, name):
    return json.loads((COMPAT / version / name).read_text(encoding="utf-8"))


def rules(findings):
    return sorted({f["rule"] for f in findings})


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TestReport(unittest.TestCase):
    def migrated(self, doc):
        out, done, todo = migrate(copy.deepcopy(doc))
        return report(doc, out, todo)

    def test_results_a_table_can_hold_become_a_table(self):
        d = load("0.39", "submission-native.json")
        d["evidence"][0]["results"] = [{"id": f"R{i + 1}", "variable": "D1", "value": 0.1 * i,
                                        "conditions": {"series": i}} for i in range(9)]
        next(c for c in d["claims"] if c["id"] == "C2")["planning"] = "exploratory"   # rule 110 from v0.46
        rep = self.migrated(d)
        self.assertEqual(rep["must_change"], [])                              # rule 131 (v0.51) is met
        self.assertNotIn("W40", rules(rep["should_change"]))

    def test_judgement_no_rule_checks_is_left_to_decide(self):
        rep = report({"schema_version": "0.40"}, {"schema_version": "0.41"},
                     ["C3: no longer inherits D4, the assumptions of a method it is not about; add them",
                      "paper.declarations: ask the guarantor (warning 29)", "D2: give it a kind (rule 63)"])
        self.assertEqual(rep["to_decide"], ["C3: no longer inherits D4, the assumptions of a method it is not about; "
                                            "add them"])

class TestCommand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, doc):
        path = Path(self.tmp.name) / "paper.claimset.json"
        path.write_text(json.dumps(doc))
        return str(path)

    def test_a_principal_claim_without_planning_is_given_the_derived_one(self):
        """v0.46, rule 110: a principal claim states its planning, which migrate could not guess. From v0.48 the
        planning follows from the claim's test or estimate (§3.3.3): nothing is left to decide."""
        code, out, _ = run("migrate", self.write(load("0.40", "submission-native.json")), "--json")
        rep = json.loads(out)
        self.assertNotIn("110", rules(rep["must_change"]))
        self.assertFalse(any("without planning" in t for t in rep["to_decide"]), rep)

    def test_errors_left_fail_the_command(self):
        d = load("0.40", "submission-from-lab.json")
        next(c for c in d["claims"] if c["id"] == "C2")["test"]["quantities"]["lower"]["variable"] = "gone"
        code, out, _ = run("migrate", self.write(d))
        self.assertEqual(code, 1)
        self.assertIn(f"specification 0.40 -> {NOW}", out)
        self.assertIn(f"must change: 1 error(s) under v{NOW} that the file did not have under v0.40", out)
        self.assertIn("The migrated file has errors", out)
        code, out, _ = run("migrate", self.write(d), "--json")
        rep = json.loads(out)
        self.assertEqual((code, rules(rep["must_change"]), rep["changed"][:2]),
                         (1, ["91"], ["paper -> study", f"schema_version 0.40 -> {NOW}"]))
        self.assertIn("claims:C2: planning removed", " ".join(rep["changed"]))      # derived from v0.48

    def test_a_clean_migration(self):
        code, out, _ = run("migrate", self.write(load("0.40", "submission-from-lab.json")))
        self.assertEqual(code, 0, out)
        self.assertIn(f"changed: schema_version 0.40 -> {NOW}", out)
        self.assertIn("The migrated file has no errors.", out)
        code, out, _ = run("migrate", self.write(json.loads((ROOT / "examples" / "submission-native.json").read_text())))
        self.assertEqual(code, 0)
        self.assertIn("nothing to migrate or change", out)


if __name__ == "__main__":
    unittest.main()
