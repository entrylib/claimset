"""The hand-over from exploration to confirmation (lab record v0.27 as amended on 2026-12-10): rehearsals (§5.7.2),
an exploratory run under a confirmatory or estimation plan, checked as if it were a deciding run, that never decides
the plan and never says its verdict; and a plan's quantities and estimands named by a result of the record (§5.7.3)."""

import os
import unittest

os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests
from claimset.lab import nextstep
from claimset.lab.core import rehearsal, rehearsed
from claimset.lab.summary import build

from test_lab_decision import FREQ, RuleCase


class TestRehearsal(RuleCase):
    def rehearse(self, plan, **kw):
        rn, _ = self.run_(plan=plan, exploratory=True, **kw)
        st = self.lab.state()
        return rn, rehearsal(st, plan, st.get(rn))

    def test_a_working_script_is_ready_and_no_verdict_is_given(self):
        pl = self.plan()
        rn, (problems, values) = self.rehearse(pl)
        self.assertEqual(problems, [])
        self.assertEqual(values, {"p": 0.01, "d": 0.1, "upper": 0.15})        # the values bound, not the verdict
        st = self.lab.state()
        self.assertEqual(st.get(rn)["body"]["label"], "exploratory")
        self.assertIsNone(st.deciding_runs(pl))                                # it never decides the plan
        self.assertEqual([r["id"] for r in rehearsed(st, pl)], [rn])
        plan = next(p for p in build(self.lab.read())["plans"] if p["id"] == pl)
        self.assertEqual((plan["runs"], plan["rehearsals"], plan["done"]), ([], [rn], False))

    def test_a_crashed_script_is_reported(self):
        _, (problems, _) = self.rehearse(self.plan(), code=3)
        self.assertTrue(any("ended failed (exit code 3)" in p for p in problems), problems)

    def test_a_quantity_that_binds_nothing_is_reported(self):
        rule = dict(FREQ, quantities=dict(FREQ["quantities"], n={"variable": "series used"}))
        _, (problems, values) = self.rehearse(self.plan(rule=rule))
        self.assertIn("quantity 'n' matches 0 results of the deciding runs, not exactly one", problems)
        self.assertNotIn("n", values)

    def test_a_missing_diagnostic_and_an_uncounted_exclusion_are_reported(self):
        pl = self.plan(diagnostics=["convergence failures"], exclusions=[{"name": "boundary", "rule": "r"}])
        _, (problems, _) = self.rehearse(pl)
        self.assertIn("diagnostic 'convergence failures' is not reported", problems)
        self.assertTrue(any(p.startswith("exclusion 'boundary' is not counted") for p in problems), problems)

    def test_a_rule_that_cannot_be_evaluated_is_reported(self):
        rule = dict(FREQ, supported="p < alpha and d > 0", not_supported="p < alpha and d > 0")
        _, (problems, _) = self.rehearse(self.plan(rule=rule))
        self.assertTrue(any("both rules hold" in p for p in problems), problems)

    def test_the_plan_is_then_run_and_decided_as_before(self):
        pl = self.plan()
        self.rehearse(pl)
        rn, _ = self.run_(plan=pl)
        st = self.lab.state()
        self.assertEqual([r["id"] for r in st.deciding_runs(pl)[1]], [rn])
        plan = next(p for p in build(self.lab.read())["plans"] if p["id"] == pl)
        self.assertTrue(plan["done"])

    def test_next_asks_for_a_rehearsal_once(self):
        pl = self.plan()
        self.assertTrue(any(f"rehearse {pl}" in s for s, _ in nextstep.steps(self.lab.read())))
        self.rehearse(pl)
        self.assertFalse(any(f"rehearse {pl}" in s for s, _ in nextstep.steps(self.lab.read())))
        self.assertTrue(any(f"run the test {pl} plans" in s for s, _ in nextstep.steps(self.lab.read())))


class TestCli(RuleCase):
    def cli(self, *argv):
        import contextlib
        import io
        from claimset import cli
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            try:
                from shapes import named
                code = cli.main(named(self, ["lab", argv[0], "--lab", str(self.dir), *argv[1:]]))
            except SystemExit as exc:
                code = exc.code
        return code, err.getvalue()

    def test_rehearse_says_ready_or_what_would_fail(self):
        import sys
        pl = self.plan()
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, cwd)
        code, err = self.cli("run", "--plan", pl, "--rehearse", "--by", self.agent, "--",
                             sys.executable, str(self.script), "0.1", "0.05", "0.15", "0.01")
        self.assertEqual(code, 0, err)
        self.assertIn(f"rehearsal of {pl}: ready", err)
        self.assertIn("p = 0.01", err)
        self.assertNotIn("supported", err.split("rehearsal")[1])               # never the verdict
        code, err = self.cli("run", "--rehearse", "--by", self.agent, "--", sys.executable, str(self.script))
        self.assertIn("name the plan it rehearses", err)


class TestQuantityFromResult(TestCli):
    def plan_cli(self, *extra):
        code, err = self.cli("plan", "--by", self.agent, "--design", "d", "--analysis", "a", *extra)
        self.assertEqual(code, 0, err)
        st = self.lab.state()
        return st.latest(max((e for e in st.events if e["type"] == "plan"), key=lambda e: st.pos[e["id"]])["id"])

    def test_a_quantity_copies_a_results_variable_conditions_and_field(self):
        import json
        import sys
        script = self.script.parent / "grid.py"
        script.write_text("import json, os\njson.dump([{'variable': 'MASE', 'value': 1.1, 'conditions': "
                          "{'method': 'ETS', 'h': 12}, 'interval': {'level': 0.95, 'lower': 1.0, 'upper': 1.2}}, "
                          "{'variable': 'MASE', 'value': 1.3, 'conditions': {'method': 'ARIMA', 'h': 12}, "
                          "'statistic': 'mean'}], open(os.environ['CLAIMSET_RESULTS'], 'w'))\n")
        from claimset.lab.run import run_command
        rn = run_command(self.lab, self.agent, [sys.executable, str(script)], echo=False,
                         cwd=self.tmp.name)["run"]["id"]
        pl = self.plan_cli("--kind", "confirmatory", "--hypotheses", self.h, "--framework", "frequentist",
                           "--parameter", "alpha=0.05", "--parameter", "test=paired t-test", "--parameter", "sides=less",
                           "--parameter", "correction=none", "--parameter", "sample=10 series",
                           "--quantity", f"ets={rn}.1",
                           "--quantity", f"top={rn}.1:interval.upper", "--quantity", f"arima={rn}.2",
                           "--supported", "top < arima", "--not-supported", "ets > arima")
        q = pl["body"]["decision"]["quantities"]
        self.assertEqual(q["ets"], {"variable": "MASE", "conditions": {"method": "ETS", "h": 12}})
        self.assertEqual(q["top"], {"variable": "MASE", "conditions": {"method": "ETS", "h": 12},
                                    "field": "interval.upper"})
        self.assertNotIn("statistic", q["arima"])                    # a quantity binds by variable and conditions
        self.assertEqual(json.loads(json.dumps(q["arima"]))["conditions"], {"method": "ARIMA", "h": 12})
        code, err = self.cli("plan", "--by", self.agent, "--design", "d", "--analysis", "a", "--kind",
                             "confirmatory", "--hypotheses", self.h, "--framework", "frequentist",
                             "--quantity", f"x={rn}.9", "--supported", "x < 1", "--not-supported", "x > 1")
        self.assertNotEqual(code, 0)
        self.assertIn(f"no result '{rn}.9'", err)


class TestUncommitted(unittest.TestCase):
    """What makes a run dirty, named (§5.9, as amended on 2026-12-10): changed and untracked files, not ignored ones,
    and nothing in the lab's own directory."""

    def test_the_files_are_named(self):
        import subprocess
        import tempfile
        from pathlib import Path
        from claimset.lab.run import code_version, uncommitted
        with tempfile.TemporaryDirectory() as d:
            git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
            subprocess.run(git + ["init", "-q"], cwd=d, check=True)
            (Path(d) / "fit.py").write_text("x = 1\n")
            (Path(d) / ".gitignore").write_text("out.csv\n")
            subprocess.run(git + ["add", "."], cwd=d, check=True)
            subprocess.run(git + ["commit", "-qm", "c"], cwd=d, check=True)
            self.assertEqual(uncommitted(d, Path(d) / "lab"), [])
            (Path(d) / "fit.py").write_text("x = 2\n")
            (Path(d) / "notes.txt").write_text("n\n")
            (Path(d) / "out.csv").write_text("o\n")                    # ignored: not a change
            (Path(d) / "lab").mkdir()
            (Path(d) / "lab" / "log.jsonl").write_text("{}\n")         # the lab's own files: not the code
            self.assertEqual(sorted(uncommitted(d, Path(d) / "lab")), ["fit.py", "notes.txt"])
            self.assertTrue(code_version(d, Path(d) / "lab")[1])


if __name__ == "__main__":
    unittest.main()
