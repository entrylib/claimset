"""The copies the package carries (specifications, examples, the skills' texts) must match their sources."""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sync_skills", ROOT / "tools" / "sync_skills.py")
sync_skills = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sync_skills)


class TestSkillCopies(unittest.TestCase):
    def test_skill_copies_match_sources(self):
        diff = sync_skills.differences()
        self.assertEqual(
            diff, [],
            msg="Run `python3 tools/sync_skills.py`: " + ", ".join(str(d.relative_to(ROOT)) for _, d in diff),
        )

    def test_the_skills_bundle_no_copies(self):
        """A skill is its texts (v0.60): no copy of the validator, the package, a specification or an example lies
        beside it, and it names none."""
        import re
        for skill in sorted((ROOT / "skills").iterdir()):
            self.assertEqual([f.name for f in skill.iterdir() if f.is_dir()], [], skill.name)
            for text in skill.glob("*.md"):
                self.assertEqual(re.findall(r"(?:scripts|references)/[A-Za-z0-9_./-]+", text.read_text("utf-8")), [],
                                 text.name)


if __name__ == "__main__":
    unittest.main()


class TestPackageVersion(unittest.TestCase):
    def test_package_version_follows_the_spec(self):
        """pip upgrades only when the version changes: the package's version starts with the spec version."""
        import re
        from claimset import SPEC_VERSION, __version__
        pyproject = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^version = "([^"]+)"', pyproject, re.M).group(1), __version__)
        self.assertTrue(__version__.startswith(SPEC_VERSION + "."), __version__)


class TestSkillReferences(unittest.TestCase):
    """Every file a SKILL.md names under references/ exists in that skill (a skill that names an old
    specification sends its reader to a file that is not there)."""

    def test_referenced_files_exist(self):
        import re
        root = Path(__file__).resolve().parent.parent / "skills"
        missing = []
        for skill in sorted(root.glob("*/SKILL.md")):
            for ref in set(re.findall(r"references/[A-Za-z0-9_.-]+\.md", skill.read_text(encoding="utf-8"))):
                if not (skill.parent / ref).is_file():
                    missing.append(f"{skill.parent.name}: {ref}")
        self.assertEqual(missing, [])

