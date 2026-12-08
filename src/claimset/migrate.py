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
- v0.48: nothing changes but the version; a claim's `stage`, a hypothesis's `basis` and `exploration.stages` are
  new and optional (§3.3.3, §3.1.1);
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

import re

from .validate import (ENTRY_FIELDS, MAX_SHORT_CHARS, OLD_SETUP_ROLES, SCHEMA_VERSION, _named_definitions, as_dict,
                       as_list, claimset_text, entry_of, field_path, shorten_term, study_of,
                       bind_quantity, bindable, inherited_assumptions)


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


def migrate(doc):
    """(migrated copy, list of changes made, list of things left to do)."""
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
        if isinstance(c, dict) and c.get("role") == "principal" and not c.get("planning"):
            todo.append(f"claims:{c.get('id')} is a principal claim without planning: say how it was planned "
                        f"(\"planning\", v0.46, §3.3.3): confirmatory, confirmatory_with_deviations, "
                        f"planned_estimate or exploratory")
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
        if isinstance(c, dict) and c.get("planning") in ("confirmatory", "confirmatory_with_deviations") and \
                isinstance(test, dict) and not test.get("lab_plan") and not test.get("registration"):
            todo.append(f"{c.get('id')}: a confirmatory test names its plan, lab_plan or registration; with neither "
                        f"the claim is exploratory (rule 81)")
    for c in out.get("claims") or []:
        if not isinstance(c, dict) or "about" in c or _is_assumption(c):
            continue
        need = "rule 64" if c.get("role") == "principal" else "warning 27"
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
        if test.get("verdict") != "computed" or not isinstance(test.get("quantities"), dict):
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
    return out, done, todo


def registration_target(uri):
    """(target, id_type) of a registration given as a URI before v0.39: a DOI when it is one, otherwise a URL."""
    import re
    m = re.match(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)?(10\.\d{4,9}/\S+)$", uri.strip(), re.I)
    if m:
        return m.group(1), "doi"
    return uri.strip(), "url"


#: A to-do item that names a rule or warning: the target version's validator reports it when it applies
CITES_RULE = re.compile(r"\b(?:rule|warning) \d+\b")


def _validation(doc):
    """The report of a submission (or of a correction or revision, when it names the claimset it changes)."""
    from .validate import validate
    entry = entry_of(doc)
    return validate(doc, revision=bool(entry.get("id")) and not entry.get("correction_reason"))


def _key(finding):
    """A finding by rule and place, a place in `paper` (v0.46 and earlier) named where v0.47 puts it, so that a
    warning the file had is not reported as new because its field moved."""
    where = finding.get("where")
    if isinstance(where, str) and (where == "paper" or where.startswith(("paper.", "paper["))):
        head = re.match(r"paper\.([a-z_]+)", where)
        where = field_path(head.group(1)) + where[len(head.group(0)):] if head else "study" + where[len("paper"):]
        where = where.replace("other_papers", "other_claimsets")
    return finding.get("rule"), where


def report(original, migrated, todo=()):
    """What the migration asks of the file, comparing it under the version it declared with the migrated file under
    the current version (spec §2.6): {"from", "to", "must_change": the errors the current version raises that the
    file did not have, "should_change": the new warnings, "to_decide": the to-do items no rule checks (what needs
    the writer's or the guarantor's judgement), "already": {"errors", "warnings"} the file had before, which the
    migration did not cause, "errors": whether the migrated file has errors}. A file of a version before the
    baseline has no rules to compare with: everything the current version reports is new."""
    before, after = _validation(original), _validation(migrated)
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
