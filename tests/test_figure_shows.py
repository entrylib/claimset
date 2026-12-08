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
    d["evidence"][0]["results"].append(copy.deepcopy(READ))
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
        rep = V.validate(plotted(["E1.R1", "E1.R2"]))
        self.assertEqual([e["where"] for e in rep.errors if e["rule"] == "67"], ["artefacts:A3.shows"])
        self.assertNotIn("67", rules(V.validate(plotted(["E1.R1"]))))

    def test_a_file_of_v047_is_checked_by_its_own_rules(self):
        d = plotted(["E1.R1", "E1.R2"])
        d["schema_version"] = "0.47"
        self.assertNotIn("artefacts:A3.shows", [e["where"] for e in V.validate(d).errors if e["rule"] == "67"])

    def test_a_data_plot_with_nothing_shown_or_read(self):
        d = copy.deepcopy(EXAMPLE)
        d["artefacts"].append(copy.deepcopy(FIGURE))
        d["claims"][2]["support"][0]["artefacts"].append("A3")
        rep = V.validate(d)
        self.assertIn("W30", rules(rep, "warnings"))
        self.assertIn("figure_without_data", rep.computed["C2"]["verifiability_flags"])


class TestFigureShows(unittest.TestCase):
    def test_both_once(self):
        d = plotted(["E1.R1"])
        self.assertEqual(V.figure_shows(d, d["artefacts"][-1]), ["E1.R1", "E1.R2"])
        d = plotted(["E1.R2", "E1.R1"])
        self.assertEqual(V.figure_shows(d, d["artefacts"][-1]), ["E1.R2", "E1.R1"])

    def test_the_derived_view_lists_both_in_shows(self):
        d = plotted(["E1.R1"])
        self.assertEqual(V.with_derived_values(d)["artefacts"][-1]["shows"], ["E1.R1", "E1.R2"])
        self.assertEqual(V.with_derived_values(plotted())["artefacts"][-1]["shows"], ["E1.R2"])

    def test_warning_70_counts_a_claim_citing_what_is_read_off(self):
        d = plotted()
        self.assertNotIn("W70", rules(V.validate(d), "warnings"))   # C2 cites E1 as a whole
        d["claims"][2]["support"][0]["results"] = ["E1.R1"]
        self.assertIn("W70", rules(V.validate(d), "warnings"))
        d["claims"][2]["support"][0]["results"] = ["E1.R1", "E1.R2"]
        self.assertNotIn("W70", rules(V.validate(d), "warnings"))


class TestMigrate(unittest.TestCase):
    def test_migrate_drops_the_repeats(self):
        d = plotted(["E1.R1", "E1.R2"])
        d["schema_version"] = "0.47"
        out, done, todo = migrate(d)
        self.assertEqual(out["artefacts"][-1]["shows"], ["E1.R1"])
        self.assertTrue(any("E1.R2 removed" in x for x in done), done)
        d = plotted(["E1.R2"])
        d["schema_version"] = "0.47"
        out, _, _ = migrate(d)
        self.assertNotIn("shows", out["artefacts"][-1])


if __name__ == "__main__":
    unittest.main()
