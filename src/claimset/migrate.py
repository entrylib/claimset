"""Bringing a claimset written under an earlier version (v0.23 or later) to the current version.

`migrate` makes the changes that need no judgement and lists what does; `report` then compares the file under
the version it declared with the migrated file under the current one: what must change (new errors), what
should change (new warnings), what the file already had, and what no rule checks (to decide).

Only what is mechanical is changed:
- v0.30: the roles of each evidence `setup` are renamed (compared -> studied, data -> cases, design -> procedure,
  measures -> lens);
- v0.32: the kind `measure` is renamed `variable`; a result's `quantity` is renamed `variable`;
- v0.38: an excerpt's `gloss` moves to the linguistics extension (`ext.linguistics.gloss` on its result); a test's
  quantities name the result they bind by `variable` (was `quantity`); its flags `coded_before_plan` and
  `codebook_changed_after_plan`, and count quantities, move to the qualitative extension (`ext.qualitative` on the
  claim); the extensions used are declared;
- v0.39: a test's `registration`, a URI until v0.38, becomes the ID of a reference listing the registration (a DOI
  when the URI is one; otherwise a URL, whose archived copy is listed to give);
- v0.40: nothing changes but the version; highlights are listed for the guarantor to choose;
- v0.41: nothing changes but the version; the quantities of computed tests that bind no observation, or several,
  are listed to rebind (rule 91), since restructured evidence (result entries made into tables) leaves them
  naming what is gone;
- v0.42: nothing changes but the version (planned estimates and the flag diagnostic_missing are new);
- v0.43: nothing changes but the version; claims labelled `extension` that `extends` the very work their `cited`
  support names are listed: if a claim states what that work establishes, its novelty is `synthesis` (new);
- v0.44: nothing changes but the version; the estimands of planned estimates that match several observations are
  listed: if the plan fixed all of them as a grid of values, the estimand is a table estimand (`table: true`, new);
- v0.45: nothing changes but the version; the definitions that a table or a result names, whose terms are longer
  than 30 characters and have no symbol, are listed: give each a `short` label (new) for the reading view's key;
- v0.46: nothing changes but the version; the principal claims without `planning` are listed: each states how it
  was planned (rule 110, new): `confirmatory`, `confirmatory_with_deviations`, `planned_estimate` or `exploratory`;
- v0.47: the object `paper` is split into `study` and `entry` (§3.1): the entry's identifier, version, history,
  status and date go into `entry`, everything else into `study`; `paper.study` becomes `study.lab_study`, and
  `exploration.covers.other_papers` becomes `other_claimsets`;
- v0.48: each fact is written once (`written_once`). What the platform now assigns (a claim's `role`,
  `planning`, `verification`, its `novelty` when a relation gives it, `verifiability`; the study's `origin`; a
  model's `weights`) and what other fields determine (the exploration's totals, its own `tests` and `questions`, a
  test's `verdict`, `preregistered`, `converted_from.converter`, a unit its variable's definition gives, a claim's
  `warrant` its argument support names, an axiom's `check`) are removed when they agree with what is derived, and
  listed, kept, when they do not: the writer decides. A claim's `limitations` are merged into the limitations'
  `affects`; both lists of corrections become `study.corrections`; `covers.questions` becomes `stages`; a figure's
  `underlying_data` moves into `shows`, which drops the results read off the figure (`read_from`); a quant estimate written in the evidence's own fields becomes a result; a
  manuscript that is the published paper is removed. A limitation lab export wrote for a deviation with category
  `analytic_flexibility` gets category `deviation` (lab record erratum of 2026-12-08). A claim that cited the
  estimate of evidence that holds nothing else cites its one result. A claim of an entry is not `cited` support
  (§3.15, rule 125): such support becomes a `depends_on` naming its versioned ID and an entry of `cited_claims`
  (`cited_entries`); a target without its version, and a claim left with no support, are listed. A plan is
  written once (§3.3.3, `plans_once`): the claims whose tests, estimates or explorations name one lab-record plan,
  or one registration, or, naming neither, are the same, become one item of `plans` that each names in `plan`
  (with its own `rules` when the plan decided each hypothesis by its own); claims whose copies of a plan disagree
  are listed, unchanged, never merged by a guess; an entry of `not_claimed` names its plan in place of its
  `lab_plan`;
- v0.49: the blocks of review 0.1 and qualitative 0.1, retired for new files (rule 129), become blocks of 0.2
  (`review_v0_2`, `qualitative_v0_2`), each fact written once: an extract moves into the `cited` support entry whose
  reference and locator it repeated (a claim's `contested_by` is kept as written); a reference's `artefact` is the
  artefact that names it; `flow.identified` is dropped when it is the searches' results summed; a claim's `counts`
  move to its plan, whose test no longer writes the quantities they give. A value that disagrees with what 0.2
  derives is kept and listed;
- v0.50: nothing to convert: a claim's planning and verification are derived (a formal claim, and an interpretive
  claim with no test or estimate, has no planning; an argued interpretation has a verification);
- v0.51 (`tables_v051`): a column holding the uncertainty of another column's values, which named it by the
  condition `uncertainty`, gives `field` instead, and so does a quantity that bound it; an evidence object with more
  than five result entries a table can hold records them as tables (`claimset.lab.tables.tabulate`), its intervals,
  `n` and uncertainties in columns with `field`, and every citation of a result moved names its row and column; a
  table of more than ten rows is held in a CSV file (`files`, when the caller gives a place to write it; otherwise
  it is listed);
- `schema_version` is set to the current version.
From v0.33 a claim inherits the assumptions of the methods studied only for its own subject (§3.2): the
assumptions a claim inherited under v0.32 and no longer does are listed, to be added to its own `assumptions`
where it does rest on them.
From v0.36 a claimset has one guarantor, a person: organisations in positions other than conversion
guarantor, and extra guarantors, are listed. What needs judgement is listed, not guessed: definitions without a `kind` (rule 63), claims that need an `about`
(rule 64 for principal claims, warning 27 for the others), figures that need a `function` (rule 67), evidence without a setup (rule 61) and evidence or artefacts
without an availability (rule 75), the
`exemplars` of qualitative evidence, which become excerpt results (rule 66), declarations (warning 29) and
highlights (warning 39).
"""

import json
import re

from .validate import (ENTRY_FIELDS, MAX_SHORT_CHARS, OLD_SETUP_ROLES, SCHEMA_VERSION, _named_definitions, as_dict,
                       as_list, claimset_text, claim_role, entry_of, field_path, shorten_term, study_of,
                       bind_quantity, bindable, inherited_assumptions, read_off, test_verdict)


def _is_assumption(claim):
    return any(isinstance(s, dict) and s.get("kind") == "assumption" for s in claim.get("support") or [])


def split_paper(doc, done):
    """v0.47 (§3.1): the object `paper` becomes `study` and `entry`, in place of it, keeping the file's order."""
    if not isinstance(doc.get("paper"), dict) or "study" in doc:
        return doc
    p = doc["paper"]                       # read as a paper whatever version the file declares
    study = {("lab_study" if k == "study" else k): v for k, v in p.items() if k not in ENTRY_FIELDS}
    entry = {k: v for k, v in p.items() if k in ENTRY_FIELDS}
    exploration = study.get("exploration")
    covers = exploration.get("covers") if isinstance(exploration, dict) else None
    if isinstance(covers, dict) and "other_papers" in covers:
        covers["other_claimsets"] = covers.pop("other_papers")
        done.append("study.exploration.covers: other_papers -> other_claimsets")
    out = {}
    for k, v in doc.items():
        if k == "paper":
            out["study"] = study
            if entry:
                out["entry"] = entry
        else:
            out[k] = v
    moved = [f for f in doc["paper"] if f in ENTRY_FIELDS]
    done.append("paper -> study" + (f" and entry ({', '.join(moved)})" if moved else "")
                + ("; paper.study -> study.lab_study" if "study" in doc["paper"] else ""))
    return out


def migrate(doc, files=None, stem="claimset"):
    """(migrated copy, list of changes made, list of things left to do). `files`: a dict that is given the files
    the migration writes, {path relative to the claimset's folder: text} (a long table's rows, v0.51), named after
    `stem`; without it, such tables are listed to move."""
    import copy
    out = copy.deepcopy(doc)
    done, todo = [], []
    out = split_paper(out, done)                    # read as the file's own version, before it is raised
    if out.get("schema_version") != SCHEMA_VERSION:
        done.append(f"schema_version {out.get('schema_version')} -> {SCHEMA_VERSION}")
        out["schema_version"] = SCHEMA_VERSION
    evidence = {e.get("id"): e for e in out.get("evidence") or [] if isinstance(e, dict)}
    defs = {d.get("id"): d for d in out.get("definitions") or [] if isinstance(d, dict) and isinstance(d.get("id"), str)}
    text = claimset_text(out)
    for k in _named_definitions(list(evidence.values()), set(defs)):
        d = defs[k]
        if isinstance(d.get("term"), str) and len(d["term"].strip()) > MAX_SHORT_CHARS and not d.get("symbol") \
                and not d.get("short") and shorten_term(d["term"], text) is None:
            todo.append(f"definitions:{k} \"{d['term'].strip()}\" is named in a table or a result: give it a short "
                        f"label, at most {MAX_SHORT_CHARS} characters (\"short\", v0.45, §3.2), for the key under the "
                        f"table")
    for c in out.get("claims") or []:
        est = c.get("estimate") if isinstance(c, dict) else None
        if not isinstance(est, dict) or not isinstance(est.get("estimands"), dict):
            continue
        evs = [evidence[s["evidence"]] for s in as_list(c.get("support"))
               if isinstance(s, dict) and s.get("evidence") in evidence]
        for name, q in est["estimands"].items():
            if not isinstance(q, dict) or q.get("table") is not None or not isinstance(q.get("variable"), str):
                continue
            hits = [h for e in evs for h in bind_quantity(q, bindable(e), [x for x in as_list(e.get("lab_runs"))
                                                                         if isinstance(x, str)])]
            if len(hits) > 1:
                todo.append(f"claims:{c.get('id')}.estimate.estimands.{name} matches {len(hits)} observations: if the "
                            f"plan fixed all of them as a grid of values to estimate, mark it a table estimand "
                            f"(\"table\": true, v0.44, §3.3.3) and remove it from not_obtained; otherwise give the "
                            f"conditions that pick one")
    for c in out.get("claims") or []:
        if not isinstance(c, dict) or c.get("novelty") != "extension":
            continue
        cited = {s.get("reference") for s in as_list(c.get("support")) if isinstance(s, dict) and s.get("kind") == "cited"}
        extended = {r.get("reference") for r in as_list(c.get("relations")) if isinstance(r, dict)
                    and r.get("type") == "extends"}
        if cited & extended - {None}:
            todo.append(f"claims.{c.get('id')}: labelled extension, it extends the work it cites as support "
                        f"({', '.join(sorted(cited & extended))}). If it states what that work establishes, label it "
                        f"synthesis and drop the extends relation (v0.43, §3.7); keep extension only if it goes beyond")
    for e in out.get("evidence") or []:
        if not isinstance(e, dict):
            continue
        setup = e.get("setup")
        if isinstance(setup, dict):
            renamed = {}
            for role, ids in setup.items():
                new = OLD_SETUP_ROLES.get(role, role)
                if new != role:
                    done.append(f"{e.get('id')}.setup: {role} -> {new}")
                renamed.setdefault(new, [])
                renamed[new] += [i for i in (ids if isinstance(ids, list) else [ids]) if i not in renamed[new]]
            e["setup"] = renamed
        for rs in e.get("results") or []:
            if isinstance(rs, dict) and "quantity" in rs and "variable" not in rs:
                rs_items = list(rs.items())
                rs.clear()
                rs.update({("variable" if k == "quantity" else k): v for k, v in rs_items})
                done.append(f"{e.get('id')}.{rs.get('id')}: quantity -> variable")
        for rs in e.get("results") or []:
            v = rs.get("value") if isinstance(rs, dict) else None
            if isinstance(v, dict) and "gloss" in v:
                gloss = v.pop("gloss")
                ext = rs.setdefault("ext", {})
                if isinstance(ext, dict):
                    ext.setdefault("linguistics", {})["gloss"] = gloss
                    exts = out.setdefault("extensions", {})
                    if isinstance(exts, dict):
                        exts.setdefault("linguistics", "0.1")
                done.append(f"{e.get('id')}.{rs.get('id')}: gloss -> ext.linguistics.gloss")
        if "exemplars" in e:
            todo.append(f"{e.get('id')}: record each exemplar as a result whose value is the excerpt "
                        f"{{text, locator}}, then remove exemplars (rule 66)")
    for coll in ("evidence", "artefacts"):
        for x in out.get(coll) or []:
            if isinstance(x, dict) and "availability" not in x:
                todo.append(f"{x.get('id')}: give its availability; not_stated when the claimset does not say (rule 75)")
            if coll == "evidence" and isinstance(x, dict) and x.get("profile") != "formal" and not x.get("setup"):
                todo.append(f"{x.get('id')}: give its setup, the parts of the study by role (rule 61)")
    guarantors = []
    for c in out.get("contributors") or []:
        if isinstance(c, dict) and c.get("type") == "organisation" and \
                set(c.get("positions") or []) - {"conversion_guarantor"}:
            todo.append(f"{c.get('id')}: an organisation is only ever a conversion guarantor (v0.36); the guarantor "
                        f"is one person with an ORCID iD; record a funder in study.declarations or an institution as "
                        f"a person's affiliation (rule 14)")
        if isinstance(c, dict) and "guarantor" in (c.get("positions") or []):
            guarantors.append(c.get("id"))
    if len(guarantors) > 1:
        todo.append(f"{', '.join(guarantors)}: one guarantor only, the person who submits (v0.36); give the others "
                    f"the position supervisor or contributor (rule 16)")
    for d in out.get("definitions") or []:
        if not isinstance(d, dict):
            continue
        if d.get("kind") == "measure":
            d["kind"] = "variable"
            done.append(f"{d.get('id')}: kind measure -> variable")
        if "kind" not in d:
            todo.append(f"{d['id']} ({d.get('term')}): give it a kind, what sort of thing the term names (rule 63)")
    if str(doc.get("schema_version")) in ("0.32",):
        defs = {d.get("id"): d for d in out.get("definitions") or [] if isinstance(d, dict)}
        evid = {e.get("id"): e for e in out.get("evidence") or [] if isinstance(e, dict)}
        for c in out.get("claims") or []:
            if not isinstance(c, dict):
                continue
            before = inherited_assumptions({k: v for k, v in c.items() if k != "about"}, defs, evid)
            now = set(inherited_assumptions(c, defs, evid)) | set(as_list(c.get("assumptions")))
            lost = [a for a in before if a not in now]
            if lost:
                todo.append(f"{c.get('id')}: no longer inherits {', '.join(lost)}, the assumptions of a method it is "
                            f"not about (§3.2); list in its assumptions those it rests on")
    for c in out.get("claims") or []:
        test = c.get("test") if isinstance(c, dict) else None
        if not isinstance(test, dict):
            continue
        moved = {}
        flags = test.get("flags")
        if isinstance(flags, list):
            qual = [f for f in flags if f in ("coded_before_plan", "codebook_changed_after_plan")]
            if qual:
                test["flags"] = [f for f in flags if f not in qual]
                if not test["flags"]:
                    del test["flags"]
                moved["test_flags"] = qual
        for name, q in list((test.get("quantities") or {}).items()) if isinstance(test.get("quantities"), dict) else []:
            if not isinstance(q, dict):
                continue
            if "count" in q:
                moved.setdefault("counts", {})[name] = q.pop("count")
                q["variable"] = f"count: {name}"
            elif "quantity" in q:
                items = list(q.items())
                q.clear()
                q.update({("variable" if k == "quantity" else k): v for k, v in items})
                done.append(f"{c.get('id')}.test.quantities.{name}: quantity -> variable")
        if moved:
            ext = c.setdefault("ext", {})
            if isinstance(ext, dict):
                ext.setdefault("qualitative", {}).update(moved)
                exts = out.setdefault("extensions", {})
                if isinstance(exts, dict):
                    exts.setdefault("qualitative", "0.1")
            done.append(f"{c.get('id')}: {', '.join(sorted(moved))} -> ext.qualitative")
    refs = out.get("references") if isinstance(out.get("references"), list) else None
    ref_ids = {as_dict(x).get("id") for x in refs or []}
    for c in out.get("claims") or []:
        test = c.get("test") if isinstance(c, dict) else None
        reg = test.get("registration") if isinstance(test, dict) else None
        if isinstance(reg, str) and reg.strip() and reg not in ref_ids:
            if refs is None:
                refs = out["references"] = []
            target, id_type = registration_target(reg)
            same = next((x for x in refs if as_dict(x).get("target") == target), None)
            if same is None:
                n = max([int(i[1:]) for i in ref_ids if isinstance(i, str) and i[1:].isdigit() and i[0] == "B"] or [0])
                same = {"id": f"B{n + 1}", "target": target, "id_type": id_type}
                refs.append(same)
                ref_ids.add(same["id"])
                if id_type == "url":
                    todo.append(f"references:{same['id']}: give the archive_uri of the registration {target} "
                                f"(rule 51)")
            test["registration"] = same["id"]
            done.append(f"{c.get('id')}.test.registration: {reg} -> reference {same['id']}")
        if isinstance(test, dict) and not test.get("lab_plan") and not test.get("registration"):
            todo.append(f"{c.get('id')}: a test makes its claim confirmatory and names its plan, lab_plan or "
                        f"registration; a hypothesis tested with no plan fixed in advance gives no test, and the "
                        f"claim is exploratory (rule 117)")
    for c in out.get("claims") or []:
        if not isinstance(c, dict) or "about" in c or _is_assumption(c):
            continue
        need = "rule 64" if claim_role(out, c) == "principal" else "warning 27"
        todo.append(f"{c.get('id')}: give its about, the atom of its statement ({need})")
    for a in out.get("artefacts") or []:
        if isinstance(a, dict) and a.get("kind") == "figure" and "function" not in a:
            todo.append(f"{a.get('id')}: give the figure its function, data_plot, specimen or diagram, and for a "
                        f"data plot the observations it shows (rule 67)")
    study = study_of(out)
    if study.get("origin") == "native" and "declarations" not in study:
        todo.append("study.declarations: ask the guarantor for funding and competing interests, and record ethics "
                    "and consent where people took part (warning 29)")
    evidence = {as_dict(e).get("id"): as_dict(e) for e in out.get("evidence") or []}
    for c in out.get("claims") or []:
        test = as_dict(as_dict(c).get("test"))
        if test_verdict(test) != "computed" or not isinstance(test.get("quantities"), dict):
            continue
        evs = [evidence[s["evidence"]] for s in as_list(c.get("support"))
               if isinstance(s, dict) and s.get("evidence") in evidence]
        for name, q in test["quantities"].items():
            if not isinstance(q, dict) or not isinstance(q.get("variable"), str) or q["variable"].startswith("count:"):
                continue
            hits = [h for e in evs for h in bind_quantity(q, bindable(e), as_list(e.get("lab_runs")))]
            if len(hits) != 1:
                todo.append(f"{c.get('id')}.test.quantities.{name}: binds {len(hits)} observations of "
                            f"{', '.join(e.get('id', '?') for e in evs) or 'no evidence'}; name the result entry or "
                            f"table cell its value was computed from, by its variable and conditions (rule 91)")
    if study.get("origin") == "native" and "highlights" not in study:
        todo.append("study.highlights: ask the guarantor which principal claims and own terms a reader should take "
                    "first, at most five (§3.1, warning 39)")
    written_once(out, done, todo)
    cited_entries(out, done, todo)
    plans_once(out, done, todo)
    review_v0_2(out, done, todo)
    qualitative_v0_2(out, done, todo)
    v060(out, done, todo)
    tables_v051(out, done, todo, files, stem)
    return out, done, todo


def _quantities(out):
    """Every test quantity and estimand of the file: on its claims and on its plans (v0.48)."""
    holders = [as_dict(c) for c in as_list(out.get("claims"))] + [as_dict(p) for p in as_list(out.get("plans"))]
    for h in holders:
        for part, key in (("test", "quantities"), ("estimate", "estimands")):
            qs = as_dict(as_dict(h.get(part)).get(key))
            for q in qs.values():
                if isinstance(q, dict):
                    yield q


def _rewrite_refs(out, moved):
    """Each citation of a moved observation, `moved` {old reference: [new references]}, in support entries,
    relations and figures' `shows`, replaced by where it went."""
    def fix(refs):
        new = []
        for x in refs:
            for y in moved.get(x, [x]):
                if y not in new:
                    new.append(y)
        return new
    n = 0
    for c in as_list(out.get("claims")):
        for key in ("support", "relations"):
            for s in as_list(as_dict(c).get(key)):
                if isinstance(s, dict) and isinstance(s.get("results"), list) and any(x in moved for x in s["results"]):
                    s["results"] = fix(s["results"])
                    n += 1
    for a in as_list(out.get("artefacts")):
        if isinstance(a, dict) and isinstance(a.get("shows"), list) and any(x in moved for x in a["shows"]):
            a["shows"] = fix(a["shows"])
            n += 1
    return n


def _next_artefact_id(out):
    taken = {as_dict(a).get("id") for a in as_list(out.get("artefacts"))}
    k = 1
    while f"A{k}" in taken:
        k += 1
    return f"A{k}"


def tables_v051(out, done, todo, files=None, stem="claimset"):
    """§3.4: uncertainty columns give `field` (v0.51); every result entry a table can hold becomes a cell of a
    table (v0.60; more than five of them, in v0.51); a table of more than ten rows goes to a CSV file (v0.51)."""
    from .lab import tables as _tables
    from .validate import ENUM, MAX_INLINE_ROWS, table_can_hold
    # 1. A column of uncertainties: condition `uncertainty` -> field uncertainty.<kind>
    for e in as_list(out.get("evidence")):
        for tb in as_list(as_dict(e).get("tables")):
            if not isinstance(tb, dict) or not isinstance(tb.get("columns"), list):
                continue
            plain = {json.dumps([c if isinstance(c, str) else c.get("variable"),
                                 as_dict(as_dict(c).get("conditions")), as_dict(c).get("statistic")],
                                sort_keys=True, default=str)
                     for c in tb["columns"] if "uncertainty" not in as_dict(as_dict(c).get("conditions"))}
            for i, c in enumerate(tb["columns"]):
                kind = as_dict(as_dict(c).get("conditions")).get("uncertainty")
                if kind is None:
                    continue
                conds = {k: v for k, v in c["conditions"].items() if k != "uncertainty"}
                key = json.dumps([c.get("variable"), conds, c.get("statistic")], sort_keys=True, default=str)
                where = f"evidence:{e.get('id')}.tables:{tb.get('id')}.columns[{i}]"
                if kind not in ENUM["uncertainty_kind"] or key not in plain:
                    todo.append(f"{where}: a column of uncertainties ({kind}) with no column of the values they "
                                f"belong to; from v0.51 it gives field uncertainty.<kind> beside that column (§3.4, "
                                f"rule 133)")
                    continue
                new = {k: v for k, v in c.items() if k != "conditions"}
                if conds:
                    new["conditions"] = conds
                new["field"] = f"uncertainty.{kind}"
                tb["columns"][i] = {k: new[k] for k in ("variable", "conditions", "statistic", "approximate", "field")
                                    if k in new}
                done.append(f"{where}: the condition uncertainty {kind} -> field uncertainty.{kind}")
    for q in _quantities(out):
        kind = as_dict(q.get("conditions")).get("uncertainty")
        if kind in ENUM["uncertainty_kind"] and q.get("field", "value") == "value":
            q["conditions"] = {k: v for k, v in q["conditions"].items() if k != "uncertainty"}
            if not q["conditions"]:
                del q["conditions"]
            q["field"] = f"uncertainty.{kind}"
            done.append(f"a quantity of {q.get('variable')} reads field uncertainty.{kind} (was its condition)")
    # 2. Result entries a table can hold -> tables
    for e in as_list(out.get("evidence")):
        if not isinstance(e, dict) or e.get("profile") == "formal":
            continue
        results = [x for x in as_list(e.get("results")) if isinstance(x, dict)]
        if not any(table_can_hold(x) for x in results):
            continue
        eid = e.get("id")
        # only the entries a table can hold are moved: the others stay, with their IDs
        events = [{"id": x.get("id"), "seq": i, "body": x} for i, x in enumerate(results) if table_can_hold(x)]
        cols = {}
        own = [t for t in as_list(e.get("tables")) if isinstance(t, dict)]
        # the new tables are numbered after the evidence's own, whatever those are called: counting them (T2 alone,
        # or T1 and T3) gave a new table the ID of one that was there, so a citation of the new table's row or column
        # read the other table, and both, when long, were written to one file
        numbers = [int(x.group(1)) for x in (re.fullmatch(r"T(\d+)", t["id"]) for t in own
                                              if isinstance(t.get("id"), str)) if x]
        tables, entries, refs = _tables.tabulate(events, eid, columns=cols, first=max(numbers, default=0) + 1)
        if not tables:
            todo.append(f"evidence:{eid}.results: result entries a table can hold, "
                        f"which could not be made into tables (two record the same observation?): record them as "
                        f"tables (§3.4, rule 131)")
            continue
        e["tables"] = own + tables
        back = {ref: old for old, ref in refs.items()}
        for x in entries:                           # an entry no table took keeps the ID it had
            old = back.get(f"{eid}.{x.get('id')}")
            if old is not None:
                x["id"] = old
                refs.pop(old)
        order = {id(x): i for i, x in enumerate(results)}
        by_id = {x.get("id"): x for x in results}
        entries = sorted([x for x in results if not table_can_hold(x)] + entries,
                         key=lambda x: order.get(id(by_id.get(x.get("id"), x)), len(order)))
        left = [x.get("id") for x in entries if table_can_hold(x)]
        if left:
            todo.append(f"evidence:{eid}.results {', '.join(map(str, left))}: two entries record the same "
                        f"observation, so no table holds them: remove the repeat, or tell them apart by a condition "
                        f"(§3.4, rule 131)")
        if entries:
            e["results"] = entries
        else:
            e.pop("results", None)
        moved = {f"{eid}.{rid}": [ref] + ([cols[rid]] if rid in cols else []) for rid, ref in refs.items()
                 if isinstance(rid, str)}
        moved = {k: v for k, v in moved.items() if v != [k]}
        _rewrite_refs(out, moved)
        done.append(f"evidence:{eid}: {len(results) - len(entries)} result entr"
                    f"{'y' if len(results) - len(entries) == 1 else 'ies'} -> table(s) "
                    f"{', '.join(t['id'] for t in tables)}; their citations name the rows and columns")
        todo.append(f"evidence:{eid}.tables {', '.join(t['id'] for t in tables)}: give each a self-contained "
                    f"description (made from its columns: {'; '.join(t['description'] for t in tables)}), and check "
                    f"that each claim citing them cites the rows and columns it rests on (§3.4)")
        if any(x.get("artefact") for x in results if table_can_hold(x)):
            todo.append(f"evidence:{eid}: results moved into tables named the artefact of their full data; name it "
                        f"in each table's artefact")
    # 3. A table of more than ten rows -> a CSV file
    for e in as_list(out.get("evidence")):
        for tb in as_list(as_dict(e).get("tables")):
            if not isinstance(tb, dict) or not _tables.to_file(tb, MAX_INLINE_ROWS):
                continue
            where = f"evidence:{e.get('id')}.tables:{tb.get('id')}"
            if files is None:
                todo.append(f"{where}: {len(tb['rows'])} rows: hold them in a CSV file of the package (rows_file "
                            f"and n_rows; §3.4, rule 132); `claimset migrate FILE` writes it")
                continue
            path = f"files/{stem}.{e.get('id')}.{tb.get('id')}.csv"
            text, artefact = _tables.table_file(tb, e.get("id"), path)
            if isinstance(study_of(out).get("licence"), str):
                artefact["licence"] = study_of(out)["licence"]      # the study's values, under its licence
            aid = _next_artefact_id(out)
            out.setdefault("artefacts", []).append(dict({"id": aid}, **artefact))
            files[path] = text
            n = len(tb.pop("rows"))
            tb["rows_file"], tb["n_rows"] = aid, n
            e["artefacts"] = list(dict.fromkeys(as_list(e.get("artefacts")) + [aid]))
            done.append(f"{where}: its {n} rows -> {path} (artefact {aid})")


SCOPE_KEY_WORDS = {"population": "population", "setting": "setting", "period": "period", "geography": "geography",
                   "language": "language", "data_type": "data type"}


#: The values of `planning` before v0.60 that said, beside confirmatory, what another field records (§3.3.3).
PLANNED_BEFORE_V060 = ("confirmatory_with_deviations", "planned_estimate")


def _two_plannings(c, w, done):
    """v0.60: a claim's planning is `confirmatory` or `exploratory`. What the two other values added is recorded
    where it always was: the plan's `estimate`, and the limitation of category `deviation`. A `planning_changed`
    that then names the planning the claim has says nothing and goes."""
    if c.get("planning") in PLANNED_BEFORE_V060:
        done.append(f"{w}: planning {c['planning']} -> confirmatory")
        c["planning"] = "confirmatory"
    pc = c.get("planning_changed")
    if isinstance(pc, dict) and pc.get("from") in PLANNED_BEFORE_V060:
        pc["from"] = "confirmatory"
        done.append(f"{w}: planning_changed.from -> confirmatory")


def v060(out, done, todo):
    """v0.60: a claim's `assessments` become its one `strength`; `provenance` and `field_provenance` go, a field a
    conversion inferred becoming a departure; `study.corrections` is `study.departures`; a scope is two lists,
    `conditions` and `excludes`, and holds what `about.conditions` held; a support entry writes no `kind` that what
    it points to gives (§2.2, §3.1, §3.3.2, §3.3.5, §4, §5)."""
    from .validate import DEF_ID_RE, derived_support_kind
    study = out.get("study") if isinstance(out.get("study"), dict) else {}
    converted = study.get("converted_from") is not None
    defs = [d for d in as_list(out.get("definitions")) if isinstance(d, dict) and isinstance(d.get("id"), str)]
    labels = {}
    for d in defs:
        for label in (d.get("term"), d.get("short")):
            if isinstance(label, str) and label.strip():
                labels.setdefault(" ".join(label.split()).casefold(), d["id"])
    if "corrections" in study:
        study["departures"] = as_list(study.get("departures")) + [x for x in as_list(study.pop("corrections"))]
        done.append("study.corrections -> study.departures")
    inferred, had_provenance = [], 0
    for c in as_list(out.get("claims")):
        if not isinstance(c, dict):
            continue
        w = f"claims:{c.get('id')}"
        _two_plannings(c, w, done)
        # strength
        if "assessments" in c:
            found = [a for a in as_list(c.pop("assessments")) if isinstance(a, dict)]
            own = [a for a in found if a.get("by") == "author"]
            if own:
                a = own[0]
                c["strength"] = {k2: a[k1] for k1, k2 in (("strength", "level"), ("rationale", "rationale"),
                                                         ("source_span", "source_span")) if k1 in a}
                done.append(f"{w}: assessments -> strength ({a.get('strength')})")
                if not (isinstance(a.get("rationale"), str) and a["rationale"].strip()):
                    todo.append(f"{w}.strength: give its rationale, why the claim has this strength (rule 139)")
            other = [a for a in found if a not in own[:1]]
            if other:
                todo.append(f"{w}: {len(other)} assessment(s) not by the authors, or beyond the first, were removed: "
                            f"a claimset records the authors' one strength; a reviewer's judgement is a review "
                            f"(revision specification)")
            elif not own:
                done.append(f"{w}: empty assessments removed")
        # provenance
        spans = "; ".join(x for x in as_list(c.get("source_spans")) if isinstance(x, str))
        had_provenance += "provenance" in c or "field_provenance" in c
        if c.pop("provenance", None) == "inferred" and converted:
            inferred.append((f"{c.get('id')}.statement", spans))
        for path, v in as_dict(c.pop("field_provenance", None)).items():
            if v == "inferred" and converted:
                inferred.append((f"{c.get('id')}.{path}", spans))
        # scope and about.conditions
        about = c.get("about") if isinstance(c.get("about"), dict) else {}
        old = c.get("scope") if isinstance(c.get("scope"), dict) else {}
        moved = as_list(about.pop("conditions", None)) if "conditions" in about else []
        if old or moved:
            def item(x, key=None):
                x = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)
                named = labels.get(" ".join(x.split()).casefold())
                return named or (f"{SCOPE_KEY_WORDS[key]}: {x}" if key else x)
            conds = [x for x in moved if isinstance(x, str) and x.strip()]
            for key in SCOPE_KEY_WORDS:
                if old.get(key) not in (None, "", []):
                    conds += [item(x, key) for x in (old[key] if isinstance(old[key], list) else [old[key]])]
            given = old.get("conditions")
            conds += [item(x) for x in (given if isinstance(given, list) else [given] if given else [])]
            excl = old.get("excludes")
            excl = [item(x) for x in (excl if isinstance(excl, list) else [excl] if excl else [])]
            extra = [k for k in old if k not in SCOPE_KEY_WORDS and k not in ("conditions", "excludes")]
            for k in extra:
                conds += [f"{k.replace('_', ' ')}: {x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)}"
                          for x in (old[k] if isinstance(old[k], list) else [old[k]]) if x not in (None, "")]
            new = {}
            if conds:
                new["conditions"] = list(dict.fromkeys(conds))
            if excl:
                new["excludes"] = list(dict.fromkeys(excl))
            if new != old:
                if new:
                    c["scope"] = new
                else:
                    c.pop("scope", None)
                done.append(f"{w}.scope: conditions and excludes" + (
                    f", with what about.conditions held ({', '.join(map(str, moved))})" if moved else ""))
                named = [k for k in SCOPE_KEY_WORDS if old.get(k) not in (None, "", [])
                         and not all(DEF_ID_RE.match(item(x, k)) for x in (old[k] if isinstance(old[k], list)
                                                                           else [old[k]]))]
                if named:
                    todo.append(f"{w}.scope.conditions: {', '.join(named)} kept as text: where the claimset defines "
                                f"it, or several claims share it, name its definition by ID instead (§3.3.2)")
        # support kinds
        for i, sup in enumerate(as_list(c.get("support"))):
            if not isinstance(sup, dict) or "kind" not in sup:
                continue
            given = derived_support_kind(out, sup)
            if given == sup["kind"]:
                del sup["kind"]
            elif given is not None:
                todo.append(f"{w}.support[{i}]: kind is {sup['kind']}, but what the entry points to gives {given}: "
                            f"point it to what supports the claim, and remove kind (§4, rule 137)")
    if inferred:
        study["departures"] = as_list(study.get("departures")) + [
            {"kind": "inferred", "field": f, "where": spans or "not stated in the source",
             "reason": "Inferred by the conversion: the source does not state it."} for f, spans in inferred]
        done.append(f"study.departures: + {len(inferred)} field(s) the conversion inferred "
                    f"({', '.join(f for f, _ in inferred)}; were provenance and field_provenance)")
        todo.append("study.departures: for each entry of kind inferred, say in reason what it was inferred from")
    if had_provenance:
        done.append(f"claims: provenance and field_provenance removed from {had_provenance} claim(s) (a native claimset is "
                    f"its authors' own; a converted one gives source_spans)")


def _declare(out, name, version, done):
    exts = out.get("extensions")
    if isinstance(exts, dict) and exts.get(name) != version:
        done.append(f"extensions.{name}: {exts.get(name)} -> {version}")
        exts[name] = version


def _drop_empty_block(obj, name):
    """Remove an extension's block from an object when it is empty, and `ext` when it holds nothing else."""
    ext = obj.get("ext")
    if isinstance(ext, dict) and ext.get(name) == {}:
        del ext[name]
        if not ext:
            del obj["ext"]


def review_v0_2(out, done, todo):
    """v0.49 (review 0.2, spec/extensions/review-v0.2.md): the blocks of review 0.1 become blocks of 0.2, each fact
    written once. A claim's extracts move into the cited support entries they quote (the entry with the extract's
    reference and locator; one is added when the claim cites the work at that locator nowhere, and the writer is told);
    `contested_by` is kept as written; a reference's `artefact` is
    dropped once the artefact names the reference (set when it names none; kept and listed when it names another);
    `flow.identified` is dropped when it is the searches' results summed (kept and listed otherwise)."""
    if as_dict(out.get("extensions")).get("review") != "0.1":
        return
    review_blocks(out, done, todo)
    _declare(out, "review", "0.2", done)


def review_blocks(out, done, todo):
    """The moves of review_v0_2, which lab export also makes on the blocks it writes (lab record §9)."""
    refs = {r.get("id"): r for r in as_list(out.get("references")) if isinstance(r, dict)}
    arts = {a.get("id"): a for a in as_list(out.get("artefacts")) if isinstance(a, dict)}
    for rid, r in refs.items():
        block = as_dict(as_dict(r.get("ext")).get("review"))
        if "artefact" not in block:
            continue
        aid, w = block["artefact"], f"references:{rid}.ext.review.artefact"
        a = arts.get(aid) if isinstance(aid, str) else None
        if a is not None and a.get("reference") in (None, rid):
            if a.get("reference") is None:
                a["reference"] = rid
                done.append(f"artefacts:{aid}.reference: {rid} (the copy of {rid} that was read, review 0.2 §1.1)")
            del block["artefact"]
            done.append(f"{w} removed: the artefact {aid} names {rid} (review 0.2 §1.1)")
        else:
            todo.append(f"{w} names {json.dumps(aid)}, " + (f"which names {a.get('reference')}, not {rid}"
                                                             if a is not None else "which is not an artefact of the "
                                                                                   "file")
                        + ": in review 0.2 the artefact holding the copy that was read names the reference (§1.1). "
                          "Set the right artefact's reference, then remove artefact here")
    for c in as_list(out.get("claims")):
        if not isinstance(c, dict):
            continue
        block = as_dict(c.get("ext")).get("review")
        if not isinstance(block, dict):
            continue
        cid = c.get("id")
        if isinstance(block.get("extracts"), list):
            kept = []
            for i, e in enumerate(block["extracts"]):
                where = f"claims:{cid}.ext.review.extracts[{i}]"
                if not isinstance(e, dict) or not isinstance(e.get("reference"), str):
                    kept.append(e)
                    todo.append(f"{where}: an extract names the reference of a cited support entry of the claim; "
                                f"move its passage into that entry's ext.review.extracts (review 0.2 §1.2)")
                    continue
                support = c.setdefault("support", []) if isinstance(c.get("support", []), list) else None
                if support is None:
                    kept.append(e)
                    continue
                cited = [s for s in support if isinstance(s, dict) and s.get("kind") == "cited"
                         and s.get("reference") == e["reference"]]
                same = [s for s in cited if s.get("locator") == e.get("locator")]
                passage = {k: v for k, v in e.items() if k not in ("reference", "locator")}
                if same:
                    entry = same[0]
                elif e.get("locator") is not None or not cited:
                    entry = {"kind": "cited", "reference": e["reference"]}
                    if e.get("locator") is not None:
                        entry["locator"] = e["locator"]
                    support.append(entry)
                    todo.append(f"{where}: the claim cited {e['reference']} nowhere"
                                + (f" at {json.dumps(e.get('locator'))}" if e.get("locator") is not None else "")
                                + ": a cited support entry was added for its extract (review 0.2 §1.2); check it, and "
                                  "merge it with the claim's other citation of the work if they are the same place")
                else:
                    entry = cited[0]
                    todo.append(f"{where}: the extract gave no locator, and the claim cites {e['reference']} at "
                                f"{json.dumps(entry.get('locator'))}: it was put in that support entry (review 0.2 "
                                f"§1.2); check that the passage is there")
                ext = entry.setdefault("ext", {})
                ext.setdefault("review", {}).setdefault("extracts", []).append(passage)
                done.append(f"{where} -> the cited support entry of {e['reference']}"
                            + (f" at {json.dumps(entry['locator'])}" if entry.get("locator") is not None else ""))
            if kept:
                block["extracts"] = kept
            else:
                del block["extracts"]
        _drop_empty_block(c, "review")
    study = study_of(out)
    block = as_dict(as_dict(study.get("ext")).get("review"))
    flow = block.get("flow")
    if isinstance(flow, dict) and "identified" in flow and as_list(block.get("searches")):
        results = [as_dict(s).get("results") for s in block["searches"]]
        total = sum(n for n in results if isinstance(n, int) and not isinstance(n, bool))
        if flow["identified"] == total and all(isinstance(n, int) and not isinstance(n, bool) for n in results):
            del flow["identified"]
            done.append("study.ext.review.flow.identified removed (the searches' results summed, review 0.2 §1.3)")
        else:
            todo.append(f"study.ext.review.flow.identified is {json.dumps(flow['identified'])}, but the searches "
                        f"returned {total} records: in review 0.2 it is their sum and is not written (§1.3). Correct "
                        f"the searches' results if a count is wrong, then remove identified")


def qualitative_v0_2(out, done, todo):
    """v0.49 (qualitative 0.2, spec/extensions/qualitative-v0.2.md): a claim's counts move to the plan of its test,
    once, and the test no longer writes the quantity `{"variable": "count: <name>"}` each gives. Counts that
    disagree between the claims of one plan, or a claim without a plan, are listed, unchanged."""
    if as_dict(out.get("extensions")).get("qualitative") != "0.1":
        return
    counts_to_plans(out, done, todo)
    _declare(out, "qualitative", "0.2", done)


def counts_to_plans(out, done, todo):
    """The move of qualitative_v0_2, which lab export also makes once it has written the plans (lab record §9):
    each claim's counts to its plan, once, and the quantities they give out of the plan's test."""
    plans = {p.get("id"): p for p in as_list(out.get("plans")) if isinstance(p, dict)}
    for c in as_list(out.get("claims")):
        if not isinstance(c, dict):
            continue
        block = as_dict(c.get("ext")).get("qualitative")
        if not isinstance(block, dict) or not isinstance(block.get("counts"), dict):
            continue
        cid = c.get("id")
        plan = plans.get(c.get("plan")) if isinstance(c.get("plan"), str) else None
        if plan is None or not isinstance(plan.get("test"), dict):
            todo.append(f"claims:{cid}.ext.qualitative.counts: counts are quantities of a test, and in qualitative 0.2 "
                        f"they are on the test's plan (§1.3); the claim names no plan with a test: give it one, then "
                        f"run `claimset migrate` again")
            continue
        pw = f"plans:{plan['id']}"
        mine = plan.setdefault("ext", {}).setdefault("qualitative", {}).setdefault("counts", {})
        clash = [n for n, v in block["counts"].items() if n in mine and mine[n] != v]
        if clash:
            todo.append(f"claims:{cid}.ext.qualitative.counts: {', '.join(clash)} differ from the counts of the same "
                        f"name another claim of {plan['id']} gives: a plan's counts are written once, on it "
                        f"(qualitative 0.2 §1.3); make them agree, then run `claimset migrate` again")
            continue
        mine.update(block["counts"])
        del block["counts"]
        done.append(f"claims:{cid}.ext.qualitative.counts -> {pw}.ext.qualitative.counts")
        _drop_empty_block(c, "qualitative")
    from .extensions.qualitative_count import result_variable
    for pid, plan in plans.items():
        counts = as_dict(as_dict(as_dict(plan.get("ext")).get("qualitative")).get("counts"))
        test = as_dict(plan.get("test"))
        quantities = test.get("quantities")
        if not counts or not isinstance(quantities, dict):
            continue
        for name in counts:
            q = quantities.get(name)
            if q == {"variable": result_variable(name)}:
                del quantities[name]
                done.append(f"plans:{pid}.test.quantities.{name} removed (the count {name} gives it, qualitative 0.2 "
                            f"§1.3)")
            elif q is not None:
                todo.append(f"plans:{pid}.test.quantities.{name} is {json.dumps(q)}: in qualitative 0.2 the count "
                            f"{name} gives the quantity {{\"variable\": \"{result_variable(name)}\"}}, which is not "
                            f"written (§1.3); remove it, or rename the count if the quantity binds something else")
        if not quantities:
            del test["quantities"]


def _plan_key(c, kind):
    """What makes claims one plan: the lab-record plan their body names; else the registration, with the kind of
    body (a registration may fix tests and estimates); else the body and time themselves."""
    body = as_dict(c.get(kind))
    if isinstance(body.get("lab_plan"), str) and body["lab_plan"]:
        return ("lab plan", body["lab_plan"])
    if isinstance(body.get("registration"), str) and body["registration"]:
        return ("registration", body["registration"], kind)
    return ("same", kind, json.dumps([body, c.get("planned_at"), c.get("planned_at_anchor")], sort_keys=True))


def _one_plan(cs, kind):
    """The plan of claims grouped by `_plan_key`: (plan without its ID, {claim ID: its rules}, []), or (None, None,
    [what differs]) when the claims' copies of the plan disagree."""
    from .validate import with_rules
    differ = []
    for f in ("planned_at", "planned_at_anchor"):
        if len({json.dumps(c.get(f)) for c in cs}) > 1:
            differ.append(f)
    kinds = {next((k for k in ("test", "estimate", "exploration") if isinstance(c.get(k), dict)), None) for c in cs}
    if len(kinds) > 1:
        return None, None, ["what the plan fixed (a test on some claims, an estimate or an exploration on others)"]
    plan = {f: cs[0][f] for f in ("planned_at", "planned_at_anchor") if f in cs[0]}
    if kind != "test":
        if len({json.dumps(c[kind], sort_keys=True) for c in cs}) > 1:
            fields = sorted({f for c in cs for f in c[kind]
                             if len({json.dumps(x[kind].get(f), sort_keys=True) for x in cs}) > 1})
            differ += [f"{kind}.{f}" for f in fields]
        plan[kind] = cs[0][kind]
        return (None, None, differ) if differ else (plan, {}, [])
    tests = [{k: v for k, v in c["test"].items() if k != "verdict"} for c in cs]
    shared = {}
    for f in ("runs", "lab_plan", "registration", "addresses", "flags"):
        values = {json.dumps(t.get(f), sort_keys=True) for t in tests}
        if len(values) > 1:
            differ.append(f"test.{f}")
        elif f in tests[0]:
            shared[f] = tests[0][f]
    quantities = {}
    for t in tests:
        for name, q in as_dict(t.get("quantities")).items():
            if name in quantities and quantities[name] != q:
                differ.append(f"test.quantities.{name}")
            quantities.setdefault(name, q)
    if differ:
        return None, None, sorted(set(differ), key=differ.index)
    test = {}
    rules = {}
    own = ("framework", "parameters", "supported", "not_supported")
    if len({json.dumps([t.get(f) for f in own], sort_keys=True) for t in tests}) == 1:
        test.update({f: tests[0][f] for f in own if f in tests[0]})
    else:
        frameworks = {json.dumps(t.get("framework")) for t in tests}
        if len(frameworks) == 1 and "framework" in tests[0]:
            test["framework"] = tests[0]["framework"]
        params = [as_dict(t.get("parameters")) for t in tests]
        common = {k: v for k, v in params[0].items() if all(k in p and p[k] == v for p in params[1:])}
        if common:
            test["parameters"] = common
        for c, t, p in zip(cs, tests, params):
            r = {}
            if "framework" not in test and "framework" in t:
                r["framework"] = t["framework"]
            mine = {k: v for k, v in p.items() if k not in common}
            if mine:
                r["parameters"] = mine
            r.update({f: t[f] for f in ("supported", "not_supported") if f in t})
            rules[c.get("id")] = r
    if quantities:
        test["quantities"] = quantities
    test.update(shared)
    test = {k: test[k] for k in dict.fromkeys([*tests[0], *test]) if k in test}       # in the order it was written
    plan["test"] = test
    for c, t in zip(cs, tests):                       # each claim reads back the test it gave
        read = with_rules(test, rules.get(c.get("id")))
        if read != t:
            own, got = set(as_dict(t.get("quantities"))), set(as_dict(read.get("quantities")))
            if own - got:
                differ.append(f"the quantities of {c.get('id')} that its own rules do not use "
                              f"({', '.join(sorted(own - got))})")
            elif got - own:
                differ.append(f"test.quantities ({', '.join(sorted(got - own))}, which {c.get('id')} does not give)")
            else:
                differ.append(f"what {c.get('id')} reads from the plan")
    return (None, None, differ) if differ else (plan, rules, [])


def plans_once(out, done, todo):
    """v0.48 (§3.3.3, *Plans*): a plan is written once, in `plans`, and each claim it decided names it. The claims
    whose tests (estimates, explorations) name one lab-record plan, or one registration, or, naming neither, are the
    same, become one plan; claims whose copies of a plan disagree are listed, unchanged, for the writer to decide.
    Each entry of `not_claimed` names its plan by `plan` in place of `lab_plan`."""
    from .validate import PLANNED_CLAIM_FIELDS, plan_lab_plan
    claims = [c for c in as_list(out.get("claims")) if isinstance(c, dict)]
    plans = [p for p in as_list(out.get("plans")) if isinstance(p, dict)]
    numbers = [int(p["id"][1:]) for p in plans if isinstance(p.get("id"), str) and re.match(r"^G\d+$", p["id"])]
    next_id = [max(numbers, default=0)]

    def new_id():
        next_id[0] += 1
        return f"G{next_id[0]}"

    groups = {}
    kind_of = {}                                        # what each claim's plan fixed, for not_claimed below
    for c in claims:
        kinds = [k for k in ("test", "estimate", "exploration") if isinstance(c.get(k), dict)]
        kind = kinds[0] if kinds else None
        kind_of[c.get("id")] = kind
        if len(kinds) > 1:
            todo.append(f"claims:{c.get('id')}: gives {' and '.join(kinds)}: a plan fixed one of them (§3.3.3, "
                        f"rule 117). Keep what its plan fixed, then run `claimset migrate` again")
            continue
        if kind is None:
            if any(f in c for f in ("planned_at", "planned_at_anchor")):
                todo.append(f"claims:{c.get('id')}: planned_at with no test, estimate or exploration: the time of a "
                            f"plan goes with what the plan fixed, in plans (§3.3.3); give the plan, or remove it")
            continue
        groups.setdefault(_plan_key(c, kind), (kind, []))[1].append(c)
    made = []
    for key, (kind, cs) in groups.items():
        ids = ", ".join(str(c.get("id")) for c in cs)
        if any("verdict" in as_dict(c.get("test")) for c in cs):
            todo.append(f"claims {ids}: their plan is written once, in plans, when the test's verdict above is "
                        f"settled: run `claimset migrate` again")
            continue
        plan, rules, differ = _one_plan(cs, kind)
        if plan is None:
            what = f"lab plan {key[1]}" if key[0] == "lab plan" else f"registration {key[1]}" \
                if key[0] == "registration" else "the same plan"
            todo.append(f"claims {ids}: their {kind}s name {what}, but differ in {'; '.join(differ)}. A plan is "
                        f"written once (plans, §3.3.3), and v0.48 refuses a {kind} on a claim (rule 128): "
                        + ("make the copies agree, then run `claimset migrate` again"
                           if key[0] == "lab plan" else
                           "make the copies agree, then run `claimset migrate` again; or, if they are different plans "
                           "of one registration, list each in plans and name it in its claims' plan"))
            continue
        pid = new_id()
        plan = {"id": pid, **plan}
        plans.append(plan)
        made.append(pid)
        for c in cs:
            for f in PLANNED_CLAIM_FIELDS:
                c.pop(f, None)
            c["plan"] = pid
            if rules.get(c.get("id")):
                c["rules"] = rules[c["id"]]
        named = f" (lab plan {key[1]})" if key[0] == "lab plan" else f" (registration {key[1]})" \
            if key[0] == "registration" else ""
        done.append(f"claims {ids}: {kind}, planned_at and planned_at_anchor -> plans:{pid}{named}; each names it in "
                    f"plan" + (", with its own rules" if rules else ""))
    by_lab = {plan_lab_plan(p): p["id"] for p in plans if plan_lab_plan(p)}
    exp = as_dict(as_dict(out.get("study")).get("exploration"))
    for i, x in enumerate(as_list(exp.get("not_claimed"))):
        if not isinstance(x, dict) or not isinstance(x.get("lab_plan"), str) or not x["lab_plan"]:
            continue
        lp = x["lab_plan"]
        if lp not in by_lab:
            # a verdict is a test's; else the plan is of the kind of the plan that repeated it, whose claim `into` is
            kind = "test" if "outcome" in x else kind_of.get(x.get("into")) if isinstance(x.get("into"), str) \
                else None
            if kind not in ("test", "estimate"):
                todo.append(f"study.exploration.not_claimed[{i}]: lab_plan {lp} -> plan: list its plan in plans, "
                            f"{{id, test: {{lab_plan: {lp}}}}} for a test or {{id, estimate: {{lab_plan: {lp}}}}} "
                            f"for an estimate, and name it here in plan in place of lab_plan (§3.1.1, rule 127)")
                continue
            pid = new_id()
            plans.append({"id": pid, kind: {"lab_plan": lp}})
            by_lab[lp] = pid
            made.append(pid)
        entry = {("plan" if k == "lab_plan" else k): (by_lab[lp] if k == "lab_plan" else v) for k, v in x.items()}
        x.clear()
        x.update(entry)
        done.append(f"study.exploration.not_claimed[{i}]: lab_plan {lp} -> plan {by_lab[lp]}")
    if made:
        keyed = {}
        for k, v in out.items():
            if k != "plans":
                keyed[k] = v
            if k == "claims":
                keyed["plans"] = plans
        if "plans" not in keyed:
            keyed["plans"] = plans
        out.clear()
        out.update(keyed)


def cited_entries(out, done, todo):
    """v0.48 (§3.15, rule 125): a claim of an entry is not `cited` support. Each `cited` support entry naming one by
    its versioned ID, directly or through a reference, becomes a `depends_on` of the claim and an entry of
    `cited_claims` (the platform copies its name and statement); a reference that nothing names any more is removed.
    A target without its version, and a claim left without support, are listed."""
    from .validate import CITED_TARGET_RE, ENTRY_CLAIM_RE
    refs = {b.get("id"): b for b in as_list(out.get("references")) if isinstance(b, dict)}
    listed = [as_dict(x).get("target") for x in as_list(out.get("cited_claims"))]
    moved_refs = set()
    for c in as_list(out.get("claims")):
        if not isinstance(c, dict) or not isinstance(c.get("support"), list):
            continue
        w = f"claims:{c.get('id')}"
        keep = []
        for s in c["support"]:
            s_ = as_dict(s)
            target = s_.get("target")
            if s_.get("kind") == "cited" and "reference" in s_:
                target = as_dict(refs.get(s_["reference"])).get("target")
            target = target.strip() if isinstance(target, str) else target
            if s_.get("kind") != "cited" or not (isinstance(target, str) and ENTRY_CLAIM_RE.match(target)):
                keep.append(s)
                continue
            if not CITED_TARGET_RE.match(target):
                todo.append(f"{w}: its cited support names {target}, a claim of an entry, without the version you "
                            f"read: give it (<id>@v<n>#C<n>), then name it in depends_on and list it in cited_claims "
                            f"(§3.15, rule 125)")
                keep.append(s)
                continue
            if target not in as_list(c.get("depends_on")):
                c["depends_on"] = as_list(c.get("depends_on")) + [target]
            if target not in listed:
                out["cited_claims"] = as_list(out.get("cited_claims")) + [{"target": target}]
                listed.append(target)
            if "reference" in s_:
                moved_refs.add(s_["reference"])
            done.append(f"{w}: cited support of {target} -> depends_on and cited_claims (§3.15; the platform copies "
                        f"its name and statement)")
        if len(keep) != len(c["support"]):
            c["support"] = keep
            if not keep:
                todo.append(f"{w}: its only support was the claim of an entry it rests on, now in depends_on: give "
                            f"it support of its own, an argument with a warrant saying how it follows, or its "
                            f"evidence (rule 2)")
    for bid in sorted(moved_refs):
        rest = json.dumps({k: v for k, v in out.items() if k != "references"})
        if f'"{bid}"' not in rest and f"[[{bid}:" not in rest:
            out["references"] = [b for b in as_list(out.get("references")) if as_dict(b).get("id") != bid]
            if not out["references"]:
                del out["references"]
            done.append(f"references:{bid} removed: the claim of an entry it named is a cited claim")


#: The statement lab export gave the limitation of a deviation, before the erratum of 2026-12-08 gave it category
#: `deviation` (lab record §9).
EXPORTED_DEVIATION = re.compile(r"^Lab run \S+ deviated from plan \S+:")


def _keep_or_drop(obj, key, derived, where, todo, done, why):
    """A value v0.48 derives: dropped when it is what is derived (or nothing is), kept with a to-do item when it
    differs, so that the writer decides (the current version then refuses it until they do)."""
    if key not in obj:
        return
    if obj[key] == derived or derived is None and key in ("verification",):
        del obj[key]
        done.append(f"{where}: {key} removed ({why})")
        return
    todo.append(f"{where}: {key} is {json.dumps(obj[key])}, but v0.48 derives {json.dumps(derived)} ({why}). "
                f"{CONFLICT_HELP.get(key, 'Decide which is right, change the fields it is derived from if needed')}, "
                f"then remove {key}")


CONFLICT_HELP = {
    "role": "If a principal claim does rest on it, add the link (depends_on or assumptions); if it is a "
            "contribution, list it in study.contributions",
    "planning": "A test makes a claim confirmatory: if no plan fixed the test before the data were seen, remove "
                "test (the outcome stays in hypothesis); a deviation from the plan is a limitation of category "
                "deviation that affects the claim",
    "novelty": "A relation to another work gives it: contradicts or fails_to_replicate a refutation, replicates a "
               "replication, extends an extension. If the work is only the closest earlier result, relate to it "
               "with addresses and keep the label; if the claim goes beyond it, keep the relation",
    "verification": "It follows from the checks and the formal evidence: record the checks that were made, and "
                    "give the evidence its proof_artefact and checker if a proof assistant checked the proof",
    "origin": "A claimset is converted exactly when it gives converted_from",
    "weights": "Weights are open when the model gives weights_uri, where they can be downloaded",
    "verdict": "A test with quantities is computed from them; one whose rules are text is judged",
    "tests": "List each planned test of the lab record that gives no claim in exploration.not_claimed",
    "questions": "List the study's questions in exploration.stages",
    "based_on": "A published version is made from the version before it, which previous_version names: check "
                "which version this one was made from",
}


def written_once(out, done, todo):
    """v0.48 (§2.6, *Changes since v0.47*): each fact is written once. What other fields determine is removed when
    it agrees with them, and listed when it does not; lists written twice are merged; fields that moved are moved."""
    from .validate import (_affected, derived_planning, derived_roles, derived_verification, relation_novelty,
                           study_origin, model_weights, test_verdict, derived_tests, definition_unit,
                           estimate_result, PUBLISHED_URI, converter, is_assumption, HYPOTHESIS_COUNTS, OUTCOMES)
    claims = [c for c in as_list(out.get("claims")) if isinstance(c, dict)]
    lims = {l.get("id"): l for l in as_list(out.get("limitations")) if isinstance(l, dict)}
    # Row 1: a claim's limitations are those whose affects names it
    for c in claims:
        if "limitations" not in c:
            continue
        for lid in as_list(c.get("limitations")):
            lim = lims.get(lid)
            if lim is None:
                todo.append(f"claims:{c.get('id')}.limitations names {lid}, which is not a limitation of the file")
            elif c.get("id") not in as_list(lim.get("affects")):
                lim["affects"] = as_list(lim.get("affects")) + [c.get("id")]
                done.append(f"limitations:{lid}.affects: + {c.get('id')} (listed in its limitations)")
        del c["limitations"]
        done.append(f"claims:{c.get('id')}: limitations removed (the limitations whose affects names it)")
    # Lab record erratum of 2026-12-08: a deviation exported as analytic_flexibility
    for lid, lim in lims.items():
        if lim.get("category") == "analytic_flexibility" and EXPORTED_DEVIATION.match(str(lim.get("statement"))):
            lim["category"] = "deviation"
            done.append(f"limitations:{lid}: category analytic_flexibility -> deviation (a deviation from a lab "
                        f"plan, as lab export now writes it)")
    roles = derived_roles(out)
    for c in claims:
        w = f"claims:{c.get('id')}"
        if is_assumption(c) and "role" in c:
            del c["role"]
            done.append(f"{w}: role removed (derived from study.contributions and what rests on the claim)")
        _keep_or_drop(c, "role", roles.get(c.get("id")), w, todo, done,
                      "principal when listed in study.contributions, supporting when a principal claim rests on it, "
                      "otherwise secondary")
        _two_plannings(c, w, done)
        _keep_or_drop(c, "planning", derived_planning(out, c), w, todo, done,
                      "confirmatory with a test or an estimate, otherwise exploratory")
        given = relation_novelty(c)
        if "novelty" in c and not is_assumption(c):
            if given is not None:
                _keep_or_drop(c, "novelty", given, w, todo, done, "from the claim's relations to other works")
            elif c["novelty"] in ("refutation", "replication", "extension"):
                todo.append(f"{w}: novelty is {c['novelty']}, but the claim names no work it "
                            f"{ {'refutation': 'refutes', 'replication': 'replicates', 'extension': 'extends'}[c['novelty']] }: "
                            f"v0.48 derives the label from that relation. Give the relation and remove novelty, or "
                            f"label it no_prior_found, synthesis or not_applicable")
        if "verification" in c:
            _keep_or_drop(c, "verification", derived_verification(out, c), w, todo, done,
                          "from the claim's checks and formal evidence")
        for f in ("verifiability", "verifiability_flags"):
            if f in c:
                del c[f]
                done.append(f"{w}: {f} removed (assigned by the platform)")
        test = c.get("test")
        if isinstance(test, dict) and "verdict" in test:
            _keep_or_drop(test, "verdict", test_verdict({k: v for k, v in test.items() if k != "verdict"}),
                          f"{w}.test", todo, done, "computed when the test has quantities, otherwise judged")
        argued = {as_dict(s).get("warrant") for s in as_list(c.get("support")) if as_dict(s).get("kind") == "argument"}
        if isinstance(c.get("warrant"), str) and c["warrant"] in argued:
            del c["warrant"]
            done.append(f"{w}: warrant removed (its argument support names it)")
        if c.get("assumption_category") == "axiom" and c.get("check") == "untestable":
            del c["check"]
            done.append(f"{w}: check removed (an axiom is untestable)")
    # Row 32: a published file names the version before it in previous_version, not based_on too
    entry = as_dict(out.get("entry"))
    if "based_on" in entry and "version" in entry:
        _keep_or_drop(entry, "based_on", entry.get("previous_version"), "entry", todo, done,
                      "a published file names the version before it in previous_version")
    study = out.get("study") if isinstance(out.get("study"), dict) else {}
    if "origin" in study:
        _keep_or_drop(study, "origin", study_origin(out), "study", todo, done,
                      "converted exactly when the study gives converted_from")
    for m in as_list(out.get("models")):
        if isinstance(m, dict) and "weights" in m:
            _keep_or_drop(m, "weights", model_weights(out, m), f"models:{m.get('id')}", todo, done,
                          "open when the model gives weights_uri, otherwise api_only")
    # Row 13: one list of corrections
    cf, pub = as_dict(study.get("converted_from")), as_dict(study.get("published_as"))
    moved = [dict({"kind": "misprint"}, **x) for x in as_list(cf.pop("corrections", None)) if isinstance(x, dict)]
    moved += [x for x in as_list(pub.pop("corrections", None)) if isinstance(x, dict)]
    if moved:
        study["corrections"] = as_list(study.get("corrections")) + moved
        done.append("study.corrections: the corrections of converted_from and published_as, in one list "
                    "(a conversion's are of kind misprint)")
        if cf:
            for x in moved:
                oid, _, path = str(x.get("field")).partition(".")
                c = next((c for c in claims if c.get("id") == oid), None)
                fp = as_dict(c.get("field_provenance")) if c else {}
                if path and fp.get(path) == "inferred":
                    del fp[path]
                    if not fp:
                        c.pop("field_provenance", None)
                    done.append(f"claims:{oid}.field_provenance.{path} removed (the correction makes it inferred)")
    if "converter" in cf:
        if cf["converter"] == converter(out):
            del cf["converter"]
            done.append("study.converted_from.converter removed (the contributor with position converter)")
        else:
            todo.append(f"study.converted_from.converter names {cf['converter']}, who does not hold the position "
                        f"converter: give the converting agent that position, then remove converted_from.converter")
    # Rows 15 to 17: the exploration's counts
    exp = study.get("exploration")
    if isinstance(exp, dict):
        for part, keys in (("hypotheses", HYPOTHESIS_COUNTS), ("runs", ("confirmatory", "exploratory"))):
            counts = as_dict(exp.get(part))
            if "total" in counts:
                del counts["total"]
                done.append(f"study.exploration.{part}.total removed (a sum)")
        if "tests" in exp:
            stored = {k: as_dict(exp["tests"]).get(k, 0) for k in OUTCOMES}
            if stored == derived_tests(out):
                del exp["tests"]
                done.append("study.exploration.tests removed (counted from the claims and not_claimed)")
            else:
                todo.append(f"study.exploration.tests counts {json.dumps(stored)}, but the claims whose test names a "
                            f"lab-record plan and not_claimed give {json.dumps(derived_tests(out))}: "
                            f"{CONFLICT_HELP['tests']}, then remove tests")
        cov = as_dict(exp.get("covers"))
        if "questions" in cov:
            listed = {as_dict(x).get("question") for x in as_list(exp.get("stages"))}
            added = [q for q in as_list(cov.pop("questions")) if isinstance(q, str) and q not in listed]
            if added:
                exp["stages"] = as_list(exp.get("stages")) + [{"question": q} for q in added]
            done.append("study.exploration.covers.questions -> stages (the study's questions)")
        for part in ("hypotheses", "tests"):
            if "total" in as_dict(as_dict(cov.get("lab")).get(part)):
                del cov["lab"][part]["total"]
                done.append(f"study.exploration.covers.lab.{part}.total removed (a sum)")
        if "questions" in exp and "stages" in exp:
            if exp["questions"] == len(as_list(exp["stages"])):
                del exp["questions"]
                done.append("study.exploration.questions removed (the number of questions stages lists)")
            else:
                todo.append(f"study.exploration.questions is {exp['questions']}, but stages lists "
                            f"{len(as_list(exp['stages']))}: {CONFLICT_HELP['questions']}, then remove questions")
    # Rows 26 to 28: evidence
    for e in as_list(out.get("evidence")):
        if not isinstance(e, dict):
            continue
        eid = e.get("id")
        if "preregistered" in e:
            cited_reg = any(as_dict(c.get("test")).get("registration") or as_dict(c.get("estimate")).get("registration")
                            for c in claims if any(as_dict(s).get("evidence") == eid for s in as_list(c.get("support"))))
            if e["preregistered"] is True and not cited_reg:
                todo.append(f"evidence:{eid}: preregistered, but no claim citing it names its registration: give "
                            f"the registration in references and name it in the claim's test or estimate "
                            f"(registration); preregistered is removed in v0.48")
            del e["preregistered"]
            done.append(f"evidence:{eid}: preregistered removed (a claim citing it names its registration)")
        res = estimate_result(e)
        if res is not None:
            e["results"] = as_list(e.get("results")) + [res]
            for k in ("estimand", "estimate", "interval", "uncertainty"):
                e.pop(k, None)
            done.append(f"evidence:{eid}: estimand, estimate, interval and uncertainty -> result {eid}.{res['id']}")
            if len(e["results"]) == 1 and not as_list(e.get("tables")):
                # the claims citing the evidence cited its estimate, now its one result: name it (audit row 28)
                for c in claims:
                    for i, sp in enumerate(as_list(c.get("support"))):
                        if isinstance(sp, dict) and sp.get("evidence") == eid and not sp.get("results"):
                            sp["results"] = [f"{eid}.{res['id']}"]
                            done.append(f"claims:{c.get('id')}.support[{i}].results: {eid}.{res['id']} (the "
                                        f"estimate it cited)")
        for i, rs in enumerate(as_list(e.get("results"))):
            rs = as_dict(rs)
            if "unit" in rs and rs["unit"] == definition_unit(out, rs.get("variable")):
                del rs["unit"]
                done.append(f"evidence:{eid}.results[{i}].unit removed (the unit of {rs.get('variable')})")
        for t in as_list(e.get("tables")):
            t = as_dict(t)
            if isinstance(t.get("units"), list):
                cols = as_list(t.get("columns"))
                for k, u in enumerate(t["units"]):
                    col = cols[k] if k < len(cols) else None
                    var = col if isinstance(col, str) else as_dict(col).get("variable")
                    if u is not None and u == definition_unit(out, var):
                        t["units"][k] = None
                        done.append(f"evidence:{eid}.{t.get('id')}.units[{k}] removed (the unit of {var})")
                if all(u is None for u in t["units"]):
                    del t["units"]
    # Rows 24, 26, 31: artefacts
    pid = (pub.get("id") or "").strip().lower() if isinstance(pub.get("id"), str) else None
    for a in list(as_list(out.get("artefacts"))):
        if not isinstance(a, dict):
            continue
        aid = a.get("id")
        for i, col in enumerate(as_list(a.get("columns"))):
            col = as_dict(col)
            if "unit" in col and col["unit"] == definition_unit(out, col.get("variable")):
                del col["unit"]
                done.append(f"artefacts:{aid}.columns[{i}].unit removed (the unit of {col.get('variable')})")
        if "underlying_data" in a:
            if a.get("function") == "data_plot":
                if a["underlying_data"] not in as_list(a.get("shows")):
                    a["shows"] = as_list(a.get("shows")) + [a["underlying_data"]]
                del a["underlying_data"]
                done.append(f"artefacts:{aid}: underlying_data -> shows")
            else:
                todo.append(f"artefacts:{aid}: underlying_data names the data of a figure that is not a data_plot: "
                            f"if the figure plots data, make it a data_plot that shows {a['underlying_data']}; "
                            f"underlying_data is removed in v0.48")
        read = set(read_off(out, aid)) if a.get("kind") == "figure" else set()
        repeated = [x for x in as_list(a.get("shows")) if x in read]
        if repeated:
            a["shows"] = [x for x in as_list(a.get("shows")) if x not in read]
            if not a["shows"]:
                del a["shows"]
            done.append(f"artefacts:{aid}.shows: {', '.join(repeated)} removed (read off the figure: its read_from "
                        f"names it)")
        uri = a.get("uri")
        if a.get("kind") == "manuscript" and isinstance(uri, str) and PUBLISHED_URI.match(uri.strip()):
            rest = json.dumps({k: v for k, v in out.items() if k != "artefacts"}) + json.dumps(
                [x for x in as_list(out.get("artefacts")) if x is not a])
            same = pid and pid in uri.strip().lower()
            if same and f'"{aid}"' not in rest:
                out["artefacts"].remove(a)
                if not out["artefacts"]:
                    del out["artefacts"]
                done.append(f"artefacts:{aid} removed: the manuscript is the published paper study.published_as "
                            f"names")
            else:
                todo.append(f"artefacts:{aid} names a published paper ({uri}): name it in study.published_as "
                            f"{{id_type, id}}, and remove the artefact or give it the location of an unpublished "
                            f"draft" + (f"; {aid} is cited elsewhere in the file: cite the paper instead" if same else ""))


def registration_target(uri):
    """(target, id_type) of a registration given as a URI before v0.39: a DOI when it is one, otherwise a URL."""
    import re
    m = re.match(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)?(10\.\d{4,9}/\S+)$", uri.strip(), re.I)
    if m:
        return m.group(1), "doi"
    return uri.strip(), "url"


#: A to-do item that names a rule or warning: the target version's validator reports it when it applies
CITES_RULE = re.compile(r"\b(?:rule|warning) \d+\b")


def _validation(doc, files_root=None):
    """The report of a submission (or of a correction or revision, when it names the claimset it changes);
    `files_root`: the folder its tables held in files are read from."""
    from . import legacy
    if legacy.is_legacy(doc):
        # what the file had under its own rules: release 0.51.4's validator knows those of v0.51; an earlier file
        # has no rules left to compare with, so nothing is counted as there before
        from .legacy.validate import Report, validate
        if doc.get("schema_version") != ".".join(map(str, legacy.LAST)):
            return Report()
    else:
        from .validate import validate
    entry = entry_of(doc)
    return validate(doc, revision=bool(entry.get("id")) and not entry.get("correction_reason"), files_root=files_root)


def _key(finding):
    """A finding by rule and place, a place in `paper` (v0.46 and earlier) named where v0.47 puts it, so that a
    warning the file had is not reported as new because its field moved."""
    where = finding.get("where")
    if isinstance(where, str) and (where == "paper" or where.startswith(("paper.", "paper["))):
        head = re.match(r"paper\.([a-z_]+)", where)
        where = field_path(head.group(1)) + where[len(head.group(0)):] if head else "study" + where[len("paper"):]
        where = where.replace("other_papers", "other_claimsets")
    return finding.get("rule"), where


def report(original, migrated, todo=(), files_root=None):
    """What the migration asks of the file, comparing it under the version it declared with the migrated file under
    the current version (spec §2.6): {"from", "to", "must_change": the errors the current version raises that the
    file did not have, "should_change": the new warnings, "to_decide": the to-do items no rule checks (what needs
    the writer's or the guarantor's judgement), "already": {"errors", "warnings"} the file had before, which the
    migration did not cause, "errors": whether the migrated file has errors}. A file of v0.51 is compared with
    what release 0.51.4 reported of it; an earlier one has no rules to compare with: everything the current version
    reports is new. `files_root`: the folder
    of both files, from which tables held in files are read (§3.4)."""
    before, after = _validation(original, files_root), _validation(migrated, files_root)
    old = {_key(f) for f in before.errors + before.warnings if f.get("rule") != "79"}
    return {
        "from": original.get("schema_version"), "to": migrated.get("schema_version"),
        "must_change": [f for f in after.errors if _key(f) not in old],
        "should_change": [f for f in after.warnings if _key(f) not in old],
        "to_decide": [x for x in todo if not CITES_RULE.search(x)],
        "already": {"errors": [f for f in after.errors if _key(f) in old],
                    "warnings": [f for f in after.warnings if _key(f) in old]},
        "errors": bool(after.errors),
    }
