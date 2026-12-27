"""Warnings 75 to 78 (claimset spec §3.6, *One figure per claim*, and §4; from v0.49 as amended on 2026-12-09): a
figure a support entry names in `artefacts` plots something the entry cites; one claim names a figure; a data figure
is named by a claim; a figure's description names no lab-record or claim ID."""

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
        for rule in ("W75", "W76", "W77", "W78"):
            self.assertEqual(warned(EXAMPLE, rule), [], rule)

    def test_a_figure_of_what_the_entry_cites_is_not_warned(self):
        for shows, results in ((["E1.T1"], ["E1.T1"]),                 # the same table
                               (["E1.T1.r1"], ["E1.T1"]),              # a row of the table cited
                               (["E1.T1"], ["E1.T1.r2"]),              # the table of the row cited
                               (["E1.T2.r1"], ["E1.T2.r1"]),
                               (["E1.T1"], None)):                     # the whole evidence cited
            d = with_figure(shows, results)
            self.assertEqual(V.validate(d).errors, [], shows)
            self.assertEqual(warned(d, "W75"), [], (shows, results))

    def test_a_figure_of_something_else_is_warned(self):
        for shows, results in ((["E1.T2"], ["E1.T1"]),                 # another table of the evidence
                               (["E1.T1.r2"], ["E1.T1.r1"]),           # another row
                               (["E2.T1"], None)):                     # another evidence object
            d = with_figure(shows, results)
            self.assertEqual(V.validate(d).errors, [], shows)
            self.assertEqual(warned(d, "W75"), ["claims:C2.support[0].artefacts"], (shows, results))


class TestOneFigurePerClaim(unittest.TestCase):
    def test_a_figure_one_claim_names_is_not_warned(self):
        d = with_figure(["E1.T1"])
        for rule in ("W76", "W77", "W78"):
            self.assertEqual(warned(d, rule), [], rule)

    def test_a_figure_two_claims_name_is_warned(self):
        d = with_figure(["E1.T1"])
        next(c for c in d["claims"] if c["id"] == "C4")["support"][0]["artefacts"] = ["A9"]
        self.assertEqual(warned(d, "W76"), ["artefacts:A9"])

    def test_a_data_figure_no_claim_names_is_warned(self):
        d = with_figure(["E1.T1"])
        next(c for c in d["claims"] if c["id"] == "C2")["support"][0]["artefacts"] = ["A2"]
        self.assertEqual(warned(d, "W77"), ["artefacts:A9"])        # C2 cites E1.T1, which A9 shows: still unnamed
        d["artefacts"][-1]["function"] = "diagram"
        d["artefacts"][-1].pop("shows")
        self.assertEqual(warned(d, "W77"), [])                       # a diagram is never support

    def test_lab_and_claim_ids_in_a_caption_are_warned(self):
        d = with_figure(["E1.T1"], description="Mean MASE by horizon from RN3, for C2 (hypothesis H1).")
        w = [x for x in V.validate(d).warnings if x["rule"] == "W78"]
        self.assertEqual([x["where"] for x in w], ["artefacts:A9.description"])
        self.assertIn("RN3, C2, H1", w[0]["message"])

    def test_what_only_reads_like_an_id_is_not_warned(self):
        d = with_figure(["E1.T1"], description="Mean MASE by horizon, Q1 2020 to Q4 2024, against an AR1 model; "
                                               "C40 and $H_1$ are not IDs here.")
        self.assertEqual(warned(d, "W78"), [])


if __name__ == "__main__":
    unittest.main()
