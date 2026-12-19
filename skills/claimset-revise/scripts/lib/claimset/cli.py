"""Command-line interface: `claimset <command> ...`."""

import argparse
import hashlib
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from . import LAB_SPEC_VERSION, SPEC_VERSION, __version__
from . import bundle as _bundle
from . import render as _render
from . import renumber as _renumber
from . import migrate as _migrate
from . import package as _package
from . import revision as _revision
from . import validate as _validate
from .lab import cli as _lab_cli
from .lab.core import report as _report


def _cmd_validate(args):
    rep = _validate.validate_path(args.file, published=args.published, revision=args.revision)
    if rep is None:
        return 1
    _validate.print_report(rep, published=args.published, as_json=args.json)
    return 1 if rep.errors else 0


def _cmd_subfields(args):
    """The OpenAlex subfields a submission may propose (specification §3.1), all or those whose name holds the words."""
    from . import subfields
    found = subfields.find(args.words)
    for sid, name in found:
        print(f"{sid}  {name}")
    if not found:
        print(f"no subfield's name holds {' and '.join(repr(w) for w in args.words)}: try fewer or other words, or "
              f"`claimset subfields` for all {len(subfields.SUBFIELDS)}", file=sys.stderr)
        return 1
    return 0


def _cmd_setup(args):
    """Create, attach or adopt study branches (lab record spec §3)."""
    from .lab import record
    from .lab.core import LabError
    try:
        if args.ci:
            print(f"wrote {record.write_ci()}: pull requests fail if they bring study records into the code")
        if args.study:
            lab, what, notes = record.setup(args.study, title=args.title, repository=args.repository,
                                            remote=args.remote or "origin", adopt=args.adopt,
                                            by=args.by or __import__("os").environ.get("CLAIMSET_ACTOR"),
                                            desk=args.desk, upgrade=args.remote is not None)
            print(f"{args.study}: {what} at {lab.root.parent} (branch {record.PREFIX}{args.study})")
            for n in notes:
                print(f"  {n}")
            _print_next(lab, args.by or __import__("os").environ.get("CLAIMSET_ACTOR"))
        elif not args.ci:
            done = record.attach_all(remote=args.remote or "origin")
            for study, what in done:
                print(f"{study}: {what}")
            if not done:
                print("no study branches on the remote; create one with `claimset setup --study NAME --title …`")
        return 0
    except LabError as exc:
        _report(exc)
        return 1


def _cmd_studies(args):
    from .lab import record
    rows = record.studies()
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    if not rows:
        print("no studies in this repository. To start one: claimset setup --study NAME --title \"…\"; it then says "
              "what to do next, and so does claimset lab next at every step")
        return 0
    for r in rows:
        if not r.get("attached"):
            print(f"{r['study']}: branch {r['branch']}, not checked out (`claimset setup --study {r['study']}`)")
            continue
        state = [f"{r.get('events', '?')} events", f"{r.get('open', 0)} open hypotheses",
                 f"{r.get('pending', 0)} pending plans"]
        if not r.get("on_branch"):
            state.append("NOT on its study branch: `claimset setup --study " + r["study"] + " --adopt`")
        elif r.get("desk"):
            state.append("desk mode: committed, not pushed or anchored")
        elif r.get("unpushed"):
            state.append(f"{r['unpushed']} commits not pushed")
        print(f"{r['study']}: " + ", ".join(state))
        if r.get("next"):
            print(f"  next: {r['next']}")
    print("Record every run with `claimset lab run`, choices with `claimset lab decide`; implementation work "
          "belongs to the study too. Run `claimset lab next` (with --study NAME when there are several) before each "
          "step and follow it: it names every step of the lab skill's path, in order.")
    return 0


def _print_next(lab, actor=None):
    """The next step of a study just set up, as every writing command of the lab gives it."""
    from .lab.cli import next_line
    try:
        print(f"claimset: next: {next_line(lab, actor)}", file=sys.stderr)
    except Exception:  # noqa: BLE001 - a hint, never a reason for the setup to look failed
        pass


def _cmd_tag(args):
    """Mark a version of a claimset with a git tag claimset/<study>/<name>/v<n> (the version as committed)."""
    import subprocess
    from .lab.layout import parse_claimset_path

    parsed = parse_claimset_path(args.file)
    if parsed is None:
        print(f"ERROR: {args.file} is not a claimset of a study: claimset/<study>/<name>.claimset.json",
              file=sys.stderr)
        return 1
    folder, study, name = parsed
    path = Path(args.file).resolve()

    def git(*a):
        return subprocess.run(["git", *a], cwd=path.parent, capture_output=True, text=True)
    if git("ls-files", "--error-unmatch", str(path)).returncode != 0:
        print(f"ERROR: {args.file} is not committed; commit it first", file=sys.stderr)
        return 1
    if git("status", "--porcelain", "--", str(path)).stdout.strip():
        print(f"ERROR: {args.file} has uncommitted changes; commit them first", file=sys.stderr)
        return 1
    doc = json.loads(path.read_text(encoding="utf-8"))
    rep = _validate.validate(doc, local_root=folder)
    if rep.errors:
        print(f"ERROR: {args.file} does not validate ({len(rep.errors)} errors); run `claimset validate`",
              file=sys.stderr)
        return 1
    prefix = f"claimset/{study}/{name}/v"
    existing = [t for t in git("tag", "--list", f"{prefix}*").stdout.split() if t[len(prefix):].isdigit()]
    tag = f"{prefix}{1 + max([int(t[len(prefix):]) for t in existing] or [0])}"
    message = args.message or f"{study}/{name}: version {tag.rsplit('v', 1)[1]}"
    out = git("tag", "-a", tag, "-m", message)
    if out.returncode != 0:
        print(f"ERROR: git tag failed: {out.stderr.strip()}", file=sys.stderr)
        return 1
    print(f"{tag} (push it with `git push origin {tag}`)")
    return 0


def _cmd_render(args):
    if args.html:
        print("ERROR: the HTML page view has left the claimset package: how a claimset looks to people is a "
              "platform's (EntryLib shows it at https://entrylib.org). `claimset render` gives the reading view, "
              "the plain text written for AI models.", file=sys.stderr)
        return 2
    try:
        with open(args.file, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read {args.file}: {exc}", file=sys.stderr)
        return 1
    rep = _validate.validate(doc, published=args.published)
    if rep.errors:
        print(f"ERROR: {args.file} does not validate ({len(rep.errors)} errors); the reading view is made only "
              f"from a valid file. Run `claimset validate {args.file}`.", file=sys.stderr)
        return 1
    from . import views as _views
    if args.split:
        os.makedirs(args.split, exist_ok=True)
        written = dict(_views.files(doc, args.base), **{"claimset.txt": _render.render(doc)})
        for name, text in written.items():
            with open(os.path.join(args.split, name), "w", encoding="utf-8") as fh:
                fh.write(text)
        print(f"Wrote {len(written)} files to {args.split}: overview.txt, then one per claim, evidence object and "
              f"definition, references.txt and claimset.txt.")
        return 0
    if args.claim:
        from . import claim as _claim
        try:
            text = (json.dumps(_claim.claim_bundle(doc, args.claim), indent=1, ensure_ascii=False) + "\n"
                    if args.bundle else _claim.render_claim(doc, args.claim, args.base))
        except KeyError:
            print(f"ERROR: {args.file} has no claim {args.claim}", file=sys.stderr)
            return 1
    elif args.overview:
        text = _views.overview(doc, args.base)
    else:
        text = _render.render(doc)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    return 0


def _cmd_renumber(args):
    try:
        with open(args.file, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read {args.file}: {exc}", file=sys.stderr)
        return 1
    if _renumber.published(doc):
        print(f"ERROR: {args.file} names a published claimset (entry.id or entry.version): its IDs never change "
              f"(spec §9, Order and IDs). Place new claims where they belong in the file instead.", file=sys.stderr)
        return 1
    order = args.order or _renumber.default_order(doc)
    out, mapping = _renumber.renumber(doc, order)
    with open(args.output or args.file, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(f"order: {order}" + ("" if args.order else " (the default for a claimset "
                                   + ("with" if order == "sections" else "without") + " sections)"))
    for old, new in mapping.items():
        if old != new:
            print(f"{old} -> {new}")
    return 0


def _cmd_migrate(args):
    try:
        with open(args.file, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read {args.file}: {exc}", file=sys.stderr)
        return 1
    key = "paper" if _validate.has_paper_object(doc) else "entry"
    entry = _validate.entry_of(doc)
    assigned = [f"{key}.{f}" for f in _validate.PLATFORM_ENTRY_FIELDS if f in entry]
    if assigned:
        # A published file never changes; a correction or revision submission names the entry in entry.id
        # without the platform's fields (spec §9) and is migrated like any submission.
        print(f"ERROR: {args.file} is a published claimset ({', '.join(assigned)}): published versions never "
              f"change. Start a new version with `claimset correct {args.file} -o correction.json`, which migrates it: a "
              f"correction, or a revision when it answers unresolved review comments (`claimset revision start`; "
              f"spec §9).", file=sys.stderr)
        return 1
    target = Path(args.output or args.file)
    written = {}
    out, done, todo = _migrate.migrate(doc, files=written, stem=_stem(target))
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    _write_files(target, written)
    rep = _migrate.report(doc, out, todo, files_root=target.resolve().parent)
    if args.json:
        print(json.dumps(dict(rep, changed=done), indent=1, ensure_ascii=False))
        return 1 if rep["errors"] else 0

    def line(f):
        return f"  {f.get('rule')} {f.get('where') or '(file)'}: {f.get('message')}"
    print(f"{args.output or args.file}: specification {rep['from']} -> {rep['to']}")
    for x in done:
        print(f"changed: {x}")
    if rep["must_change"]:
        print(f"must change: {len(rep['must_change'])} error(s) under v{rep['to']} that the file did not have under "
              f"v{rep['from']}:")
        print("\n".join(line(f) for f in rep["must_change"]))
    if rep["should_change"]:
        print(f"should change: {len(rep['should_change'])} new warning(s) under v{rep['to']}:")
        print("\n".join(line(f) for f in rep["should_change"]))
    if rep["to_decide"]:
        print("to decide (no rule checks these; they need your or the guarantor's judgement):")
        print("\n".join(f"  {x}" for x in rep["to_decide"]))
    already = rep["already"]
    if already["errors"] or already["warnings"]:
        print(f"already there under v{rep['from']}, not caused by the migration, still to fix: "
              f"{len(already['errors'])} error(s), {len(already['warnings'])} warning(s):")
        for f in already["errors"] + already["warnings"]:
            print(line(f))
    if not (done or rep["must_change"] or rep["should_change"] or rep["to_decide"]):
        print("nothing to migrate or change")
    print(f"The migrated file has {'errors: fix them before submitting' if rep['errors'] else 'no errors'}.")
    return 1 if rep["errors"] else 0


def start_correction(doc, kind="correction"):
    """A published claimset made into the start of a correction or revision (spec §9): the fields the platform assigns
    (in the entry, and in claims, study and models), and the previous correction's reason removed, entry.id kept, and,
    for a correction, entry.based_on set to the version it is made from (`paper.id` and `paper.based_on` in a
    claimset of v0.46 or earlier, which keeps its version). A revision, which `write_new_version` raises to the
    current version, names that version in its response's `revises.version` only (revision §4.1, claimset v0.48 §9),
    and gets no based_on. Returns
    (submission, the global ID of the version it is made from)."""
    out = _validate.without_platform_values(doc)     # what the platform writes into claims (§2.2, §5)
    if _validate.has_paper_object(out):
        entry = study = out.get("paper") if isinstance(out.get("paper"), dict) else {}
    else:
        entry = out.get("entry") if isinstance(out.get("entry"), dict) else {}
        study = out.get("study") if isinstance(out.get("study"), dict) else {}
    if not entry.get("id") or not isinstance(entry.get("version"), int):
        raise ValueError("not a published claimset: it needs entry.id and entry.version")
    based_on = f"{entry['id']}@v{entry['version']}"
    for f in _validate.PLATFORM_ENTRY_FIELDS + ("correction_reason",):
        entry.pop(f, None)
    if isinstance(study.get("classification"), dict):
        study["classification"].pop("topics", None)             # platform-assigned (§3.1)
    if kind == "correction":
        entry["based_on"] = based_on
    return out, based_on


def table_files_to_package(doc):
    """The files of tables held in a file (spec §3.4, rule 106) named by the address a platform published them at,
    named again by their path in the package, as a submission names them: `files/<the file's name>`. Changes `doc`;
    returns [(artefact ID, address, path, version)] for the files to fetch into the package."""
    held = {t.get("rows_file") for e in doc.get("evidence") or [] if isinstance(e, dict)
            for t in e.get("tables") or [] if isinstance(t, dict) and isinstance(t.get("rows_file"), str)}
    taken = {a.get("uri") for a in doc.get("artefacts") or [] if isinstance(a, dict)}
    out = []
    for a in doc.get("artefacts") or []:
        if not isinstance(a, dict) or a.get("id") not in held:
            continue
        uri = a.get("uri")
        if not isinstance(uri, str) or not uri.startswith(("https://", "http://")):
            continue
        name = urllib.parse.unquote(urllib.parse.urlparse(uri).path.rsplit("/", 1)[-1])
        if not name.lower().endswith(".csv") or "/" in name or name in ("", ".", ".."):
            continue
        path, n = f"files/{name}", 1
        while path in taken:                                    # two files of one name: keep both
            n += 1
            path = f"files/{name[:-4]}-{n}.csv"
        taken.add(path)
        a["uri"] = path
        out.append((a["id"], uri, path, a.get("version")))
    return out


def fetch_file(url, timeout=60):
    """The bytes at `url` (claimset correct fetches the files of tables into the package)."""
    req = urllib.request.Request(url, headers={"User-Agent": f"claimset/{__version__}"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _cmd_correct(args):
    try:
        with open(args.file, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read {args.file}: {exc}", file=sys.stderr)
        return 1
    try:
        out, based_on = start_correction(doc)
    except ValueError as exc:
        print(f"ERROR: {args.file}: {exc}", file=sys.stderr)
        return 1
    failed = write_new_version(out, based_on, args.output, args.no_fetch, "correction")
    print("Make sure it is the current version: a correction made from an older one would undo the versions after it, and "
          "the platform refuses it. Then make the changes, add entry.correction_reason, and validate. A new version is "
          "a correction unless it answers unresolved review comments; those are answered by a revision, started "
          "with `claimset revision start` (spec §9).")
    return 1 if failed else 0


def _stem(path):
    """The name a claimset's files are named after: its file name without .claimset.json or .json."""
    name = Path(path).name
    for end in (".claimset.json", ".json"):
        if name.endswith(end):
            return name[:-len(end)] or "claimset"
    return name or "claimset"


def _write_files(claimset_path, files):
    """Write the files a migration made ({path relative to the claimset's folder: text}) beside the claimset."""
    root = Path(claimset_path).resolve().parent
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"wrote {p}")


def write_new_version(out, based_on, output, no_fetch=False, kind="correction"):
    """Write the start of a new version (`start_correction`'s result) to `output`: migrated to the current
    specification, with the files of tables named by their path in the package and fetched (unless `no_fetch`).
    `kind` names it in the messages: "correction" or "revision". Returns the IDs of the artefacts whose files
    could not be fetched."""
    done, written = [], {}
    if out.get("schema_version") != _validate.SCHEMA_VERSION:
        out, done, _todo = _migrate.migrate(out, files=written, stem=_stem(output))
    files = table_files_to_package(out)
    _write_files(output, written)
    with open(output, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(f"{output}: a {kind} of {based_on} ({'entry.based_on' if kind == 'correction' else 'the response names it in revises.version'}).")
    for x in done:
        print(f"changed: {x}")
    if done:
        print(f"Run `claimset migrate {output}` to see what the current specification asks beyond these changes.")
    failed = []
    if files:
        root = Path(output).resolve().parent
        print(f"{len(files)} table file(s) named again by their path in the package (spec §3.4, rule 106):")
        for aid, url, path, version in files:
            target = root / path
            if no_fetch:
                print(f"  {aid}: {path}  (fetch it from {url})")
                continue
            try:
                data = fetch_file(url)
            except (OSError, ValueError) as exc:
                failed.append(aid)
                print(f"  {aid}: {path}  NOT FETCHED from {url}: {exc}")
                continue
            got = "sha256:" + hashlib.sha256(data).hexdigest()
            if isinstance(version, str) and version.startswith("sha256:") and got != version:
                failed.append(aid)
                print(f"  {aid}: {path}  NOT KEPT: the file at {url} is not the version the artefact records")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            print(f"  {aid}: {path}  fetched")
        print(f"Submit the {kind} with its package (`claimset package`), which holds these files.")
    return failed


def _cmd_package(args):
    try:
        changes, files = _package.build(args.file, args.output, update_source=args.update)
    except _package.PackageError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for line in changes:
        print(f"version: {line}" + (" (also in the claimset file)" if args.update else ""))
    print(f"packaged {len(files)} file(s) with {Path(args.file).name} into {args.output}")
    rep = _validate.validate_path(args.output)
    if rep is None:
        return 1
    _validate.print_report(rep)
    return 1 if rep.errors else 0


def _cmd_submit(args):
    from . import submit as _submit
    try:
        out = _submit.submit(args.source, args.portal, new_entry=args.new_entry)
    except _submit.SubmitError as exc:
        print(json.dumps({"error": str(exc), **exc.body}, indent=1) if args.json else _submit.describe_error(exc),
              file=sys.stdout if args.json else sys.stderr)
        return 1
    saved = _submit.save_record(out)
    print(json.dumps(out, indent=1) if args.json else _submit.describe_submission(out, saved))
    return 0


def _cmd_preview(args):
    from . import preview as _preview
    try:
        if args.checked is not None:
            out = _preview.check(args.file, args.checked)
        else:
            out = _preview.preview(args.file, open_pages=not args.no_open)
    except _preview.PreviewError as exc:
        print(json.dumps({"error": str(exc)}, indent=1) if args.json else f"ERROR: {exc}",
              file=sys.stdout if args.json else sys.stderr)
        return 2
    if args.json:
        print(json.dumps(out, indent=1))
    else:
        print(_preview.describe_check(args.file) if args.checked is not None else _preview.describe(out, args.file))
    return 0


def _cmd_score(args):
    from . import score as _score
    from .submit import SubmitError
    try:
        find = _score.search_finder(args.portal) if args.novelty else None
        cited = _score.published_scores(args.portal) if args.cited else None
        out = _score.score(args.file, find, cited)
        text = None if args.json else _score.describe(out, args.top)
    except (_score.ScoreError, SubmitError) as exc:
        print(json.dumps({"error": str(exc)}, indent=1) if args.json else f"ERROR: {exc}",
              file=sys.stdout if args.json else sys.stderr)
        return 2
    print(json.dumps(out, indent=1) if args.json else text)
    return 0 if out["valid"] else 1


def _cmd_search(args):
    from . import search as _search
    from .submit import SubmitError
    try:
        if args.cite:
            out = _search.fetch_cited(args.cite, args.portal)
            key = "cited_claims" if _search.TARGET.match(args.cite.strip())["kind"] == "C" else "cited_definitions"
            print(json.dumps(out, indent=1, ensure_ascii=False) if args.json else
                  f"Add to {key} (copied from the published version):\n{json.dumps(out, ensure_ascii=False)}")
            return 0
        words = " ".join(args.words)
        if not words.strip():
            print("error: give the words to search for, or --cite <versioned ID>", file=sys.stderr)
            return 2
        if args.entries:
            found, describe = _search.search_entries(words, args.portal, args.limit), _search.describe_entries
        elif args.definitions:
            found, describe = _search.search_definitions(words, args.portal, args.limit), _search.describe_definitions
        else:
            found = _search.search(words, args.portal, args.limit, scores=not args.no_scores)
            describe = _search.describe
    except (_search.SearchError, SubmitError) as exc:
        print(json.dumps({"error": str(exc)}, indent=1) if args.json else f"ERROR: {exc}",
              file=sys.stdout if args.json else sys.stderr)
        return 2
    print(json.dumps({"query": words, "results": found}, indent=1, ensure_ascii=False) if args.json
          else describe(found, words))
    return 0


def _cmd_status(args):
    from . import submit as _submit
    record = _submit.load_record(args.submission)
    sid = args.submission or (record or {}).get("id")
    if not sid:
        print("error: give the submission's id (sub_...); no submission is kept in .claimset/submissions here",
              file=sys.stderr)
        return 1
    try:
        out = _submit.status(sid, args.portal)
    except _submit.SubmitError as exc:
        print(_submit.describe_error(exc), file=sys.stderr)
        return 1
    if args.json:
        if record and out.get("state") == "pending" and record.get("consent"):
            out = {**out, "consent": record["consent"]}
        print(json.dumps(out, indent=1))
    else:
        print(_submit.describe_status(out, record))
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="claimset",
        description="Tools for claimsets, the open format for research written by and for LLMs. EntryLib "
                    "(https://entrylib.org) is the registry where claimsets become entries.",
        epilog="Start here: `claimset guide` says what to do, by situation, and the rules every agent follows.",
    )
    p.add_argument(
        "--version",
        action="version",
        version=f"claimset {__version__} (spec {SPEC_VERSION}, lab record {LAB_SPEC_VERSION})",
    )
    sub = p.add_subparsers(dest="command", metavar="command")

    v = sub.add_parser("validate", help="validate a claimset file against the specification")
    v.add_argument("file", help="path to the claimset JSON file, or to a submission package (a BagIt folder or zip)")
    v.add_argument("--published", action="store_true",
                   help="check a published file instead of a submission")
    v.add_argument("--revision", action="store_true",
                   help="the file is a revision submission, naming the entry it revises in entry.id")
    v.add_argument("--json", action="store_true", help="machine-readable report")
    v.set_defaults(func=_cmd_validate)

    sf = sub.add_parser("subfields", help="list the OpenAlex subfields a submission may propose (spec §3.1)",
                        description="Print the OpenAlex subfields, one per line as `<ID>  <name>`: all of them, or "
                                    "those whose name holds every word given. The ID goes in "
                                    "study.classification.subfield once the guarantor agrees to the name.")
    sf.add_argument("words", nargs="*", help="words the subfield's name holds, in any case (e.g. statistics)")
    sf.set_defaults(func=_cmd_subfields)

    rv = sub.add_parser("render", help="the reading view of a claimset: plain text for reading models")
    rv.add_argument("file", help="path to the claimset JSON file")
    rv.add_argument("-o", "--output", help="write the reading view to this file")
    rv.add_argument("--published", action="store_true", help="the file is a published claimset")
    rv.add_argument("--claim", help="only this claim and what it rests on (a claim bundle): C4")
    rv.add_argument("--bundle", action="store_true", help="with --claim: the claim bundle as JSON, not its reading view")
    rv.add_argument("--overview", action="store_true", help="only the overview: what the claimset contains")
    rv.add_argument("--split", metavar="DIR", help="write the split views into DIR: overview.txt, one file per claim, "
                                                   "evidence object and definition, references.txt, and claimset.txt "
                                                   "(the whole reading view)")
    rv.add_argument("--base", default="", help="the address the split views are served from, for their links "
                                               "(https://example.org/p/2026.000001/); without it they link by file name")
    rv.add_argument("--html", action="store_true", help=argparse.SUPPRESS)       # removed in 0.41.14: says so
    rv.set_defaults(func=_cmd_render)

    rn = sub.add_parser("renumber", help="before the first submission: renumber claims and other objects in "
                                         "reading order, rewriting every reference")
    rn.add_argument("file", help="path to the claimset JSON file (rewritten in place unless -o is given)")
    rn.add_argument("-o", "--output", help="write the renumbered claimset to this file")
    rn.add_argument("--order", choices=_renumber.ORDERS,
                    help="sections: the order the write-up shows the claims in (study.sections, then the claims in no "
                         "section by role), with definitions in the order the write-up first uses them; role: by "
                         "role, then where the claimset first makes each claim. Default: sections when the claimset "
                         "has sections, else role")
    rn.set_defaults(func=_cmd_renumber)

    pk = sub.add_parser("package", help="build the submission package (BagIt): the claimset with the files its "
                                        "artefacts name by relative path, with their checksums")
    pk.add_argument("file", help="path to the claimset JSON file; packaged files are found beside it")
    pk.add_argument("-o", "--output", required=True, help="the package to write: a folder, or a .zip file")
    pk.add_argument("--update", action="store_true",
                    help="also write the files' checksums into the artefacts' version in the claimset file")
    pk.set_defaults(func=_cmd_package)

    sc = sub.add_parser("score", help="optional, before submitting: the scores the claimset would have once published, "
                                      "by EntryLib's rubric, and its biggest issues; computed on this machine")
    sc.add_argument("file", help="a claimset JSON file, or a submission package (zip or folder)")
    sc.add_argument("--novelty", action="store_true",
                    help="also compare the principal claims with those published on EntryLib (sends the words of "
                         "their statements to its public search; nothing else leaves this machine)")
    sc.add_argument("--cited", action="store_true",
                    help="score the claims the file cites that are published on EntryLib (id_type claimset) by "
                         "their scores there (sends those claims' identifiers; nothing else leaves this machine)")
    sc.add_argument("--top", type=int, default=3, help="how many of the biggest issues to put first (default 3)")
    sc.add_argument("--portal", help="the platform asked by --novelty and --cited (default: $CLAIMSET_PORTAL, else "
                                     "https://entrylib.org)")
    sc.add_argument("--json", action="store_true", help="the scores as JSON")
    sc.set_defaults(func=_cmd_score)

    se = sub.add_parser("search", help="the claims published on EntryLib that match some words, each by its versioned "
                                       "ID with its name, statement and score (or, with --entries or --definitions, "
                                       "the entries or their definitions): search before stating a claim or defining "
                                       "a term, and cite what an entry states instead of restating it (spec §3.15)")
    se.add_argument("words", nargs="*", help="what to search for: words, \"a phrase\", or, -word")
    se.add_argument("--cite", metavar="ID", help="instead of searching: the cited_claims or cited_definitions entry "
                                                 "for a versioned ID (entrylib:2026.000013@v6#C4 or …#D5), its words "
                                                 "copied from that version")
    what = se.add_mutually_exclusive_group()
    what.add_argument("--entries", action="store_true", help="search the entries instead of their claims: each by its "
                                                              "versioned ID, with its title and principal claims")
    what.add_argument("--definitions", action="store_true", help="search the entries' definitions instead of their "
                                                                  "claims: each by its versioned ID (…#D5), to cite "
                                                                  "one instead of defining the term again")
    se.add_argument("--limit", type=int, default=10, help="at most this many results (default 10, at most 50)")
    se.add_argument("--no-scores", action="store_true", help="do not read the claims' scores")
    se.add_argument("--portal", help="the platform searched (default: $CLAIMSET_PORTAL, else https://entrylib.org)")
    se.add_argument("--json", action="store_true", help="the results as JSON")
    se.set_defaults(func=_cmd_search)

    ln = sub.add_parser("lean", help="before submitting: candidates for text a reader does not need (repeats, "
                                     "duplicate relations, unused definitions and references, additions to a "
                                     "published version), and the brief for a reviewing agent; edits nothing")
    from . import lean as _lean
    _lean.add_arguments(ln)
    ln.set_defaults(func=lambda a: _lean.run(a))

    pv = sub.add_parser("preview", help="required before submitting, and checked: the claimset as EntryLib will show "
                                        "it (its write-up and its record in one page, without the scores), drawn on this "
                                        "machine by entrylib-pages")
    pv.add_argument("file", help="a claimset JSON file, or a submission package (zip or folder)")
    pv.add_argument("--no-open", action="store_true", help="write the page without opening it in a browser")
    pv.add_argument("--checked", metavar="WORDS", help="record that the person who answers for the claimset has checked "
                                                       "the preview drawn of it as it is now, with what they said "
                                                       "(required before submitting; draws nothing)")
    pv.add_argument("--json", action="store_true", help="the page's path as JSON")
    pv.set_defaults(func=_cmd_preview)

    sb = sub.add_parser("submit", help="submit a package or claimset file to the platform (EntryLib); prints the "
                                       "consent link for the guarantor and keeps it in .claimset/submissions/")
    sb.add_argument("source", help="a submission package (zip or folder, from `claimset package`), a claimset JSON "
                                   "file, or an https URL where one is deposited")
    sb.add_argument("--portal", help="the platform (default: $CLAIMSET_PORTAL, else https://entrylib.org)")
    sb.add_argument("--new-entry", action="store_true",
                    help="a new entry with the same title as one of the guarantor's entries, not a duplicate of it")
    sb.add_argument("--json", action="store_true", help="the platform's answer as JSON")
    sb.set_defaults(func=_cmd_submit)

    st = sub.add_parser("status", help="the state of a submission: pending, confirmed, publishing, published, "
                                       "refused or expired")
    st.add_argument("submission", nargs="?", help="the submission's id, as `claimset submit` printed it (sub_...); "
                                                  "by default the latest kept in .claimset/submissions/")
    st.add_argument("--portal", help="the platform (default: $CLAIMSET_PORTAL, else https://entrylib.org)")
    st.add_argument("--json", action="store_true", help="the platform's answer as JSON")
    st.set_defaults(func=_cmd_status)

    cr = sub.add_parser("correct", help="start a new version (a correction) from a published claimset: remove the "
                                        "fields the platform assigns, keep entry.id and record the version it is made "
                                        "from in entry.based_on. A version that answers unresolved review comments is "
                                        "a revision: `claimset revision start`")
    cr.add_argument("file", help="the published claimset JSON file (the current version)")
    cr.add_argument("-o", "--output", required=True, help="write the correction's starting file here")
    cr.add_argument("--no-fetch", action="store_true",
                    help="do not fetch the files of tables held in a file; list them, with where to fetch each")
    cr.set_defaults(func=_cmd_correct)

    mg = sub.add_parser("migrate", help="bring a claimset to the current specification: make the mechanical changes, "
                                        "then report what the new version requires that the file's own did not "
                                        "(must and should change) and what needs judgement; exit 1 while the "
                                        "migrated file has errors")
    mg.add_argument("file", help="path to the claimset JSON file (rewritten in place unless -o is given)")
    mg.add_argument("-o", "--output", help="write the migrated claimset to this file")
    mg.add_argument("--json", action="store_true", help="the report as JSON: changed, must_change, should_change, "
                                                       "to_decide, already")
    mg.set_defaults(func=_cmd_migrate)

    su = sub.add_parser("setup", help="create, attach or adopt study branches (claimset/<study>), checked out "
                                      "at claimset/<study>/")
    su.add_argument("--study", help="the study (default: attach every study branch of the remote)")
    su.add_argument("--title", help="working title, for a new study")
    su.add_argument("--repository", help="URI of the repository, for a new study")
    su.add_argument("--remote", help="the git remote study branches are pushed to (default origin); given for a "
                                      "study kept in desk mode, it starts anchoring it")
    su.add_argument("--desk", action="store_true",
                    help="desk mode, for a new study: the record is committed on its study branch after every "
                         "command but never pushed, so nothing is anchored (no remote needed)")
    su.add_argument("--adopt", action="store_true",
                    help="move a study committed on the code branch (claimset/<study>/) onto its own branch")
    su.add_argument("--by", help="actor recording the move, for --adopt (default: $CLAIMSET_ACTOR)")
    su.add_argument("--ci", action="store_true", help="also write a GitHub workflow that keeps study records out "
                                                       "of pull requests")
    su.set_defaults(func=_cmd_setup)

    sd = sub.add_parser("studies", help="the studies of this repository and their state")
    sd.add_argument("--json", action="store_true")
    sd.set_defaults(func=_cmd_studies)

    tg = sub.add_parser("tag", help="mark the committed version of a claimset with a git tag "
                                    "(claimset/<study>/<name>/v<n>)")
    tg.add_argument("file", help="claimset/<study>/<name>.claimset.json")
    tg.add_argument("-m", "--message", help="tag message")
    tg.set_defaults(func=_cmd_tag)

    _revision.add_parser(sub)
    _bundle.add_parsers(sub)
    from . import agents as _agents
    _agents.add_parsers(sub)
    _lab_cli.add_parser(sub)
    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    return _lab_cli.run(args.func, args)


if __name__ == "__main__":
    sys.exit(main())
