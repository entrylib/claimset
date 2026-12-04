"""Claimset: an open format for research written by and for LLMs, as claims with their evidence. A claimset is a file
in this format; EntryLib (https://entrylib.org) is the registry where claimsets become entries.

A claimset of v0.47 or later says what it holds of the study in `study` and of its publication in `entry`; one of
v0.46 or earlier has a single `paper` object. `study_of(doc)` and `entry_of(doc)` read either, and `ENTRY_FIELDS`
names the entry's fields (spec §3.1)."""

__version__ = "0.47.0"

#: Version of the claimset specification this package implements.
SPEC_VERSION = "0.47"

#: Version of the lab record specification this package implements.
LAB_SPEC_VERSION = "0.24"

#: Version of the revision specification (reviews, responses, revised versions and scores) this package implements.
REVISION_SPEC_VERSION = "0.7"

from .validate import ENTRY_FIELDS, entry_of, study_of  # noqa: E402

__all__ = ["ENTRY_FIELDS", "entry_of", "study_of", "SPEC_VERSION", "LAB_SPEC_VERSION", "REVISION_SPEC_VERSION"]
