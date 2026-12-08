"""Readers of a claimset of v0.48 (`with_derived_values`, `with_platform_values`): a published file keeps the values
the platform wrote at publication, its record, and gets only those it lacks; a submission gets the derived values; a
claim bundle (§2.3) is copied as it is."""

import os
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests

from claimset import validate as V  # noqa: E402
from claimset.claim import claim_bundle  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples" / "submission-native.json").read_text(encoding="utf-8"))


def claim(d, cid):
    return next(c for c in d["claims"] if c["id"] == cid)


class TestPublishedValuesKept(unittest.TestCase):
    """A published file's platform-assigned values are the record: readers add what is absent, never overwrite."""

    def published(self):
        return json.loads((ROOT / "examples" / "published-native.json").read_text(encoding="utf-8"))

    def test_with_derived_values_keeps_a_published_files_values(self):
        d = self.published()
        c = next(c for c in d["claims"] if c.get("role") == "principal")
        c["role"], c["planning"] = "secondary", "confirmatory"       # as a later derivation would no longer give
        d["study"]["origin"] = "native"
        out = V.with_derived_values(d)
        c2 = claim(out, c["id"])
        self.assertEqual((c2["role"], c2["planning"]), ("secondary", "confirmatory"))
        del c["role"]
        self.assertEqual(claim(V.with_derived_values(d), c["id"])["role"], "principal")   # absent: filled
        self.assertEqual(claim(V.with_derived_values(d, validating=True), c["id"])["planning"],
                         V.platform_values(d)["claims"][c["id"]]["planning"])            # the validator derives

    def test_with_platform_values_keeps_a_published_files_values(self):
        d = self.published()
        c = next(c for c in d["claims"] if c.get("verifiability"))
        c["verifiability"], c["role"] = "audit_only", "secondary"
        out = claim(V.with_platform_values(d), c["id"])
        self.assertEqual((out["verifiability"], out["role"]), ("audit_only", "secondary"))

    def test_a_submission_gets_the_derived_values(self):
        d = copy.deepcopy(EXAMPLE)
        claim(d, "C2")["role"] = "secondary"                          # refused in a submission (rule 24)
        self.assertEqual(claim(V.with_derived_values(d), "C2")["role"], "principal")
        self.assertEqual(claim(V.with_platform_values(d), "C2")["role"], "principal")

    def test_a_bundle_is_copied_as_it_is(self):
        d = copy.deepcopy(EXAMPLE)
        d["study"]["corrections"] = [{"kind": "correction", "field": "C2.statement", "where": "abstract",
                                      "printed": "x", "recorded": "y", "reason": "z"}]
        d["study"]["published_as"] = {"id_type": "doi", "id": "10.1/abc"}
        b = claim_bundle(d, "C3")
        self.assertEqual(V.with_derived_values(b), b)
        self.assertEqual(V.with_platform_values(b, {}), b)
        b2 = claim_bundle(d, "C2")
        self.assertEqual(claim(V.with_derived_values(b2), "C2")["role"], "principal")


if __name__ == "__main__":
    unittest.main()
