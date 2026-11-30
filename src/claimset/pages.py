"""What a page of a claimset needs of the format, as one object: `FORMAT`.

EntryLib's pages (the `entrylib-pages` package, `entrylib_pages`) import no claimset code; whoever draws a page gives
them this object, so that a page writes values as the reading view for models does (spec Appendix D, claimset.render),
shows the verifiability the platform computes for a file not yet published (validate), and names a paper's subfield
(subfields). `claimset preview` passes it; a platform passes it once (`entrylib_pages.use(FORMAT)`). Its interface is
`entrylib_pages.format`.
"""

from types import SimpleNamespace

from . import render
from .subfields import SUBFIELDS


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
    verifiability=verifiability, subfield_name=subfield_name)
