"""v0.48 (claimset spec §3.6, rule 67): a figure's `shows` names only what is not read off it; the results read off a
figure are linked to it by their `read_from`. `figure_shows` returns both; warnings 30 and 70, the flag
`figure_without_data`, the derived view and `claimset migrate` read them so."""

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from claimset import validate as V  # noqa: E402
from claimset.migrate import migrate  # noqa: E402
from claimset.render import render  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))
FIGURE = {"id": "A3", "kind": "figure", "function": "data_plot", "uri": "https://example.org/repo/fig1.png",
          "licence": "CC-BY-4.0", "availability": {"level": "public"},
          "description": "Mean relative MASE reduction of method M by horizon."}
READ = {"id": "R2", "variable": "D1", "value": 0.1, "conditions": {"horizon": 12},
        "read_from": {"artefact": "A3", "precision": 0.01}}


def plotted(shows=None):
    """The example with a data plot of which R2 is read off, cited by C2; `shows` as given."""
    d = copy.deepcopy(EXAMPLE)
    fig = dict(FIGURE, **({"shows": shows} if shows is not None else {}))
    d["artefacts"].append(fig)
    d["evidence"][0].setdefault("results", []).append(copy.deepcopy(READ))
    return d


def rules(rep, kind="errors"):
    return {x["rule"] for x in getattr(rep, kind)}


class TestRule67(unittest.TestCase):
    def test_a_figure_shows_what_is_read_off_it_without_naming_it(self):
        rep = V.validate(plotted())
        self.assertNotIn("67", rules(rep))
        self.assertNotIn("W30", rules(rep, "warnings"))          # it shows what is read off it
        self.assertNotIn("figure_without_data", rep.computed["C2"]["verifiability_flags"])

    def test_shows_naming_a_result_read_off_the_figure_is_refused(self):
        rep = V.validate(plotted(["E1.T1.r1", "E1.R2"]))
        self.assertEqual([e["where"] for e in rep.errors if e["rule"] == "67"], ["artefacts:A3.shows"])
        self.assertNotIn("67", rules(V.validate(plotted(["E1.T1.r1"]))))

    def test_a_data_plot_with_nothing_shown_or_read(self):
        d = copy.deepcopy(EXAMPLE)
        d["artefacts"].append(copy.deepcopy(FIGURE))
        d["claims"][2]["support"][0]["artefacts"].append("A3")
        rep = V.validate(d)
        self.assertIn("W30", rules(rep, "warnings"))
        self.assertIn("figure_without_data", rep.computed["C2"]["verifiability_flags"])


class TestFigureShows(unittest.TestCase):
    def test_both_once(self):
        d = plotted(["E1.T1.r1"])
        self.assertEqual(V.figure_shows(d, d["artefacts"][-1]), ["E1.T1.r1", "E1.R2"])
        d = plotted(["E1.R2", "E1.T1.r1"])
        self.assertEqual(V.figure_shows(d, d["artefacts"][-1]), ["E1.R2", "E1.T1.r1"])

    def test_the_derived_view_lists_both_in_shows(self):
        d = plotted(["E1.T1.r1"])
        self.assertEqual(V.with_derived_values(d)["artefacts"][-1]["shows"], ["E1.T1.r1", "E1.R2"])
        self.assertEqual(V.with_derived_values(plotted())["artefacts"][-1]["shows"], ["E1.R2"])

    def test_warning_70_counts_a_claim_citing_what_is_read_off(self):
        d = plotted()
        self.assertNotIn("W70", rules(V.validate(d), "warnings"))   # C2 cites E1 as a whole
        d["claims"][2]["support"][0]["results"] = ["E1.T1.r1"]
        self.assertIn("W70", rules(V.validate(d), "warnings"))
        d["claims"][2]["support"][0]["results"] = ["E1.T1.r1", "E1.R2"]
        self.assertNotIn("W70", rules(V.validate(d), "warnings"))


class TestMigrate(unittest.TestCase):
    pass



class TestDiagramShows(unittest.TestCase):
    """Rule 67 (§3.6): a diagram's `shows` names the definitions, claims and evidence objects it explains. It is
    still never evidence."""

    def diagram(self, shows=None):
        d = copy.deepcopy(EXAMPLE)
        a = {"id": "A3", "availability": {"level": "public"}, "kind": "figure", "function": "diagram",
             "description": "How method M forms a forecast.", "licence": "CC-BY-4.0"}
        if shows is not None:
            a["shows"] = shows
        d["artefacts"].append(a)
        return d

    def test_a_diagram_names_what_it_explains(self):
        did = EXAMPLE["definitions"][0]["id"]
        cid = EXAMPLE["claims"][0]["id"]
        eid = EXAMPLE["evidence"][0]["id"]
        before = V.validate(self.diagram())
        for shows in ([did], [did, cid, eid]):
            rep = V.validate(self.diagram(shows))
            self.assertEqual(rep.errors, [], shows)
            self.assertEqual(rules(rep, "warnings"), rules(before, "warnings"))     # and no warning of a data plot
        self.assertIn("A3 [figure, diagram] How method M forms a forecast.", render(self.diagram([did])))
        self.assertIn(f"shows {did}", render(self.diagram([did])))                 # the reading view says it

    def test_what_it_names_is_in_the_claimset(self):
        for shows in (["D999"], [], "D1", ["E1.T1"], [EXAMPLE["definitions"][0]["id"], "B1"]):
            rep = V.validate(self.diagram(shows))
            self.assertEqual([e["where"] for e in rep.errors if e["rule"] == "67"], ["artefacts:A3.shows"], shows)

    def test_only_a_data_plot_and_a_diagram_say_what_they_show(self):
        d = self.diagram([EXAMPLE["definitions"][0]["id"]])
        d["artefacts"][-1]["function"] = "specimen"
        self.assertIn("67", rules(V.validate(d)))

    def test_it_is_still_never_evidence(self):
        d = self.diagram([EXAMPLE["claims"][-1]["id"]])
        c = next(c for c in d["claims"] if any(isinstance(s, dict) and s.get("evidence") for s in c["support"]))
        next(s for s in c["support"] if s.get("evidence"))["artefacts"] = ["A3"]
        self.assertIn("67", rules(V.validate(d)))

if __name__ == "__main__":
    unittest.main()
