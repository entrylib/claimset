"""The reader of claimsets written before v0.60 (claimset spec §2.6; `claimset.legacy`): a file of every version
from v0.39 to v0.51 is read as release 0.51.4 read it."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from claimset import legacy  # noqa: E402
from claimset.claim import render_claim  # noqa: E402
from claimset.render import render  # noqa: E402
from claimset.validate import validate  # noqa: E402
from claimset.views import files  # noqa: E402

LEGACY = ROOT / "tests" / "legacy"
FILES = sorted(LEGACY.glob("0.*/*.json"))


def load(f):
    return json.loads(f.read_text(encoding="utf-8"))


class TestLegacyReader(unittest.TestCase):
    def test_there_is_a_file_of_every_version(self):
        self.assertEqual(sorted({f.parent.name for f in FILES}), [f"0.{n}" for n in range(39, 52)])

    def test_the_reading_view_is_the_one_release_0_51_4_wrote(self):
        for f in FILES:
            self.assertEqual(render(load(f)), f.with_suffix(".txt").read_text(encoding="utf-8"), f.name)

    def test_split_views_and_claim_bundles_are_read(self):
        for f in FILES:
            doc = load(f)
            self.assertTrue(legacy.is_legacy(doc))
            self.assertIn("overview.txt", files(doc))
            cid = doc["claims"][0]["id"]
            self.assertIn(cid, render_claim(doc, cid))

    def test_an_earlier_version_is_not_accepted_as_a_submission(self):
        for f in FILES:
            report = validate(load(f), published=f.name.startswith("published-"))
            self.assertEqual({e["rule"] for e in report.errors}, {"79"}, f.name)
            self.assertIn("claimset migrate", str(report.errors))


if __name__ == "__main__":
    unittest.main()
