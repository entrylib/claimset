"""`claimset preview`: the claimset as EntryLib will show it, drawn on this machine before it is submitted.

The page is drawn by `entrylib-pages`, the package EntryLib's own site draws its pages with, so the preview is the page
that will be published (its write-up and its record), without the scores. It is claimset's one dependency, imported
here alone, so that the rest of the package (and the copies bundled with the skills) runs on the standard library; the
format package itself draws no page.

    preview(path, folder=".", open_pages=False) -> {"page": path, "fingerprint": hex, "warnings": n, "entrylib":
                                                    [{where, what}], "entrylib_note": why it was not searched}
    check(path, said, folder=".")                 -> records that the preview was checked, and what was said
    previewed(doc, folder=".")                    -> whether this claimset has been previewed here
    checked(doc, folder=".")                      -> whether its preview has been checked
    fingerprint(doc)                              -> what a preview is recorded under

A checked preview is required before `claimset submit` (it refuses a claimset whose preview was not drawn and checked):
the person who answers for the claimset sees it as readers will before it goes, and says so; `--checked` records their
words (an agent records what the person said, never its own judgement). The page holds both views (a switch shows one
or the other) and embeds its figures, so it shows them wherever it is opened. Both are recorded in .claimset/previews/<fingerprint>.json, beside .claimset/submissions/,
under a fingerprint of the claimset that `claimset package` does not change (the checksums it writes into the artefacts
aside), so a claimset previewed as a file can be submitted as its package. Drawing it again asks for a new check.
"""

import base64
import datetime as dt
import hashlib
import json
import shutil
import webbrowser
import zipfile
from pathlib import Path

INSTALL = "pip install entrylib-pages (claimset installs it; this one is missing or broken)"
RECORDS = Path(".claimset") / "previews"
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
               ".svg": "image/svg+xml", ".webp": "image/webp"}


class PreviewError(Exception):
    """The claimset could not be previewed: it cannot be read, it has errors, or entrylib-pages is not installed."""


def _packaged(uri):
    return isinstance(uri, str) and uri and "://" not in uri and not uri.startswith(("/", "\\", "doi:"))


def fingerprint(doc):
    """A checksum of the claimset as submitted: its JSON in a canonical form, the `version` checksums of the files it
    packages left out (`claimset package` writes them)."""
    d = json.loads(json.dumps(doc))
    for a in d.get("artefacts") or []:
        if isinstance(a, dict) and _packaged(a.get("uri")):
            a.pop("version", None)
    return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _data(z):
    """The payload folder of a package's zip (`data/`, under the bag's own folder when it has one)."""
    for name in z.namelist():
        if name == "bagit.txt" or name.endswith("/bagit.txt"):
            return name[: -len("bagit.txt")] + "data/"
    return None


def read(path):
    """(the claimset, the folder its files are in, or a zip to unpack) of a claimset file or a submission package
    (zip or folder)."""
    p = Path(path)
    if not p.exists():
        raise PreviewError(f"no such file: {p}")
    try:
        if p.is_dir():
            data = p / "data"
            files = sorted(data.glob("*.claimset.json")) or sorted(data.glob("*.json"))
            if not files:
                raise PreviewError(f"{p} is not a submission package: no claimset in its data/")
            return json.loads(files[0].read_text(encoding="utf-8")), data, None
        if zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                data = _data(z)
                names = [n for n in z.namelist() if data and n.startswith(data) and n.count("/") == data.count("/")
                         and n.endswith(".json")]
                names = [n for n in names if n.endswith(".claimset.json")] or names
                if not names:
                    raise PreviewError(f"{p} is not a submission package: no claimset in its data/")
                return json.loads(z.read(names[0]).decode("utf-8")), None, p
        return json.loads(p.read_text(encoding="utf-8")), p.resolve().parent, None
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        raise PreviewError(f"cannot read {p}: {exc}") from None


def _stem(path):
    name = Path(path).name
    for ext in (".claimset.json", ".json", ".zip"):
        if name.endswith(ext):
            return name[: -len(ext)]
    return name


def _embedded(where, default):
    """A figure's address for the preview: a file of the package as a `data:` URI (so the page shows it wherever it is
    opened, alone), one already published on EntryLib by its address; None for anything else."""
    root, cache = Path(where).resolve(), {}

    def file_url(a):
        src = default(a)
        if not src or "://" in src:
            return src
        f = (root / src).resolve()
        mime = IMAGE_TYPES.get(f.suffix.lower())
        if mime is None or root not in f.parents or not f.is_file():
            return None
        if f not in cache:
            cache[f] = f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode("ascii")
        return cache[f]
    return file_url


def preview(path, folder=".", open_pages=False):
    """Draw the claimset at `path` as EntryLib will show it: one page holding its write-up and its record, with a
    switch between them and its figures embedded, written beside the claimset (for a zip, in a folder made beside it,
    where its files are unpacked); then record the preview. Raises PreviewError."""
    from .validate import validate
    doc, where, zipped = read(path)
    rep = validate(doc)
    if rep.errors:
        raise PreviewError(f"{path} has {len(rep.errors)} validation error(s): fix them first "
                           f"(claimset validate {path})")
    from .pages import FORMAT
    try:
        import entrylib_pages
    except ImportError:
        raise PreviewError(f"previewing needs EntryLib's pages, which are not installed: {INSTALL}") from None
    stem = _stem(path)
    if zipped is not None:                                  # unpacked beside the zip, so that its figures show
        where = Path(zipped).resolve().parent / f"{stem}.preview"
        if where.exists():
            shutil.rmtree(where)
        with zipfile.ZipFile(zipped) as z:
            data = _data(z)
            for n in z.namelist():
                rel = n[len(data):] if n.startswith(data) else None
                if rel and not n.endswith("/") and ".." not in rel.split("/") and not rel.startswith("/"):
                    out = where / rel
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(z.read(n))
    note = ("<p class=\"muted\">Drawn by <code>claimset preview</code> on this machine, without the scores "
            "(<code>claimset score</code> gives them). Check every claim, its evidence and its figures as a reader "
            "will see them before submitting: the switch above shows the write-up and its record.</p>")
    # the file as it will be published (what the platform writes into it, §2.2), with every value written once
    # also where the pages read it in files of every version (validate.with_derived_values)
    from .validate import with_derived_values, with_platform_values
    shown = with_derived_values(with_platform_values(doc, rep.computed))
    html = entrylib_pages.preview_page(shown, fmt=FORMAT, note=note,
                                       file_url=_embedded(where, entrylib_pages.file_url))
    out = Path(where) / f"{stem}.preview.html"
    out.write_text(html, encoding="utf-8")
    old = Path(where) / f"{stem}.preview-record.html"       # the second page of earlier versions: gone
    if old.is_file():
        old.unlink()
    pages = {"page": str(out)}
    fp = fingerprint(doc)
    _record(fp, path, pages, getattr(entrylib_pages, "__version__", None), folder)
    if open_pages:
        try:
            webbrowser.open(out.resolve().as_uri())
        except (OSError, webbrowser.Error):                 # no browser here (a sandbox): the path is printed
            pass
    # what the claimset states that EntryLib already publishes: cite it or say how it differs (claimset §3.15)
    from .search import compare
    close, why = compare(json.loads(json.dumps(doc)))
    return {**pages, "fingerprint": fp, "warnings": len(rep.warnings), "entrylib": close, "entrylib_note": why}


def _record(fp, path, pages, version, folder="."):
    d = Path(folder) / RECORDS
    try:
        d.mkdir(parents=True, exist_ok=True)
        ignore = d.parent / ".gitignore"
        if not ignore.exists():
            ignore.write_text("# claimset's local records: never committed\n*\n", encoding="utf-8")
        (d / f"{fp}.json").write_text(json.dumps(
            {"file": str(path), "pages": pages, "entrylib_pages": version,
             "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}, indent=1) + "\n", encoding="utf-8")
    except OSError:
        raise PreviewError(f"the preview was drawn ({', '.join(pages.values())}) but cannot be recorded in {d}: "
                           f"`claimset submit` needs the record; run both in a folder you can write to") from None


def previewed(doc, folder="."):
    """Whether this claimset (as `fingerprint` names it) has been previewed in `folder`."""
    return (Path(folder) / RECORDS / f"{fingerprint(doc)}.json").is_file()


def check(path, said, folder="."):
    """Record that the person who answers for the claimset has checked the preview of the claimset at `path`, as it is
    now, with what they said. Raises PreviewError if it has not been previewed, or nothing was said."""
    said = (said or "").strip()
    if not said:
        raise PreviewError("record what the person who answers for the claimset said when they checked the preview: "
                           "--checked \"<their words>\"")
    doc = read(path)[0]
    rec = Path(folder) / RECORDS / f"{fingerprint(doc)}.json"
    if not rec.is_file():
        raise PreviewError(f"{path} has not been previewed as it is now: `claimset preview {path}` draws it; show it "
                           f"to the person who answers for the claimset, then record their check")
    try:
        data = json.loads(rec.read_text(encoding="utf-8"))
        data["checked"] = {"said": said, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
        rec.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise PreviewError(f"cannot record the check in {rec}: {exc}") from None
    return data


def checked(doc, folder="."):
    """Whether the preview of this claimset, as it is now, has been checked (`check`)."""
    try:
        data = json.loads((Path(folder) / RECORDS / f"{fingerprint(doc)}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and isinstance(data.get("checked"), dict) and bool(data["checked"].get("said"))


def describe(out, path):
    return (f"The claimset as EntryLib will show it (without the scores), its write-up and its record in one page, "
            f"with a switch between them and its figures embedded:\n  {out['page']}\nShow it to the person who "
            f"answers for the claimset. When they have checked it, record what they said:\n"
            f"  claimset preview {path} --checked \"<their words>\"\n`claimset submit` takes the claimset then, not "
            f"before. A change to it needs a new preview and a new check." + entrylib(out))


def entrylib(out):
    """What the preview found on EntryLib, as `claimset preview` prints it: the claims and definitions close to the
    claimset's, each to cite or to set apart; a note when EntryLib could not be searched."""
    from .search import BY_HAND
    if out.get("entrylib"):
        return ("\nEntryLib already publishes claims or definitions close to this claimset's. Before submitting, "
                "cite each one it rests on or states again, or say how the claimset's differs:\n"
                + "\n".join(f"  - {i['where']}: {i['what']}" for i in out["entrylib"]))
    note = out.get("entrylib_note")
    if note and "($CLAIMSET_SEARCH)" not in note:
        return f"\nEntryLib could not be searched for claims close to this claimset's ({note.split('. ')[0]}): {BY_HAND}."
    return ""


def describe_check(path):
    return (f"Recorded: the preview of {path} was checked. `claimset submit {path}` takes it now; a change to it needs "
            f"a new preview and a new check.")
