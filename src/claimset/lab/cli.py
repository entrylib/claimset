"""`claimset lab ...` commands (lab record spec §10)."""

import argparse
import json
import os
import re
import shlex
import sys
from pathlib import Path

from .core import (REVISION_RE, Lab, LabError, bind_estimands, duplicate_runs, estimand_matches, file_hash,
                   first_run_notice, is_table_estimand,
                   missing_diagnostics, plan_flags, plan_warnings, rehearsal, uncounted_exclusions, verify)
from . import summary as _summary
from .run import run_command
from .core import report as _report
from . import export as _export
from . import decision as _decision
from . import anchor as _anchor
from . import guard as _guard
from . import protect as _protect
from . import layout as _layout
from . import record as _record
from . import draft as _draft
from . import toollog as _toollog
from .. import validate as _claimset

#: Commands that only read the record: they are allowed anywhere and never commit.
READERS = {"summary", "list", "show", "verify", "verdict", "guard", "studies", "quote", "next"}


def _obtained(value):
    """--obtained's value: none (true), or special_case (lab record §5.4)."""
    if value == "special_case":
        return value
    raise argparse.ArgumentTypeError("--obtained takes no value, or special_case")

def _lab(args):
    return Lab(_layout.find_lab(args.lab, getattr(args, "study", None)))


def _typed(args):
    """The command as typed, without `claimset lab` (lab record §4.8): what the tool log names it by."""
    argv = getattr(args, "typed", None) or sys.argv[1:]
    argv = [a for a in argv]
    if "lab" in argv:
        argv = argv[argv.index("lab") + 1:]
    return " ".join(shlex.quote(a) if (" " in a or not a) else a for a in argv)[:300]


def _noted(args, kind, rule=None):
    """Note in the tool log (§4.8) that the command was refused by a rule, warned of something, or could not anchor.
    Nothing is noted where there is no record yet, and noting never fails the command."""
    try:
        lab = _lab(args)
    except Exception:                               # noqa: BLE001 - no lab to note it in
        return
    _toollog.note(lab, kind, rule, getattr(args, "by", None) or os.environ.get("CLAIMSET_ACTOR"), _typed(args))


def _warn(args, name, text):
    """Show a warning, and note it in the tool log by its name (§4.8)."""
    print(f"claimset: warning: {text}", file=sys.stderr)
    _noted(args, "warning", name)


def _actor(args, required=True):
    by = args.by or os.environ.get("CLAIMSET_ACTOR")
    if required and not by:
        raise LabError("L8", "say who is writing: --by ACTOR or the CLAIMSET_ACTOR environment variable")
    return by


def _clean(body):
    return {k: v for k, v in body.items() if v is not None and v != []}


def _emit(args, event):
    if getattr(args, "json", False):
        print(json.dumps(event, ensure_ascii=False, indent=2))
    elif event.get("supersedes"):
        # a correction is named by its revision (§4.3): PL1.R2, not a new ID people would take for another plan;
        # every command accepts the label
        print(_lab(args).view(_actor(args, required=False)).label(event["id"]))
    else:
        print(event["id"])


# arguments that hold a command line or free text, never a reference to an event
_NOT_REFS = {"command", "words", "why", "text", "reason", "design", "analysis", "definition", "statement", "comment",
             "summary", "basis_text"}


def _resolve_refs(args):
    """Replace each revision label given as an argument (PL1.R2, §4.3) by the event ID it names."""
    def labels(v):
        return [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and REVISION_RE.match(x)]
    if not any(labels(v) for k, v in vars(args).items() if k not in _NOT_REFS):
        return
    st = _view(args)
    for k, v in vars(args).items():
        if k in _NOT_REFS or not labels(v):
            continue
        setattr(args, k, [st.resolve(x) if isinstance(x, str) else x for x in v] if isinstance(v, list)
                else st.resolve(v))


def _auto_anchor(lab, event):
    """Anchor after a plan or a stage event (or after every event, if configured); warn instead of failing. A lab on its study
    branch is committed after the command, and pushed at its anchor points, instead (see run())."""
    cfg = _anchor.anchoring(lab)
    if not cfg or _record.config(lab):
        return
    if event["type"] in ("plan", "stage") or cfg.get("every") == "event":
        try:
            entry = _anchor.anchor(lab)
            print(f"claimset: anchored seq {entry['seq']} at {entry['receipt']['commit'][:12]}", file=sys.stderr)
        except LabError as exc:
            print(f"claimset: WARNING {event['id']} was written but not anchored: {exc.message}", file=sys.stderr)
            _toollog.note(lab, "anchor_failed", by=event.get("by"), command=event.get("type"))


def _write(args, etype, body, by=None):
    lab = _lab(args)
    by = _actor(args) if by is None else by
    if getattr(args, "draft", None):
        return _write_draft(args, lab, etype, body, by)
    event = lab.append(etype, _clean(body), by=by, supersedes=getattr(args, "supersedes", None))
    _emit(args, event)
    _auto_anchor(lab, event)
    return 0


def _write_draft(args, lab, etype, body, by, supersedes=False):
    """Add the event to a draft instead of the record (lab record §3.6)."""
    supersedes = getattr(args, "supersedes", None) if supersedes is False else supersedes
    event, broken = _draft.add(lab, args.draft, etype, _clean(body), by, supersedes)
    if getattr(args, "json", False):
        print(json.dumps(event, ensure_ascii=False, indent=2))
    else:
        print(f"{event['id']} (draft {args.draft}; not recorded)")
    for w in broken:
        _warn(args, "draft_breaks_later", f"the change breaks a later drafted event, {w}")
    print(f"claimset: next: when the draft is complete, show it to the supervisor (claimset lab draft show "
          f"{args.draft}); revise it with --draft {args.draft} --supersedes ID until they agree; then record it with "
          f"their words (claimset lab draft record {args.draft} --on-behalf-of … --words \"…\")",
          file=sys.stderr)
    return 0


# ---------------------------------------------------------------- handlers

def cmd_init(args):
    explicit = args.lab or os.environ.get("CLAIMSET_LAB")
    continues = None
    if getattr(args, "continues", None) or getattr(args, "continues_head", None):
        if not (args.continues and args.continues_head):
            raise LabError("schema", "init: --continues names the earlier record's log, and --continues-head the "
                                     "header hash of its last event; give both")
        continues = {"record": args.continues, "head": args.continues_head}
    if not explicit and args.study and _layout.repo_top() is not None:
        # in a git repository a study lives on its own branch (§3)
        lab, what, notes = _record.setup(args.study, title=args.title, repository=args.repository,
                                         continues=continues)
        print(f"INIT {lab.log_path} (on branch {_record.PREFIX}{args.study})")
        for n in notes:
            print(n)
        return 0
    if explicit:
        root = Path(explicit)
    elif args.study:
        root = _layout.study_dir(args.study) / "lab"
    else:
        raise LabError("layout", "name the study: `claimset lab init --study NAME --title …` creates "
                                 "claimset/NAME/lab (or give the directory with --lab)")
    if args.study:
        _layout.check_name(args.study, "study")
    lab = Lab.create(root, args.title, args.repository, study=args.study, continues=continues)
    print(f"INIT {lab.log_path}")
    top = _layout.studies_top(lab.root)
    if top is not None:
        for name, line in _layout.add_ignores(top):
            print(f"added '{line}' to {name}, so package builds leave the studies out")
    return 0


def cmd_claimset(args):
    """A claimset drawn from the record: a `claimset` event, or a `paper` event in a record begun before v0.24
    (§5.17)."""
    from .core import claimset_event_type
    lab = _lab(args)
    body = {"name": _layout.check_name(args.name, "claimset"), "questions": args.questions, "title": args.title}
    event = lab.append(claimset_event_type(lab.state()), _clean(body), _actor(args), args.supersedes)
    _emit(args, event)
    return 0


def _rel(path, top):
    try:
        return Path(path).resolve().relative_to(top.resolve()).as_posix()
    except ValueError:
        return str(Path(path).resolve())


def cmd_move(args):
    """Move the lab (and files the record names) to a new place, and record the move (§3.4)."""
    import shutil

    lab = _lab(args)
    st = lab.state()
    if any(a not in st.merged and lab.read_side(a) for a in lab.side_logs()):
        raise LabError("move", "merge the open agent and contributor logs before moving the lab")
    study = args.study or st.study
    if args.to:
        dest = Path(args.to)
    elif study:
        dest = _layout.study_dir(study, lab.root) / "lab"
    else:
        raise LabError("move", "give the new place with --to, or the study's name with --study")
    if dest.exists() and any(dest.iterdir()):
        raise LabError("move", f"{dest} exists and is not empty")
    top = _layout.repo_top(lab.root) or Path.cwd()
    moves = []
    for spec in args.also:
        if "=" not in spec:
            raise LabError("move", f"--also '{spec}': use OLD=NEW")
        old, new = spec.split("=", 1)
        if not Path(old).exists():
            raise LabError("move", f"--also: {old} does not exist")
        if Path(new).exists():
            raise LabError("move", f"--also: {new} exists")
        moves.append((Path(old), Path(new)))
    absolute = lambda x: x if x.is_absolute() else Path.cwd() / x
    body = {"from": _rel(lab.root, top), "to": _rel(absolute(dest), top),
            "study": study if study != st.study else None,
            "moved": [{"from": _rel(o, top), "to": _rel(absolute(n), top)}
                      for o, n in moves] or None}
    body = _clean(body)
    by = _actor(args)
    st.check("relocation", st.next_id("relocation"), by, body, None)    # refuse before moving anything
    cfg = _anchor.load_config(lab)
    if cfg.get("anchor") and not cfg["anchor"].get("branch"):
        cfg["anchor"]["branch"] = _anchor.default_branch(lab)      # keep the branch the anchors are on
        _anchor.save_config(lab, cfg)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.rmdir()
    shutil.move(str(lab.root), str(dest))
    done = []
    try:
        for old, new in moves:
            new.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old), str(new))
            done.append((old, new))
        moved = Lab(dest, clock=lab.clock)
        event = moved.append("relocation", body, by)
    except Exception:
        for old, new in reversed(done):
            shutil.move(str(new), str(old))
        shutil.move(str(dest), str(lab.root))
        raise
    _emit(args, event)
    print(f"moved {body['from']} to {body['to']}; commit the move (git add -A) so history follows it",
          file=sys.stderr)
    t = _layout.studies_top(dest)
    if t is not None:
        for name, line in _layout.add_ignores(t):
            print(f"added '{line}' to {name}, so package builds leave the studies out", file=sys.stderr)
    return 0


def _parse_model(spec):
    parts = [p.strip() for p in spec.split("|")]
    if len(parts) < 3:
        raise LabError("schema", f"--model '{spec}': use 'provider|name|version[|identifier]'")
    m = {"provider": parts[0], "name": parts[1], "version": parts[2]}
    if len(parts) > 3 and parts[3]:
        m["identifier"] = parts[3]
    return m


def cmd_actor(args):
    lab = _lab(args)
    st = lab.state()
    if getattr(args, "contributor", None):      # an agent registering in a contributor's open log (§3.7)
        st = lab.view(f"{args.contributor}.AC1")
    new_id = st.next_id("actor")
    by = _actor(args, required=False) or new_id
    if args.words and by == new_id:
        raise LabError("L28", "actor: --words records what a person told the agent registering them; give the "
                              "agent's ID with --by (or $CLAIMSET_ACTOR)")
    models, record_source, system = [_parse_model(m) for m in args.model], args.record_source, None
    if args.kind == "agent":
        if not models and os.environ.get("CLAIMSET_MODEL"):
            # The human set the model in the harness's configuration (§5.2): user_reported, not the agent's word
            models = [_parse_model(os.environ["CLAIMSET_MODEL"])]
            record_source = record_source or "user_reported"
        if args.system:
            parts = [x.strip() for x in args.system.split("|")]
            system = {"name": parts[0], "version": parts[1] if len(parts) > 1 else None,
                      "uri": parts[2] if len(parts) > 2 else None}
        else:
            from .. import agents as _agents
            system = _agents.detect_system()
    elif args.system:
        raise LabError("schema", "actor: --system is the harness an agent runs in; people and organisations have none")
    body = {"kind": args.kind, "name": args.name, "orcid": args.orcid, "models": models or None,
            "system": _clean(system) if system else None, "label": args.label,
            "record_source": record_source, "words": args.words}
    event = lab.append("actor", _clean(body), by=by, supersedes=args.supersedes)
    _emit(args, event)
    return 0


def _held_files(paths, flag="--holdout"):
    out = []
    for h in paths or []:
        if not Path(h).is_file():
            raise LabError("schema", f"{flag} {h}: no such file")
        out.append({"path": h, "hash": file_hash(h)})
    return out or None


def cmd_question(args):
    from .core import STAGES_VERSION, question_stage
    st = _view(args)
    stage = args.stage
    if stage is None and not (st.spec_version is not None and st.spec_version < STAGES_VERSION):
        # a correction keeps the stage its question is in (L38); a new question begins in exploration
        sup = getattr(args, "supersedes", None)
        stage = (question_stage(st, sup) if isinstance(sup, str) and st.get(sup) is not None else None) \
            or "exploration"
    return _write(args, "question", {"text": args.text, "stage": stage,
                                     "holdout": _held_files(args.holdout), "on_behalf_of": args.on_behalf_of,
                                     "words": args.words, "unconfirmed": True if args.unconfirmed else None})


def cmd_stage(args):
    """Move a question from exploration to confirmation, with the supervisor's word (§5.23, L38)."""
    return _write(args, "stage", {"question": args.question, "to": "confirmation", "summary": args.summary,
                                  "on_behalf_of": args.on_behalf_of, "words": args.words})


def _about_from_args(args):
    """A hypothesis's `about` from --subject, --relation, --object, --comparator and --condition, or None."""
    given = [args.subject, args.relation, args.object, args.comparator, args.condition]
    if not any(given):
        return None
    if not args.subject or not args.relation:
        raise LabError("schema", "about: give at least --subject and --relation (and --object, --comparator, "
                                 "--condition where they apply)")
    obj = args.object or []
    return {"subject": args.subject, "relation": args.relation,
            "object": None if not obj else (obj[0] if len(obj) == 1 else obj),
            "comparator": args.comparator, "conditions": list(args.condition or [])}


def _extension(args, name, by=None):
    """Declare an extension the command needs, unless the record has it (§5.22). Returns the record's view."""
    from .. import extensions as _ext
    lab = _lab(args)
    by = _actor(args) if by is None else by
    st = _view(args) if getattr(args, "draft", None) else lab.view(by)
    if name not in st.extensions:
        if getattr(args, "draft", None):
            _write_draft(args, lab, "extension", {"name": name, "version": _ext.latest(name)}, by, None)
            return _view(args)
        if st.owner:
            raise LabError("L30", f"the {name} extension is declared in the main log, before agent logs that use "
                                  f"it start: `claimset lab extension {name}` there, after merging this log")
        version = _ext.latest(name)
        event = lab.append("extension", {"name": name, "version": version}, by=by)
        _emit(args, event)
        st = lab.view(by)
    return st


def cmd_extension(args):
    from .. import extensions as _ext
    version = args.version or _ext.latest(args.name)
    if version is None:
        raise LabError("L30", f"extension: this tool does not know the extension {args.name}; "
                              f"spec/extensions/README.md lists the extensions")
    return _write(args, "extension", {"name": args.name, "version": version})


def _entrylib_search(args, text, kind="hypothesis"):
    """Search EntryLib for what a hypothesis states (claims close to it) or a term names (its published definitions),
    as it is recorded or drafted (§5.4, §5.19, L43), and say what was found: a claim or definition an entry publishes
    is cited, not tested or defined again. Never stops the work: when EntryLib cannot be reached, the record says so.
    `--searched-by-hand` records a person's search instead. $CLAIMSET_SEARCH=off turns the search off (no network, as
    in tests): nothing is recorded."""
    lab = _lab(args)
    if getattr(args, "searched_by_hand", None):
        return {"by": "person", "at": lab.clock(), "query": args.searched_by_hand, "matches": args.found or []}
    if args.found:
        raise LabError("schema", "--found goes with --searched-by-hand: the claims a person's search found")
    from .. import search as _search
    if _search.off():
        return None
    if kind == "term":
        found, query, why = _search.definitions_of(text)
    else:
        found, query, why = _search.nearby(text)
    if query is None:
        return None
    if why:
        print(f"claimset: note: EntryLib could not be searched ({why.split('. ')[0]}); the record says so. Search "
              f"it by hand (https://entrylib.org, or its MCP tool search_claims) and record that search: "
              f"--searched-by-hand \"<words>\" --found <versioned IDs>", file=sys.stderr)
        return {"by": "tool", "at": lab.clock(), "query": query, "unreachable": why.split(". ")[0][:300]}
    if found:
        what = "definition" if kind == "term" else "claim"
        print(f"claimset: EntryLib publishes {len(found)} {what}{'s' if len(found) != 1 else ''} close to this. If "
              f"one states it, cite it instead of {'defining' if kind == 'term' else 'testing'} it again (claimset "
              f"lab capture --cite <ID>, then "
              + ("name the source as the term's --source" if kind == "term"
                 else "name the source as a premise in the status's evidence, or as the hypothesis's basis")
              + f"); if one is close, say how yours differs:", file=sys.stderr)
        for r in found:
            words = r.get("definition") if kind == "term" else r.get("statement")
            print(f"  {r['target']}  {' '.join(str(words or '').split())[:160]}", file=sys.stderr)
    return {"by": "tool", "at": lab.clock(), "query": query, "matches": [r["target"] for r in found]}


def cmd_term(args):
    body = {"term": args.term, "kind": args.kind, "definition": args.definition, "source": args.source,
            "broader": args.broader or None}
    if not args.supersedes:
        body["search"] = _entrylib_search(args, args.term, "term")
    if args.include or args.exclude or args.example:
        body["code"] = _clean({"include": args.include, "exclude": args.exclude, "examples": args.example or None})
    return _write(args, "term", _record_forms(args, "term", _clean(body)))


def cmd_code(args):
    from . import sources as _sources
    lab = _lab(args)
    by = _actor(args)
    st = lab.view(by)
    src = st.latest(args.source) if st.get(args.source) else None
    if src is None or src["type"] != "source":
        raise LabError("L12", f"no source '{args.source}'")
    body = {"source": src["id"], "codes": list(args.codes or []), "unit": args.unit, "pass": args.pass_,
            "memo": args.memo, "withdrawn": True if args.withdraw else None,
            "none_apply": True if args.none else None}
    if args.none:
        if args.codes or args.excerpt or args.withdraw:
            raise LabError("schema", "code --none: the source was read and no code applies: give no codes, excerpt "
                                     "or --withdraw")
        body["codes"] = []
    elif args.withdraw:
        if not args.supersedes:
            raise LabError("schema", "code: --withdraw corrects a coding: give --supersedes CD…")
        body["codes"] = []
    else:
        body["code_versions"] = {c: st.latest(c)["id"] for c in body["codes"] if st.get(c)}
    if args.excerpt:
        sel = _sources.quote(lab, src, args.excerpt)
        if sel["occurrences"] > 1:
            raise LabError("L25", f"code: the words occur {sel['occurrences']} times in {src['id']}; quote enough to "
                                  f"tell them apart")
        body["quote"] = {k: sel[k] for k in ("exact", "prefix", "suffix", "start", "end")}
    return _write(args, "coding", body, by=by)


# ---------------------------------------------------------------- the review extension (review-v0.1.md §2)

def cmd_protocol(args):
    _extension(args, "review")
    body = {"question": args.question, "sources": args.source or None, "include": args.include or None,
            "exclude": args.exclude or None, "period": args.period, "guideline": args.guideline}
    return _write(args, "protocol", body)


def cmd_search(args):
    _extension(args, "review")
    body = {"source": args.in_, "query": args.query, "results": args.results, "at": args.at,
            "protocol": args.protocol}
    return _write(args, "search", body)


def cmd_screen(args):
    from .review import parse_work
    _extension(args, "review")
    body = {"work": parse_work(args.work), "title": args.title, "stage": args.stage, "decision": args.decision,
            "reason": args.reason, "read": args.read, "version": args.version, "source": args.source,
            "searches": args.from_ or None}
    return _write(args, "screening", body)


def cmd_extract(args):
    from . import sources as _sources
    from .review import parse_work
    st = _extension(args, "review")
    body = {"work": parse_work(args.work), "for": args.for_, "against": args.against, "locator": args.locator,
            "source": args.source, "text": args.text}
    if args.quote is not None:
        lab = _lab(args)
        src = st.latest(args.source) if args.source and st.get(args.source) else None
        if src is None or src["type"] != "source":
            raise LabError("review.L4", "extract --quote: give the captured copy it is quoted from (--source SR…)")
        sel = _sources.quote(lab, src, args.quote)
        if sel["occurrences"] > 1:
            raise LabError("review.L4", f"extract: the words occur {sel['occurrences']} times in {src['id']}; quote "
                                        f"enough to tell them apart")
        body["quote"] = {k: sel[k] for k in ("exact", "prefix", "suffix", "start", "end")}
        body["source"] = src["id"]
    return _write(args, "extract", body)


def cmd_hypothesis(args):
    from .core import STAGES_VERSION
    st = _view(args)
    staged = not (st.spec_version is not None and st.spec_version < STAGES_VERSION)
    if staged and args.from_exploration:
        # Lab record v0.25: where a hypothesis comes from is said once, by its basis; its origin follows from it.
        raise LabError("schema", "hypothesis: in a record begun under v0.25 or later, say where a hypothesis comes "
                                 "from with its basis: --basis exploration --prompted-by <the run or result that "
                                 "suggested it>; --from-exploration is for older records")
    body = {"statement": args.statement, "question": args.question,
            "origin": "from_exploration" if args.from_exploration else "a_priori",
            "prompted_by": args.prompted_by}
    if args.independence:
        body["independence"] = args.independence
    if args.basis or args.basis_ref or args.basis_text or args.obtained:
        if not args.basis:
            raise LabError("schema", "hypothesis: --basis-ref, --basis-text and --obtained go with --basis (its kind)")
        body["basis"] = _clean({"kind": args.basis, "ref": args.basis_ref, "text": args.basis_text,
                                "obtained": args.obtained})
    about = _about_from_args(args)
    if about is not None:
        body["about"] = about
    body["search"] = _entrylib_search(args, args.statement)
    return _write(args, "hypothesis", _clean(body))


def cmd_assume(args):
    return _write(args, "assumption", {"statement": args.statement, "category": args.category,
                                       "check": args.check, "check_evidence": args.check_evidence})


def cmd_note(args):
    return _write(args, "note", {"text": args.text, "refers_to": args.refers_to})


def cmd_capture(args):
    from . import sources as _sources
    lab = _lab(args)
    by = _actor(args)
    if args.private and args.public:
        raise LabError("schema", "capture: --private or --public, not both")
    vis = "private" if args.private else "public" if args.public else None
    words = {k: getattr(args, k) for k in ("name", "statement", "term", "definition", "symbol", "short")
             if getattr(args, k, None)}
    if args.cite:
        if args.file or args.fetch or args.supersedes:
            raise LabError("schema", "capture --cite takes the versioned ID alone (and, without the network, the "
                                     "words as published), no file")
        event = _sources.cite(lab, by, args.cite, words=words or None)
        _emit(args, event)
        kind = "claim" if "#C" in args.cite else "definition"
        eid = event["id"]
        step = (f"name {eid} as a premise of the hypothesis that rests on it (claimset lab status … --evidence {eid}), "
                f"or as its basis (--basis literature --basis-ref {eid})" if kind == "claim" else
                f'record the term as the entry defines it: claimset lab term "<term>" --kind <kind> --source {eid}')
        print(f"claimset: next: {step}; export cites it as published, by its versioned ID", file=sys.stderr)
        _auto_anchor(lab, event)
        return 0
    if words:
        raise LabError("schema", "capture: --name, --statement, --term, --definition, --symbol and --short go with "
                                 "--cite")
    if args.supersedes and not args.file and not args.fetch:
        rights = None
        if args.licence or args.terms or args.own:
            rights = {k: v for k, v in (("holder", "study" if args.own else "third_party"), ("licence", args.licence),
                                        ("terms", args.terms)) if v}
        event = _sources.correct(lab, by, args.supersedes, uri=args.uri, method=args.method,
                                 retrieved_at=args.retrieved_at, title=args.title, format=args.format,
                                 visibility=vis, rights=rights, archive_uri=args.archive_uri, venue=args.venue,
                                 published_at=args.published_at, description=args.description,
                                 author=args.author, author_as_given=args.author_as_given)
        _emit(args, event)
        _auto_anchor(lab, event)
        return 0
    if args.supersedes:
        raise LabError("schema", "capture --supersedes corrects a source's description, with the same files: give "
                                 "no file; a page captured again is a new source (§5.20)")
    event = _sources.capture(lab, by, file=args.file, url=args.uri, fetch_url=args.fetch, method=args.method,
                             retrieved_at=args.retrieved_at, title=args.title, fmt=args.format, text=args.text,
                             visibility=vis, holder="study" if args.own else "third_party", licence=args.licence,
                             terms=args.terms, archive_uri=args.archive_uri, venue=args.venue,
                             published_at=args.published_at, description=args.description,
                             author=args.author, author_as_given=args.author_as_given)
    _emit(args, event)
    b = event["body"]
    if b.get("uri") and not b.get("archive_uri") and (b.get("rights") or {}).get("holder") == "third_party":
        print(f"claimset: note: {event['id']} has no archived copy; a claimset cites a web page with one "
              f"(a web archive snapshot): save one and give --archive-uri when you correct it, or before export",
              file=sys.stderr)
    _auto_anchor(lab, event)
    return 0


def cmd_quote(args):
    from . import sources as _sources
    st = _view(args)
    src = st.latest(args.source) if st.get(args.source) else None
    if src is None or src["type"] != "source":
        raise LabError("L12", f"no source '{args.source}'")
    sel = _sources.quote(_lab(args), src, args.words)
    print(json.dumps(sel, ensure_ascii=False, indent=None if args.json else 2))
    if sel["occurrences"] > 1 and not args.json:
        print(f"claimset: warning: the words occur {sel['occurrences']} times in {src['id']}; the first is given, "
              f"so quote enough to tell them apart", file=sys.stderr)
    return 0


def _alternative(v):
    option, sep, reason = v.partition("|")
    if not sep or not option.strip() or not reason.strip():
        raise argparse.ArgumentTypeError(f"'{v}': give OPTION|REASON, the option not chosen and why, e.g. "
                                         f"\"squared error|it is minimised by the mean, not the median\"")
    return {"option": option.strip(), "reason": reason.strip()}


def cmd_decide(args):
    body = {"text": args.text, "prompted_by": args.prompted_by, "affects": args.affects}
    if args.basis_ref or args.basis_text:
        if not args.basis:
            raise LabError("schema", "decide: --basis-ref and --basis-text go with --basis (its kind)")
    if args.basis:
        body["basis"] = _clean({"kind": args.basis, "ref": args.basis_ref, "text": args.basis_text})
    for k in ("statement", "alternatives", "premises"):
        v = getattr(args, k)
        if v:
            body[k] = list(v) if isinstance(v, list) else v
    return _write(args, "decision", body)


def cmd_void(args):
    """A decided plan made void, repeated by a later plan (lab record §5.7.4, *Void plans*; §5.11; rule L37)."""
    void = {"plan": args.plan, "repeated_by": args.repeated_by, "defects": list(args.defect)}
    if args.analysis_reworded:
        void["analysis_reworded"] = True
    return _write(args, "decision", {"text": args.why, "affects": [args.plan, args.repeated_by],
                                     "void": void,
                                     "on_behalf_of": args.on_behalf_of, "words": args.words})


def _moved_pair(v):
    hyp, sep, src = v.partition("=")
    if not sep or not hyp.strip() or not src.strip():
        raise argparse.ArgumentTypeError(f"'{v}': give HYPOTHESIS=SOURCE, e.g. H1=SR9 (the source that captured the "
                                         f"claim of the other entry, capture --cite)")
    return {"hypothesis": hyp.strip(), "claim": src.strip()}


def cmd_moved(args):
    """Formal results moved to another study, whose entry states them (lab record §5.7.4, *Moved results*; §5.11;
    rule L46)."""
    return _write(args, "decision", {"text": args.why,
                                     "affects": [m["hypothesis"] for m in args.moved],
                                     "moved": list(args.moved),
                                     "on_behalf_of": args.on_behalf_of, "words": args.words})


def cmd_status(args):
    body = {"target": args.target, "to": args.to, "rationale": args.why, "evidence": args.evidence,
            "revised_to": args.revised_to, "plan": args.plan, "rule": args.rule}
    if args.proof is not None:
        body["proof"] = _proof_from(args.proof, args.source)
        body.update(on_behalf_of=args.on_behalf_of, words=args.words)
    elif args.source is not None or args.on_behalf_of is not None or args.words is not None:
        raise LabError("schema", "status: --source, --on-behalf-of and --words go with --proof")
    return _write(args, "status", body)


def _proof_from(path, source):
    """The proof a status carries (lab record §5.5, *Proofs*), read from a JSON file: `{foundation, steps}` or
    `{foundation, proof_artefact, checker}`. `source`: the captured derivation the steps restate."""
    try:
        proof = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise LabError("schema", f"status: cannot read the proof from {path} ({e}); it is a JSON file "
                                 f"{{\"foundation\": …, \"steps\": [{{\"id\", \"statement\", \"by\", \"rule\"}}]}}")
    if isinstance(proof, dict) and source is not None:
        proof = dict(proof, source=source)
    return proof


def cmd_check(args):
    return _write(args, "check", {"target": args.target, "outcome": args.outcome, "extent": args.extent,
                                  "notes": args.notes, "resolution": args.resolution,
                                  "on_behalf_of": args.on_behalf_of, "words": args.words})


def cmd_artefact(args):
    h = args.hash
    p = Path(args.path_or_uri)
    if h is None and p.is_file():
        h = file_hash(p)
    return _write(args, "artefact", {"kind": args.kind, "path_or_uri": args.path_or_uri, "hash": h,
                                     "licence": args.licence, "description": args.description})


RESULT_REF_RE = re.compile(r"^((?:[A-Za-z0-9-]+\.)?(?:RN\d+\.\d+|RS\d+))(?::([a-z_.]+))?$")


def _from_result(args, spec, estimand=False):
    """A quantity or an estimand given as a result of the record (`RN4.3`, a row of a run's results file, or `RS12`,
    a result event of a record begun before v0.23), with an optional field (`RN4.3:interval.upper`): the result's
    variable and conditions, and for an estimand its statistic, copied (lab record §5.7.3, as amended on 2026-12-10).
    Any other text is returned as it is."""
    m = RESULT_REF_RE.match(spec.strip()) if isinstance(spec, str) else None
    if not m:
        return spec
    st = _view(args)
    hit = st.get(m.group(1))
    if hit is None:
        hit = next((r for rs in st.results_of.values() for r in rs if r.get("id") == m.group(1)), None)
    if hit is None or not isinstance(hit.get("body"), dict):
        raise LabError("L12", f"no result '{m.group(1)}': name a result of the record (RN4.3, the third row of RN4's "
                              f"results), as `claimset lab show RN4` lists them")
    b = hit["body"]
    out = {"variable": _decision.observed(b)}
    if isinstance(b.get("conditions"), dict) and b["conditions"]:
        out["conditions"] = dict(b["conditions"])
    if estimand and b.get("statistic") is not None:
        out["statistic"] = b["statistic"]
    if m.group(2):
        out["field"] = m.group(2)
    return out


def _json_or_text(v):
    try:
        return json.loads(v)
    except json.JSONDecodeError:
        return v


def _resolution_test(comment, reviews):
    """The current resolution test of a review comment, from review and re-review files (revision spec §6.3): the
    latest replacement or accepted test given in a verdict, or the comment's own test."""
    m = re.match(r"^(\S+@v[1-9]\d*)/(RV[1-9]\d*)\.(c[1-9]\d*)$", comment)
    if not m:
        raise LabError("schema", f"--comment {comment}: give the comment's global ID, <claimset>@v<n>/RV<k>.c<m>")
    test = None
    for path in reviews:
        try:
            doc = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise LabError("schema", f"--review {path}: {exc}") from None
        if not isinstance(doc, dict):
            raise LabError("schema", f"--review {path}: not a review")
        target = (doc.get("target") or {}).get("version") if isinstance(doc.get("target"), dict) else None
        if doc.get("id") == m.group(2) and target == m.group(1):
            for c in doc.get("comments") or []:
                if isinstance(c, dict) and c.get("id") == m.group(3) and test is None:
                    test = c.get("resolution_test")
        for v in doc.get("verdicts") or []:
            if isinstance(v, dict) and v.get("comment") == comment:
                test = v.get("accepted_test") or v.get("replacement_test") or test
    if not isinstance(test, dict):
        raise LabError("schema", f"--comment {comment}: no resolution test for it in "
                                 f"{', '.join(reviews) or 'the review files given (--review)'}")
    if test.get("framework") == "documentary" or not test.get("quantities"):
        raise LabError("schema", f"--comment {comment}: its resolution test is decided by text, not computed from "
                                 f"results; answer it in the response rather than with a planned test")
    return test


RULE_FOR_RE = re.compile(r"^\s*(H\d+)\s*:\s*(.+)$", re.S)


def _decision_from_args(args):
    """The decision rule from --decision FILE, overridden by the individual options."""
    d = {}
    if args.decision:
        try:
            d = json.loads(Path(args.decision).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise LabError("schema", f"--decision {args.decision}: {exc}") from None
        if not isinstance(d, dict):
            raise LabError("schema", f"--decision {args.decision} must hold a JSON object")
    if args.framework:
        d["framework"] = args.framework
    for p in args.parameter:
        k, v = _parse_param(p)
        d.setdefault("parameters", {})[k] = v
    for q in args.quantity:
        if "=" not in q:
            raise LabError("schema", f"--quantity '{q}': use name=\"quantity text\" or name='{{json}}'")
        name, spec = q.split("=", 1)
        spec = _from_result(args, _json_or_text(spec))
        d.setdefault("quantities", {})[name] = spec if isinstance(spec, dict) else {"variable": str(spec)}
    for outcome, given in (("supported", args.supported), ("not_supported", args.not_supported)):
        for text in given or []:
            m = RULE_FOR_RE.match(text)
            if m:                       # "H1: expression": that hypothesis's rule (v0.16)
                d.setdefault("rules", {}).setdefault(m.group(1), {})[outcome] = m.group(2).strip()
            else:
                d[outcome] = text
    return d or None


def _record_forms(args, etype, body):
    """The body in the record's forms, declaring the extensions it needs first (core.record_forms)."""
    from .core import record_forms
    body, needs = record_forms(_view(args), etype, body)
    for name in sorted(needs):
        _extension(args, name)
    return body


def _choices(given):
    """--choice "WHAT|CHOICE|SOURCE[|REF]" (§5.7, `choices`): where each choice of the design came from."""
    out = []
    for text in given or []:
        parts = [p.strip() for p in text.split("|")]
        if len(parts) not in (3, 4) or not all(parts[:3]):
            raise LabError("schema", f"--choice '{text}': use \"WHAT|CHOICE|SOURCE\" or \"WHAT|CHOICE|SOURCE|REF\", "
                                     f"e.g. \"measure|RMSSE|good-practice|study-planning/prediction/evaluation#mean-forecasts\"")
        c = {"what": parts[0], "choice": parts[1], "source": parts[2]}
        if len(parts) == 4 and parts[3]:
            c["ref"] = parts[3]
        out.append(c)
    return out


#: What `plan --repeat-of` copies from the plan it repeats: what rule L37 compares (lab record §5.7.4, *Void plans*).
REPEAT_COPIED = ("kind", "hypotheses", "question", "estimands", "analysis", "decision", "runs", "data", "holdout",
                 "exclusions", "diagnostics", "criterion", "ext", "setup")


def _repeat_of(args):
    """The fields a repeat copies from the decided plan it repeats (`plan --repeat-of`), refusing options that would
    set them anew."""
    given = [o for o, v in (("--kind", args.kind), ("--hypotheses", args.hypotheses), ("--question", args.question),
                            ("--estimand", args.estimand), ("--analysis", args.analysis),
                            ("--decision", args.decision), ("--framework", args.framework),
                            ("--parameter", args.parameter), ("--quantity", args.quantity),
                            ("--supported", args.supported), ("--not-supported", args.not_supported),
                            ("--runs", args.runs), ("--data", args.data), ("--holdout", args.holdout),
                            ("--exclusion", args.exclusion), ("--diagnostic", args.diagnostic),
                            ("--criterion", args.criterion), ("--comment", args.comment),
                            *((f"--{role}", getattr(args, role)) for role in _claimset.SETUP_ROLES)) if v]
    if given:
        raise LabError("schema", f"plan --repeat-of copies what a repeat keeps from {args.repeat_of}; leave out "
                                 f"{', '.join(given)}. Give the design (and choices) anew. A test of other parts, or "
                                 f"by another analysis or rule, is a new plan, not a repeat")
    st = _view(args)
    if st.get(args.repeat_of) is None or st.get(args.repeat_of).get("type") != "plan":
        raise LabError("L12", f"plan --repeat-of: no plan '{args.repeat_of}'")
    decided = st.deciding_runs(args.repeat_of)
    if decided is None and not st.stopped_runs(args.repeat_of):
        raise LabError("L37", f"plan --repeat-of: {st.label(args.repeat_of)} is not decided; a repeat is planned "
                              f"after the runs whose defect it repeats, or as soon as one of them failed without "
                              f"writing a result")
    pv = decided[0] if decided else st.plan_rule_version(args.repeat_of)
    return {f: pv["body"].get(f) for f in REPEAT_COPIED if pv["body"].get(f) not in (None, [], {})}


def cmd_plan(args):
    from .run import code_version

    copied = _repeat_of(args) if args.repeat_of else None
    if copied is not None:
        args.kind = copied["kind"]
    if not args.kind:
        raise LabError("schema", "plan: --kind is required (confirmatory, estimation or exploratory)")
    if copied is None and not args.analysis:
        raise LabError("schema", "plan: --analysis is required (except with --repeat-of)")

    data = [{"description": d, "hash": file_hash(d)} if Path(d).is_file() else {"description": d}
            for d in args.data]
    holdout = []
    for h in args.holdout:
        if not Path(h).is_file():
            raise LabError("schema", f"--holdout {h}: no such file")
        holdout.append({"path": h, "hash": file_hash(h)})
    addresses = list(args.addresses or [])
    decision = _decision_from_args(args)
    design = args.design
    if args.comment:
        if decision is not None:
            raise LabError("schema", "--comment takes the decision rule from the comment's resolution test; leave out "
                                     "--framework, --parameter, --quantity, --supported, --not-supported and --decision")
        test = _resolution_test(args.comment, args.review)
        decision = {"framework": test["framework"], "parameters": test.get("parameters") or {},
                    "quantities": test["quantities"], "supported": test.get("withdrawn"),
                    "not_supported": test.get("upheld")}
        design = design or test.get("procedure")
        addresses = [args.comment] + [a for a in addresses if a != args.comment]
    if not design:
        raise LabError("schema", "plan: --design is required (with --comment it defaults to the test's procedure)")
    exclusions = []
    for x in args.exclusion:
        if "=" not in x:
            raise LabError("schema", f"--exclusion '{x}': use name=\"rule\", e.g. edge=\"models within 1e-8 of the "
                                     f"boundary\"")
        name, rule = x.split("=", 1)
        exclusions.append({"name": name.strip(), "rule": rule.strip()})
    commit, dirty = code_version(os.getcwd(), _lab(args).root)
    setup = {role: list(getattr(args, role)) for role in ("studied", "cases", "procedure", "lens", "context")
             if getattr(args, role)}
    estimands = {}
    for q in args.estimand:
        if "=" not in q:
            raise LabError("schema", f"--estimand '{q}': use name=\"variable\" or name='{{json}}'")
        name, spec = q.split("=", 1)
        spec = _from_result(args, _json_or_text(spec), estimand=True)
        estimands[name.strip()] = spec if isinstance(spec, dict) else {"variable": str(spec)}
    if estimands and args.kind != "estimation":
        raise LabError("schema", "--estimand is for estimation plans (--kind estimation); a confirmatory plan binds "
                                 "results with --quantity")
    body = {"kind": args.kind, "hypotheses": args.hypotheses or None if args.kind == "estimation" else args.hypotheses,
            "question": args.question, "estimands": estimands or None, "diagnostics": args.diagnostic or None,
            "design": design, "analysis": args.analysis,
            "setup": setup or None,
            "new_data": args.new_data, "exclusions": exclusions or None, "addresses": addresses or None,
            "choices": _choices(args.choice) or None,
            "decision": decision, "requires_approval": True if args.requires_approval else None,
            "runs": args.runs, "criterion": args.criterion, "data": data, "holdout": holdout,
            "code_version": commit, "dirty": dirty if commit is not None else None}
    if copied is not None:                          # the repeat keeps what L37 compares, word for word
        body.update({f: None for f in REPEAT_COPIED})
        body.update(copied)
    body = _record_forms(args, "plan", body)
    warnings = plan_warnings(_view(args), body)
    for name, q in estimands.items():               # what an estimand will bind (§5.7.8, as amended 2026-11-16)
        if isinstance(q, dict) and not q.get("conditions") and "table" not in q:
            warnings.append(f"estimand {name} names no conditions: if the runs give several results of "
                            f"{q.get('variable')!r} (one per setting of a grid), it reports all of them as a table; "
                            f"give conditions to estimate one value, or say so with "
                            f"--estimand '{name}={{\"variable\": \"{q.get('variable')}\", \"table\": true}}'")
    code = _write(args, "plan", body)
    for w in warnings:
        _warn(args, "plan", w)
    if code == 0 and getattr(args, "supersedes", None) and not getattr(args, "draft", None):
        from .core import deciding_note             # a correction gives no new deciding runs (§5.7.2)
        note = deciding_note(_view(args), args.supersedes, correcting=True)
        if note:
            print(f"claimset: notice: {note}", file=sys.stderr)
    return code


def cmd_verdict(args):
    st = _view(args)
    plan = st.get(args.plan)
    if plan is None or plan["type"] != "plan":
        raise LabError("L12", f"no plan '{args.plan}'")
    d = st.deciding_runs(args.plan)
    pv = st.plan_rule_version(args.plan)
    if pv is not None and pv["body"].get("kind") == "estimation":
        return _estimate(args, st, pv, d)
    if pv is None or "decision" not in pv["body"]:
        raise LabError("schema", f"{args.plan} has no decision rule")
    rule = pv["body"]["decision"]
    runs = st.plan_runs.get(st.root(args.plan), [])
    hyps = [h for h in pv["body"].get("hypotheses") or [] if isinstance(h, str)]
    out = {"plan": pv["id"], "plan_label": st.label(pv["id"]), "framework": rule.get("framework"), "decided": bool(d),
           "deciding_runs": [r["id"] for r in d[1]] if d else [r["id"] for r in runs],
           "runs_needed": pv["body"].get("runs", 1)}

    def one(eff):
        x = {"framework": eff.get("framework"), "supported": eff.get("supported"),
             "not_supported": eff.get("not_supported")}
        if d and _decision.computed(eff):
            x.update(_decision.verdict(eff, [[e["body"] for e in st.results_of.get(r["id"], [])] for r in d[1]]))
        elif d:
            x["verdict"] = None
            x["note"] = "text rules: judge which rule the evidence meets and record it with --rule"
        return x
    if _decision.per_hypothesis(rule):
        out["hypotheses"] = {h: one(_decision.effective(rule, h, st.same_hypothesis)) for h in hyps}
    else:
        out.update(one(rule))
    if d:
        unclear = []
        out["flags"] = plan_flags(st, d[0], d[1], lab=_lab(args), notes=unclear)
        out["warnings"] = unclear + _verdict_warnings(st, d)
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    parts = list(out["hypotheses"].items()) if "hypotheses" in out else [(None, out)]
    for h, x in parts:
        head = f"{out['plan_label']} {h}" if h else out["plan_label"]
        print(f"{head} ({x['framework']}): supported if {x['supported']}; "
              f"not_supported if {x['not_supported']}; otherwise inconclusive")
    if not d:
        print(f"Not decided yet: {len(runs)} of {out['runs_needed']} deciding runs "
              f"({', '.join(out['deciding_runs']) or 'none'}).")
        return 0
    print(f"Deciding runs: {', '.join(out['deciding_runs'])}")
    for h, x in parts:
        lead = f"{h}: " if h else ""
        for k, v in (x.get("values") or {}).items():
            print(f"  {lead}{k} = {v}")
        for p in x.get("problems") or []:
            print(f"  {lead}problem: {p}")
        print(f"{lead}Verdict: {x['verdict']}" if x.get("verdict") else f"{lead}{x['note']}")
    for f in out.get("flags") or []:
        print(f"  flag: {f.replace('_', ' ')}")
    for w in out.get("warnings") or []:
        print(f"  warning: {w}")
    return 0


def _verdict_warnings(st, d):
    return ([f"exclusion '{x}': no deciding run reports how many units it excluded (a result whose quantity contains "
             f"\"excluded\" or the exclusion's name)" for x in uncounted_exclusions(st, d[0], d[1])]
            + [f"diagnostic '{name}': {run} reports no result of this variable, which the plan requires"
               for run, name in missing_diagnostics(st, d[0], d[1])])


def _estimate(args, st, pv, d):
    """`lab verdict` for an estimation plan (§5.7.8): the values its estimands bind, with no verdict."""
    runs = st.plan_runs.get(st.root(pv["id"]), [])
    out = {"plan": pv["id"], "kind": "estimation", "decided": bool(d),
           "deciding_runs": [r["id"] for r in d[1]] if d else [r["id"] for r in runs],
           "runs_needed": pv["body"].get("runs", 1), "estimands": {}}
    if d:
        matches = estimand_matches(st, d[0], d[1])
        for name, (res, value) in bind_estimands(st, d[0], d[1]).items():
            q = (d[0]["body"].get("estimands") or {}).get(name)
            if is_table_estimand(q, matches.get(name, [])):
                out["estimands"][name] = {"table": [r["id"] for r in matches.get(name, [])]}
                continue
            out["estimands"][name] = {"result": res["id"] if res else None, "value": value}
        unclear = []
        out["flags"] = plan_flags(st, d[0], d[1], lab=_lab(args), notes=unclear)
        out["warnings"] = unclear + _verdict_warnings(st, d)
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    print(f"{out['plan']} (estimation): estimates {', '.join(sorted(pv['body'].get('estimands') or {}))}; no "
          f"decision rule, so no verdict: the values are reported as a planned estimate")
    if not d:
        print(f"Not done yet: {len(runs)} of {out['runs_needed']} deciding runs "
              f"({', '.join(out['deciding_runs']) or 'none'}).")
        return 0
    print(f"Deciding runs: {', '.join(out['deciding_runs'])}")
    for name, x in out["estimands"].items():
        if "table" in x:
            print(f"  {name}: a table of {len(x['table'])} results" if x["table"] else
                  f"  {name}: a table estimand, not obtained (no result of the deciding runs matches it)")
            continue
        print(f"  {name} = {x['value']} ({x['result']})" if x["result"] else
              f"  {name}: not obtained (no single result of the deciding runs holds it)")
    for f in out.get("flags") or []:
        print(f"  flag: {f.replace('_', ' ')}")
    for w in out.get("warnings") or []:
        print(f"  warning: {w}")
    return 0


def cmd_approve(args):
    st = _view(args)
    t = st.get(args.target)
    if t is not None and t["type"] == "plan" and args.target != st.root(args.target) \
            and st.latest(args.target)["id"] != args.target:
        latest = st.latest(args.target)["id"]
        raise LabError("ref", f"{st.label(args.target)} is not the plan's latest revision: {st.label(latest)} is. "
                              f"Approve the revision the supervisor was shown; an approval counts for the revisions "
                              f"written before it")
    return _write(args, "approval", {"target": args.target, "comment": args.comment,
                                     "on_behalf_of": args.on_behalf_of, "words": args.words})


def cmd_deviate(args):
    return _write(args, "deviation", {"plan": args.plan, "run": args.run, "text": args.text,
                                      "reason": args.reason})


def _parse_param(p):
    if "=" not in p:
        raise LabError("schema", f"--param '{p}': use name=value")
    k, v = p.split("=", 1)
    try:
        v = json.loads(v)
    except json.JSONDecodeError:
        pass
    return k, v


def cmd_count(args):
    """A run of the qualitative extension's counter (qualitative §2.4): the plan's counts, or one exploratory count
    from the options."""
    from .run import count_run
    lab = _lab(args)
    by = _actor(args)
    counts = None
    if not args.plan:
        if not args.codes:
            raise LabError("schema", "count: give --plan, or --codes (with --unit, --distinct-by, --where) for an "
                                     "exploratory count")
        spec = {"codes": args.codes, "match": args.match, "unit": args.unit, "distinct_by": args.distinct_by,
                "where": dict(_parse_param(w) for w in args.where) or None}
        counts = {args.name: {k: v for k, v in spec.items() if v is not None}}
    out = count_run(lab, by, plan=args.plan, counts=counts, echo=not args.json)
    run = out["run"]
    if args.json:
        print(json.dumps({"run": run, "results": out["results"], "problems": out["problems"]},
                         ensure_ascii=False, indent=2))
    print(f"claimset: recorded {run['id']} ({run['body']['label']}, {run['body']['exit_status']})"
          + ("; results " + " ".join(r["id"] for r in out["results"]) if out["results"] else ""), file=sys.stderr)
    for p in out["problems"]:
        print(f"claimset: results.json {p}", file=sys.stderr)
    cfg = _anchor.anchoring(lab)
    if cfg and cfg.get("every") == "event":
        _auto_anchor(lab, out["results"][-1] if out["results"] else run)
    code = out["exit_code"]
    return 1 if code is None else (code if code >= 0 else 1)


def cmd_run(args):
    argv = list(args.command)
    if argv and argv[0] == "--":
        argv = argv[1:]
    lab = _lab(args)
    if args.rehearse and not args.plan:
        raise LabError("schema", "run --rehearse: name the plan it rehearses (--plan PL2)")
    out = run_command(lab, _actor(args), argv, plan=args.plan, exploratory=args.exploratory or args.rehearse,
                      parameters=dict(_parse_param(p) for p in args.param) or None,
                      seeds=args.seed or None, data=args.data or None)
    run = out["run"]
    if args.json:
        print(json.dumps({"run": run, "results": out["results"], "problems": out["problems"]},
                         ensure_ascii=False, indent=2))
    msg = (f"claimset: recorded {run['id']} ({run['body']['label']}, {run['body']['exit_status']}, "
           f"exit code {out['exit_code']})")
    if out["results"] and not out.get("rows"):
        msg += "; results " + " ".join(r["id"] for r in out["results"])
    if out.get("rows"):
        path = run["body"]["results"]["path"]
        msg += (f"; {out['rows']} results in runs/{run['id']}/{path} "
                f"({run['id']}.1 to {run['id']}.{out['rows']})")
    print(msg, file=sys.stderr)
    for p in out["problems"]:
        print(f"claimset: results.json {p}", file=sys.stderr)
    if out.get("compressed"):
        print(f"claimset: compressed {', '.join(out['compressed'])} (over 1 MB of text) to .gz in "
              f"runs/{run['id']}/; read them with zcat, or pandas and R as they are", file=sys.stderr)
    for path in out.get("large") or []:
        _warn(args, "large_output", f"runs/{run['id']}/{path} is over 50 MB even compressed: more than a package "
              f"carries, and heavy for the study branch; have the script write less (fewer rows or columns, or "
              f"Parquet) and run it again")
    if run["body"].get("dirty"):                # what made it dirty: recorded, never refused (§5.9)
        from .run import uncommitted
        files = uncommitted(os.getcwd(), lab.root)
        named = ", ".join(files[:8]) + (f" and {len(files) - 8} more" if len(files) > 8 else "")
        print(f"claimset: {run['id']} ran with uncommitted changes{' in ' + named if named else ''}: recorded "
              f"(dirty), not refused. " + ("A deciding run so made is flagged code_changed_after_plan: commit the "
                                           "code first. " if run["body"]["label"] == "confirmatory" else "")
              + "A file the scripts write belongs in .gitignore, and is then not a change", file=sys.stderr)
    if args.plan and run["body"]["label"] == "exploratory":          # a rehearsal of the plan (§5.7.2)
        problems, values = rehearsal(lab.view(_actor(args)), args.plan, run)
        shown = "; ".join(f"{k} = {v}" for k, v in values.items())
        if problems:
            print(f"claimset: rehearsal of {args.plan}: a deciding run like {run['id']} would not decide it: "
                  + "; ".join(problems) + (f" (bound: {shown})" if shown else "")
                  + ". Fix the script or the plan before its deciding run", file=sys.stderr)
        elif values or run["body"].get("exit_status") == "success":
            print(f"claimset: rehearsal of {args.plan}: ready; a deciding run like {run['id']} can be decided"
                  + (f" (bound on this run's data: {shown})" if shown else ""), file=sys.stderr)
    notice = first_run_notice(lab.view(_actor(args)), run)
    if notice:
        print(f"claimset: notice: {notice}", file=sys.stderr)
    dup = duplicate_runs(lab.view(_actor(args)), run) if run["body"]["label"] == "confirmatory" else []
    if dup:
        _warn(args, "repeated_run", f"{run['id']} repeats {', '.join(dup)} (same command, code version, seeds and "
              f"parameters under another plan); one plan can name several hypotheses, so one run can decide "
              f"them all")
    cfg = _anchor.anchoring(lab)
    if cfg and cfg.get("every") == "event":
        _auto_anchor(lab, out["results"][-1] if out["results"] else run)
    code = out["exit_code"]
    return 1 if code is None else (code if code >= 0 else 1)


def _view(args):
    """The state the current actor sees: its open agent log on top of the main log, or the main log; with --draft,
    the draft's events on top of that, as if recorded (lab record §3.6)."""
    if getattr(args, "draft", None):
        lab = _lab(args)
        return _draft.simulate(lab, _draft.load(lab, args.draft, must_exist=False), _actor(args, required=False))[0]
    return _lab(args).view(_actor(args, required=False))


def cmd_show(args):
    st = _view(args)
    e = st.get(args.id)
    if e is None:
        raise LabError("L12", f"no event '{args.id}'")
    chain = st.chain(args.id)
    # a root ID means the latest revision; any other ID (or a label, PL1.R2) names that revision (§4.3)
    shown = st.latest(args.id) if args.id == chain[0] else e
    out = {"event": shown, "revision": st.label(shown["id"]), "correction_chain": chain if len(chain) > 1 else []}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_list(args):
    st = _view(args)
    events = st.events
    if args.type:
        events = [e for e in events if e["type"] == args.type]
    if args.last:
        events = events[-args.last:]
    if args.json:
        print(json.dumps(events, ensure_ascii=False, indent=2))
    else:
        for e in events:
            print(_summary.list_line(e, st.label(e["id"])))
    return 0


def cmd_anchor(args):
    lab = _lab(args)
    cfg = _anchor.load_config(lab)
    if args.git or args.remote or args.branch or args.every:
        current = cfg.get("anchor") or {}
        cfg["anchor"] = {"service": "git_remote",
                         "remote": args.remote or current.get("remote", "origin"),
                         "branch": args.branch or current.get("branch", _anchor.DEFAULT_BRANCH),
                         "every": args.every or current.get("every", "plan")}
        _anchor.save_config(lab, cfg)
    entry = _anchor.anchor(lab)
    if args.json:
        print(json.dumps(entry, indent=2))
    else:
        r = entry["receipt"]
        print(f"anchored seq {entry['seq']} at {r['remote']}/{r['branch']} {r['commit'][:12]}")
    return 0


def cmd_guard(args):
    if args.print_config:
        from .. import agents as _agents
        config = _agents.hook_config(args.agent, _guard.guard_command())
        for path, content in config.items():
            if len(config) > 1 or args.agent != "claude":
                print(f"# {path}")                       # Claude Code's: the JSON alone, as before
            print(json.dumps(content, indent=2) if isinstance(content, dict) else content)
        if not config:
            print(f"{_agents.harness(args.agent).name} runs no command before a tool call: it has no guard",
                  file=sys.stderr)
            return 1
        return 0
    return _guard.main_hook(sys.stdin, sys.stderr, agent=args.agent, stdout=sys.stdout)


def cmd_protect(args):
    out = _protect.protect(_lab(args), undo=args.undo)
    for line in out["messages"]:
        print(line)
    return 0 if out["ok"] else 1


def cmd_view(args):
    """The reading view of the record, or the trail of a hypothesis or of an exported claim (lab record §11)."""
    from . import view as _view
    lab = _lab(args)
    events = lab.read()
    if args.claim:
        given = args.claimset or None
        path = Path(given) if given and (given.endswith(".json") or Path(given).is_file()) else None
        if path is None:
            st = lab.state()
            name = given or (next(iter(st.claimsets.values()))["body"].get("name") if len(st.claimsets) == 1
                             else st.study)
            path = lab.root.parent / f"{name}.claimset.json"
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        text = _view.claim_trail(events, doc, args.claim)
        if text is None:
            raise LabError("view", f"{args.claim} of {path} names no hypothesis of the record (hypothesis.lab_event)")
    elif args.hypothesis:
        try:
            text = _view.trail(events, args.hypothesis)
        except KeyError:
            raise LabError("view", f"no event {args.hypothesis} in the record") from None
    else:
        text = _view.render(events)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"claimset: wrote {args.output} ({len(text.encode('utf-8')):,} bytes)", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


def cmd_contribute(args):
    """Open a contributor's log (lab record §3.7). Run by the person, in a terminal of their own."""
    from .. import agents as _agents
    harness = _agents.detect()
    if harness is not None:
        raise LabError("harness", f"`claimset lab contribute` registers you, a person, and runs inside {harness.name}, "
                                  f"where an agent writes as itself (lab record §4.6): run it in a terminal of your "
                                  f"own, outside {harness.name}")
    lab = _lab(args)
    log, event = lab.contribute(orcid=args.orcid, github=args.github, name=args.name)
    from .core import log_prefix, side_log_rel
    key = log_prefix(log)
    if args.json:
        print(json.dumps({"log": side_log_rel(log), "registration": event}, ensure_ascii=False, indent=2))
        return 0
    print(f"claimset: opened {side_log_rel(log)}" + (f"; registered you as {event['id']}" if event else ""))
    print(f"Write as {key}.AC1 (--by {key}.AC1, or CLAIMSET_ACTOR={key}.AC1). An agent working for you registers "
          f"itself in your log: `claimset lab actor --kind agent --name … --model … --contributor {key}`. Commit "
          f"lab/contributors/ and your runs' folders to the study branch; the record's owner merges your log with "
          f"`claimset lab merge {key}`.")
    return 0


def cmd_start(args):
    lab = _lab(args)
    by = _actor(args)
    path = lab.start_agent(by)
    print(f"{by} now writes to {path} until `claimset lab merge {by}`")
    return 0


def cmd_merge(args):
    lab = _lab(args)
    event = lab.merge(_actor(args), args.actors or None)
    if args.json:
        print(json.dumps(event, ensure_ascii=False, indent=2))
    else:
        b = event["body"]
        print(f"{event['id']}: merged {b['events_merged']} events from "
              f"{', '.join(list(b['agents']) + list(b.get('contributors') or []))}")
    _auto_anchor(lab, event)
    return 0


def _check_export(lab, chosen, args):
    """`claimset lab export --check FILE`: what the completed claimset changed of the record's fields (§9)."""
    try:
        doc = json.loads(Path(args.check).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LabError("export", f"cannot read {args.check}: {exc}") from None
    found = _export.check(lab, doc, chosen)
    if args.json:
        print(json.dumps({"claimset": args.check, "differences": found}, ensure_ascii=False, indent=2))
    elif found:
        print(f"{args.check} changed what the record decides ({len(found)}); restore it as export wrote it:")
        for f in found:
            print(f"  - {f}")
    else:
        print(f"{args.check} keeps everything export took from the record.")
    return 1 if found else 0


def _compare_with_entrylib(out):
    """At export (§9): search EntryLib for each claim and definition of the draft. What it publishes close to them
    joins the completion list (cite it, or say how the claimset's differs); a claim the record holds no search for
    (L43) and with nothing close is labelled no_prior_found, its search now made. Never stops the export: when
    EntryLib cannot be reached, the completion list says so."""
    from .. import search as _search
    items, why = _search.compare(out["draft"], out.get("unsearched") or ())
    settled = {c["id"] for c in out["draft"]["claims"] if c.get("novelty") and c["id"] in (out.get("unsearched") or ())}
    out["completion"] = [i for i in out["completion"]
                         if i["where"] not in {f"claims.{c}.novelty" for c in settled}] + items
    if why and not _search.off():
        out["completion"].append({"where": "claims", "what": f"EntryLib could not be searched for claims and "
                                                             f"definitions close to the draft's ({why.split('. ')[0]}):"
                                                             f" {_search.BY_HAND}, and cite or set apart each one"})


def cmd_export(args):
    from ..validate import validate

    lab = _lab(args)
    chosen = _export.select_claimset(lab, args.claimset)
    if args.check:
        return _check_export(lab, chosen, args)
    if args.output:
        out_path = Path(args.output)
    else:
        st = lab.state()
        name = (chosen or {}).get("name") or st.study
        out_path = (_layout.claimset_path(st.study, name, lab.root) if st.study and name
                    else Path("claimset.draft.json"))
    if out_path.exists() and not args.force:
        raise LabError("export", f"{out_path} exists; choose another --output or add --force")
    stem = out_path.name.removesuffix(".json").removesuffix(".claimset").removesuffix(".draft")
    out = _export.export(lab, chosen, results_path=f"files/{stem}.results.csv")
    _compare_with_entrylib(out)
    try:
        out_path.write_text(json.dumps(out["draft"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for rel, text in out["files"].items():      # beside the claimset, where `claimset package` finds them
            target = out_path.parent / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
    except OSError as exc:
        raise LabError("export", f"could not write {out_path}: {exc.strerror or exc}") from None
    rep = validate(out["draft"])
    if args.json:
        print(json.dumps({"output": str(out_path), "files": [str(out_path.parent / f) for f in out["files"]],
                          "mapping": out["mapping"], "completion": out["completion"],
                          "validation": {"errors": rep.errors, "warnings": rep.warnings}},
                         ensure_ascii=False, indent=2))
        return 0
    draft = out["draft"]
    print(f"Wrote {out_path}: {len(draft['claims'])} claims, {len(draft['evidence'])} evidence, "
          f"{len(draft['contributors'])} contributors, {len(draft['artefacts'])} artefacts.")
    for rel in out["files"]:
        print(f"Wrote {out_path.parent / rel}: every result of the record, at full precision.")
    for k, v in out["mapping"].items():
        if k.startswith("C"):
            c = next(x for x in draft["claims"] if x["id"] == k)
            label = (f"{c['hypothesis']['outcome']}, {c.get('planning')}" if "hypothesis" in c else "assumption")
            print(f"  {k} <- {v} ({label})")
    print("To complete before submission:")
    for item in out["completion"]:
        print(f"  - {item['where']}: {item['what']}")
    print(f"Validator: {len(rep.errors)} error(s), {len(rep.warnings)} warning(s) in the draft; "
          f"`claimset validate {out_path}` lists them.")
    return 0


def cmd_verify(args):
    rep = verify(_lab(args), check_files=not args.no_files, remote=args.remote)
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        state = "OK" if rep["ok"] else "FAILED"
        print(f"{state}: {rep['events']} events, {len(rep['errors'])} error(s), {rep['withheld']} withheld")
        for e in rep["errors"]:
            where = f"{e['log']} " if e.get("log") else ""
            print(f"  ERROR [{e['rule']}] {where}seq {e['seq']} {e['id'] or ''}: {e['message']}")
        for a, x in (rep.get("agents") or {}).items():
            state = f"merged by {x['merged_by']}" if x["merged_by"] else "open"
            print(f"  agent log {a}: {x['events']} events, {state}")
        for w in rep.get("warnings") or []:
            where = f"{w['log']} " if w.get("log") else ""
            print(f"  WARNING [{w['rule']}] {where}seq {w['seq']}: {w['message']}")
        for n in rep.get("notes") or []:
            print(f"  NOTE {n}")
        if rep["unchecked_types"]:
            print("  Not yet checked by this version: " + ", ".join(rep["unchecked_types"]))
    return 0 if rep["ok"] else 1


def _anchored(lab, events):
    """Whether what must be anchored is: the newest plan or move to confirmation is covered by an anchor (§7.1;
    the events between such points are committed, and pushed with the next one). True when the record is not set
    up to be anchored, or it cannot be told."""
    try:
        if not events or not _anchor.anchoring(lab):
            return True
        due = [e for e in events if e.get("type") in _record.ANCHOR_POINTS]
        return not due or _anchor.covered(lab, due[-1])
    except LabError:
        return True


def cmd_draft(args):
    """Drafts (lab record §3.6): list, show, check, drop, discard and record."""
    from .run import code_version
    lab = _lab(args)
    if args.action == "list":
        found = _draft.names(lab)
        if args.json:
            print(json.dumps(found))
        else:
            for name in found:
                print(f"{name}: {len(_draft.load(lab, name))} drafted events")
            if not found:
                print("no drafts")
        return 0
    if not args.name:
        raise LabError("draft", f"draft {args.action}: name the draft (claimset lab draft list shows them)")
    by = _actor(args, required=args.action == "record")
    if args.action == "show":
        print(_draft.render(lab, args.name, by), end="")
        return 0
    if args.action == "check":
        problems, warns = _draft.check(lab, args.name, by)
        for w in warns:
            _warn(args, "draft", w)
        if problems:
            for eid, exc in problems:
                print(f"{eid}: [{exc.rule}] {exc.message}")
            return 1
        print(f"draft {args.name}: OK, it can be recorded")
        return 0
    if args.action == "drop":
        if not args.id:
            raise LabError("draft", "draft drop: name the drafted event to remove (claimset lab draft show lists them)")
        for w in _draft.drop(lab, args.name, args.id):
            _warn(args, "draft_breaks_later", w)
        print(f"dropped {args.id} from draft {args.name}")
        return 0
    if args.action == "discard":
        _draft.discard(lab, args.name)
        print(f"discarded draft {args.name}")
        return 0
    written, approvals = _draft.record(lab, args.name, by,
                                       {"on_behalf_of": args.on_behalf_of, "words": args.words,
                                        "comment": args.comment},
                                       code_version(os.getcwd(), lab.root))
    if args.json:
        print(json.dumps({"recorded": dict(written), "approvals": approvals}, indent=2))
    else:
        for old, new in written:
            print(f"{new}" + (f" (drafted as {old})" if old != new else ""))
        for a in approvals:
            print(a)
    return 0


def cmd_next(args):
    """What to do next: the steps still open, each with its command (lab record §2, principle 8)."""
    from . import nextstep
    lab = _lab(args)
    st = lab.view(_actor(args, required=False), lab.read())
    todo = nextstep.steps(st.events, _actor(args, required=False), _anchored(lab, st.events), _drafts(lab, args))
    nudge = _record.push_nudge(lab, always=True) if _record.config(lab) else None
    if nudge:
        todo.append(nudge)
    if args.json:
        print(json.dumps([{"step": w, "command": c} for w, c in todo], ensure_ascii=False, indent=2))
        return 0
    if not todo:
        print("Next: " + nextstep.line(st.events))
        return 0
    print(f"Next: {todo[0][0]}.\n  {todo[0][1]}")
    if len(todo) > 1:
        print("Then:")
        for what, command in todo[1:]:
            print(f"- {what}.\n  {command}")
    return 0


def _not_a_person(lab, by):
    """Inside an agent harness, the agent writes as itself (lab record §4.6): a command written as a person is refused.
    A person's approval is recorded by the agent on their behalf, with their words."""
    from .. import agents as _agents
    harness = _agents.detect()
    if harness is None or not by:
        return
    st = lab.state()
    actor = st.latest(by) if st.get(by) is not None else None
    if actor is not None and actor["type"] == "actor" and (actor["body"] or {}).get("kind") == "human":
        raise LabError("harness", f"{by} is a person, and this command runs inside {harness.name}, where an agent "
                                  f"writes: write as yourself (--by your own actor ID). A person's approval is recorded "
                                  f"with `claimset lab approve … --by <you> --on-behalf-of {by} --words \"<their "
                                  f"reply>\"`. A person who wants to write as themselves runs the command in a "
                                  f"terminal of their own, outside {harness.name}.")


def _drafts(lab, args):
    """[(name, drafted events with the IDs the record would give them now)] for `next` (lab record §3.6)."""
    return _drafts_of(lab, _actor(args, required=False))


def _drafts_of(lab, actor):
    out = []
    for name in _draft.names(lab):
        try:
            out.append((name, _draft.simulate(lab, _draft.load(lab, name), actor)[2]))
        except LabError:
            continue
    return out


def next_line(lab, actor=None):
    """The next step of the record at `lab`, in one line: after a writing command, after `claimset setup`, and for
    each study `claimset studies` lists at the start of a session (claimset lab next gives them all)."""
    from . import nextstep
    events = lab.view(actor, lab.read()).events
    return nextstep.line(events, actor, _anchored(lab, events), _drafts_of(lab, actor))


def _refused_next(args):
    """After a command refused by a rule: the step that is open, in one line (lab record §10.1), so that the
    refusal leads back to the path. Nothing where there is no record, or the record cannot be read."""
    try:
        lab = _lab(args)
        if lab.exists() and getattr(args, "lab_command", None) not in READERS:
            print(f"claimset: open now: {next_line(lab, _actor(args, required=False))}", file=sys.stderr)
    except Exception:  # noqa: BLE001 - a hint, never a second failure
        pass


def _print_next(lab, args):
    """After a writing command, the next step in one line (claimset lab next gives them all)."""
    try:
        print(f"claimset: next: {next_line(lab, _actor(args, required=False))}", file=sys.stderr)
    except Exception:  # noqa: BLE001 - a hint, never a reason for a written event to look failed
        pass


def cmd_summary(args):
    lab = _lab(args)
    if getattr(args, "tool", False):                # what the tool refused or warned of (§4.8)
        found = _toollog.counts(lab)
        print(json.dumps(found, ensure_ascii=False, indent=2) if args.json else _toollog.render(found))
        return 0
    main = lab.read()
    st = lab.view(_actor(args, required=False), main)
    s = _summary.build(st.events)
    if st.owner:
        s["view"] = {"actor": st.owner, "own_events": len(st.agent_events), "base": st.base,
                     "newer_main_events": len(main) - st.base}
    merged = lab.view(main=main).merged
    s["agent_logs"] = {a: {"events": len(lab.read_side(a)), "merged_by": merged.get(a)} for a in lab.side_logs()}
    drafts = {name: len(_draft.load(lab, name)) for name in _draft.names(lab)}
    if drafts:
        s["drafts"] = drafts
    if args.json:
        print(json.dumps(s, ensure_ascii=False, indent=2))
    else:
        print(_summary.render(s))
    return 0


# ---------------------------------------------------------------- parser

#: The tools around a record that are not steps of the research (lab record §10.1): they keep the record safe and
#: move it. `claimset guard`, `claimset protect`, `claimset move`, `claimset anchor`.
RECORD_TOOLS = ("guard", "protect", "move", "anchor")


def record_tools(sub, common, writer, name=None, also=""):
    """Add the parsers of RECORD_TOOLS to `sub`: the top-level commands, or their names under `claimset lab`.
    `name`: the attribute that holds the command's name there (`lab_command`); at the top level it is set here."""
    def cmd(tool, func, help_, parents):
        p = sub.add_parser(tool, help=help_ + also.format(tool), parents=list(parents))
        p.set_defaults(func=func, **({} if name else {"lab_command": tool}))
        return p

    p = cmd("move", cmd_move, "move the lab (and files it names) to a new place, recording the move", (writer,))
    p.add_argument("--to", help="new lab directory (default claimset/<study>/lab)")
    p.add_argument("--also", nargs="+", default=[], metavar="OLD=NEW", help="other files or folders to move")

    p = cmd("anchor", cmd_anchor, "record the head of the log outside the agent's reach", (common,))
    p.add_argument("--git", action="store_true", help="use git anchoring (records the configuration)")
    p.add_argument("--remote", help="git remote (default origin)")
    p.add_argument("--branch", help=f"anchor branch (default {_anchor.DEFAULT_BRANCH})")
    p.add_argument("--every", choices=["plan", "event"], help="anchor after every plan (default) or every event")

    p = cmd("guard", cmd_guard, "hook for agent harnesses: refuse tool calls that would modify the lab", ())
    p.add_argument("--print-config", action="store_true",
                   help="print the hook configuration for --agent (`claimset init --guard` writes it)")
    p.add_argument("--agent", default="claude", metavar="NAME",
                   help="the harness: claude (default), codex, gemini, qwen, opencode, copilot, cursor, cline; the "
                        "guard reads every harness's tool calls, so this matters only for --print-config and for "
                        "harnesses that answer otherwise than by exit code 2 (cline)")

    p = cmd("protect", cmd_protect, "make the log files append-only at the operating-system level", (common,))
    p.add_argument("--undo", action="store_true", help="remove the append-only attribute")


def lab_parents():
    """(common, writer): the options every lab command takes, and those of a command that writes."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--lab", help="lab directory (default: $CLAIMSET_LAB, else the study's lab)")
    common.add_argument("--study", help="the study whose lab to use (claimset/STUDY/lab; default: "
                                        "$CLAIMSET_STUDY, or the only study in the repository)")
    common.add_argument("--json", action="store_true", help="print JSON")
    writer = argparse.ArgumentParser(add_help=False, parents=[common])
    writer.add_argument("--by", help="actor ID of the writer (default: $CLAIMSET_ACTOR)")
    writer.add_argument("--supersedes", metavar="ID", help="write this event as a correction of ID")
    return common, writer


#: The lab's commands as `claimset lab --help` lists them: the core path first, in the order a study meets it, then
#: the modules a study uses only when it needs them (each a part of the claimset-lab skill), then the tools that
#: set a record up and protect it. Every command is in one group.
COMMAND_GROUPS = (
    ("The core path", (
        ("The pipeline: what is open now, and the record to read", ("next", "summary", "view", "show", "list")),
        ("Starting", ("init", "actor", "question", "stage")),
        ("Exploring: always open (claimset-lab, exploring.md)",
         ("run", "note", "term", "hypothesis", "assume", "decide", "artefact", "draft")),
        ("Confirmation: a planned test or estimate (claimset-lab, confirmation.md)",
         ("plan", "approve", "deviate", "verdict", "status", "void")),
        ("Finishing", ("claimset", "verify", "export")),
    )),
    ("Modules, used when a study needs them", (
        ("Sources and what EntryLib publishes (claimset-lab, sources.md)", ("capture", "quote", "moved")),
        ("Literature review (review extension; sources.md)", ("protocol", "search", "screen", "extract")),
        ("Coding sources (qualitative extension; sources.md)", ("code", "count", "extension")),
        ("Collaboration (claimset-lab, collaboration.md)", ("start", "merge", "contribute", "check")),
    )),
    ("Set-up and protection, also without `lab` (claimset anchor, …)", (
        ("", ("anchor", "guard", "protect", "move")),
    )),
)


def grouped_help(lab, lab_sub):
    """The help of `claimset lab`: its commands by COMMAND_GROUPS, each with its one-line help."""
    import textwrap
    helps = {a.dest: a.help or "" for a in lab_sub._choices_actions}
    lines = ["usage: claimset lab <command> [options]      (claimset lab <command> --help for its options)", "",
             "Keep a lab record of research as it happens. Run `claimset lab next` and do the step it names."]
    for title, groups in COMMAND_GROUPS:
        lines += ["", title.upper() if not title.startswith("Set-up") else title]
        for name, commands in groups:
            if name:
                lines += ["", f"  {name}"]
            for c in commands:
                text = textwrap.wrap(helps.get(c, ""), 76) or [""]
                lines.append(f"    {c:<11} {text[0]}")
                lines += [f"    {'':<11} {t}" for t in text[1:]]
    return "\n".join(lines) + "\n"


def add_parser(subparsers):
    record_tools(subparsers, *lab_parents())        # claimset guard, protect, move, anchor
    lab = subparsers.add_parser("lab", help="keep a lab record of research as it happens")
    lab_sub = lab.add_subparsers(dest="lab_command", metavar="lab-command")

    common, writer = lab_parents()

    viewer = argparse.ArgumentParser(add_help=False, parents=[common])
    viewer.add_argument("--by", help="read as this actor: its open agent log included (default: $CLAIMSET_ACTOR)")

    def cmd(name, func, help_, parents=(writer,)):
        p = lab_sub.add_parser(name, help=help_, parents=list(parents))
        p.set_defaults(func=func)
        return p

    p = lab_sub.add_parser("init", help="create a lab record", parents=[common])
    p.add_argument("--title", required=True, help="working title of the research")
    p.add_argument("--repository", help="URI of the project repository")
    p.add_argument("--continues", metavar="URL",
                   help="the record this one carries on: its log at a fixed version (a commit) (§5.1)")
    p.add_argument("--continues-head", metavar="HASH", help="the header hash of that record's last event (sha256:…)")
    p.set_defaults(func=cmd_init)

    p = cmd("claimset", cmd_claimset, "record a claimset drawn from the record and the questions it reports")
    p.add_argument("name", help="the claimset's name (lower-case letters, digits, hyphens): "
                                "claimset/<study>/<name>.claimset.json")
    p.add_argument("--questions", nargs="+", required=True, metavar="ID", help="the questions it reports")
    p.add_argument("--title", help="working title of the claimset")

    p = cmd("actor", cmd_actor, "register an agent, person or organisation")
    p.add_argument("--kind", required=True, choices=["agent", "human", "organisation"])
    p.add_argument("--name", required=True)
    p.add_argument("--model", action="append", default=[],
                   help="'provider|name|version[|identifier]'; repeat for several models (default: $CLAIMSET_MODEL, "
                        "set by the human; recorded as user_reported)")
    p.add_argument("--system", metavar="NAME[|VERSION[|URI]]",
                   help="the harness the agent runs in (default: the one that identifies itself in the environment)")
    p.add_argument("--label", help="an agent: what it does here, in a few words (drafting, proof checking); "
                                   "--name stays the system's name")
    p.add_argument("--orcid")
    p.add_argument("--contributor", metavar="KEY",
                   help="register in this contributor's open log (their ORCID iD, or github-ACCOUNT): an agent "
                        "working for a contributor (§3.7)")
    p.add_argument("--record-source", choices=["harness", "user_reported", "self_reported"])
    p.add_argument("--words", help="an agent registering a person: the person's reply giving their name (and ORCID "
                                   "iD), verbatim")

    p = cmd("question", cmd_question, "record a research question, in the stage it begins in")
    p.add_argument("text")
    p.add_argument("--stage", choices=sorted(_claimset.ENUM["stage"]),
                   help="exploration (the default: the study looks, with no hypothesis it must test) or "
                        "confirmation (the study already holds a basis for a hypothesis on it); lab record v0.25")
    p.add_argument("--holdout", action="append", default=[], metavar="FILE",
                   help="a data file kept out of the question's exploration (hashed): no exploratory run may read "
                        "it (rule L41); repeat for several")
    p.add_argument("--on-behalf-of", dest="on_behalf_of", metavar="AC",
                   help="the human actor who chose the stage (the agent writes with --by; L48)")
    p.add_argument("--words", help="their reply, as they gave it")
    p.add_argument("--unconfirmed", action="store_true",
                   help="nobody answered: the question begins in exploration, and the record says the choice was "
                        "not confirmed")

    p = cmd("stage", cmd_stage, "move a question from exploration to confirmation: the supervisor's decision, "
                                "recorded with their words (lab record §5.23)")
    p.add_argument("question", help="question ID (Q2)")
    p.add_argument("--summary", help="what the exploration found that the question moves on")
    p.add_argument("--on-behalf-of", dest="on_behalf_of", metavar="AC",
                   help="the human actor whose decision an agent records (the agent writes with --by)")
    p.add_argument("--words", help="the human's reply, verbatim (required with --on-behalf-of)")

    p = cmd("term", cmd_term, "record a term: a method, data set, population, design, variable, concept or "
                              "theory the study names (the claimset's definitions are exported from these)")
    p.add_argument("term", help="the term as the study writes it, e.g. \"MASE\"")
    p.add_argument("--kind", required=True, choices=sorted(_claimset.ENUM["definition_kind"]),
                   help="a kind of definition (claimset §3.2)")
    p.add_argument("--definition",
                   help="what the term means here; for the study's own method, every defining equation, "
                        "with each symbol explained once, where it first appears in the study's terms")
    p.add_argument("--source", help="where a borrowed term is defined: a DOI, arXiv ID or citation; or the source "
                                    "that captured an entry's definition (capture --cite), for a term used as the "
                                    "entry defines it, given with no --definition")
    for q in (p,):
        q.add_argument("--searched-by-hand", dest="searched_by_hand", metavar="WORDS",
                       help="EntryLib was searched by a person, with these words, for claims stating this: recorded "
                            "in place of the tool's own search (§5.4, L43)")
        q.add_argument("--found", nargs="+", metavar="ID", help="with --searched-by-hand: the versioned IDs of the "
                                                                  "claims that search found (none: leave it out)")
    p.add_argument("--include", help="makes the term a code of the codebook (kind concept): what a passage must show "
                                     "to get it")
    p.add_argument("--exclude", help="a code's exclusion criteria: what does not count, though it may look alike")
    p.add_argument("--example", action="append", metavar="TEXT", help="a typical passage for the code; repeat")
    p.add_argument("--broader", nargs="+", metavar="TM", help="the broader terms (codes, themes) this is a kind of")

    p = cmd("extension", cmd_extension, "declare an extension of the claimset format the record uses (lab record "
                                        "§5.22); commands that need one declare it themselves")
    p.add_argument("name", help="the extension, as registered (spec/extensions/README.md): e.g. qualitative")
    p.add_argument("--version", help="the version to follow (default: the latest this tool knows)")

    p = cmd("count", cmd_count, "count coded material from the codings in force: a plan's counts (its deciding "
                                "run) or an exploratory count")
    p.add_argument("--plan", metavar="PL", help="run the plan's count quantities as its deciding run")
    p.add_argument("--codes", nargs="+", metavar="TM", help="exploratory: the codes counted (with narrower codes)")
    p.add_argument("--match", choices=["any", "all"], help="a unit qualifies with any (default) or all the codes")
    p.add_argument("--unit", choices=["source", "coding"], help="what is counted (default source)")
    p.add_argument("--distinct-by", dest="distinct_by", choices=["source", "coding", "author", "year", "venue"],
                   help="count distinct values of this among the qualifying units")
    p.add_argument("--where", action="append", default=[], metavar="KEY=VALUE",
                   help="keep only codings with pass, unit, coder, venue, published_from or published_to; repeat")
    p.add_argument("--name", default="n", help="exploratory: the count's name (default n)")

    p = cmd("code", cmd_code, "apply codes to a captured source, or to a passage of it (a coding)")
    p.add_argument("source", help="source ID (SR1)")
    p.add_argument("--codes", nargs="+", metavar="TM", help="the codes applied (terms with --include)")
    p.add_argument("--excerpt", help="the passage coded, as the source has it (checked against its text); leave out "
                                     "to code the whole source")
    p.add_argument("--unit", help="what was coded: thread, post, issue, answer, paragraph")
    p.add_argument("--pass", dest="pass_", metavar="PASS", help="the coding pass or round: 1, 2, \"second coder\"")
    p.add_argument("--memo", help="why these codes: the coder's note")
    p.add_argument("--withdraw", action="store_true", help="with --supersedes: the passage no longer has codes")
    p.add_argument("--none", action="store_true", help="the source was read and no code applies (it stays in the "
                                                       "sample, so counts have their denominator)")

    p = cmd("hypothesis", cmd_hypothesis, "record a hypothesis")
    p.add_argument("statement", help="mark the terms it names: [[TM3:MASE]]")
    p.add_argument("--question", required=True, help="question ID")
    p.add_argument("--from-exploration", action="store_true",
                   help="in records begun before v0.25: the hypothesis was suggested by results (give --prompted-by); "
                        "from v0.25, --basis exploration says it")
    p.add_argument("--prompted-by", nargs="+", default=[], metavar="ID")
    p.add_argument("--independence", metavar="TEXT",
                   help="written after runs but not suggested by them: what it rests on instead, and why the runs "
                        "did not shape it (rule L31)")
    p.add_argument("--basis", choices=sorted(_claimset.ENUM["basis"]),
                   help="what the hypothesis rests on (required in confirmation, rule L40): literature, theory, "
                        "supervisor, brief, review, exploration (suggested by the study's runs: give --prompted-by; it "
                        "makes the hypothesis's origin from_exploration) or other (say it with --basis-text)")
    p.add_argument("--basis-ref", dest="basis_ref", metavar="REF",
                   help="where: an event of the record (SR4, NT2), a DOI, a published claim")
    p.add_argument("--basis-text", dest="basis_text", metavar="TEXT", help="what it rests on, in words")
    p.add_argument("--obtained", nargs="?", const=True, type=_obtained,
                   help="the result the hypothesis states was obtained before this record, by another study or in a "
                        "publication (lab record v0.26, §5.4): --basis-ref names where. --obtained special_case: the "
                        "earlier result is a special case of the hypothesis, which states it under wider conditions "
                        "(either sign, fewer assumptions). It is then tested only on new data or re-derived (L44), "
                        "and export relates its claim to that result (replicates; extends for a special case)")
    for q in (p,):
        q.add_argument("--searched-by-hand", dest="searched_by_hand", metavar="WORDS",
                       help="EntryLib was searched by a person, with these words, for claims stating this: recorded "
                            "in place of the tool's own search (§5.4, L43)")
        q.add_argument("--found", nargs="+", metavar="ID", help="with --searched-by-hand: the versioned IDs of the "
                                                                  "claims that search found (none: leave it out)")
    p.add_argument("--subject", metavar="TM|TEXT", help="about: what the hypothesis is about (a term ID or text)")
    p.add_argument("--relation", metavar="TEXT", help="about: what is asserted of the subject, e.g. \"has lower "
                                                       "error than\"")
    p.add_argument("--object", nargs="+", metavar="TM|TEXT",
                   help="about: the variable, outcome, property or theme (several variable terms for one atom)")
    p.add_argument("--comparator", metavar="TM|TEXT", help="about: what the subject is compared with")
    p.add_argument("--condition", action="append", default=[], metavar="TM|TEXT",
                   help="about: a data set, population, setting or other condition; repeat for several")

    p = cmd("assume", cmd_assume, "record an assumption")
    p.add_argument("statement")
    p.add_argument("--category", required=True,
                   choices=["theoretical", "statistical", "methodological", "data", "axiom",
                            "theorem_condition", "paradigmatic"])
    p.add_argument("--check", required=True, choices=["tested", "sensitivity_analysed", "unchecked", "untestable"])
    p.add_argument("--check-evidence", metavar="ID")

    p = cmd("note", cmd_note, "record an observation")
    p.add_argument("text")
    p.add_argument("--refers-to", nargs="+", default=[], metavar="ID")

    p = cmd("capture", cmd_capture, "record an outside source (a saved page, post, transcript or document) as data: "
                                    "its file, hash, how it was obtained and whose it is")
    p.add_argument("file", nargs="?", help="the file as you saved it (default); leave out with --fetch or --cite")
    p.add_argument("--cite", metavar="ID", help="a claim or definition of an entry the study uses, by its versioned "
                                                "ID (entrylib:2026.000013@v6#C4): its words are fetched from EntryLib "
                                                "as that version publishes them (lab record §5.20)")
    for f, what in (("name", "a claim's name"), ("statement", "a claim's statement"), ("term", "a definition's term"),
                    ("definition", "a definition's text"), ("symbol", "a definition's symbol"),
                    ("short", "a definition's short label")):
        p.add_argument(f"--{f}", help=f"with --cite, without the network: {what}, copied as the entry publishes it")
    p.add_argument("--uri", help="where the source was found (required with --fetch)")
    p.add_argument("--fetch", action="store_true", help="have the tool fetch the public page at --uri itself")
    p.add_argument("--method", choices=["saved", "browser"], help="how the file was obtained (default saved)")
    p.add_argument("--retrieved-at", dest="retrieved_at", metavar="TIME",
                   help="when you retrieved it, UTC (2026-11-05T12:00:00Z) or a date; --fetch records it itself")
    p.add_argument("--title")
    p.add_argument("--format", metavar="MEDIA_TYPE", help="e.g. text/html (default: from the file name)")
    p.add_argument("--text", metavar="FILE", help="its text, for formats the tool cannot read (PDF, images)")
    p.add_argument("--private", action="store_true", help="keep its files out of git and the published package; the "
                                                          "record keeps their hashes (default for content written by "
                                                          "others)")
    p.add_argument("--public", action="store_true", help="publish the file with the package")
    p.add_argument("--own", action="store_true", help="the study's own material, not content written by others")
    p.add_argument("--licence", metavar="SPDX", help="the source's licence, if it has one")
    p.add_argument("--terms", help="the terms under which it is shared, if it has no licence")
    p.add_argument("--archive-uri", dest="archive_uri", help="an archived copy of the page (a web archive snapshot)")
    p.add_argument("--venue", help="where it was published (a forum, a repository, a journal)")
    p.add_argument("--published-at", dest="published_at", metavar="DATE", help="when it was written or published")
    p.add_argument("--author", metavar="HANDLE", help="who wrote it: recorded as a stable pseudonym for the study "
                                                      "(a-…), so counts can tell authors apart without names")
    p.add_argument("--author-as-given", dest="author_as_given", action="store_true",
                   help="record --author as given (an organisation, a public author), not as a pseudonym")
    p.add_argument("--description")

    p = cmd("protocol", cmd_protocol, "record a review's protocol (review extension): the sources it searches and "
                                      "what a work must meet to be included, before the first search")
    p.add_argument("--question", metavar="Q", help="the question the review answers (Q1)")
    p.add_argument("--source", action="append", metavar="NAME", help="a database, journal or engine searched; repeat")
    p.add_argument("--include", action="append", metavar="CRITERION", help="what a work must meet; repeat")
    p.add_argument("--exclude", action="append", metavar="CRITERION", help="what excludes a work; repeat")
    p.add_argument("--period", help="the publication period covered, e.g. 1950-2026")
    p.add_argument("--guideline", help="the reporting guideline followed, e.g. PRISMA 2020")

    p = cmd("search", cmd_search, "record a search run for a review (review extension): where, the query, how many "
                                  "records it returned")
    p.add_argument("--in", dest="in_", required=True, metavar="SOURCE", help="the database, journal or engine")
    p.add_argument("--query", required=True, help="the query as run")
    p.add_argument("--results", required=True, type=int, help="the number of records it returned")
    p.add_argument("--at", metavar="TIME", help="when it was run, UTC (default now)")
    p.add_argument("--protocol", metavar="PT", help="the protocol it follows")

    p = cmd("screen", cmd_screen, "record a screening decision on a work (review extension): include or exclude, at "
                                  "title and abstract or at full text, and how far it was read")
    p.add_argument("work", help="the work: doi:10.…, arxiv:…, isbn:…, pmid:…, handle:…, a URL, or reference:\"…\"")
    p.add_argument("--stage", required=True, choices=["title_abstract", "full_text"])
    p.add_argument("--decision", required=True, choices=["include", "exclude"])
    p.add_argument("--reason", help="why; required when excluding")
    p.add_argument("--read", choices=["full_text", "abstract", "secondary"],
                   help="how far it was read; required when including")
    p.add_argument("--version", choices=["published", "preprint", "author_copy", "working_paper", "other"],
                   help="the version read, which locators follow")
    p.add_argument("--source", metavar="SR", help="the captured copy that was read")
    p.add_argument("--from", dest="from_", nargs="+", metavar="SE", help="the searches that found it")
    p.add_argument("--title", help="the work as cited")

    p = cmd("extract", cmd_extract, "record a passage of an included work that supports or opposes hypotheses or "
                                    "design choices (review extension): quoted from its captured copy, with where "
                                    "it is")
    p.add_argument("work", help="the work, as screened (doi:10.…, a URL, …)")
    p.add_argument("--for", dest="for_", nargs="+", metavar="ID",
                   help="the hypotheses and design choices (decisions with --statement) it supports")
    p.add_argument("--against", nargs="+", metavar="ID",
                   help="the hypotheses and design choices it opposes: export lists the work, with the passage, as "
                        "contesting their claims (review extension 0.3)")
    p.add_argument("--locator", help="where in the work, in the version read (Section 5; Theorem 3.1)")
    p.add_argument("--source", metavar="SR", help="the captured copy the quote is from")
    p.add_argument("--quote", help="the passage, as it appears in the captured copy's text")
    p.add_argument("--text", help="the passage as read, where no copy was captured (an abstract)")

    p = cmd("quote", cmd_quote, "check that words are in a captured source and print their locator",
            parents=(viewer,))
    p.add_argument("source", help="source ID (SR1)")
    p.add_argument("words", help="the excerpt, as it appears in the source")

    p = cmd("decide", cmd_decide, "record a decision and its reason; with --statement, a design choice the study "
                                  "does not test, which export reports as a prescriptive claim")
    p.add_argument("text", help="the decision and why it was taken")
    p.add_argument("--prompted-by", nargs="+", default=[], metavar="ID")
    p.add_argument("--affects", nargs="+", default=[], metavar="ID")
    p.add_argument("--statement", metavar="TEXT",
                   help="a design choice, as its claim will state it (\"Method M is fitted by minimising absolute "
                        "error\"): what is chosen, supported by references rather than tested by the study (lab "
                        "record §5.11, L47). A choice the study tests is a hypothesis")
    p.add_argument("--alternative", dest="alternatives", action="append", type=_alternative, metavar="OPTION|REASON",
                   help="with --statement: an option considered and not chosen, and why (repeatable)")
    p.add_argument("--basis", choices=sorted(_claimset.ENUM["basis"] - {"exploration"}),
                   help="with --statement (required): what the choice rests on: literature (a work or a claim of an "
                        "entry: --basis-ref SR4, a DOI, entrylib:…@v…#C…), theory (a proof: --basis-ref H2), "
                        "supervisor, brief, review, or other (say it with --basis-text)")
    p.add_argument("--basis-ref", dest="basis_ref", metavar="REF",
                   help="where: a captured source (SR4), a hypothesis (H2), a DOI, a published claim")
    p.add_argument("--basis-text", dest="basis_text", metavar="TEXT", help="what it rests on, in words")
    p.add_argument("--premise", dest="premises", nargs="+", metavar="ID",
                   help="with --statement: further sources (SR…) and hypotheses (H…) the choice rests on")

    p = cmd("moved", cmd_moved, "list formal results as moved to another study, whose entry states them: the "
                              "claimset cites that entry's claims instead of stating them again (a person's word)")
    p.add_argument("moved", nargs="+", type=_moved_pair, metavar="H=SR",
                   help="a hypothesis decided by a proof, and the source that captured the claim of the other entry "
                        "stating its result (claimset lab capture --cite entrylib:…@v…#C…)")
    p.add_argument("--why", required=True, help="why the results are stated in the other study")
    p.add_argument("--on-behalf-of", dest="on_behalf_of", metavar="AC",
                   help="the person whose decision an agent records (the agent writes with --by)")
    p.add_argument("--words", help="the person's reply, verbatim (required with --on-behalf-of)")

    p = cmd("void", cmd_void, "make a decided plan void: a defect in its code made its runs meaningless, and a later "
                              "plan repeats it on the same data, with the same analysis and rule (a person's word); "
                              "a plan one of whose deciding runs failed without writing a result is made void before "
                              "it is decided")
    p.add_argument("plan", help="the plan whose runs the defect made meaningless: decided, or with a deciding run that "
                                "failed without writing a result")
    p.add_argument("--repeated-by", dest="repeated_by", required=True, metavar="PLAN",
                   help="the decided plan that repeats it: written after its runs, same hypotheses or estimands, data, "
                        "analysis and rule")
    p.add_argument("--defect", nargs="+", default=[], metavar="DV",
                   help="the deviations recording what went wrong in its deciding runs, written before the repeat")
    p.add_argument("--why", required=True, help="what the defect was and why the runs mean nothing")
    p.add_argument("--analysis-reworded", dest="analysis_reworded", action="store_true",
                   help="the repeat's analysis says the same steps in other words, as the person has read and "
                        "confirms; the claimset quotes both texts")
    p.add_argument("--on-behalf-of", dest="on_behalf_of", metavar="AC",
                   help="the person whose decision an agent records (the agent writes with --by)")
    p.add_argument("--words", help="the person's reply, verbatim (required with --on-behalf-of)")

    p = cmd("status", cmd_status, "change a hypothesis's status")
    p.add_argument("target", help="hypothesis ID")
    p.add_argument("to", choices=["testing", "supported", "not_supported", "inconclusive", "revised", "abandoned"])
    p.add_argument("--why", required=True, help="rationale")
    p.add_argument("--evidence", nargs="+", default=[], metavar="ID")
    p.add_argument("--revised-to", metavar="ID")
    p.add_argument("--plan", metavar="ID", help="the decided plan whose verdict this status reports")
    p.add_argument("--rule", choices=["supported", "not_supported", "neither"],
                   help="for plans with text rules: which rule the evidence met")
    p.add_argument("--proof", metavar="FILE",
                   help="the proof that decides the hypothesis, with no plan: a JSON file {foundation, steps: [{id, "
                        "statement, by, rule}]}, or {foundation, proof_artefact, checker} for a machine-checkable "
                        "proof. Then have it checked (claimset lab check)")
    p.add_argument("--source", metavar="ID",
                   help="with --proof: the captured derivation the steps restate (a source: claimset lab capture), "
                        "made outside the record; the first check compares the two")
    p.add_argument("--on-behalf-of", metavar="ACTOR", help="with --proof: the person who made the derivation")
    p.add_argument("--words", help="with --on-behalf-of: the person's words giving it, as they gave them")

    p = cmd("check", cmd_check, "record an independent check of an event")
    p.add_argument("target")
    p.add_argument("--outcome", required=True, choices=["confirmed", "disputed", "inconclusive"])
    p.add_argument("--extent", required=True, choices=["full", "partial"])
    p.add_argument("--notes")
    p.add_argument("--resolution")
    p.add_argument("--on-behalf-of", dest="on_behalf_of", metavar="AC",
                   help="the person whose check an agent records (the agent writes with --by): they checked, and "
                        "you record their answer")
    p.add_argument("--words", help="the person's reply, verbatim (required with --on-behalf-of)")

    p = cmd("artefact", cmd_artefact, "register a file or resource (hashed if it is a local file)")
    p.add_argument("path_or_uri")
    p.add_argument("--kind", required=True,
                   choices=sorted(_claimset.ENUM["artefact_kind"]), help="an artefact kind (claimset §3.6)")
    p.add_argument("--description", required=True)
    p.add_argument("--licence")
    p.add_argument("--hash")

    p = cmd("plan", cmd_plan, "record a plan before running it")
    p.add_argument("--repeat-of", dest="repeat_of", metavar="PLAN",
                   help="repeat a decided plan whose runs a defect made meaningless: copies its kind, hypotheses or "
                        "question and estimands, analysis, decision rule, runs, data, holdout, exclusions and "
                        "diagnostics; give --design (and choices) anew; then claimset lab void")
    p.add_argument("--kind", choices=["confirmatory", "estimation", "exploratory"],
                   help="confirmatory: tests hypotheses by a decision rule; estimation: fixes values to estimate, "
                        "with no rule; exploratory: anything else")
    p.add_argument("--hypotheses", nargs="+", default=[], metavar="ID",
                   help="hypotheses the plan tests (required for confirmatory)")
    p.add_argument("--question", metavar="Q", help="estimation: the question whose values it estimates")
    p.add_argument("--estimand", action="append", default=[], metavar="NAME=VARIABLE",
                   help="estimation: a value it estimates, the result that will hold it: name=RN4.3 (copies that "
                        "exploratory result's variable, conditions and statistic), name=\"variable\", or "
                        "name='{\"variable\": …, \"conditions\": {…}, \"field\": \"interval.upper\"}'; repeat")
    p.add_argument("--choice", action="append", default=[], metavar="WHAT|CHOICE|SOURCE|REF",
                   help="where a choice that can change the conclusion came from: source brief, supervisor, good-practice, "
                        "literature or agent (not yet agreed); REF names the entry, paper or claim; repeat, "
                        "e.g. \"measure|RMSSE|good-practice|study-planning/prediction/evaluation#mean-forecasts\"")
    p.add_argument("--diagnostic", action="append", default=[], metavar="VARIABLE",
                   help="a check every deciding run reports as a result of this variable (convergence, residual "
                        "test, coverage); a run without it flags the test diagnostic_missing; repeat")
    p.add_argument("--design", help="what will be run, on what, with which settings (required, except with "
                                     "--comment: the test's procedure)")
    p.add_argument("--analysis", help="what will be computed from the outputs (required, except with --repeat-of)")
    p.add_argument("--requires-approval", dest="requires_approval", action="store_true",
                   help="no confirmatory run until the supervisor's approval of this plan is recorded")
    for role, what in (("studied", "what the test studies or compares: methods, interventions, a phenomenon"),
                       ("cases", "what or whom it is tested on: data sets, populations, participants"),
                       ("procedure", "how: evaluation scheme, trial design, sampling, analytic approach"),
                       ("lens", "what is measured or how it is read: measures, outcomes, instruments, a coding "
                                "frame"),
                       ("context", "where and when, when it bounds the test")):
        p.add_argument(f"--{role}", nargs="+", default=[], metavar="TM", help=f"setup: {what} (term IDs)")
    p.add_argument("--comment", metavar="ID",
                   help="run a review comment's resolution test: its global ID (<claimset>@v<n>/RV<k>.c<m>); the "
                        "decision rule is the test (supported: its withdrawn rule; not supported: its upheld rule)")
    p.add_argument("--review", action="append", default=[], metavar="FILE",
                   help="the review holding the comment, and any re-review that replaced its test")
    p.add_argument("--addresses", nargs="+", metavar="ID", help="review comments whose resolution test the plan runs")
    p.add_argument("--new-data", dest="new_data", metavar="TEXT",
                   help="what this test uses that the runs which suggested its hypotheses did not")
    p.add_argument("--exclusion", action="append", default=[], metavar="NAME=RULE",
                   help="a rule that leaves units out of the analysis, e.g. edge=\"models within 1e-8 of the "
                        "boundary\"; the runs should report how many it excluded; repeat for several")
    p.add_argument("--framework", choices=list(_decision.FRAMEWORKS), help="how the outcome will be decided")
    p.add_argument("--parameter", action="append", default=[], metavar="NAME=VALUE",
                   help="a parameter fixed in advance, e.g. alpha=0.05, sides=greater; repeat for several")
    p.add_argument("--quantity", action="append", default=[], metavar="NAME=QUANTITY",
                   help="a result the rules use: name=RN4.3 (copies that result's variable and conditions; "
                        "RN4.3:interval.upper reads that field), name=\"variable\", or name='{\"variable\": …, "
                        "\"conditions\": {…}, \"field\": \"interval.lower\"}'; repeat for several")
    p.add_argument("--supported", action="append", metavar="RULE",
                   help="rule for supported: an expression over quantities and parameters, or text for formal and "
                        "qualitative plans; prefix it with a hypothesis ID (\"H1: s < 0.1\") to give each "
                        "hypothesis of the plan its own rule, and repeat")
    p.add_argument("--not-supported", dest="not_supported", action="append", metavar="RULE",
                   help="rule for not_supported (refuted); \"H1: …\" as for --supported")
    p.add_argument("--runs", type=int, help="how many successful confirmatory runs decide the plan (default 1)")
    p.add_argument("--decision", metavar="FILE", help="the whole decision rule as a JSON file")
    p.add_argument("--holdout", action="append", default=[], metavar="FILE",
                   help="data kept for this test only (hashed); runs that use it elsewhere are flagged")
    p.add_argument("--criterion", help="records begun under lab record v0.4 or earlier only")
    p.add_argument("--data", action="append", default=[], metavar="FILE",
                   help="data file the plan uses (hashed); repeat for several")

    p = cmd("verdict", cmd_verdict, "the verdict a decided plan's rule gives", parents=(viewer,))
    p.add_argument("plan", help="plan ID")

    p = cmd("approve", cmd_approve, "record an approval of a plan or other event: by the human, or by an agent on "
                                    "the human's behalf with their words")
    p.add_argument("target")
    p.add_argument("--comment")
    p.add_argument("--on-behalf-of", dest="on_behalf_of", metavar="AC",
                   help="the human actor whose approval an agent records (the agent writes with --by)")
    p.add_argument("--words", help="the human's reply, verbatim (required with --on-behalf-of)")

    p = cmd("run", cmd_run, "run a command and record its run and results",
            parents=(common,))
    p.add_argument("--by", help="actor ID of the writer (default: $CLAIMSET_ACTOR)")
    p.add_argument("--plan", metavar="ID", help="plan this run carries out")
    p.add_argument("--exploratory", action="store_true", help="label the run exploratory even under a plan")
    p.add_argument("--rehearse", action="store_true",
                   help="rehearse the plan (--plan) on exploration data: an exploratory run, checked as if it were a "
                        "deciding run (every quantity binds one result, diagnostics and exclusions are reported, the "
                        "rule can be evaluated); it never decides the plan")
    p.add_argument("--param", action="append", default=[], metavar="NAME=VALUE")
    p.add_argument("--seed", action="append", type=int, default=[])
    p.add_argument("--data", action="append", default=[], metavar="FILE", help="input file (hashed)")
    p.add_argument("command", nargs=argparse.REMAINDER, help="-- command and arguments")

    p = cmd("deviate", cmd_deviate, "record that a run departed from its plan")
    p.add_argument("--plan", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--text", required=True, help="what differed")
    p.add_argument("--reason", required=True, help="why")

    p = cmd("start", cmd_start, "start an agent log: this actor's events go there until it is merged")

    p = cmd("merge", cmd_merge, "merge finished agent logs and contributors' logs into the main log")
    p.add_argument("actors", nargs="*", metavar="LOG",
                   help="agent logs (AC2) and contributors (their key: an ORCID iD, or github-ACCOUNT) to merge "
                        "(default: all open ones)")

    p = cmd("view", cmd_view, "the record as plain text to read, or the trail of one hypothesis or claim (§11)",
            parents=(common,))
    p.add_argument("--hypothesis", metavar="ID", help="the trail of this hypothesis")
    p.add_argument("--claim", metavar="ID", help="the trail of this claim of an exported claimset (its hypothesis)")
    p.add_argument("--claimset", metavar="NAME|FILE", help="the claimset whose claim: a `claimset lab claimset` name "
                                                           "or a claimset file (default: the only one)")
    p.add_argument("-o", "--output", metavar="FILE", help="write it to FILE")

    p = cmd("contribute", cmd_contribute, "a person adding to the record: open your own log (lab record §3.7)",
            parents=(common,))
    who = p.add_mutually_exclusive_group(required=True)
    who.add_argument("--orcid", help="your ORCID iD: your log's key and the prefix of your IDs")
    who.add_argument("--github", metavar="ACCOUNT", help="your GitHub account, if you have no ORCID iD")
    p.add_argument("--name", help="your name, for your registration (your first log only)")


    p = cmd("show", cmd_show, "show one event, with corrections resolved", parents=(viewer,))
    p.add_argument("id")

    p = cmd("list", cmd_list, "list events, one per line", parents=(viewer,))
    p.add_argument("--type")
    p.add_argument("--last", type=int)

    p = cmd("verify", cmd_verify, "check the hash chain, the rules and the run files", parents=(common,))
    p.add_argument("--no-files", action="store_true", help="skip checking run directories against their hashes")
    p.add_argument("--remote", action="store_true", help="also check the log against the anchor branch on the remote")

    p = cmd("export", cmd_export, "draft a claimset submission from the record", parents=(common,))
    p.add_argument("--claimset", metavar="NAME", help="the claimset to export (a `claimset lab claimset` name): its "
                                                      "questions only")
    p.add_argument("-o", "--output", help="draft file (default claimset/<study>/<name>.claimset.json, or "
                                          "claimset.draft.json for a lab without a study)")
    p.add_argument("--force", action="store_true", help="overwrite the draft file")
    p.add_argument("--check", metavar="CLAIMSET", help="write nothing: report what a completed claimset changed of "
                                                        "what export takes from the record (claims of hypotheses, "
                                                        "planning, tests, exploration counts, the agents' models)")

    # the tools around the record, also at the top level (`claimset guard`), where they are named from v0.60; here
    # under the names installed hooks and earlier instructions call them by
    record_tools(lab_sub, common, writer, name="lab_command", also=" (also: claimset {})")
    p = cmd("summary", cmd_summary, "current state of the research", parents=(viewer,))
    p.add_argument("--tool", action="store_true",
                   help="instead: what the tool refused, warned of or failed to anchor so far, by rule (the counts "
                        "of lab/tool.jsonl)")
    cmd("next", cmd_next, "what to do next: the steps still open, each with its command", parents=(viewer,))

    def lab_help(args):
        lab.print_help()
        return 2

    for name in ("question", "term", "hypothesis", "assume", "plan"):
        lab_sub.choices[name].add_argument(
            "--draft", metavar="NAME",
            help="add the event to the draft NAME, to agree with the supervisor before it is recorded (lab record "
                 "§3.6); with --supersedes naming a drafted event, replace it")

    p = lab_sub.add_parser("draft", help="drafts: what the study will test, agreed with the supervisor before it is "
                                         "recorded (list, show, check, drop, discard, record)", parents=[common])
    p.add_argument("action", choices=["list", "show", "check", "drop", "discard", "record"])
    p.add_argument("name", nargs="?", help="the draft's name")
    p.add_argument("id", nargs="?", help="drop: the drafted event to remove")
    p.add_argument("--by", help="actor ID of the writer (default: $CLAIMSET_ACTOR)")
    p.add_argument("--comment", help="record: the approval's comment (default: names the draft)")
    p.add_argument("--on-behalf-of", dest="on_behalf_of", metavar="AC",
                   help="record: the supervisor whose approval of the draft's plans the agent records")
    p.add_argument("--words", help="record: the supervisor's reply agreeing to the draft, verbatim")
    p.set_defaults(func=cmd_draft)

    lab.set_defaults(func=lab_help)
    lab.format_help = lambda: grouped_help(lab, lab_sub)
    return lab


def run(func, args):
    """Run a handler, turning LabError into a message and exit code 1. A command that writes is refused unless the
    lab is on its study branch (or a lab outside the study layout); afterwards, what changed is committed to the
    study branch and pushed (§3, §7.1)."""
    try:
        command = getattr(args, "lab_command", None)
        lab, before = None, 0
        if command and command not in READERS and command not in ("init", "move"):
            lab = _lab(args)
            if lab.exists():
                lab.check_current()           # a record of an earlier version is read, not written or exported (L29)
                _record.check_writable(lab)
                _record.migrate(lab)          # a receipt an earlier tool left uncommitted (lab record v0.15)
                before = len(lab.read())
                _not_a_person(lab, getattr(args, "by", None) or os.environ.get("CLAIMSET_ACTOR"))
        if command and command not in ("init", "move"):
            _resolve_refs(args)
        code = func(args)
        if code == 0 and lab is not None and lab.exists() and len(lab.read()) > before:
            _print_next(lab, args)
        if lab is not None and lab.exists() and _record.config(lab):
            entry = _record.save(lab, before, push_now=True if command in ("export", "anchor") else None)
            if entry:
                print(f"claimset: pushed {entry['receipt']['branch']} at seq {entry['seq']} "
                      f"({entry['receipt']['commit'][:12]}): anchored", file=sys.stderr)
            elif code == 0 and len(lab.read()) > before:
                nudge = _record.push_nudge(lab)             # a long stretch without an anchor point (§7.1)
                if nudge:
                    print(f"claimset: {nudge[0]}: {nudge[1]}", file=sys.stderr)
        return code
    except LabError as exc:
        _report(exc)
        if _toollog.RULE.match(str(exc.rule)):
            _noted(args, "refusal", exc.rule)
            _refused_next(args)
        return 1
