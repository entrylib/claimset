"""The qualitative extension, version 0.2 (spec/extensions/qualitative-v0.2.md): codebooks, codings and counts of
coded material, each count written once, on its plan. Never edit once released: a new version of the extension is a
new module.

The claimset part (check) is here, with what the core derives from it (`test_quantities`, the quantities a plan's
test gets from its counts), the readers' accessor `counts`, which reads blocks of 0.1 and 0.2 alike, and `derived`,
which writes into a reader's view of a file of 0.2 the counts 0.1 wrote on claims. The lab record part is
implemented by the lab tool, in the module LAB names: its event types (LAB_EVENTS) and the lab events its blocks may
appear on (LAB_BLOCKS), the same as 0.1's.
"""

import json
import re

NAME = "qualitative"
VERSION = "0.2"
#: The first claimset version this version is for: its core lets a plan carry a block (claimset §2.7).
CORE = (0, 49)
OBJECTS = {"definition", "claim", "plan"}

#: Lab record: event types this extension defines (type -> ID prefix), events its blocks may appear on, and the
#: module that implements them.
LAB_EVENTS = {"coding": "CD"}
LAB_BLOCKS = {"term", "plan", "run"}
LAB = "claimset.lab.qualitative"

CODE_FIELDS = {"include", "exclude", "examples"}
TEST_FLAGS = ("coded_before_plan", "codebook_changed_after_plan")
FIELDS = {"definition": {"code"}, "claim": {"test_flags"}, "plan": {"counts"}}
#: A name a test's rules can use (claimset §3.3.3, validate.RULE_NAME_RE).
RULE_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)$")


def _dict(x):
    return x if isinstance(x, dict) else {}


def _list(x):
    return x if isinstance(x, list) else []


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


def code_problems(code):
    """What makes a code's criteria invalid: {include, exclude, examples} (§2.1)."""
    if not isinstance(code, dict) or not isinstance(code.get("include"), str) or not code["include"].strip():
        return ["a code needs include: what a passage must show to get the code"]
    out = []
    extra = sorted(set(code) - CODE_FIELDS)
    if extra:
        out.append(f"a code has only include, exclude and examples, not {', '.join(extra)}")
    if code.get("exclude") is not None and not (isinstance(code["exclude"], str) and code["exclude"].strip()):
        out.append("a code's exclude is non-empty text")
    ex = code.get("examples")
    if ex is not None and not (isinstance(ex, list) and all(isinstance(x, str) and x.strip() for x in ex)):
        out.append("a code's examples are a list of texts")
    return out


def _counter():
    try:
        from . import qualitative_count
    except ImportError:                          # the submit skill: extensions/ is a top-level package
        import importlib
        qualitative_count = importlib.import_module(__name__.rsplit(".", 1)[0] + ".qualitative_count")
    return qualitative_count


def count_quantity(name):
    """The quantity a count gives its plan's test: it binds the counter's result, `{"variable": "count: <name>"}`."""
    return {"variable": _counter().result_variable(name)}


def test_quantities(plan):
    """{name: quantity} the test of a plan gets from the plan's counts (§1.3): derived, not written. Only counts
    whose names a rule can use; empty when the plan has none."""
    counts = _dict(_block(plan)).get("counts")
    return {n: count_quantity(n) for n in _dict(counts) if isinstance(n, str) and RULE_NAME.match(n)}


def check(blocks, doc, r):
    defs = {d.get("id"): d for d in _list(doc.get("definitions")) if isinstance(d, dict) and isinstance(d.get("id"), str)}
    core = _core(doc)
    if blocks and core is not None and core < CORE:
        r.err("qualitative.6", "extensions.qualitative", f"version 0.2 of the qualitative extension is for claimsets "
                                                         f"of v{CORE[0]}.{CORE[1]} and later, whose core lets a plan "
                                                         f"carry a block; this file follows v{core[0]}.{core[1]}: "
                                                         f"declare 0.1, or bring the file to the current version "
                                                         f"(`claimset migrate`)")

    def is_code(did):
        return isinstance(did, str) and isinstance(_dict(_block(defs.get(did))).get("code"), dict)

    for where, typ, obj, block in blocks:
        allowed = FIELDS[typ]
        if typ == "claim" and "counts" in block:
            r.err("qualitative.5", f"{where}.counts", "not written on a claim in version 0.2: the counts are on the "
                                                      "plan of the claim's test, written once (`claimset migrate` "
                                                      "moves them)")
        extra = set(block) - allowed - ({"counts"} if typ == "claim" else set())
        if extra:
            r.err("qualitative.1", where, f"on a {typ}: only {', '.join(sorted(allowed))}; not "
                                          f"{', '.join(sorted(extra))}")
        if typ == "definition" and "code" in block:
            if obj.get("kind") != "concept":
                r.err("qualitative.2", f"{where}.code", "a code of a codebook is a definition of kind concept")
            for p in code_problems(block["code"]):
                r.err("qualitative.2", f"{where}.code", p)
        elif typ == "claim" and "test_flags" in block:
            flags = block["test_flags"]
            if not isinstance(obj.get("test"), dict):       # the claim as read with its plan (claimset rule 128)
                r.err("qualitative.3", f"{where}.test_flags", "flags of a planned test: the claim has a test")
            if not isinstance(flags, list) or not flags or any(f not in TEST_FLAGS for f in flags):
                r.err("qualitative.3", f"{where}.test_flags", f"a non-empty list of {', '.join(TEST_FLAGS)}")
        elif typ == "plan" and "counts" in block:
            _check_counts(r, f"{where}.counts", block["counts"], obj, is_code)


def _check_counts(r, w, counts, plan, is_code):
    """Rules qualitative.4 and qualitative.5 on the counts of a plan."""
    test = plan.get("test")
    if not isinstance(test, dict):
        r.err("qualitative.4", w, "counts are quantities of a test: on a plan whose body is a test")
        test = {}
    if not isinstance(counts, dict) or not counts:
        r.err("qualitative.4", w, "an object {name: count}")
        return
    written = _dict(test.get("quantities"))
    params = _dict(test.get("parameters"))
    for name, spec in counts.items():
        cw = f"{w}.{name}"
        if not RULE_NAME.match(name):
            r.err("qualitative.4", cw, "a count's name is the name of a quantity of the test, which its rules use: a "
                                       "letter or _, then letters, digits and _")
        if name in params:
            r.err("qualitative.4", cw, f"{name} is a parameter of the test: a count's name is a quantity's")
        if name in written:
            if written[name] == count_quantity(name):
                r.err("qualitative.5", f"{w[:-len('.ext.qualitative.counts')]}.test.quantities.{name}",
                      f"derived from the count {name}, not written in version 0.2: remove it (`claimset migrate` "
                      f"does)")
            else:
                r.err("qualitative.4", cw, f"the test has a quantity {name} of its own: a count's name is the "
                                           f"quantity the count gives the test; rename one of them")
        for p in _counter().spec_problems(name, spec):
            r.err("qualitative.4", cw, p)
        for c in (spec.get("codes") or []) if isinstance(spec, dict) and isinstance(spec.get("codes"), list) else []:
            if not is_code(c):
                r.err("qualitative.4", f"{cw}.codes", f"{c} is not a code: a definition with a qualitative block "
                                                      f"holding its criteria")


# ---------- Readers: files of 0.1 and 0.2 alike ----------

def _plan_of(doc, c):
    pid = _dict(c).get("plan")
    for p in _list(_dict(doc).get("plans")):
        if isinstance(p, dict) and p.get("id") == pid:
            return p
    return None


def counts(doc, c):
    """The counts of coded material a claim's test binds, {name: count} (a copy; empty when none). Version 0.1:
    the claim's block's `counts`; 0.2: its plan's."""
    if declared(doc) == "0.1":
        found = _dict(_block(c)).get("counts")
    else:
        found = _dict(_block(_plan_of(doc, c))).get("counts")
    return json.loads(json.dumps(found)) if isinstance(found, dict) else {}


def derived(doc):
    """In place, a reader's view of a file of version 0.2 (validate.with_derived_values): each claim whose plan has
    counts gets them in its own block, where 0.1 wrote them. The plan's block is kept as it is; the quantities the
    counts give are in the claim's test already (validate.claim_test)."""
    if declared(doc) == "0.1":
        return doc
    for c in _list(_dict(doc).get("claims")):
        found = counts(doc, c) if isinstance(c, dict) else {}
        if found and isinstance(c.get("ext", {}), dict):
            c.setdefault("ext", {}).setdefault(NAME, {})["counts"] = found
    return doc
