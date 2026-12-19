"""The review extension, version 0.3 (spec/extensions/review-v0.3.md): literature reviews, how they found and read
the works they cite, the passages their claims rest on, and the passages of works that contest them, each fact
written once. Version 0.3 is 0.2 with a `contested_by` entry that may give `locator` and `extracts` (review.4). Never edit once released: a new
version of the extension is a new module.

The claimset part (check) is here, with the readers' accessors, which read blocks of 0.1, 0.2 and 0.3 alike (`extracts`,
`contested_by`, `artefact_read`, `flow`) and `derived`, which writes into a reader's view of a file of 0.2 the values
0.1 wrote. The lab record part is implemented by the lab tool, in the module LAB names: its event types (LAB_EVENTS),
the same as 0.1's.
"""

import re

NAME = "review"
VERSION = "0.3"
#: The first claimset version this version is for: its core lets a support entry carry a block (claimset §2.7).
CORE = (0, 49)
OBJECTS = {"study", "reference", "claim", "support"}

#: Lab record: event types this extension defines (type -> ID prefix), and the module that implements them.
LAB_EVENTS = {"protocol": "PT", "search": "SE", "screening": "SC", "extract": "XT"}
LAB_BLOCKS = set()
LAB = "claimset.lab.review"

READ = ("full_text", "abstract", "secondary")
VERSIONS = ("published", "preprint", "author_copy", "working_paper", "other")
KINDS = ("summary", "recommendation")
FLAGS = ("searched_before_protocol", "protocol_changed_after_search")
FIELDS = {"study": {"protocol", "searches", "flow", "flags"},
          "reference": {"read", "version", "checked_on", "via", "lab_event"},
          "claim": {"kind", "contested_by"},
          "support": {"extracts"}}
#: The fields of an entry of a claim's `contested_by` (from 0.3: `locator` and `extracts`).
CONTESTED_FIELDS = {"reference", "note", "locator", "extracts"}
EXTRACT_FIELDS = {"exact", "prefix", "suffix", "start", "end", "artefact", "text", "lab_event"}
#: What 0.1 wrote that 0.2 does not (rule review.6): where, field -> where the fact is now.
REMOVED = {"claim": {"extracts": "on the claim's cited support entries, each in the entry's own review block"},
           "reference": {"artefact": "the artefact holding the copy names the reference in its own reference "
                                     "(claimset §3.13)"},
           "extract": {"reference": "the support entry the extract is on names the work",
                       "locator": "the support entry the extract is on gives the locator"}}
FLOW_COUNTS = ("identified", "duplicates", "screened", "excluded_screening", "assessed", "included", "other_sources")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)$")


def _text(x):
    return isinstance(x, str) and bool(x.strip())


def _texts(x):
    return isinstance(x, list) and bool(x) and all(_text(v) for v in x)


def _list(x):
    return x if isinstance(x, list) else []


def _dict(x):
    return x if isinstance(x, dict) else {}


def _count(x):
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def _block(obj):
    b = _dict(_dict(obj).get("ext")).get(NAME)
    return b if isinstance(b, dict) else None


def _core(doc):
    v = _dict(doc).get("schema_version")
    m = VERSION_RE.match(v) if isinstance(v, str) else None
    return (int(m.group(1)), int(m.group(2))) if m else None


def declared(doc):
    """The version of the extension a claimset declares, or None."""
    v = _dict(_dict(doc).get("extensions")).get(NAME)
    return v if isinstance(v, str) else None


def _is_v0_1(doc):
    return declared(doc) == "0.1"


def protocol_problems(p):
    """What makes a protocol invalid (§1.3, §2.1)."""
    if not isinstance(p, dict):
        return ["the protocol is an object"]
    out = []
    if not _texts(p.get("sources")):
        out.append("a protocol names the sources searched: a non-empty list of texts")
    if not _texts(p.get("include")):
        out.append("a protocol states what a work must meet to be included: a non-empty list of texts")
    if p.get("exclude") is not None and not _texts(p["exclude"]):
        out.append("a protocol's exclude is a list of texts")
    for k in ("question", "period", "guideline", "lab_event"):
        if p.get(k) is not None and not _text(p[k]):
            out.append(f"a protocol's {k} is non-empty text")
    return out


def flow_problems(f):
    """What makes a flow invalid (§1.3)."""
    if not isinstance(f, dict) or not f:
        return ["the flow is an object of counts"]
    out = []
    for k, v in f.items():
        if k == "excluded_full_text":
            if not (isinstance(v, dict) and all(_text(r) and _count(n) for r, n in v.items())):
                out.append("excluded_full_text is {reason: count}, each count a non-negative integer")
        elif k not in FLOW_COUNTS:
            out.append(f"the flow has no count {k}")
        elif not _count(v):
            out.append(f"{k} is a non-negative integer")
    chain = [f.get(k) for k in ("included", "assessed", "screened")]
    known = [v for v in chain if _count(v)]
    if any(a > b for a, b in zip(known, known[1:])):
        out.append("included <= assessed <= screened")
    return out


def _search_ok(s):
    return (isinstance(s, dict) and _text(s.get("source")) and _text(s.get("query"))
            and isinstance(s.get("date"), str) and bool(DATE.match(s["date"])) and _count(s.get("results")))


def _removed(r, where, kind, field):
    r.err("review.6", where, f"not written from version 0.2: {REMOVED[kind][field]} (`claimset migrate` converts a "
                             f"block of 0.1)")


def check(blocks, doc, r):
    refs = {x.get("id"): x for x in _list(doc.get("references")) if isinstance(x, dict) and isinstance(x.get("id"), str)}
    arts = {x.get("id") for x in _list(doc.get("artefacts")) if isinstance(x, dict) and isinstance(x.get("id"), str)}
    core = _core(doc)
    if blocks and core is not None and core < CORE:
        r.err("review.7", "extensions.review", f"version 0.3 of the review extension is for claimsets of "
                                               f"v{CORE[0]}.{CORE[1]} and later, whose core lets a support entry carry "
                                               f"a block; this file follows v{core[0]}.{core[1]}: declare 0.1, or bring "
                                               f"the file to the current version (`claimset migrate`)")
    used = False
    study_searches = None
    for where, typ, obj, block in blocks:
        allowed = FIELDS.get(typ)
        if allowed is None:
            r.err("review.1", where, f"a review block is on the study, a reference, a claim or a cited support "
                                     f"entry, not a {typ}")
            continue
        removed = REMOVED.get(typ, {})
        for f in sorted(set(block) & set(removed)):
            _removed(r, f"{where}.{f}", typ, f)
        extra = set(block) - allowed - set(removed)
        if extra:
            r.err("review.1", where, f"on a {typ}: only {', '.join(sorted(allowed))}; not {', '.join(sorted(extra))}")
        if typ == "reference":
            used = True
            if block.get("read") not in READ:
                r.err("review.2", f"{where}.read", f"how far the work was read: one of {', '.join(READ)}")
            if block.get("version") is not None and block["version"] not in VERSIONS:
                r.err("review.2", f"{where}.version", f"one of {', '.join(VERSIONS)}")
            if block.get("checked_on") is not None and not (isinstance(block["checked_on"], str)
                                                            and DATE.match(block["checked_on"])):
                r.err("review.2", f"{where}.checked_on", "a date YYYY-MM-DD")
            for k in ("via", "lab_event"):
                if block.get(k) is not None and not _text(block[k]):
                    r.err("review.2", f"{where}.{k}", "non-empty text")
        elif typ == "claim":
            used = True
            if "kind" in block and block["kind"] not in KINDS:
                r.err("review.4", f"{where}.kind", f"one of {', '.join(KINDS)}")
            if "contested_by" in block:
                cb = block["contested_by"]
                if not isinstance(cb, list) or not cb:
                    r.err("review.4", f"{where}.contested_by", "a non-empty list of {reference, note}")
                    cb = []
                for i, x in enumerate(cb):
                    xw = f"{where}.contested_by[{i}]"
                    if not (isinstance(x, dict) and isinstance(x.get("reference"), str) and x["reference"] in refs):
                        r.err("review.4", xw, "{reference, note, locator, extracts}: a reference of the file, with a "
                                              "one-sentence note, the passage's extracts, or both")
                        continue
                    extra = set(x) - CONTESTED_FIELDS
                    if extra:
                        r.err("review.4", xw, f"only {', '.join(sorted(CONTESTED_FIELDS))}; not "
                                              f"{', '.join(sorted(extra))}")
                    if "note" in x and not _text(x["note"]):
                        r.err("review.4", f"{xw}.note", "a one-sentence note: what the work states")
                    if "locator" in x and not _text(x["locator"]):
                        r.err("review.4", f"{xw}.locator", "non-empty text: where in the work")
                    if "extracts" in x:
                        _check_extracts(r, f"{xw}.extracts", x["extracts"], arts)
                    elif "note" not in x:
                        r.err("review.4", xw, "say what the work states: a one-sentence note, or the passage's "
                                              "extracts (from 0.3), or both")
        elif typ == "support":
            used = True
            if obj.get("kind") != "cited":
                r.err("review.1", where, "extracts quote the work a support entry of kind cited names: a review "
                                         "block is on a cited support entry")
            if "extracts" in block:
                _check_extracts(r, f"{where}.extracts", block["extracts"], arts)
        elif typ == "study":
            if "protocol" in block:
                for p in protocol_problems(block["protocol"]):
                    r.err("review.5", f"{where}.protocol", p)
            if "searches" in block:
                study_searches = block["searches"]
                if not isinstance(study_searches, list):
                    r.err("review.5", f"{where}.searches", "a list of searches")
                    study_searches = []
                for i, s in enumerate(study_searches):
                    if not _search_ok(s):
                        r.err("review.5", f"{where}.searches[{i}]", "{source, query, date YYYY-MM-DD, results}: non-empty "
                                                                   "source and query, a non-negative integer of results")
            if "flow" in block:
                for p in flow_problems(block["flow"]):
                    r.err("review.5", f"{where}.flow", p)
                if isinstance(block["flow"], dict) and "identified" in block["flow"] and study_searches:
                    r.err("review.6", f"{where}.flow.identified", "not written when the searches are given: it is "
                                                                  "their results summed (`claimset migrate` removes it)")
            if "flags" in block and not (isinstance(block["flags"], list) and all(f in FLAGS for f in block["flags"])):
                r.err("review.5", f"{where}.flags", f"a list of {', '.join(FLAGS)}")
    _warnings(doc, refs, used, study_searches, r)


def _check_extracts(r, w, ex, arts):
    """Rules review.3 and review.6 on the extracts of a support entry."""
    if not isinstance(ex, list) or not ex:
        r.err("review.3", w, "a non-empty list of extracts")
        return
    for i, e in enumerate(ex):
        ew = f"{w}[{i}]"
        if not isinstance(e, dict):
            r.err("review.3", ew, "an extract is an object")
            continue
        for f in sorted(set(e) & set(REMOVED["extract"])):
            _removed(r, f"{ew}.{f}", "extract", f)
        bad = set(e) - EXTRACT_FIELDS - set(REMOVED["extract"])
        if bad:
            r.err("review.3", ew, f"an extract has no {', '.join(sorted(bad))}")
        if not (_text(e.get("exact")) or _text(e.get("text"))):
            r.err("review.3", ew, "the passage: exact (from a captured copy) or text")
        if e.get("artefact") is not None and (not isinstance(e["artefact"], str) or e["artefact"] not in arts):
            r.err("review.3", f"{ew}.artefact", f"{e['artefact']} is not an artefact of the file")
        for k in ("lab_event", "prefix", "suffix"):
            if e.get(k) is not None and not isinstance(e[k], str):
                r.err("review.3", f"{ew}.{k}", "text")
        if e.get("lab_event") is not None and not _text(e["lab_event"]):
            r.err("review.3", f"{ew}.lab_event", "non-empty text")
        s, t = e.get("start"), e.get("end")
        if (s is not None or t is not None) and not (isinstance(s, int) and isinstance(t, int)
                                                     and not isinstance(s, bool) and not isinstance(t, bool) and s < t):
            r.err("review.3", ew, "start and end are integers, start < end")


def _cited(c, refs):
    return [s for s in _list(_dict(c).get("support")) if isinstance(s, dict) and s.get("kind") == "cited"
            and isinstance(s.get("reference"), str) and s["reference"] in refs]


def _warnings(doc, refs, used, searches, r):
    if not used:
        return

    def read_of(rid):
        b = _block(refs.get(rid))
        return b.get("read") if b else None

    any_read = any(read_of(rid) for rid in refs)
    unsaid = []
    for c in _list(doc.get("claims")):
        if not isinstance(c, dict):
            continue
        cited = _cited(c, refs)
        if not cited:
            continue
        cid = c.get("id")
        rids = [s["reference"] for s in cited]
        reads = [read_of(x) for x in rids]
        if all(x in ("abstract", "secondary") for x in reads):
            r.warn("review.w1", f"claims:{cid}", "rests only on works read in their abstracts or through others' "
                                                 "accounts: a full text could qualify what it states")
        if any_read and not any(_dict(_block(s)).get("extracts") for s in cited):
            r.warn("review.w2", f"claims:{cid}", "no extract: the passage its cited support rests on is not shown")
        unsaid += [x for x, rd in zip(rids, reads) if rd is None and x not in unsaid]
    for x in unsaid:
        r.warn("review.w4", f"references:{x}", "how this cited work was read is not said (ext.review.read)")
    reviewed = any(isinstance(c, dict) and c.get("role") == "principal" and _has_block(c) for c in _list(doc.get("claims")))
    if reviewed and not searches:                     # a review's own claims; background quoted in a study is not one
        r.warn("review.w3", "study.ext.review.searches", "no searches recorded: the claims were confirmed against works "
                                                         "the authors knew, not searched for; say so in their "
                                                         "limitations")


def _has_block(c):
    return _block(c) is not None or any(_block(s) is not None for s in _list(_dict(c).get("support")))


# ---------- Readers: files of 0.1, 0.2 and 0.3 alike ----------

def extracts(doc, c):
    """The passages a claim rests on, each with the `reference` and `locator` of the cited support entry it quotes,
    as version 0.1 wrote them: [{reference, locator, exact, prefix, suffix, start, end, artefact, text, lab_event}].
    Version 0.1: the claim block's `extracts`, as written; 0.2: those of the claim's cited support entries, in their
    order. Copies; empty when there are none."""
    import json
    if _is_v0_1(doc):
        return json.loads(json.dumps([e for e in _list(_dict(_block(c)).get("extracts")) if isinstance(e, dict)]))
    out = []
    for s in _list(_dict(c).get("support")):
        if not isinstance(s, dict) or s.get("kind") != "cited":
            continue
        for e in _list(_dict(_block(s)).get("extracts")):
            if isinstance(e, dict):
                head = {"reference": s.get("reference")}
                if s.get("locator") is not None:
                    head["locator"] = s["locator"]
                out.append(dict(head, **json.loads(json.dumps(e))))
    return out


def contested_by(doc, c):
    """The works that state the opposite of a claim or qualify it, [{reference, note, locator, extracts}]: the claim's
    block's `contested_by`, as written, in 0.1, 0.2 and 0.3 alike (a copy; empty when there are none; `locator` and
    `extracts` from 0.3)."""
    import json
    return json.loads(json.dumps([x for x in _list(_dict(_block(c)).get("contested_by")) if isinstance(x, dict)]))


def artefact_read(doc, reference_id):
    """The artefact holding the captured copy of a cited work that was read, or None. Version 0.1: the reference's
    block's `artefact`, as written; 0.2: the artefact that names the reference in its `reference` (claimset §3.13),
    one holding a captured copy (its `version` a `sha256:` hash) first."""
    refs = {x.get("id"): x for x in _list(_dict(doc).get("references")) if isinstance(x, dict)}
    if _is_v0_1(doc):
        a = _dict(_block(refs.get(reference_id))).get("artefact")
        return a if isinstance(a, str) else None
    naming = [a for a in _list(_dict(doc).get("artefacts")) if isinstance(a, dict) and isinstance(a.get("id"), str)
              and a.get("reference") == reference_id]
    captured = [a for a in naming if isinstance(a.get("version"), str) and a["version"].startswith("sha256:")]
    return (captured or naming or [{}])[0].get("id")


def _study(doc):
    doc = _dict(doc)
    return _dict(doc.get("study")) if "study" in doc else _dict(doc.get("paper"))


def flow(doc):
    """The study's PRISMA counts, with `identified`. Version 0.1: as written; 0.2: with `identified` the sum of the
    searches' results when searches are given. None without a flow."""
    import json
    block = _dict(_block(_study(doc)))
    f = block.get("flow")
    if not isinstance(f, dict):
        return None
    out = json.loads(json.dumps(f))
    searches = [s for s in _list(block.get("searches")) if _search_ok(s)]
    if not _is_v0_1(doc) and searches and "identified" not in out:
        out = dict({"identified": sum(s["results"] for s in searches)}, **out)
    return out


def derived(doc):
    """In place, a reader's view of a file of version 0.2 (validate.with_derived_values): each value 0.1 wrote and
    0.2 derives, where 0.1 wrote it, for readers written for 0.1: a claim's `extracts` (each with its support entry's
    reference and locator), a reference's `artefact`, `flow.identified`. The blocks of 0.2 are
    kept as they are."""
    if _is_v0_1(doc):
        return doc
    for c in _list(doc.get("claims")):
        if not isinstance(c, dict) or not _has_block(c):
            continue
        ex = extracts(doc, c)
        if ex:
            block = c.setdefault("ext", {}).setdefault(NAME, {}) if isinstance(c.get("ext", {}), dict) else None
            if isinstance(block, dict):
                block["extracts"] = ex
    for x in _list(doc.get("references")):
        b = _block(x)
        if b is not None and "artefact" not in b:
            a = artefact_read(doc, x.get("id"))
            if a is not None:
                b["artefact"] = a
    block = _block(_study(doc))
    if block is not None and isinstance(block.get("flow"), dict):
        block["flow"] = flow(doc)
    return doc
