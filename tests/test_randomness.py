"""What a simulation draws its random numbers for (claimset spec v0.51 as amended on 2026-12-20, §3.4, rule 136):
`repetitions`, results that estimate averages over the draws, each with its Monte Carlo error, or `test_cases`, draws
that only choose the cases a deterministic computation is run on."""

import copy
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset.render import render  # noqa: E402
from claimset.validate import validate  # noqa: E402

NATIVE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))


def simulated(**fields):
    """The example with its evidence E1 made a simulation, and its support entries naming E1 made simulation
    support, with the fields given set on E1 (None removes one)."""
    d = copy.deepcopy(NATIVE)
    e = d["evidence"][0]
    e.update(profile="simulation", seeds=[2026], runs=1)
    for k, v in fields.items():
        if v is None:
            e.pop(k, None)
        else:
            e[k] = v
    for c in d["claims"]:
        for s in c.get("support") or []:
            if s.get("evidence") == "E1" and e["profile"] == "simulation":
                s["kind"] = "simulation"
    return d


def rules(report):
    return sorted({e["rule"] for e in report.errors})


class TestRule136(unittest.TestCase):
    def test_either_value_is_valid(self):
        base = rules(validate(simulated()))
        self.assertNotIn("136", base)
        for value in ("repetitions", "test_cases"):
            with self.subTest(value=value):
                self.assertEqual(rules(validate(simulated(randomness=value))), base)

    def test_another_value_is_refused(self):
        for bad in ("monte_carlo", "", "Test_cases", 1, ["test_cases"], {"kind": "repetitions"}):
            with self.subTest(bad=bad):
                self.assertIn("136", rules(validate(simulated(randomness=bad))))

    def test_only_simulation_evidence_gives_it(self):
        d = copy.deepcopy(NATIVE)
        d["evidence"][0]["randomness"] = "repetitions"
        self.assertIn("136", rules(validate(d)))
        self.assertNotIn("136", rules(validate(NATIVE)))

    def test_the_reading_view_writes_it(self):
        text = render(simulated(randomness="test_cases"))
        self.assertIn("  randomness: test_cases", text)
        self.assertNotIn("randomness:", render(simulated()))


if __name__ == "__main__":
    unittest.main()
