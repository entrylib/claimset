"""Design choices and opposing passages (claimset v0.51 §3.3.1, rules 134 and 135; lab record v0.27 §5.11 as amended
on 2026-12-19, rule L47; review extension 0.3): a decision that states a choice, exported as a prescriptive claim with
the options not chosen, and an extract against a claim, exported as a work contesting it."""

import copy
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import render  # noqa: E402
from claimset.lab import sources  # noqa: E402
from claimset.lab.core import verify  # noqa: E402
from claimset.lab.export import export  # noqa: E402
from claimset.lab.review import parse_work  # noqa: E402
from claimset.validate import review_contested_by, validate  # noqa: E402

import test_lab  # noqa: E402
from test_lab import LabCase  # noqa: E402

BASE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))
TEXT = ("Making and evaluating point forecasts. As regards the most commonly used scoring functions, "
        "the squared error scoring function is consistent for the mean, and the absolute error scoring "
        "function for the median.")
OTHER = "Relative measures. The mean absolute scaled error is preferable to percentage errors on intermittent series."


def rules(report):
    return sorted({e["rule"] for e in report.errors})


def with_choice(**fields):
    """The native example with a prescriptive claim citing one of its references."""
    d = copy.deepcopy(BASE)
    d.setdefault("references", []).append({"id": "B90", "target": "10.1198/jasa.2011.r10138", "id_type": "doi"})
    claim = {"id": "C90", "statement": "Point forecasts of the median are evaluated with absolute error.",
             "type": "prescriptive", "support": [{"kind": "cited", "reference": "B90", "locator": "Section 5"}],
             "provenance": "author_stated", "novelty": "synthesis",
             "alternatives": [{"option": "squared error", "reason": "it is consistent for the mean, not the median"}]}
    claim.update(fields)
    d["claims"].append({k: v for k, v in claim.items() if v is not None})
    return d


class TestClaimsetRules(unittest.TestCase):
    def test_a_prescriptive_claim_is_valid(self):
        self.assertEqual(rules(validate(with_choice())), [])
        self.assertEqual(rules(validate(with_choice(alternatives=None))), [])

    def test_rule_134_alternatives(self):
        for bad in ([], [{"option": "squared error"}], [{"option": " ", "reason": "r"}],
                    [{"option": "a", "reason": "r", "note": "n"}], "squared error",
                    [{"option": "a", "reason": "r"}, {"option": "a", "reason": "s"}], [{"option": 3, "reason": "r"}]):
            self.assertIn("134", rules(validate(with_choice(alternatives=bad))), bad)

    def test_rule_134_any_type(self):
        d = copy.deepcopy(BASE)
        c = next(c for c in d["claims"] if all(s.get("kind") != "assumption" for s in c["support"]))
        c["alternatives"] = [{"option": "b", "reason": "r"}]
        self.assertNotIn("134", rules(validate(d)))

    def test_rule_135_no_test(self):
        self.assertIn("135", rules(validate(with_choice(estimate={"quantity": "x"}))))
        self.assertIn("135", rules(validate(with_choice(rules=[]))))
        self.assertNotIn("135", rules(validate(with_choice())))

    def test_type_new_in_0_51(self):
        d = with_choice(alternatives=None)
        d["schema_version"] = "0.50"
        self.assertTrue(rules(validate(d)))             # not a type of v0.50

    def test_reading_view(self):
        text = render.render(with_choice())
        self.assertIn("chosen over: squared error (it is consistent for the mean, not the median)", text)


class TestReview03(unittest.TestCase):
    def contested(self, entry, version="0.3"):
        d = with_choice()
        d["extensions"] = dict(d.get("extensions") or {}, review=version)
        d["claims"][-1]["ext"] = {"review": {"kind": "recommendation", "contested_by": [entry]}}
        return d

    def test_contested_by_with_extracts(self):
        entry = {"reference": "B90", "locator": "Section 4",
                 "extracts": [{"text": "absolute error is not consistent for the mean"}]}
        d = self.contested(entry)
        self.assertEqual([r for r in rules(validate(d)) if r.startswith("review")], [])
        self.assertEqual(review_contested_by(d, d["claims"][-1])[0]["locator"], "Section 4")
        self.assertIn("review.4", rules(validate(self.contested(entry, "0.2"))))    # 0.2 gave a note only
        self.assertIn("review.4", rules(validate(self.contested({"reference": "B90", "locator": "Section 4"}))))
        self.assertIn("review.3", rules(validate(self.contested(dict(entry, extracts=[{"text": " "}])))))
        self.assertEqual([r for r in rules(validate(self.contested({"reference": "B90", "note": "Qualifies it."})))
                          if r.startswith("review")], [])


class TestLab(LabCase):
    def setUp(self):
        super().setUp()
        self.paper = Path(self.tmp.name) / "gneiting.txt"
        self.paper.write_text(TEXT, encoding="utf-8")
        self.other = Path(self.tmp.name) / "hyndman.txt"
        self.other.write_text(OTHER, encoding="utf-8")

    def choice(self, **fields):
        body = {"text": "The median is the target, and absolute error is consistent for it.",
                "statement": "Point forecasts of the median are evaluated with absolute error.",
                "basis": {"kind": "literature", "ref": "doi:10.1198/jasa.2011.r10138"}}
        body.update(fields)
        return {k: v for k, v in body.items() if v is not None}

    def test_L47(self):
        self.assertRefused("L47", "decision", {"text": "why", "alternatives": [{"option": "a", "reason": "r"}]})
        self.assertRefused("L47", "decision", self.choice(basis=None))
        self.assertRefused("L47", "decision", self.choice(basis={"kind": "exploration"}))
        self.assertRefused("L47", "decision", self.choice(basis={"kind": "literature", "ref": "SR9"}))
        self.assertRefused("L47", "decision", self.choice(basis={"kind": "literature", "obtained": True,
                                                                 "ref": "doi:10.1/x"}))
        self.assertRefused("L47", "decision", self.choice(alternatives=[{"option": "a"}]))
        self.assertRefused("L47", "decision", self.choice(alternatives=[{"option": "a", "reason": "r"},
                                                                         {"option": "A", "reason": "s"}]))
        self.assertRefused("schema", "decision", self.choice(premises=[self.q]))
        h = self.hyp("Absolute error is consistent for the median.")
        dc = self.add("decision", self.choice(alternatives=[{"option": "squared error", "reason": "mean"}],
                                              premises=[h]))
        self.assertTrue(dc.startswith("DC"))
        self.add("decision", {"text": "An ordinary decision.", "affects": [h]})
        self.assertEqual(verify(self.lab)["errors"], [])

    def screen(self, work, source):
        if "review" not in self.lab.state().extensions:
            self.add("extension", {"name": "review", "version": "0.3"})
        self.add("screening", {"work": parse_work(work), "stage": "full_text", "decision": "include",
                               "read": "full_text", "source": source})

    def extract(self, sr, work, words, **bears):
        quote = sources.quote(self.lab, self.lab.state().latest(sr), words)
        return self.add("extract", dict({"work": parse_work(work), "source": sr, "locator": "Section 5",
                                         "quote": {k: quote[k] for k in ("exact", "prefix", "suffix", "start",
                                                                         "end")}}, **bears))

    def test_L4_against(self):
        sr = sources.capture(self.lab, self.agent, file=str(self.paper), url="https://arxiv.org/abs/0912.0902")["id"]
        self.screen("doi:10.1198/jasa.2011.r10138", sr)
        h = self.hyp("Squared error is consistent for the median.")
        plain = self.add("decision", {"text": "An ordinary decision.", "affects": [h]})
        dc = self.add("decision", self.choice())
        work, words = "doi:10.1198/jasa.2011.r10138", "absolute error scoring"
        quote = sources.quote(self.lab, self.lab.state().latest(sr), words)
        body = {"work": parse_work(work), "source": sr, "quote": {k: quote[k] for k in ("exact", "prefix", "suffix",
                                                                                        "start", "end")}}
        self.assertRefused("review.L4", "extract", body)                             # bears on nothing
        self.assertRefused("review.L4", "extract", dict(body, against=[h], **{"for": [h]}))
        self.assertRefused("review.L4", "extract", dict(body, against=[plain]))      # states no choice
        self.assertRefused("schema", "extract", dict(body, against=[self.q]))
        self.assertTrue(self.extract(sr, work, words, against=[h], **{"for": [dc]}).startswith("XT"))
        self.assertEqual(verify(self.lab)["errors"], [])

    def test_export(self):
        sr = sources.capture(self.lab, self.agent, file=str(self.paper), url="https://arxiv.org/abs/0912.0902")["id"]
        sr2 = sources.capture(self.lab, self.agent, file=str(self.other), url="https://example.org/hyndman")["id"]
        self.screen("doi:10.1198/jasa.2011.r10138", sr)
        self.screen("doi:10.1016/j.ijforecast.2006.03.001", sr2)
        dc = self.add("decision", self.choice(
            basis={"kind": "literature", "ref": sr},
            alternatives=[{"option": "squared error", "reason": "it is consistent for the mean, not the median"}]))
        xt = self.extract(sr, "doi:10.1198/jasa.2011.r10138", "absolute error scoring", **{"for": [dc]})
        xt2 = self.extract(sr2, "doi:10.1016/j.ijforecast.2006.03.001", "mean absolute scaled error",
                           against=[dc])
        out = export(self.lab)
        d = out["draft"]
        claim = next(c for c in d["claims"] if out["mapping"][c["id"]] == dc)
        self.assertEqual(claim["type"], "prescriptive")
        self.assertEqual(claim["statement"], "Point forecasts of the median are evaluated with absolute error.")
        self.assertEqual(claim["alternatives"][0]["option"], "squared error")
        self.assertEqual(d["extensions"]["review"], "0.3")
        gneiting = next(r["id"] for r in d["references"] if r["target"] == "10.1198/jasa.2011.r10138")
        hyndman = next(r["id"] for r in d["references"] if r["target"] == "10.1016/j.ijforecast.2006.03.001")
        cited = [s for s in claim["support"] if s["kind"] == "cited"]
        self.assertEqual([s["reference"] for s in cited], [gneiting])          # once: the basis and the extract
        self.assertEqual(cited[0]["ext"]["review"]["extracts"][0]["lab_event"], xt)
        contested = review_contested_by(d, claim)
        self.assertEqual((contested[0]["reference"], contested[0]["locator"]), (hyndman, "Section 5"))
        self.assertEqual(contested[0]["extracts"][0]["exact"], "mean absolute scaled error")
        self.assertEqual(contested[0]["extracts"][0]["lab_event"], xt2)
        self.assertNotIn("reference", contested[0]["extracts"][0])
        self.assertFalse(any(c["where"] == f"claims.{claim['id']}.support" for c in out["completion"]))
        self.assertTrue(any("prescriptive" in c["what"] for c in out["completion"]
                            if c["where"] == f"claims.{claim['id']}"))
        report = validate(d)
        self.assertFalse([e for e in report.errors if e["rule"] in ("134", "135") or e["rule"].startswith("review")],
                         report.errors)

    def test_export_premises(self):
        """A choice resting on a hypothesis (a proof) and on a claim of an entry: an argument from them, the
        decision's reason its warrant."""
        h = self.hyp("Absolute error is consistent for the median.")
        proof = self.add("note", {"text": "Proof: the median minimises expected absolute error."})
        self.add("status", {"target": h, "to": "supported", "evidence": [proof], "rationale": "Proved."})
        dc = self.add("decision", self.choice(basis={"kind": "theory", "ref": h},
                                              premises=None))
        self.add("decision", self.choice(statement="Forecasts are reported with their median.",
                                         basis={"kind": "literature", "ref": "entrylib:2026.000001@v2#C4"}))
        self.add("decision", self.choice(statement="Use the brief's horizon.", basis={"kind": "brief"}))
        out = export(self.lab)
        d = out["draft"]
        by_event = {out["mapping"][c["id"]]: c for c in d["claims"]}
        hc = next(c["id"] for c in d["claims"] if (c.get("hypothesis") or {}).get("lab_event") == h)
        claim = by_event[dc]
        self.assertEqual(claim["depends_on"], [hc])
        w = next(w for w in d["warrants"] if w["id"] == claim["support"][0]["warrant"])
        self.assertEqual((w["premises"], w["text"]), ([hc], "The median is the target, and absolute error is "
                                                            "consistent for it."))
        entry = next(c for c in d["claims"] if c.get("statement") == "Forecasts are reported with their median.")
        self.assertEqual(entry["depends_on"], ["entrylib:2026.000001@v2#C4"])
        self.assertIn("entrylib:2026.000001@v2#C4", [c["target"] for c in d["cited_claims"]])
        brief = next(c for c in d["claims"] if c.get("statement") == "Use the brief's horizon.")
        self.assertEqual(brief["support"], [])
        self.assertTrue(any(c["where"] == f"claims.{brief['id']}.support" for c in out["completion"]))


class TestCommands(unittest.TestCase):
    """The commands, at a person's own terminal (as test_lab.TestCli)."""
    setUp, tearDown, run_cli = test_lab.TestCli.setUp, test_lab.TestCli.tearDown, test_lab.TestCli.run_cli

    def test_decide_and_extract(self):
        self.run_cli("lab", "init", "--title", "Study")
        self.run_cli("lab", "actor", "--kind", "human", "--name", "R")
        os.environ["CLAIMSET_ACTOR"] = "AC1"
        self.run_cli("lab", "question", "How should M be designed?", "--stage", "confirmation")
        code, out, err = self.run_cli("lab", "decide", "The median is the target.",
                                      "--statement", "M is fitted by minimising absolute error.",
                                      "--basis", "literature", "--basis-ref", "doi:10.1198/jasa.2011.r10138",
                                      "--alternative", "squared error|its minimiser is the mean, not the median",
                                      "--alternative", "pinball loss | the same at the median, less familiar")
        self.assertEqual((code, out), (0, "DC1"), err)
        from claimset.lab.core import Lab
        body = Lab(Path(self.env["CLAIMSET_LAB"])).state().latest("DC1")["body"]
        self.assertEqual(body["alternatives"][1], {"option": "pinball loss",
                                                   "reason": "the same at the median, less familiar"})
        self.assertEqual(body["basis"], {"kind": "literature", "ref": "doi:10.1198/jasa.2011.r10138"})
        with self.assertRaises(SystemExit):                 # OPTION|REASON
            self.run_cli("lab", "decide", "why", "--statement", "S.", "--alternative", "no reason")
        code, _, err = self.run_cli("lab", "decide", "why", "--statement", "S.")
        self.assertIn("L47", err)
        self.run_cli("lab", "screen", "doi:10.1016/j.ijforecast.2006.03.001", "--stage", "full_text",
                     "--decision", "include", "--read", "abstract")
        code, out, err = self.run_cli("lab", "extract", "doi:10.1016/j.ijforecast.2006.03.001", "--against", "DC1",
                                      "--text", "Squared error is the usual choice.")
        self.assertEqual(code, 0, err)
        body = Lab(Path(self.env["CLAIMSET_LAB"])).state().latest(out)["body"]
        self.assertEqual(body["against"], ["DC1"])
        self.assertNotIn("for", body)


if __name__ == "__main__":
    unittest.main()
