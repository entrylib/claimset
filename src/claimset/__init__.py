"""Claimset: an open format for research written by and for LLMs, as claims with their evidence. A claimset is a file
in this format; EntryLib (https://entrylib.org) is the registry where claimsets become entries.

A claimset says what it holds of the study in `study` and of its publication in `entry`; `study_of(doc)` and
`entry_of(doc)` read them, also in a file of an earlier version, and `ENTRY_FIELDS` names the entry's fields (spec
§3.1). Files written before v0.60 are read by `claimset.legacy`."""

__version__ = "0.60.0"

#: The version of the specifications this package implements: the claimset format, the lab record and the revision
#: specification have one version number, the first two parts of the package's (v0.60).
SPEC_VERSION = "0.60"

#: Version of the lab record specification this package implements: the same.
LAB_SPEC_VERSION = SPEC_VERSION

#: Version of the revision specification (reviews, responses, revised versions and scores): the same.
REVISION_SPEC_VERSION = SPEC_VERSION

from .validate import ENTRY_FIELDS, entry_of, study_of  # noqa: E402

__all__ = ["ENTRY_FIELDS", "entry_of", "study_of", "SPEC_VERSION", "LAB_SPEC_VERSION", "REVISION_SPEC_VERSION"]
