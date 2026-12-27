# Files of the current version

Valid claimsets of the current specification version, one for each kind of study the tests need (a native
submission, a published file, one exported from a lab record, one with each extension, registered tests, choices,
long tables). Tests read them, and `tools/fuzz_types.py` puts a value of the wrong type in each of their fields.
The three that are also in `examples/` are copies of those. Files named `published-*` are published files; the
others are submissions. Files of earlier versions are in `tests/legacy/`.
