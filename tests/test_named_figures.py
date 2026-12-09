"""Warnings 75 and 76 (claimset spec §4, from v0.49 as amended on 2026-12-09): a figure a support entry names in
`artefacts` plots something the entry cites; a figure described as a claim's main figure is named by a support entry
of that claim."""

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from claimset import validate as V  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples" / "submission-from-lab.json").read_text(encoding="utf-8"))


def warned(d, rule):
    return [w["where"] for w in V.validate(d).warnings if w["rule"] == rule]


def with_figure(shows, results=("E1.R1", "E1.T1"), description="Mean MASE by horizon."):
    """The example with a figure A9 of E1, named by C2's support entry, which cites `results`."""
    d = copy.deepcopy(EXAMPLE)
    d["artefacts"].append({"id": "A9", "kind": "figure", "function": "data_plot", "uri": "files/figures/a9.png",
                           "availability": {"level": "public"}, "shows": list(shows), "description": description})
    sp = next(c for c in d["claims"] if c["id"] == "C2")["support"][0]
    sp["artefacts"] = ["A2", "A9"]
    if results is None:
        sp.pop("results", None)
    else:
        sp["results"] = list(results)
    return d


class TestNamedFigurePlotsWhatIsCited(unittest.TestCase):
    def test_the_example_is_not_warned(self):
        self.assertEqual(warned(EXAMPLE, "W75"), [])
        self.assertEqual(warned(EXAMPLE, "W76"), [])

    def test_a_figure_of_what_the_entry_cites_is_not_warned(self):
        for shows, results in ((["E1.T1"], ["E1.T1"]),                 # the same table
                               (["E1.T1.r1"], ["E1.T1"]),              # a row of the table cited
                               (["E1.T1"], ["E1.T1.r2"]),              # the table of the row cited
                               (["E1.R1"], ["E1.R1"]),
                               (["E1.T1"], None)):                     # the whole evidence cited
            d = with_figure(shows, results)
            self.assertEqual(V.validate(d).errors, [], shows)
            self.assertEqual(warned(d, "W75"), [], (shows, results))

    def test_a_figure_of_something_else_is_warned(self):
        for shows, results in ((["E1.R2"], ["E1.R1", "E1.T1"]),        # another result of the evidence
                               (["E1.T1.r2"], ["E1.T1.r1"]),           # another row
                               (["E2.R1"], None)):                     # another evidence object
            d = with_figure(shows, results)
            self.assertEqual(V.validate(d).errors, [], shows)
            self.assertEqual(warned(d, "W75"), ["claims:C2.support[0].artefacts"], (shows, results))


class TestMainFigureNamed(unittest.TestCase):
    def test_a_main_figure_named_by_its_claim_is_not_warned(self):
        d = with_figure(["E1.T1"], description="Mean MASE by horizon; the main figure of C2.")
        self.assertEqual(warned(d, "W76"), [])

    def test_a_main_figure_its_claim_does_not_name_is_warned(self):
        d = with_figure(["E1.T1"], description="Mean MASE by horizon; main figure of C2 and C4.")
        self.assertEqual(warned(d, "W76"), ["claims:C4.support"])          # C2 names it; C4 does not
        next(c for c in d["claims"] if c["id"] == "C2")["support"][0]["artefacts"] = ["A2"]
        self.assertEqual(sorted(warned(d, "W76")), ["claims:C2.support", "claims:C4.support"])

    def test_a_claim_the_file_does_not_hold_is_not_warned(self):
        d = with_figure(["E1.T1"], description="Main figure of C40.")
        self.assertEqual(warned(d, "W76"), [])


if __name__ == "__main__":
    unittest.main()
