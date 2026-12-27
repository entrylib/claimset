#!/usr/bin/env python3
"""Copy the specifications, the examples and the skills' texts into the package, and write the plugin manifests.

The package carries copies of files whose source of truth lives elsewhere in this
repository. Run this script after changing any of the sources; tests/test_sync.py
fails if the copies drift.

    python3 tools/sync_skills.py          # copy
    python3 tools/sync_skills.py --check  # report differences, exit 1 if any
"""
import filecmp
import importlib.util
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "spec"

# (source, destination) pairs, relative to the repository root.
COPIES = {
    # The package carries the specifications, the examples and the skills' texts, so that an installed package
    # prints the specification it checks against (`claimset spec`) and installs skills that match it (`claimset
    # skill install`). A skill is its texts alone: it uses the installed package, and bundles no copy of it.
    "package-data": [
        ("spec/claimset-v0.60.md", "src/claimset/data/spec/claimset-v0.60.md"),
        ("spec/reading-view-v0.60.md", "src/claimset/data/spec/reading-view-v0.60.md"),
        ("spec/packaging-v0.60.md", "src/claimset/data/spec/packaging-v0.60.md"),
        ("spec/lab-record-v0.60.md", "src/claimset/data/spec/lab-record-v0.60.md"),
        ("spec/claimset-revision-v0.60.md", "src/claimset/data/spec/claimset-revision-v0.60.md"),
        ("spec/extensions/README.md", "src/claimset/data/spec/extensions/README.md"),
        ("spec/extensions/linguistics-v0.1.md", "src/claimset/data/spec/extensions/linguistics-v0.1.md"),
        ("spec/extensions/qualitative-v0.1.md", "src/claimset/data/spec/extensions/qualitative-v0.1.md"),
        ("spec/extensions/qualitative-v0.2.md", "src/claimset/data/spec/extensions/qualitative-v0.2.md"),
        ("spec/extensions/review-v0.1.md", "src/claimset/data/spec/extensions/review-v0.1.md"),
        ("spec/extensions/review-v0.2.md", "src/claimset/data/spec/extensions/review-v0.2.md"),
        ("spec/extensions/review-v0.3.md", "src/claimset/data/spec/extensions/review-v0.3.md"),
        ("examples/submission-native.json", "src/claimset/data/examples/submission-native.json"),
        ("examples/published-native.json", "src/claimset/data/examples/published-native.json"),
        ("examples/submission-from-lab.json", "src/claimset/data/examples/submission-from-lab.json"),
        ("skills/claimset-submit/SKILL.md", "src/claimset/data/skills/claimset-submit/SKILL.md"),
        ("skills/claimset-from-paper/SKILL.md", "src/claimset/data/skills/claimset-from-paper/SKILL.md"),
        ("skills/claimset-lab/SKILL.md", "src/claimset/data/skills/claimset-lab/SKILL.md"),
        ("skills/claimset-lab/exploring.md", "src/claimset/data/skills/claimset-lab/exploring.md"),
        ("skills/claimset-lab/confirmation.md", "src/claimset/data/skills/claimset-lab/confirmation.md"),
        ("skills/claimset-lab/sources.md", "src/claimset/data/skills/claimset-lab/sources.md"),
        ("skills/claimset-lab/collaboration.md", "src/claimset/data/skills/claimset-lab/collaboration.md"),
        ("skills/claimset-revise/SKILL.md", "src/claimset/data/skills/claimset-revise/SKILL.md"),
        ("skills/claimset-review/SKILL.md", "src/claimset/data/skills/claimset-review/SKILL.md"),
        ("for-agents/AGENTS.md", "src/claimset/data/agents/AGENTS.md"),
        ("for-agents/opencode-guard.js", "src/claimset/data/agents/opencode-guard.js"),
        ("for-agents/GUIDE.md", "src/claimset/data/agents/GUIDE.md"),
        ("for-agents/RULES.md", "src/claimset/data/agents/RULES.md"),
    ],
}


def _sources(src):
    """Files under a source path: the file itself, or every .py file of a package directory."""
    if src.is_dir():
        return [f for f in sorted(src.rglob("*.py")) if "__pycache__" not in f.parts]
    return [src]


DATA = ROOT / "src" / "claimset" / "data"


def pairs():
    for items in COPIES.values():
        for src, dst in items:
            src, dst = ROOT / src, ROOT / dst
            for f in _sources(src):
                yield f, (dst / f.relative_to(src)) if src.is_dir() else dst


def stale():
    """Files in a copied package directory, or in the package's data, that no longer have a source."""
    expected = {dst for _, dst in pairs()}
    out = [f for f in sorted(DATA.rglob("*")) if f.is_file() and f not in expected] if DATA.exists() else []
    for items in COPIES.values():
        for src, dst in items:
            if (ROOT / src).is_dir() and (ROOT / dst).is_dir():
                out += [f for f in sorted((ROOT / dst).rglob("*.py"))
                        if "__pycache__" not in f.parts and f not in expected]
    return out


def plugin_files():
    """{path: text} of the plugin manifests, written from `claimset.agents.plugins` with the package's version."""
    spec = importlib.util.spec_from_file_location("_agents", ROOT / "src" / "claimset" / "agents.py")
    agents = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(agents)
    init = (ROOT / "src" / "claimset" / "__init__.py").read_text(encoding="utf-8")
    version = re.search(r'^__version__ = "([^"]+)"', init, re.M).group(1)
    return {ROOT / path: agents.plugin_text(m) for path, m in agents.plugins(version).items()}


def differences():
    out = []
    for src, dst in pairs():
        if not dst.exists() or not filecmp.cmp(src, dst, shallow=False):
            out.append((src, dst))
    for dst, text in plugin_files().items():
        if not dst.exists() or dst.read_text(encoding="utf-8") != text:
            out.append((ROOT / "src" / "claimset" / "agents.py", dst))
    return out + [(None, f) for f in stale()]


def main(argv):
    if "--check" in argv:
        diff = differences()
        for src, dst in diff:
            source = f"source {src.relative_to(ROOT)}" if src else "no source: remove it"
            print(f"out of date: {dst.relative_to(ROOT)} ({source})")
        return 1 if diff else 0
    for src, dst in pairs():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        print(f"copied {src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")
    for dst, text in plugin_files().items():
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(text, encoding="utf-8")
        print(f"wrote {dst.relative_to(ROOT)} (claimset.agents.plugins)")
    for f in stale():
        f.unlink()
        print(f"removed {f.relative_to(ROOT)} (its source is gone)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
