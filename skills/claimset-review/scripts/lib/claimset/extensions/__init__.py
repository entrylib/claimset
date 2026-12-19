"""Extensions of the claimset format (spec §2.7, rule 80, warning 33).

An extension adds fields, in blocks of its own (`ext.<name>`) on the objects it concerns; the core never depends on
them. Rule 80 itself (where blocks may appear, how they are declared) is a core rule, in validate.py; this
package is the registry of extensions and holds their own rules. Each version of an extension is a module here,
`<name>_v<major>_<minor>.py`, listed in KNOWN. A released version's module is never edited (spec §2.6): a new
version of an extension is a new module.

A module defines:
    NAME, VERSION        the extension and the version it checks
    OBJECTS              the object types its blocks may appear on (validate.EXT_OBJECT_TYPES)
    check(blocks, doc, r)   its own rules, on [(where, object type, object, block)], reported as `<name>.<n>`
                            (errors) and `<name>.w<n>` (warnings)
and may define (from claimset v0.49):
    test_quantities(plan)   the quantities a plan's test gets from the extension's block on the plan, derived and
                            not written (validate.claim_test)
    derived(doc)            in place, a reader's view of a file (validate.with_derived_values): the values an earlier
                            version of the extension wrote and this one derives, where the earlier one wrote them

A version that wrote a fact twice is retired for new files from a version of the core (RETIRED, claimset rule 129):
a file of that core version or later declares a later version. Files of earlier core versions keep it.
"""

import importlib

#: Registered extensions: name -> {version: module}. Mirrors spec/extensions/README.md.
KNOWN = {
    "linguistics": {"0.1": "linguistics_v0_1"},
    "qualitative": {"0.1": "qualitative_v0_1", "0.2": "qualitative_v0_2"},
    "review": {"0.1": "review_v0_1", "0.2": "review_v0_2", "0.3": "review_v0_3"},
}

#: Versions retired for new files: name -> {version: the first claimset version whose files may not declare it}.
#: Mirrors the column Retired of spec/extensions/README.md (claimset §2.7, rule 129).
RETIRED = {
    "qualitative": {"0.1": "0.49"},
    "review": {"0.1": "0.49"},
}


def module(name, version):
    """The module that checks `version` of extension `name`, or None if this package does not know it."""
    mod = KNOWN.get(name, {}).get(version)
    return importlib.import_module(f"{__name__}.{mod}") if mod else None


def _tuple(v):
    return tuple(int(x) for x in v.split("."))


def retired(name, version, core):
    """The claimset version from which `version` of extension `name` is retired for new files, when a file of claimset
    version `core` (a string, `0.49`) may no longer declare it; None when it may."""
    since = RETIRED.get(name, {}).get(version)
    try:
        return since if since is not None and _tuple(core) >= _tuple(since) else None
    except (AttributeError, ValueError):
        return None


def current(name, core):
    """The latest version of an extension that a file of claimset version `core` may declare, or None: one not
    retired for it (RETIRED) and not for a later core (a module's CORE, the first claimset version it is for)."""
    def fits(v):
        first = getattr(module(name, v), "CORE", None)
        try:
            return first is None or _tuple(core) >= tuple(first)
        except (AttributeError, ValueError):
            return False
    versions = [v for v in KNOWN.get(name, {}) if retired(name, v, core) is None and fits(v)]
    return max(versions, key=_tuple) if versions else None


def latest(name):
    """The latest version of an extension this package knows, or None."""
    versions = KNOWN.get(name, {})
    return max(versions, key=lambda v: tuple(int(x) for x in v.split("."))) if versions else None
