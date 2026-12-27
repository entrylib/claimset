"""Renumbering a claimset in reading order before its first submission (spec §9, *Order and IDs*).

Two orders (`order`):

- `sections`, the default for a claimset with `study.sections`: the order its write-up shows the claims in. The claims
  of each section, section by section, in the order the section lists them; then the claims in no section, in the
  `role` order. Definitions are numbered in the order the write-up first uses them: claim by claim, the terms of its
  statement, its `about` and the steps of its proof, each after the definitions its own definition names; the
  definitions no claim uses follow, in file order, each after those it names.
- `role`, the default without sections: claims by role (principal, supporting, secondary, then assumptions), each
  group by the first place the claimset makes the claim (its earliest source span); claims without spans keep their
  file order within their group. Definitions keep their order and lose their gaps.

Either way, warrants and plans (from v0.48) follow the order of the claims that use them; limitations and open questions keep their order
and lose their gaps. Every reference in the file is rewritten: ID fields, lists of IDs, the dimensions and values of
observations (table columns, row labels, cells and the keys and values of conditions), the targets of relations
within the claimset (`id_type: local`), the [[Dn:term]] marks in text and the IDs a text names (spec §8 rule 13:
`C27`, `W3`, `C4.statement`), outside its formulas, code and links. Lab-record IDs (`lab_event`, `lab_runs`), source
spans, the targets of relations to other works, the cited claims and definitions of entries (§3.15) and the IDs of
entries (`entrylib:2026.000013@v6#C4`) and the rest of the text are left alone.
"""

import re

from .validate import claim_roles, entry_of, has_paper_object, study_of

SPAN = re.compile(r"p(\d+)\.(\d+)")
MARK = re.compile(r"\[\[(D\d+):")
#: An ID named in a text (§8 rule 13), and the parts of a text where an ID is not one: formulas, code, links, markers.
NAMED_ID = re.compile(r"(?<![\w.:/\[#@-])([CWDLO]\d+)(?![\w])")
NOT_NAMES = re.compile(r"```.*?```|`[^`\n]*`|https?://\S+|\$\$.+?\$\$|\$[^$]+?\$|\[\[[A-Z]\d+:", re.S)
ROLE_ORDER = {"principal": 0, "supporting": 1, "secondary": 2}
ORDERS = ("sections", "role")


def first_span(obj):
    """(page, paragraph) of the earliest source span, or a key that sorts last."""
    found = [(int(m.group(1)), int(m.group(2))) for sp in obj.get("source_spans") or [] for m in SPAN.finditer(sp)]
    return min(found) if found else (10 ** 6, 0)


def is_assumption(claim):
    return any(isinstance(s, dict) and s.get("kind") == "assumption" for s in claim.get("support") or [])


def claim_key(claim, roles=None):
    """Where a claim goes in `role` order: by role (`roles`: claim ID -> role, validate.claim_roles), the
    assumptions after the claims, then by its first source span."""
    role = (roles or {}).get(claim.get("id"), claim.get("role"))
    group = 3 if is_assumption(claim) else ROLE_ORDER.get(role, 4)
    return (group, first_span(claim))


def has_sections(doc):
    sections = study_of(doc).get("sections")
    return isinstance(sections, list) and any(isinstance(x, dict) and x.get("claims") for x in sections)


def default_order(doc):
    """`sections` when the claimset is read in sections (study.sections), else `role`."""
    return "sections" if has_sections(doc) else "role"


def claim_order(doc, order):
    """The claims in their new order."""
    roles = claim_roles(doc)
    by_role = sorted([c for c in doc.get("claims") or [] if isinstance(c, dict)],
                     key=lambda c: claim_key(c, roles))                                           # stable
    if order != "sections":
        return by_role
    claims = {c.get("id"): c for c in by_role}
    placed = []
    for sec in study_of(doc).get("sections") or []:
        for cid in (sec.get("claims") if isinstance(sec, dict) else None) or []:
            if cid in claims and cid not in placed and not is_assumption(claims[cid]):
                placed.append(cid)
    return [claims[cid] for cid in placed] + [c for c in by_role if c.get("id") not in placed]


def definition_order(doc, claims):
    """The definitions' IDs in the order the write-up first uses them (`sections` order)."""
    defs = {d["id"]: d for d in doc.get("definitions") or [] if isinstance(d, dict) and isinstance(d.get("id"), str)}
    evidence = {e.get("id"): e for e in doc.get("evidence") or [] if isinstance(e, dict)}
    out = []

    def named(text):
        return [m.group(1) for m in MARK.finditer(text)] if isinstance(text, str) else []

    def add(did, depth=0):
        if did not in defs or did in out or depth > 50:
            return
        out.append(did)                     # held first, so that two definitions naming each other end
        for inner in named(defs[did].get("definition")):
            add(inner, depth + 1)
        out.remove(did)
        out.append(did)

    for c in claims:
        uses = named(c.get("statement"))
        about = c.get("about") if isinstance(c.get("about"), dict) else {}
        for key in ("subject", "object", "comparator"):
            v = about.get(key)
            uses += [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and x in defs]
        scope = c.get("scope") if isinstance(c.get("scope"), dict) else {}
        for key in ("conditions", "excludes"):                  # definitions a scope names (§3.3.2)
            uses += [x for x in scope.get(key) or [] if isinstance(x, str) and x in defs]
        for sp in c.get("support") or []:
            e = evidence.get(sp.get("evidence")) if isinstance(sp, dict) else None     # steps: formal evidence
            for st in (e or {}).get("steps") or []:
                uses += named(st.get("statement") if isinstance(st, dict) else None)
        for did in uses:
            add(did)
    for did in defs:
        add(did)
    return out


def plan(doc, order=None):
    """The old-to-new ID map. `order`: `sections` or `role`; by default `sections` when the claimset has sections."""
    order = order or default_order(doc)
    mapping = {}
    claims = claim_order(doc, order)
    for n, c in enumerate(claims, 1):
        mapping[c["id"]] = f"C{n}"
    warrants = {w["id"]: w for w in doc.get("warrants") or []}
    used = []
    for c in claims:
        for s in c.get("support") or []:
            w = s.get("warrant") if isinstance(s, dict) else None
            if w in warrants and w not in used:
                used.append(w)
        if c.get("warrant") in warrants and c["warrant"] not in used:
            used.append(c["warrant"])
    used += [w for w in warrants if w not in used]
    for n, w in enumerate(used, 1):
        mapping[w] = f"W{n}"
    defs = definition_order(doc, claims) if order == "sections" else [x["id"] for x in doc.get("definitions") or []]
    for n, did in enumerate(defs, 1):
        mapping[did] = f"D{n}"
    for key, prefix in (("limitations", "L"), ("open_questions", "O")):
        for n, x in enumerate(doc.get(key) or [], 1):
            mapping[x["id"]] = f"{prefix}{n}"
    # plans (§3.3.3, from v0.48): in the order of the claims that name them, then of not_claimed, then of the file
    plans = [p["id"] for p in doc.get("plans") or [] if isinstance(p, dict) and isinstance(p.get("id"), str)]
    exp = study_of(doc).get("exploration") if isinstance(study_of(doc).get("exploration"), dict) else {}
    used = []
    for pid in [c.get("plan") for c in claims] + [x.get("plan") for x in exp.get("not_claimed") or []
                                                   if isinstance(x, dict)] + plans:
        if pid in plans and pid not in used:
            used.append(pid)
    for n, pid in enumerate(used, 1):
        mapping[pid] = f"G{n}"
    return mapping


#: Left alone: lab-record IDs, source spans, targets, and the cited claims and definitions of entries (§3.15), whose
#: words and markers are their entry's.
KEEP = {"lab_event", "lab_runs", "source_spans", "target", "cited_claims", "cited_definitions"}


def rewrite(x, mapping):
    if isinstance(x, dict):
        out = {mapping.get(k, k): (v if k in KEEP else rewrite(v, mapping)) for k, v in x.items()}
        if x.get("id_type") == "local" and isinstance(x.get("target"), str):
            out["target"] = mapping.get(x["target"], x["target"])          # a claim of this claimset
        return out
    if isinstance(x, list):
        return [rewrite(v, mapping) for v in x]
    if isinstance(x, str):
        if x in mapping:
            return mapping[x]
        return _rewrite_text(MARK.sub(lambda m: f"[[{mapping.get(m.group(1), m.group(1))}:", x), mapping)
    return x


def _rewrite_text(text, mapping):
    """A text with the IDs it names rewritten, outside its formulas, code and links."""
    out, last = [], 0
    for m in NOT_NAMES.finditer(text):
        out.append(NAMED_ID.sub(lambda n: mapping.get(n.group(1), n.group(1)), text[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(NAMED_ID.sub(lambda n: mapping.get(n.group(1), n.group(1)), text[last:]))
    return "".join(out)


def published(doc):
    """A published claimset (or a correction or revision of one): its IDs are fixed."""
    entry = entry_of(doc)
    return bool(entry.get("id") or entry.get("version"))


def renumber(doc, order=None):
    """(renumbered document, old-to-new map). Claims, warrants and definitions are written in their new order.
    `order`: `sections` or `role` (module docstring); by default `sections` when the claimset has sections."""
    mapping = plan(doc, order)
    plan_ids = {p.get("id") for p in doc.get("plans") or [] if isinstance(p, dict)}
    out = rewrite(doc, {k: v for k, v in mapping.items() if k not in plan_ids})
    # a plan's ID is named only by the claims and not_claimed entries it decided (§3.3.3), never in a text or table
    exp = study_of(out).get("exploration") if isinstance(study_of(out).get("exploration"), dict) else {}
    for key, items in (("id", out.get("plans")), ("plan", out.get("claims")), ("plan", exp.get("not_claimed"))):
        for x in items or []:
            if isinstance(x, dict) and isinstance(x.get(key), str) and x[key] in plan_ids:
                x[key] = mapping[x[key]]
    order = {new: i for i, new in enumerate(mapping.values())}
    for key in ("claims", "plans", "warrants", "definitions"):
        if key in out:
            out[key] = sorted(out[key], key=lambda o: order.get(o.get("id") if isinstance(o, dict) else None,
                                                                     len(order)))
    study = out.get("paper") if has_paper_object(out) else out.get("study")     # the file's own object, to change
    if isinstance(study, dict) and isinstance(study.get("contributions"), list):
        study["contributions"] = sorted(study["contributions"], key=lambda x: order.get(x, len(order)))
    return out, mapping
