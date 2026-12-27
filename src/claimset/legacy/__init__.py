"""The reader of claimsets written before v0.60 (specification v0.39 to v0.51; claimset spec §2.6).

Entries published under those versions are never changed, so they are read as the release that last wrote them read
them: this package is the reading code of release 0.51.4, kept as it was (`render`, `views`, `claim`, `pages`, and
the accessors they use, in `validate`). It reads; it does not accept submissions: a new submission follows the
current version, and `claimset migrate` brings an older file to it.

Never change what this package reads or writes. A bug that makes it fail on a published file is fixed; nothing else.
`tests/test_legacy.py` holds the reading view of a file of every version, as release 0.51.4 wrote it.
"""

import re

#: The versions this package reads.
FIRST, LAST = (0, 39), (0, 51)


def is_legacy(doc):
    """Whether a claimset follows a version before v0.60, which this package reads."""
    v = doc.get("schema_version") if isinstance(doc, dict) else None
    m = re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)", v) if isinstance(v, str) else None
    return bool(m) and (int(m.group(1)), int(m.group(2))) <= LAST


def read_by(module):
    """A decorator for a reading function of the current version (`render.render`, `views.overview`, ...): a file of
    a version before v0.60, its first argument, is read by the function of the same name in this package's `module`."""
    import functools
    import importlib

    def wrap(fn):
        @functools.wraps(fn)
        def reader(doc, *args, **kwargs):
            if is_legacy(doc):
                return getattr(importlib.import_module(f"{__name__}.{module}"), fn.__name__)(doc, *args, **kwargs)
            return fn(doc, *args, **kwargs)
        return reader
    return wrap


def warnings(doc, published=True):
    """The warnings release 0.51.4 gave a file of a version before v0.60: [{rule, where, message}]. For a platform
    that scores or shows a published entry by them (EntryLib's rubric reads warnings 17 and 46): the current validator
    checks no file of these versions (rule 79), and an entry's scores must not change because the package did.
    None for a file this package does not read."""
    if not is_legacy(doc):
        return None
    from .validate import validate
    return list(validate(doc, published=published).warnings)
