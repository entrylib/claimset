"""Test helper: a claimset of v0.47 or later made into the shape of an earlier version, whose one `paper` object
holds what v0.47 splits into `study` and `entry` (claimset spec §3.1), for tests of earlier versions' rules built
from the current examples."""


def old_shape(doc, version):
    """Set `doc`'s schema_version to `version` (before 0.47) and, in place, join its `study` and `entry` into `paper`
    (`lab_study` back to `study`, `covers.other_claimsets` back to `other_papers`). Returns `doc`."""
    study, entry = doc.pop("study", None), doc.pop("entry", None)
    paper = {}
    if isinstance(entry, dict):
        paper.update({k: entry[k] for k in ("id",) if k in entry})
    if isinstance(study, dict):
        for k, v in study.items():
            if k == "lab_study":
                k = "study"
            if k == "exploration" and isinstance(v, dict) and isinstance(v.get("covers"), dict) \
                    and "other_claimsets" in v["covers"]:
                covers = dict(v["covers"])
                covers["other_papers"] = covers.pop("other_claimsets")
                v = dict(v, covers=covers)
            paper[k] = v
    if isinstance(entry, dict):
        paper.update({k: v for k, v in entry.items() if k != "id"})
    rest = {k: v for k, v in doc.items() if k != "schema_version"}
    doc.clear()
    doc["schema_version"] = version
    if study is not None or entry is not None:
        doc["paper"] = paper
    doc.update(rest)
    return doc
