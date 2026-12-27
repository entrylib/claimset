"""The claimset-lab skill: it uses the installed tool, and its instructions match the tool."""

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["CLAIMSET_SEARCH"] = "off"         # no automatic search of EntryLib reaches the network in tests
from claimset.cli import build_parser
from claimset.lab import guard

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "claimset-lab"
LAUNCHER = ROOT / "tests" / "claimset-launcher"            # a tool run by its path: written by the test that needs it


def lab_subparsers():
    parser = build_parser()
    top = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    lab = top.choices["lab"]
    return next(a for a in lab._actions if isinstance(a, argparse._SubParsersAction)).choices


class TestBundledTool(unittest.TestCase):
    def test_runs_without_installation(self):
        with tempfile.TemporaryDirectory() as tmp:
            # the skill bundles no copy of the tool (v0.60): the package's command is the tool
            self.assertFalse((SKILL / "scripts").exists())
            env = {k: v for k, v in os.environ.items() if k not in ("CLAIMSET_LAB", "CLAIMSET_ACTOR")}
            env["PYTHONPATH"] = str(ROOT / "src")

            def run(*args):
                return subprocess.run([sys.executable, "-m", "claimset", "lab", *args], cwd=tmp, env=env,
                                      capture_output=True, text=True)

            self.assertEqual(run("init", "--study", "demo", "--title", "T").returncode, 0)
            self.assertTrue((Path(tmp) / "claimset" / "demo" / "lab" / "lab.jsonl").exists())
            self.assertEqual(run("actor", "--kind", "human", "--name", "R").stdout.strip(), "AC1")
            self.assertEqual(run("question", "Q?", "--by", "AC1").stdout.strip(), "Q1")
            out = run("verify")
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_guard_config_points_at_the_running_tool(self):
        LAUNCHER.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
        self.addCleanup(LAUNCHER.unlink)
        cmd = guard.guard_command(argv0=str(LAUNCHER), installed="")
        self.assertIn(str(LAUNCHER.resolve()), cmd)
        self.assertTrue(cmd.endswith(" lab guard"))
        self.assertEqual(guard.guard_command(installed="/usr/bin/claimset"), "claimset lab guard")

    def test_guard_allows_bundled_tool_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "lab").mkdir()
            for command in [f'python3 {LAUNCHER} lab note "rm lab/lab.jsonl would be bad" --by AC2',
                            'python3 -m claimset lab note "> lab/lab.jsonl" --by AC2']:
                self.assertIsNone(guard.decide({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": tmp}),
                                  command)
            blocked = f"python3 {LAUNCHER} lab run --by AC2 -- rm lab/lab.jsonl"
            self.assertIsNotNone(guard.decide({"tool_name": "Bash", "tool_input": {"command": blocked}, "cwd": tmp}))


class TestSkillMatchesTool(unittest.TestCase):
    def test_every_command_and_flag_in_skill_exists(self):
        subs = lab_subparsers()
        text = "\n".join(f.read_text(encoding="utf-8") for f in sorted(SKILL.glob("*.md")))   # every part
        text = text.replace("\\\n", " ")
        uses = re.findall(r"claimset lab ([a-z]+)((?:[^`\n|#]|\|(?=[^`\n]*\"))*)", text)
        self.assertGreater(len(uses), 20)
        for sub, rest in uses:
            self.assertIn(sub, subs, f"`claimset lab {sub}` in SKILL.md is not a command")
            options = {o for a in subs[sub]._actions for o in a.option_strings}
            for flag in re.findall(r"(?<![\w-])(--[a-z][a-z-]*)", rest.split(" -- ")[0]):
                self.assertIn(flag, options, f"`claimset lab {sub} {flag}` in SKILL.md is not an option")

    def test_the_first_page_names_its_parts_and_each_part_points_back(self):
        first = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        parts = sorted(f.stem for f in SKILL.glob("*.md") if f.name != "SKILL.md")
        self.assertEqual(parts, ["collaboration", "confirmation", "exploring", "sources"])
        for part in parts:
            self.assertIn(f"`{part}.md`", first)
            text = (SKILL / f"{part}.md").read_text(encoding="utf-8")
            self.assertFalse(text.startswith("---"), "a part has no front matter: it is not a skill of its own")
            self.assertIn("claimset guide claimset-lab", text.split("\n\n")[1])
        # the first page is the pipeline and the rules: `next` comes first, and a run needs no plan
        self.assertLess(first.index("## How to work: run `claimset lab next`"), first.index("## Rules you never break"))
        self.assertIn("claimset lab run --by AC1 -- python3 explore.py", first)
        self.assertNotIn("## The path, in order", first)         # the path is what `next` prints, not a list here

    def test_what_next_points_to_is_in_the_skill(self):
        """Each step of `claimset lab next` names the part of the skill that says more: that part, and the section
        of it the step names, exist."""
        source = (ROOT / "src" / "claimset" / "lab" / "nextstep.py").read_text(encoding="utf-8")
        source = re.sub(r'"\s*\n\s*f?"', "", source)                # a pointer split over two string literals
        pointers = set(re.findall(r"\(claimset-lab, ([^)]*)\)", source))
        self.assertGreater(len(pointers), 5)
        for pointer in pointers:
            page, _, sections = pointer.partition(", ")
            if not page.endswith(".md"):
                page, sections = "SKILL.md", pointer
            self.assertTrue((SKILL / page).is_file(), pointer)
            text = (SKILL / page).read_text(encoding="utf-8")
            for section in filter(None, sections.split(" and ")):
                self.assertTrue(f"## {section}\n" in text or f"**{section}.**" in text, pointer)


class TestLabHelp(unittest.TestCase):
    """`claimset lab --help` lists the commands by the core path and the modules; each is in one group."""

    def test_every_command_is_in_one_group(self):
        from claimset.lab.cli import COMMAND_GROUPS
        grouped = [c for _, groups in COMMAND_GROUPS for _, commands in groups for c in commands]
        self.assertEqual(sorted(grouped), sorted(lab_subparsers()))
        self.assertEqual(len(grouped), len(set(grouped)))

    def test_the_help_starts_with_the_pipeline(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            build_parser().parse_args(["lab", "--help"])
        text = out.getvalue()
        self.assertLess(text.index("THE CORE PATH"), text.index("MODULES"))
        self.assertLess(text.index("    next "), text.index("    plan "))
        self.assertIn("Run `claimset lab next`", text)
        self.assertIn("--rehearse", (SKILL / "confirmation.md").read_text(encoding="utf-8"))

    def test_frontmatter(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        m = re.match(r"^---\nname: ([a-z-]+)\ndescription: (.+?)\n---\n", text, re.S)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), "claimset-lab")
        self.assertLess(len(m.group(2)), 1024)


class TestSyncDirectories(unittest.TestCase):
    def test_stale_copy_is_reported(self):
        spec = importlib.util.spec_from_file_location("sync_skills", ROOT / "tools" / "sync_skills.py")
        sync = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sync)
        extra = ROOT / "src" / "claimset" / "data" / "spec" / "zz-removed-v0.1.md"
        extra.write_text("")
        try:
            self.assertIn((None, extra), sync.differences())
        finally:
            extra.unlink()
        self.assertEqual(sync.differences(), [])


if __name__ == "__main__":
    unittest.main()
