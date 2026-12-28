"""Test helper: a claimset of v0.47 or later made into the shape of an earlier version, whose one `paper` object
holds what v0.47 splits into `study` and `entry` (claimset spec §3.1), for tests of earlier versions' rules built
from the current examples."""


import copy

from claimset.validate import BASELINE_VERSION, SCHEMA_VERSION, with_derived_values


def _sync(dst, src):
    """Make `dst` equal to `src` in place, keeping the objects and lists both have, so that a test's references into
    the claimset (a claim it holds) stay its own."""
    if isinstance(dst, dict) and isinstance(src, dict):
        for k in [k for k in dst if k not in src]:
            del dst[k]
        for k, v in src.items():
            if k in dst and isinstance(v, (dict, list)) and type(dst[k]) is type(v) and \
                    (isinstance(v, dict) or len(v) == len(dst[k])):
                _sync(dst[k], v)
            else:
                dst[k] = v
    elif isinstance(dst, list) and isinstance(src, list) and len(dst) == len(src):
        for i, v in enumerate(src):
            if isinstance(v, (dict, list)) and type(dst[i]) is type(v) and (isinstance(v, dict) or len(v) == len(dst[i])):
                _sync(dst[i], v)
            else:
                dst[i] = v


def _without_plans(doc):
    """`doc`, read with its plans (`with_derived_values`), without what v0.48 added for them: the list `plans`, a
    claim's `plan`, and a `not_claimed` entry's `plan` (claimset §3.3.3)."""
    doc.pop("plans", None)
    for c in doc.get("claims") or []:
        if isinstance(c, dict):
            c.pop("plan", None)
    study = doc.get("study") if isinstance(doc.get("study"), dict) else {}
    for x in (study.get("exploration") or {}).get("not_claimed") or [] if isinstance(study.get("exploration"),
                                                                                      dict) else []:
        if isinstance(x, dict):
            x.pop("plan", None)
    return doc


def planned(doc):
    """A copy of a claimset of v0.48 built in the shape of v0.47, each claim with its test, estimate, exploration
    and plan's time, written as v0.48 writes them: in `plans`, each claim naming its plan, as `claimset migrate` does
    (claimset §3.3.3). For tests that build a claim's test on the claim. A file of another version is returned as
    it is."""
    from claimset.migrate import plans_once
    if not isinstance(doc, dict) or doc.get("schema_version") not in (BASELINE_VERSION, SCHEMA_VERSION):
        return doc
    out = copy.deepcopy(doc)
    plans_once(out, [], [])
    if not (isinstance(out.get("entry"), dict) and "version" in out["entry"]):
        # a submission built with what v0.51 wrote: as v0.60 writes it (strength, scope, departures, support
        # kinds, observations in tables), as `claimset migrate` does
        from claimset.migrate import tables_v051, v060
        v060(out, [], [])
        tables_v051(out, [], [])
    return out


def plan_of(doc, cid):
    """The plan (an item of `plans`) that claim `cid` of a claimset of v0.48 names."""
    c = next(c for c in doc["claims"] if c.get("id") == cid)
    return next(p for p in doc["plans"] if p.get("id") == c.get("plan"))


def with_plans(doc):
    """A copy of a claimset of v0.48 read with its plans, as `with_derived_values` reads it: each claim that names a
    plan with its test, estimate or exploration and the plan's time beside its `plan` (claimset §3.3.3). For tests
    that read what an export or a migration planned."""
    from claimset.validate import _with_plans
    return _with_plans(copy.deepcopy(doc))


def inlined(doc):
    """A copy of a claimset of v0.48 with each claim's plan on the claim (its test, estimate, exploration and the
    plan's time, as v0.47 wrote them), and no `plans`: the shape `planned` takes, for tests that change a claim's
    test."""
    from claimset.validate import _with_plans
    out = _with_plans(copy.deepcopy(doc))
    return _without_plans(out)


def old_shape(doc, version):
    """Set `doc`'s schema_version to `version` (before 0.47) and, in place, join its `study` and `entry` into `paper`
    (`lab_study` back to `study`, `covers.other_claimsets` back to `other_papers`), with the values a file of v0.48
    derives written where earlier files wrote them (`with_derived_values`). Returns `doc`."""
    _sync(doc, _without_plans(with_derived_values(doc)))
    study, entry = doc.pop("study", None), doc.pop("entry", None)
    paper = {}
    if isinstance(entry, dict):
        paper.update({k: entry[k] for k in ("id",) if k in entry})
    if isinstance(study, dict):
        for k, v in study.items():
            if k == "lab_study":
                k = "study"
            if k == "exploration" and isinstance(v, dict) and isinstance(v.get("covers"), dict) \
                    and "other_claimsets" in v["covers"]:
                covers = dict(v["covers"])
                covers["other_papers"] = covers.pop("other_claimsets")
                v = dict(v, covers=covers)
            paper[k] = v
    if isinstance(entry, dict):
        paper.update({k: v for k, v in entry.items() if k != "id"})
    rest = {k: v for k, v in doc.items() if k != "schema_version"}
    doc.clear()
    doc["schema_version"] = version
    if study is not None or entry is not None:
        doc["paper"] = paper
    doc.update(rest)
    return doc


def v047(doc):
    """`doc`, a claimset of v0.48, made in place into the shape of v0.47: the values v0.48 derives written where
    v0.47 wrote them (`with_derived_values`), without what v0.48 added (`exploration.stages`, a hypothesis's
    `basis`, `study.corrections`). For tests of rules that hold by construction from v0.48, which v0.47's validator
    still checks. Returns `doc`."""
    _sync(doc, _without_plans(with_derived_values(doc)))
    doc["schema_version"] = "0.47"
    study = doc.get("study") if isinstance(doc.get("study"), dict) else {}
    study.pop("corrections", None)
    if isinstance(study.get("exploration"), dict):
        study["exploration"].pop("stages", None)
    for c in doc.get("claims") or []:
        if isinstance(c, dict) and isinstance(c.get("hypothesis"), dict):
            c["hypothesis"].pop("basis", None)
    return doc


def example(name="submission-native.json"):
    """One of the repository's examples (`examples/`), read anew."""
    import json
    from pathlib import Path
    return json.loads((Path(__file__).resolve().parent.parent / "examples" / name).read_text(encoding="utf-8"))


def tabled(doc):
    """`doc`, in place, with every result entry a table can hold recorded as a cell of a table, and the references to
    it rewritten, as `claimset migrate` does (claimset §3.4, rule 131). For tests that build an observation as a
    result entry. Returns `doc`."""
    from claimset.migrate import tables_v051
    tables_v051(doc, [], [])
    return doc


def entries_allowed(validate):
    """`validate`, with rule 131 left out of its report: for tests that write an observation as a result entry to
    test a rule of result entries (its statistic, its uncertainty, its conditions), which holds for the entries a
    table cannot hold. Rule 131 itself (no entry that a table can hold) is tested in test_v051_tables.py."""
    import functools

    @functools.wraps(validate)
    def checked(*args, **kwargs):
        report = validate(*args, **kwargs)
        report.errors = [e for e in report.errors if e["rule"] != "131"]
        return report
    return checked


# ----- what a planned test names (lab record rule L49) -----

#: The atom the hypotheses of the lab tests have, unless a test gives its own.
ATOM = {"subject": "X", "relation": "improves", "object": "Y"}
ATOM_FLAGS = ("--subject", "X", "--relation", "improves", "--object", "Y")
#: The term the plans of the lab tests name as what they study.
PART = {"term": "X", "kind": "method", "definition": "The method studied."}
ROLE_FLAGS = ("--studied", "--cases", "--procedure", "--lens", "--context")


def studied(lab, by):
    """A setup naming one term, recorded now: for a plan a test writes with `Lab.append`."""
    return {"studied": [lab.append("term", dict(PART), by=by)["id"]]}


def named(case, args):
    """A lab command line with what a planned test must name, where the test did not give it: a hypothesis gets
    the atom, and a plan that tests or estimates gets a setup of one term, recorded first by `claimset lab term`
    and once for the test. Most command-line tests are of other rules, as with `LabCase.add`."""
    import contextlib
    import io
    from claimset import cli
    args = list(args)
    words = args[1:] if args and args[0] == "lab" else args
    if not words:
        return args
    if words[0] == "hypothesis" and "--subject" not in args:
        return args + list(ATOM_FLAGS)
    kind = args[args.index("--kind") + 1] if "--kind" in args and args.index("--kind") + 1 < len(args) else None
    if words[0] != "plan" or kind not in ("confirmatory", "estimation") or any(f in args for f in ROLE_FLAGS):
        return args
    if getattr(case, "_part", None) is None:
        term = ["lab", "term", PART["term"], "--kind", PART["kind"], "--definition", PART["definition"]]
        for flag in ("--by", "--lab"):
            if flag in args:
                term += [flag, args[args.index(flag) + 1]]
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            try:
                code = cli.main(term)
            except SystemExit as e:
                code = e.code
        if code != 0:
            return args
        case._part = out.getvalue().strip()
    return args + ["--studied", case._part]
