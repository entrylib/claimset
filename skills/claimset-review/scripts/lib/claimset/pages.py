"""What a page of a claimset needs of the format, as one object: `FORMAT`.

EntryLib's pages (the `entrylib-pages` package, `entrylib_pages`) import no claimset code; whoever draws a page gives
them this object, so that a page writes values as the reading view for models does (spec Appendix D, claimset.render),
shows the verifiability the platform computes for a file not yet published (validate), names a claimset's subfield
(subfields), and reads a file's study and entry in every version (validate.study_of, validate.entry_of: a file of
v0.46 or earlier has one `paper` object). `claimset preview` passes it; a platform passes it once
(`entrylib_pages.use(FORMAT)`). Its interface is `entrylib_pages.format`.
"""

from types import SimpleNamespace

from . import render
from .subfields import SUBFIELDS
from .validate import ENTRY_FIELDS, entry_of, study_of


def verifiability(doc):
    """{claim id: verifiability} as the platform computes it at publication (validate's computed values)."""
    from .validate import validate
    return {cid: v.get("verifiability") for cid, v in (validate(doc).computed or {}).items()}


def subfield_name(sid):
    """The name of an OpenAlex subfield (`openalex:subfields/1803`), or None."""
    return SUBFIELDS.get(sid.rsplit("/", 1)[-1]) if isinstance(sid, str) else None


FORMAT = SimpleNamespace(
    number=render.number, interval=render.interval, uncertainty=render.uncertainty, value=render.value,
    statistic=render.statistic, statistic_note=render.statistic_note, DIGITS=render.DIGITS,
    verifiability=verifiability, subfield_name=subfield_name, study_of=study_of, entry_of=entry_of,
    ENTRY_FIELDS=ENTRY_FIELDS)
