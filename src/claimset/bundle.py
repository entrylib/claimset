"""The specifications and agent skills that match this package (`claimset spec`, `claimset skill ...`).

The package carries the texts of its specifications, the examples and the skills' instructions, so an
installed package can always print the specification it validates against and install skills that use
it. A skill copied into a project once does not follow later versions; `claimset skill check` finds such
copies and `claimset skill install` replaces them.
"""

import filecmp
import re
import shutil
import sys
import tempfile
from pathlib import Path

from . import LAB_SPEC_VERSION, REVISION_SPEC_VERSION, SPEC_VERSION, __version__

PACKAGE = Path(__file__).resolve().parent
DATA = PACKAGE / "data"
SKILLS = ("claimset-submit", "claimset-from-paper", "claimset-lab", "claimset-revise", "claimset-review")
DEFAULT_DIR = ".claude/skills"


def spec_path(lab=False, revision=False, part=None):
    """The file of a specification this package carries: the claimset specification, or the lab record's, the
    revision's, or a part kept in its own document (`reading-view`, `packaging`)."""
    name = f"{part}-v{SPEC_VERSION}.md" if part else f"claimset-revision-v{REVISION_SPEC_VERSION}.md" if revision \
        else f"lab-record-v{LAB_SPEC_VERSION}.md" if lab else f"claimset-v{SPEC_VERSION}.md"
    path = DATA / "spec" / name
    if not path.exists():
        raise FileNotFoundError(f"this copy of claimset ({__version__}) carries no specification texts; install "
                                f"the package (pip install claimset)")
    return path


def parts(name):
    """The parts of a skill beyond its first page: the names of the Markdown files kept beside its SKILL.md
    (claimset-lab: exploring, confirmation, sources, collaboration), each read when the work reaches it."""
    if name not in SKILLS:
        raise ValueError(f"unknown skill '{name}': the skills are {', '.join(SKILLS)}")
    return [f.stem for f in sorted((DATA / "skills" / name).glob("*.md")) if f.name != "SKILL.md"]


def files(name):
    """{path inside the skill: source file} for one skill, as this package would install it."""
    out = _files(name)
    for part in parts(name):
        out[f"{part}.md"] = DATA / "skills" / name / f"{part}.md"
    return out


def _files(name):
    """A skill is its texts: the tool, the specifications and the examples are the installed package's
    (`claimset …`, `claimset spec`, `claimset example`), never copies kept beside the skill."""
    if name not in SKILLS:
        raise ValueError(f"unknown skill '{name}': the skills are {', '.join(SKILLS)}")
    return {"SKILL.md": DATA / "skills" / name / "SKILL.md"}


def _is_claimset_skill(directory, name):
    md = directory / "SKILL.md"
    return md.exists() and f"name: {name}" in md.read_text(encoding="utf-8", errors="replace")[:500]


def check(directory, name):
    """Differences between an installed skill and this package's: [(path, what)]; empty when current."""
    target = Path(directory) / name
    if not target.exists():
        return [(name, "not installed")]
    want = files(name)
    out = []
    for rel, src in want.items():
        dst = target / rel
        if not dst.exists():
            out.append((rel, "missing"))
        elif not filecmp.cmp(src, dst, shallow=False):
            out.append((rel, "differs"))
    for f in sorted(target.rglob("*")):
        rel = f.relative_to(target).as_posix()
        if f.is_file() and "__pycache__" not in f.parts and rel not in want:
            out.append((rel, "not part of this version"))
    return out


def install(directory, name, force=False):
    """Install one skill into directory/name, replacing an earlier copy of the same skill. Returns
    "installed", "replaced" or "current"."""
    target = Path(directory) / name
    if target.exists():
        if not check(directory, name):
            return "current"
        if not (force or _is_claimset_skill(target, name)):
            raise FileExistsError(f"{target} exists and is not the {name} skill; use --force to replace it")
    Path(directory).mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{name}-", dir=str(Path(directory).resolve())))
    try:
        for rel, src in files(name).items():
            dst = staging / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        existed = target.exists()
        if existed:
            shutil.rmtree(target)
        staging.rename(target)
        return "replaced" if existed else "installed"
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def extension_spec_path(name):
    """The specification of an extension: `NAME` (its latest version), `NAME@VERSION`, or `list` (the registry)."""
    folder = DATA / "spec" / "extensions"
    if name in ("list", "README"):
        return folder / "README.md"
    from . import extensions
    ext, _, version = name.partition("@")
    version = version or extensions.latest(ext)
    path = folder / f"{ext}-v{version}.md"
    if version is None or not path.exists():
        known = ", ".join(f"{n} ({', '.join(sorted(v))})" for n, v in sorted(extensions.KNOWN.items()))
        raise FileNotFoundError(f"no specification of the extension '{name}': the extensions are {known}; "
                                f"`claimset spec --extension list` prints the registry")
    return path


EXAMPLES = {"native": "submission-native.json", "published": "published-native.json",
            "from-lab": "submission-from-lab.json"}


def cmd_example(args):
    path = DATA / "examples" / EXAMPLES[args.name]
    if not path.exists():
        print(f"ERROR: this copy of claimset ({__version__}) carries no examples; install the package "
              f"(pip install claimset)", file=sys.stderr)
        return 1
    sys.stdout.write(path.read_text(encoding="utf-8"))
    return 0


def cmd_spec(args):
    try:
        path = extension_spec_path(args.extension) if getattr(args, "extension", None) else spec_path(
            lab=args.lab, revision=args.revision,
            part="reading-view" if getattr(args, "reading_view", False) else
            "packaging" if getattr(args, "packaging", False) else None)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    text = path.read_text(encoding="utf-8")
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"{path.name} written to {args.output}")
    else:
        sys.stdout.write(text)
    return 0


def installed_dirs(root="."):
    """The skills folders of the agents (claimset.agents) that hold a claimset skill."""
    from .agents import HARNESSES
    dirs = dict.fromkeys(d for h in HARNESSES for d in h.skills)
    return [d for d in dirs if any(_is_claimset_skill(Path(root) / d / n, n) for n in SKILLS)]


def cmd_skill(args):
    names = args.names or list(SKILLS)
    if args.dir is None:
        found = installed_dirs()
        if args.action == "check" and len(found) > 1:
            return max(cmd_skill(argparse_copy(args, dir=d)) for d in found)
        args = argparse_copy(args, dir=found[0] if found else DEFAULT_DIR)
    try:
        if args.action == "check":
            stale = 0
            for name in names:
                diff = check(args.dir, name)
                if not diff:
                    print(f"{name}: current (claimset {__version__}, spec {SPEC_VERSION})")
                    continue
                stale += 1
                print(f"{name}: out of date with claimset {__version__} (spec {SPEC_VERSION}); "
                      f"run `claimset skill install --dir {args.dir}`")
                for rel, what in sorted(diff, key=lambda d: d[1] != "not part of this version")[:20]:
                    print(f"  {rel}: {what}")
            return 1 if stale else 0
        for name in names:
            print(f"{name}: {install(args.dir, name, force=args.force)} in {Path(args.dir) / name} "
                  f"(claimset {__version__}, spec {SPEC_VERSION})")
        return 0
    except (FileNotFoundError, FileExistsError, ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def guide(name=None):
    """What `claimset guide` prints: where to start and the rules, one skill's instructions (its first page), or one
    part of a skill ('claimset-lab/confirmation')."""
    from .agents import rules
    if name is None:
        text = (DATA / "agents" / "GUIDE.md").read_text(encoding="utf-8")
        return text.replace("{version}", __version__).replace("{spec}", SPEC_VERSION).replace("{rules}", rules())
    name, _, part = name.partition("/")
    if name not in SKILLS:
        raise ValueError(f"unknown skill '{name}': the skills are {', '.join(SKILLS)}")
    names = parts(name)
    if part:
        if part not in names:
            raise ValueError(f"the {name} skill has no part '{part}'"
                             + (f": its parts are {', '.join(names)}" if names else ": it is one page"))
        return (f"<!-- A part of the {name} skill of claimset {__version__}; its first page is `claimset guide "
                f"{name}`. -->\n\n" + (DATA / "skills" / name / f"{part}.md").read_text(encoding="utf-8"))
    beside = (f" Its other parts are printed by `claimset guide {name}/PART`: {', '.join(names)}." if names else "")
    note = (f"<!-- The {name} skill of claimset {__version__}. It names files kept beside it (references/, scripts/, "
            f"examples/): `claimset init`, or `claimset skill install {name} --dir DIR`, writes them. Without them, "
            f"`claimset spec` (--lab, --revision) prints the specifications and `claimset validate` checks a file."
            f"{beside} -->\n\n")
    return note + (DATA / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


PLANNING = "study-planning"
PLANNING_URL = "https://github.com/entrylib/study-planning"
#: The guides' repository as one archive of its main branch: its header names the commit (`git archive`).
PLANNING_ARCHIVE = "https://codeload.github.com/entrylib/study-planning/tar.gz/refs/heads/main"
#: How long a downloaded copy is read before the repository is asked again.
PLANNING_FRESH = 3600


def _cache_dir():
    """Where the downloaded guides are kept: $CLAIMSET_CACHE, else $XDG_CACHE_HOME/claimset, else ~/.cache/claimset."""
    import os
    base = os.environ.get("CLAIMSET_CACHE") or Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "claimset"
    return Path(base) / PLANNING


def fetch_study_planning(dest, url=PLANNING_ARCHIVE, timeout=15):
    """Download the study-planning guides from their repository into `dest`, replacing what is there: its Markdown
    files and LICENSE, and SOURCE.json naming the commit read and its date. Returns `dest`. OSError (or ValueError
    for an archive that is not the repository's) when they cannot be had."""
    import datetime as dt
    import io
    import json
    import tarfile
    import urllib.request
    with urllib.request.urlopen(url, timeout=timeout) as resp:              # noqa: S310 (a fixed https address)
        data = resp.read()
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".study-planning-", dir=dest.parent))
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            commit = tar.pax_headers.get("comment", "")
            date = ""
            for m in tar.getmembers():
                parts = Path(m.name).parts[1:]                       # under the archive's top folder
                rel = Path(*parts) if parts else None
                if (rel is None or not m.isfile() or ".." in parts or parts[0].startswith(".")
                        or not (rel.suffix == ".md" or rel.as_posix() == "LICENSE")):
                    continue
                target = tmp / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(tar.extractfile(m).read())
                date = date or dt.datetime.fromtimestamp(m.mtime, dt.timezone.utc).date().isoformat()
        if not (tmp / "README.md").is_file():
            raise ValueError(f"{url} holds no study-planning guides")
        (tmp / "SOURCE.json").write_text(json.dumps({"repository": PLANNING_URL, "commit": commit, "date": date},
                                                    indent=1) + "\n", encoding="utf-8")
        if dest.exists():
            shutil.rmtree(dest)
        tmp.rename(dest)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
    return dest


def study_planning_dir(root=None):
    """The folder of study-planning guides to read: `root` or $CLAIMSET_STUDY_PLANNING (a checkout of the
    repository) when given; else the copy downloaded from the repository, asked again when it is over an hour old,
    and read as it is when the repository cannot be reached. Its SOURCE.json names the commit read. A platform that
    publishes the guides (EntryLib) reads them here. FileNotFoundError when there are none to read."""
    import os
    import time
    root = root or os.environ.get("CLAIMSET_STUDY_PLANNING")
    if root:
        if not (Path(root) / "README.md").is_file():
            raise FileNotFoundError(f"{root} holds no study-planning guides (no README.md)")
        return Path(root)
    cache = _cache_dir()
    source = cache / "SOURCE.json"
    if source.is_file() and time.time() - source.stat().st_mtime < PLANNING_FRESH:
        return cache
    try:
        return fetch_study_planning(cache)
    except (OSError, ValueError) as exc:
        if source.is_file():
            os.utime(source)                 # offline: the copy read last time, and no new attempt for an hour
            return cache
        raise FileNotFoundError(f"the study-planning guides could not be downloaded ({exc}); read them at "
                                f"{PLANNING_URL}, or at https://entrylib.org/study-planning/") from None


def study_planning_guides(root=None):
    """The names of the guides: a field's guides by folder and stage (prediction/evaluation, inference/design, …),
    and the old places at the top (prediction, experiments, …), kept as stubs whose anchors point to where each entry
    is now. Files for those who work on the repository (AGENTS.md, CLAUDE.md) and the READMEs are not guides."""
    folder = study_planning_dir(root)
    return [f.relative_to(folder).with_suffix("").as_posix() for f in sorted(folder.rglob("*.md"))
            if f.name not in ("README.md", "AGENTS.md", "CLAUDE.md")]


#: A stub's entry: where the entry it names is now ("Moved to [prediction/evaluation#mean-forecasts](…)").
_MOVED = re.compile(r"^Moved to \[([\w./-]+#[\w-]+)\]", re.M)


def study_planning(ref=None, root=None):
    """EntryLib's good practice for planning a study (https://github.com/entrylib/study-planning), read from the
    repository (`study_planning_dir`; `root`, a folder of the guides, instead), as text: the list of guides (`ref` None or 'study-planning'), one guide
    ('study-planning/prediction'), or one entry ('study-planning/prediction#mean-forecasts'): the references a plan
    cites with source good-practice; a field ('study-planning/prediction') gives its README, the routes for each kind of
    study in it. An entry of a guide's old place (study-planning/prediction#mean-forecasts) is followed to where it is
    now. An entry is matched whatever its case (`#Principle`, `#principle`). ValueError names the guides or entries
    when `ref` matches none; FileNotFoundError when the guides cannot be read."""
    import json
    folder = study_planning_dir(root)
    source = (json.loads((folder / "SOURCE.json").read_text(encoding="utf-8"))
              if (folder / "SOURCE.json").is_file() else {})                      # a checkout records none
    rest = (ref or PLANNING).strip()
    if rest != PLANNING and not rest.startswith((PLANNING + "/", PLANNING + "#")):
        raise ValueError(f"'{ref}' is not a study-planning reference: write study-planning, "
                         f"study-planning/GUIDE or study-planning/GUIDE#ENTRY")
    rest = rest[len(PLANNING):].lstrip("/")
    name, _, entry = rest.partition("#")
    field = bool(name) and not entry and (folder / name / "README.md").is_file()
    where = f"{PLANNING_URL}/blob/main/{name + '/README.md' if field else name + '.md' if name else 'README.md'}"
    read = (f"as {PLANNING_URL} was at commit {source['commit'][:7]} ({source['date']})" if source.get("commit")
            else f"from a checkout of {PLANNING_URL}")
    note = f"<!-- EntryLib's good practice for planning a study, {read}. Online: {where} -->\n\n"
    if not name:
        if entry:
            raise ValueError(f"'{ref}': name a guide before an entry, e.g. study-planning/prediction#{entry}")
        return note + (folder / "README.md").read_text(encoding="utf-8")
    if field:
        return note + (folder / name / "README.md").read_text(encoding="utf-8")
    guides = study_planning_guides(folder)
    if name not in guides:
        raise ValueError(f"no guide '{name}' in study-planning: the guides are {', '.join(guides)}")
    text = (folder / f"{name}.md").read_text(encoding="utf-8")
    if not entry:
        return note + text
    sections = _sections(text)
    entry = next((k for k in sections if k.lower() == entry.lower()), entry)       # #Principle names ## principle
    moved = _MOVED.search(sections.get(entry, ""))
    if moved:
        return (f"<!-- study-planning/{name}#{entry} moved to study-planning/{moved.group(1)}: cite it there. -->\n"
                + study_planning(f"{PLANNING}/{moved.group(1)}", folder))
    if entry not in sections:
        raise ValueError(f"no entry '{entry}' in study-planning/{name}: the entries are "
                         f"{', '.join(k for k in sections if k not in ('Principle', 'References', 'Versions'))}")
    head = [line for line in text.split("\n")[:4] if line.startswith(("# ", "Version "))]
    cited = _cited(sections[entry], sections.get("References", ""))
    refs = ["## References\n\n" + "\n".join(cited)] if cited else []
    return note + "\n\n".join(head + [sections[entry].rstrip()] + refs) + "\n"


def _cited(entry, references):
    """The items of a guide's reference list that an entry cites as the guides do: "Gneiting 2011", "Gneiting and
    Raftery 2007", "Morris, White and Crowther 2019", "Nosek et al. 2018"."""
    import re
    items, out = [], []
    for line in references.split("\n")[1:]:
        if line.startswith("- "):
            items.append(line)
        elif line.startswith("  ") and items:
            items[-1] += "\n" + line
    text = " ".join(entry.split())
    for item in items:
        flat = " ".join(item[2:].split())
        year = re.search(r"\((\d{4}[a-z]?)\)", flat)        # 2022a, 2022b: two papers of one year
        if not year:
            continue
        names = [n.strip() for n in flat[:year.start()].replace(", and ", ", ").replace(" and ", ", ").split(", ")[0::2]]
        if len(names) == 1:
            forms = [names[0]]
        elif len(names) == 2:
            forms = [f"{names[0]} and {names[1]}"]
        else:
            forms = [f"{names[0]} et al.", ", ".join(names[:-1]) + f" and {names[-1]}"]
        if any(re.search(rf"(?<![\w,] ){re.escape(f)} {year[1]}\b", text) for f in forms):
            out.append(item)
    return out


def _sections(text):
    """{heading: the section's text from its `## ` heading to the next one} of a guide."""
    out, current = {}, None
    for line in text.split("\n"):
        if line.startswith("## "):
            current = line[3:].strip()
            out[current] = []
        if current is not None:
            out[current].append(line)
    return {k: "\n".join(v) for k, v in out.items()}


def cmd_guide(args):
    try:
        if args.skill and args.skill.split("/")[0].split("#")[0] == PLANNING:
            text = study_planning(args.skill)
        else:
            text = guide(args.skill)
    except (ValueError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0


def argparse_copy(args, **changes):
    import argparse
    return argparse.Namespace(**dict(vars(args), **changes))


def add_parsers(sub):
    g = sub.add_parser("guide", help="start here: what to do, by situation, and the rules; or one skill's "
                                     "instructions (claimset guide claimset-submit)")
    g.add_argument("skill", nargs="?", help=f"print this skill's instructions: {', '.join(SKILLS)}; one part of a "
                   f"skill, SKILL/PART (claimset-lab/confirmation); or "
                   f"study-planning, study-planning/GUIDE or study-planning/GUIDE#ENTRY: EntryLib's good practice "
                   f"for planning a study, the list, one guide or one entry")
    g.set_defaults(func=cmd_guide)

    s = sub.add_parser("spec", help="print the specification this package validates against")
    s.add_argument("--lab", action="store_true", help="the lab record specification instead")
    s.add_argument("--revision", action="store_true",
                   help="the revision specification (reviews, responses, revised versions, scores) instead")
    s.add_argument("--reading-view", action="store_true",
                   help="the reading view for models instead (how a claimset is written out as text)")
    s.add_argument("--packaging", action="store_true",
                   help="files in a repository and the submission package instead")
    s.add_argument("--extension", metavar="NAME",
                   help="the specification of an extension of the format instead: its name (linguistics, "
                        "qualitative, review), NAME@VERSION, or `list` for the registry of extensions")
    s.add_argument("-o", "--output", help="write it to this file")
    s.set_defaults(func=cmd_spec)

    x = sub.add_parser("example", help="print an example claimset: a valid submission (native), a published file "
                                       "(published), or a submission exported from a lab record (from-lab)")
    x.add_argument("name", nargs="?", default="native", choices=sorted(EXAMPLES))
    x.set_defaults(func=cmd_example)

    k = sub.add_parser("skill", help="install or check the agent skills that match this package")
    k.add_argument("action", choices=["install", "check"])
    k.add_argument("names", nargs="*", metavar="skill", help=f"{', '.join(SKILLS)} (default: all)")
    k.add_argument("--dir", default=None,
                   help=f"the skills directory (default: every agent's skills folder that holds them, else "
                        f"{DEFAULT_DIR}; `claimset init` installs them for other agents)")
    k.add_argument("--force", action="store_true", help="replace a directory that is not a claimset skill")
    k.set_defaults(func=cmd_skill)
