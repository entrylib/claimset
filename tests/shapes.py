"""Test helper: a claimset of v0.47 or later made into the shape of an earlier version, whose one `paper` object
holds what v0.47 splits into `study` and `entry` (claimset spec §3.1), for tests of earlier versions' rules built
from the current examples."""


from claimset.validate import with_derived_values


def _sync(dst, src):
    """Make `dst` equal to `src` in place, keeping the objects and lists both have, so that a test's references into
    the claimset (a claim it holds) stay its own."""
    if isinstance(dst, dict) and isinstance(src, dict):
        for k in [k for k in dst if k not in src]:
            del dst[k]
        for k, v in src.items():
            if k in dst and isinstance(v, (dict, list)) and type(dst[k]) is type(v) and \
                    (isinstance(v, dict) or len(v) == len(dst[k])):
                _sync(dst[k], v)
            else:
                dst[k] = v
    elif isinstance(dst, list) and isinstance(src, list) and len(dst) == len(src):
        for i, v in enumerate(src):
            if isinstance(v, (dict, list)) and type(dst[i]) is type(v) and (isinstance(v, dict) or len(v) == len(dst[i])):
                _sync(dst[i], v)
            else:
                dst[i] = v


def old_shape(doc, version):
    """Set `doc`'s schema_version to `version` (before 0.47) and, in place, join its `study` and `entry` into `paper`
    (`lab_study` back to `study`, `covers.other_claimsets` back to `other_papers`), with the values a file of v0.48
    derives written where earlier files wrote them (`with_derived_values`). Returns `doc`."""
    _sync(doc, with_derived_values(doc))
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


def v047(doc):
    """`doc`, a claimset of v0.48, made in place into the shape of v0.47: the values v0.48 derives written where
    v0.47 wrote them (`with_derived_values`), without what v0.48 added (`exploration.stages`, a hypothesis's
    `basis`, `study.corrections`). For tests of rules that hold by construction from v0.48, which v0.47's validator
    still checks. Returns `doc`."""
    _sync(doc, with_derived_values(doc))
    doc["schema_version"] = "0.47"
    study = doc.get("study") if isinstance(doc.get("study"), dict) else {}
    study.pop("corrections", None)
    if isinstance(study.get("exploration"), dict):
        study["exploration"].pop("stages", None)
    for c in doc.get("claims") or []:
        if isinstance(c, dict) and isinstance(c.get("hypothesis"), dict):
            c["hypothesis"].pop("basis", None)
    return doc
