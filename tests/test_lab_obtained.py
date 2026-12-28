"""Results obtained before the record (lab record v0.26 §5.4, `basis.obtained`; claimset v0.50 §3.7): the form of the
basis (L40), a test of such a result on the data that obtained it refused (L44) or, in a record begun under v0.25,
flagged (`obtained_data_reused`), the relation export writes, and what `claimset lab next` asks."""

import os
import sys
import unittest
from pathlib import Path

os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests
from claimset.lab import nextstep
from claimset.lab.core import Lab, LabError, plan_flags
from claimset.lab.export import export

from test_lab_decision import FREQ
import test_lab
from test_lab_stages import FORMAL, StageCase

DOI = "10.1016/j.ijforecast.2006.03.001"
PRIOR = {"kind": "literature", "ref": DOI, "obtained": True}

def setUpModule():
    """These tests record proofs as plans whose rule is formal, as a record begun under v0.60 does (L50)."""
    from claimset.lab import core as _core
    global _TOOL_VERSION
    _TOOL_VERSION = _core.LAB_SPEC_VERSION
    _core.LAB_SPEC_VERSION = "0.60"


def tearDownModule():
    from claimset.lab import core as _core
    _core.LAB_SPEC_VERSION = _TOOL_VERSION



class TestBasisObtained(StageCase):
    def test_a_result_obtained_before_says_where(self):
        base = {"statement": "X helps.", "question": self.q, "origin": "a_priori"}
        self.add("hypothesis", dict(base, basis=PRIOR))
        self.add("hypothesis", dict(base, basis={"kind": "literature", "obtained": True,
                                                 "ref": "entrylib:2026.000001@v2#C4"}))
        self.add("hypothesis", dict(base, basis=dict(PRIOR, obtained="special_case")))
        for bad in (dict(PRIOR, obtained=False), dict(PRIOR, obtained="yes"), dict(PRIOR, obtained="partly"),
                    {"kind": "literature", "obtained": True}):                      # no ref
            self.assertRefused("L40", "hypothesis", dict(base, basis=bad))
        rn, _ = self.run_()
        self.assertRefused("L40", "hypothesis", dict(base, origin="from_exploration", prompted_by=[rn],
                                                     basis={"kind": "exploration", "obtained": True, "ref": DOI}))
        nt = self.add("note", {"text": "A derivation."})
        self.assertRefused("L40", "hypothesis", dict(base, basis={"kind": "theory", "obtained": True, "ref": nt}))


class TestL44(StageCase):
    def test_a_test_on_the_data_that_obtained_it_is_refused(self):
        h = self.hyp("X helps.", basis=PRIOR)
        with self.assertRaises(LabError) as cm:
            self.plan([h])
        self.assertEqual(cm.exception.rule, "L44")
        self.assertIn("--new-data", str(cm.exception))

    def test_new_data_or_a_proof_is_allowed(self):
        h = self.hyp("X helps.", basis=PRIOR)
        self.plan([h], new_data="A second sample, collected for this study.")
        self.plan([h], rule=FORMAL)

    def test_a_hypothesis_from_elsewhere_is_not_refused(self):
        self.plan([self.hyp("X helps.", basis={"kind": "literature", "ref": DOI})])


class TestFlagInEarlierRecords(StageCase):
    def test_a_record_begun_under_v025_is_flagged_not_refused(self):
        lab = Lab.create(Path(self.tmp.name) / "old", "Old", lab_spec_version="0.25")
        h = lab.append("actor", {"kind": "human", "name": "R"}, by="AC1")["id"]
        q = lab.append("question", {"text": "Q?", "stage": "confirmation"}, by=h)["id"]
        hy = lab.append("hypothesis", {"statement": "X helps.", "question": q, "origin": "a_priori", "basis": PRIOR},
                        by=h)["id"]
        pl = lab.append("plan", {"kind": "confirmatory", "hypotheses": [hy], "design": "d", "analysis": "a",
                                 "decision": FREQ}, by=h)["id"]
        st = lab.state()
        self.assertIn("obtained_data_reused", plan_flags(st, st.get(pl), []))


class TestExport(StageCase):
    def decided(self, basis, to="supported"):
        h = self.hyp("X helps.", basis=basis)
        pl = self.plan([h], new_data="A second sample, collected for this study.")
        _, rs = self.run_(plan=pl) if to == "supported" else self.refuting_run(pl)
        self.add("status", {"target": h, "to": to, "rationale": "r", "evidence": rs, "plan": pl, "rule": to})
        res = export(self.lab)
        return res, next(c for c in res["draft"]["claims"] if c.get("hypothesis", {}).get("lab_event") == h)

    def refuting_run(self, pl):
        from claimset.lab.run import run_command
        out = run_command(self.lab, self.agent, [sys.executable, str(self.script), "-0.1", "-0.2", "0.0", "0.9", "0"],
                          plan=pl, echo=False, cwd=self.tmp.name)
        return out["run"]["id"], [r["id"] for r in out["results"]]

    def test_a_replication_is_related_to_the_result(self):
        res, c = self.decided(PRIOR)
        self.assertNotIn("obtained", c["hypothesis"]["basis"])
        rel = [r for r in c.get("relations", []) if r["type"] == "replicates"]
        self.assertEqual([(r["target"], r["id_type"]) for r in rel], [(DOI, "doi")])
        self.assertNotEqual(c.get("novelty"), "no_prior_found")
        self.assertFalse([t for t in res["completion"] if t["where"] == f"claims.{c['id']}.novelty"])

    def test_a_refuted_replication_fails_to_replicate(self):
        _, c = self.decided(dict(PRIOR, ref="entrylib:2026.000001@v2#C4"), to="not_supported")
        self.assertEqual([(r["type"], r["target"], r["id_type"]) for r in c["relations"]],
                         [("fails_to_replicate", "entrylib:2026.000001@v2#C4", "claimset")])

    def test_the_note_says_what_the_claim_does_with_the_result(self):
        _, c = self.decided(PRIOR)
        self.assertEqual(c["relations"][0]["note"],
                         "The result this claim tests again on new data, obtained before the study.")

    def test_a_re_derivation_says_so(self):
        """A hypothesis decided by a proof (its plan's rule is formal) re-derives the result; a special case of it is
        extended and re-derived."""
        for obtained, kind, note in ((True, "replicates", "The result this claim re-derives, obtained before the "
                                                          "study."),
                                     ("special_case", "extends", "An earlier result that this claim contains as a "
                                                                 "special case and re-derives.")):
            h = self.hyp(f"X helps ({obtained}).", basis=dict(PRIOR, obtained=obtained))
            pl = self.plan([h], rule=FORMAL)
            _, rs = self.run_(plan=pl)
            self.add("status", {"target": h, "to": "supported", "rationale": "r", "evidence": rs, "plan": pl,
                                "rule": "supported"})
            c = next(c for c in export(self.lab)["draft"]["claims"] if c.get("hypothesis", {}).get("lab_event") == h)
            self.assertEqual([(r["type"], r["note"]) for r in c["relations"]], [(kind, note)])

    def test_a_correction_of_the_basis_reaches_the_claim(self):
        """A record already written corrects a hypothesis's basis by a new version (§4.3): export reads the basis
        as corrected, and the statement the plan tested."""
        h = self.hyp("X helps.", basis={"kind": "literature", "ref": DOI})
        pl = self.plan([h], new_data="A second sample, collected for this study.")
        _, rs = self.run_(plan=pl)
        self.add("status", {"target": h, "to": "supported", "rationale": "r", "evidence": rs, "plan": pl,
                            "rule": "supported"})
        h2 = self.add("hypothesis", {"statement": "X helps.", "question": self.q, "origin": "a_priori",
                                     "basis": PRIOR}, supersedes=h)
        c = next(c for c in export(self.lab)["draft"]["claims"] if c.get("hypothesis"))
        self.assertIn(c["hypothesis"]["lab_event"], (h, h2))
        self.assertEqual([(r["type"], r["target"]) for r in c["relations"]], [("replicates", DOI)])
        self.assertNotIn("obtained", c["hypothesis"]["basis"])

    def test_a_special_case_is_extended(self):
        """A hypothesis that states an earlier result under wider conditions (`obtained: "special_case"`) extends
        it; refuted, it leaves the relation to the author."""
        res, c = self.decided(dict(PRIOR, obtained="special_case"))
        self.assertEqual([(r["type"], r["target"], r["note"]) for r in c["relations"]],
                         [("extends", DOI, "An earlier result that this claim contains as a special case and "
                                           "states under wider conditions.")])
        self.assertNotIn("obtained", c["hypothesis"]["basis"])
        res, c = self.decided(dict(PRIOR, obtained="special_case"), to="not_supported")
        self.assertFalse([r for r in c.get("relations", []) if r["type"] in ("extends", "fails_to_replicate")])
        self.assertTrue([t for t in res["completion"] if t["where"] == f"claims.{c['id']}.relations"
                         and "wider conditions" in t["what"]])

    def test_an_unpublished_work_of_the_authors_gets_a_reference(self):
        """A result first obtained in the authors' own unpublished work, captured privately: a reference as printed
        (claimset §3.13, unpublished), the relation names it and is `self`, and the artefact keeps the hash."""
        from claimset.lab.sources import capture
        proof = Path(self.tmp.name) / "proof.txt"
        proof.write_text("Theorem. The proof.")
        sr = capture(self.lab, self.agent, file=str(proof), title="The target of MAPE", author="Svetunkov, I.",
                     author_as_given=True, published_at="2026-03-01", holder="study", visibility="private")["id"]
        res, c = self.decided({"kind": "theory", "ref": sr, "obtained": True})
        rel = c["relations"][0]
        self.assertEqual((rel["type"], rel.get("self")), ("replicates", True))
        ref = next(b for b in res["draft"]["references"] if b["id"] == rel["reference"])
        self.assertEqual((ref["id_type"], ref["target"]),
                         ("reference", "Svetunkov, I. (2026). The target of MAPE. Unpublished."))
        art = next(a for a in res["draft"]["artefacts"] if a.get("reference") == ref["id"])
        self.assertTrue(art["availability"]["content_hash"])
        self.assertTrue([t for t in res["completion"] if t["where"] == f"references.{ref['id']}.target"])
        from claimset.validate import validate
        errors = [e for e in validate(res["draft"]).errors if "relations" in e["where"] or "references" in e["where"]]
        self.assertEqual(errors, [])

    def test_without_obtained_no_relation(self):
        _, c = self.decided({"kind": "literature", "ref": DOI})
        self.assertFalse([r for r in c.get("relations", []) if r["type"] in ("replicates", "fails_to_replicate")])


class TestNext(StageCase):
    def test_next_asks_whether_a_published_result_was_obtained_before(self):
        h = self.hyp("X helps.", basis={"kind": "literature", "ref": DOI})
        self.plan([h])
        todo = nextstep.steps(self.lab.read(), self.agent)
        hit = [(w, cmd) for w, cmd in todo if "obtained" in w]
        self.assertTrue(hit, todo)
        self.assertIn(f"--supersedes {h}", hit[0][1])
        self.assertIn("--obtained", hit[0][1])

    def test_not_for_a_hypothesis_that_says_so_or_rests_on_the_brief(self):
        self.plan([self.hyp("X helps.", basis=PRIOR)], new_data="New.")
        self.plan([self.hyp("Y helps.")])
        self.assertFalse([w for w, _ in nextstep.steps(self.lab.read(), self.agent) if "obtained before" in w])


class TestCommandLine(test_lab.TestCli):
    def test_obtained(self):
        self.run_cli("lab", "init", "--title", "Study")
        self.run_cli("lab", "actor", "--kind", "human", "--name", "R")
        self.run_cli("lab", "actor", "--kind", "agent", "--name", "A", "--model", "P|M|1", "--by", "AC1")
        self.run_cli("lab", "question", "Does X help?", "--stage", "confirmation", "--by", "AC2")
        code, _, err = self.run_cli("lab", "hypothesis", "X helps.", "--question", "Q1", "--obtained", "--by", "AC2")
        self.assertEqual(code, 1)
        self.assertIn("--basis", err)
        code, out, _ = self.run_cli("lab", "hypothesis", "X helps.", "--question", "Q1", "--basis", "literature",
                                    "--basis-ref", DOI, "--obtained", "--by", "AC2")
        self.assertEqual((code, out), (0, "H1"))
        self.assertEqual(Lab(Path(self.tmp.name) / "lab").state().get("H1")["body"]["basis"], PRIOR)
        code, out, _ = self.run_cli("lab", "hypothesis", "X helps either way.", "--question", "Q1", "--basis",
                                    "literature", "--basis-ref", DOI, "--obtained", "special_case", "--by", "AC2")
        self.assertEqual((code, out), (0, "H2"))
        self.assertEqual(Lab(Path(self.tmp.name) / "lab").state().get("H2")["body"]["basis"]["obtained"],
                         "special_case")
        with self.assertRaises(SystemExit):                     # argparse refuses another value
            self.run_cli("lab", "hypothesis", "X helps.", "--question", "Q1", "--basis", "literature",
                         "--basis-ref", DOI, "--obtained", "partly", "--by", "AC2")


if __name__ == "__main__":
    unittest.main()
