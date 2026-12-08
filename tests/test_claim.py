"""Claim bundles (spec v0.39 §2.3): one claim with what it rests on, as JSON and as a reading view."""

import os
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset.claim import claim_bundle, render_claim  # noqa: E402

NATIVE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))


def ids(b, lst):
    return [x["id"] for x in b.get(lst, [])]


class TestBundle(unittest.TestCase):
    def test_what_a_claim_rests_on(self):
        b = claim_bundle(NATIVE, "C2")
        self.assertEqual(b["bundle_of"], "C2")
        self.assertEqual(ids(b, "claims"), ["C2", "C1", "C3"])          # the claim first, then its assumptions
        self.assertEqual(ids(b, "definitions"), ["D1", "D2", "D3", "D4", "D5"])
        self.assertEqual(ids(b, "evidence"), ["E1"])
        self.assertEqual(ids(b, "limitations"), ["L1"])
        self.assertEqual(b["study"]["title"], NATIVE["study"]["title"])
        self.assertNotIn("contributors", b)

    def test_bundle_of_an_older_file(self):
        """A bundle is written in the v0.47 layout but keeps the file's schema_version; study_of and entry_of read it
        by its layout, so a bundle of a v0.44 or v0.46 file still gives the entry's identifier and version."""
        from claimset import entry_of, study_of
        for v in ("0.44", "0.46"):
            for f in sorted((ROOT / "tests" / "compat" / v).glob("*.json")):
                old = json.loads(f.read_text(encoding="utf-8"))
                claim = next((c["id"] for c in old.get("claims") or [] if isinstance(c, dict)), None)
                if not isinstance(old.get("paper"), dict) or claim is None:
                    continue
                old["paper"].update(id="2026.000001", version=2)
                with self.subTest(file=f"{v}/{f.name}"):
                    b = claim_bundle(old, claim)
                    self.assertEqual(b["schema_version"], old["schema_version"])
                    self.assertNotIn("paper", b)
                    self.assertEqual((entry_of(b)["id"], entry_of(b)["version"]), ("2026.000001", 2))
                    self.assertEqual(study_of(b)["title"], old["paper"]["title"])
                    self.assertEqual(entry_of(old)["id"], "2026.000001")     # the file itself, in the old layout

    def test_only_what_is_cited(self):
        d = copy.deepcopy(NATIVE)
        d["definitions"].append({"id": "D99", "term": "unused", "kind": "concept", "definition": "Not cited."})
        c2 = next(c for c in d["claims"] if c["id"] == "C2")
        d["claims"].append({**copy.deepcopy(c2), "id": "C9", "assumptions": []})     # C2 does not rest on it
        d["limitations"].append({"id": "L99", "category": "other", "statement": "On another claim.",
                                 "affects": ["C9"], "impact": "limits_scope", "mitigation": "none"})
        b = claim_bundle(d, "C2")
        self.assertNotIn("D99", ids(b, "definitions"))
        self.assertNotIn("L99", ids(b, "limitations"))

    def test_a_relation_does_not_pull_in_its_target(self):
        d = copy.deepcopy(NATIVE)
        c2 = next(c for c in d["claims"] if c["id"] == "C2")
        d["claims"].append({**copy.deepcopy(c2), "id": "C9", "assumptions": []})
        c2["relations"] = [{"type": "supports", "target": "C9"}]
        b = claim_bundle(d, "C2")
        self.assertNotIn("C9", ids(b, "claims"))
        self.assertEqual(b["claims"][0]["relations"], [{"type": "supports", "target": "C9"}])

    def test_unknown_claim(self):
        with self.assertRaises(KeyError):
            claim_bundle(NATIVE, "C99")
        with self.assertRaises(KeyError):
            claim_bundle(NATIVE, "D1")


class TestReadingView(unittest.TestCase):
    def test_render_claim(self):
        text = render_claim(NATIVE, "C2")
        self.assertTrue(text.startswith("CLAIM C2 of " + NATIVE["study"]["title"]))
        self.assertIn("\n\nC2 [", text)                        # the claim's file among the split views (§2.3)
        self.assertIn("\nE1 [", text)
        self.assertNotIn("CLAIMSET ", text)

    def test_cli(self):
        f = str(ROOT / "examples" / "submission-native.json")
        run = lambda *a: subprocess.run([sys.executable, "-m", "claimset", "render", f, *a], capture_output=True,  # noqa: E731
                                        text=True, env={"PYTHONPATH": str(ROOT / "src")})
        self.assertTrue(run("--claim", "C2").stdout.startswith("CLAIM C2 of"))
        self.assertEqual(json.loads(run("--claim", "C2", "--bundle").stdout)["bundle_of"], "C2")
        out = run("--claim", "C99")
        self.assertEqual(out.returncode, 1)
        self.assertIn("no claim C99", out.stderr)


if __name__ == "__main__":
    unittest.main()
