"""What a page of a claimset needs of the format, as one object: `FORMAT`.

EntryLib's pages (the `entrylib-pages` package, `entrylib_pages`) import no claimset code; whoever draws a page gives
them this object, so that a page writes values as the reading view for models does (spec Appendix D, claimset.render),
shows the verifiability the platform computes for a file not yet published (validate), names a claimset's subfield
(subfields), and reads a file's study and entry in every version (validate.study_of, validate.entry_of: a file of
v0.46 or earlier has one `paper` object), and reads the values a file of v0.48 or later writes once (a claim's role,
planning and limitations, the corrections, a unit its variable's definition gives, what a figure shows, a claim's plan) in a file of every version:
each by its accessor, or all at once with `with_derived_values`, which writes each where files before v0.48 gave
it. `claimset preview` passes it; a platform passes it once (`entrylib_pages.use(FORMAT)`). Its interface is
`entrylib_pages.format`.
"""

from types import SimpleNamespace

from . import render
from .subfields import SUBFIELDS
from .validate import (ENTRY_FIELDS, column_parts, claim_estimate, claim_exploration, claim_limitations, claim_novelty, claim_plan,
                       claim_planning, claim_roles, claim_test, claim_verification, corrections, entry_of,
                       planning_words,
                       exploration_counts, figure_shows, observation_unit, review_contested_by, study_of,
                       test_verdict, with_derived_values)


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
    ENTRY_FIELDS=ENTRY_FIELDS,
    # each value a file of v0.48 or later writes once, read for a file of any version (validate's accessors), and
    # the file with each of them also where files before v0.48 give it
    claim_roles=claim_roles, claim_planning=claim_planning, claim_novelty=claim_novelty,
    claim_limitations=claim_limitations, claim_verification=claim_verification, test_verdict=test_verdict,
    corrections=corrections, observation_unit=observation_unit, exploration_counts=exploration_counts,
    figure_shows=figure_shows, claim_plan=claim_plan, claim_test=claim_test, claim_estimate=claim_estimate,
    claim_exploration=claim_exploration, with_derived_values=with_derived_values,
    # a claim's planning in the words the reading view writes (`confirmatory estimate`, `with deviations`), for a
    # file of any version: a file of v0.60 writes only `confirmatory` or `exploratory` in `planning` (§3.3.3)
    planning_words=planning_words,
    # the columns of a table that hold parts of its observations (an interval's bounds, n, an uncertainty; spec
    # §3.4, from v0.51), and their headers' words as the reading view writes them
    column_parts=column_parts, part=render.part,
    # the works that oppose a claim, with the passages they quote (the review extension's contested_by; review 0.3)
    contested_by=review_contested_by)
