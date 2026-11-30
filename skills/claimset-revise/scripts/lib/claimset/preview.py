"""`claimset preview`: the paper as EntryLib will show it, drawn on this machine before it is submitted.

The page is drawn by `entrylib-pages`, the package EntryLib's own site draws its pages with, so the preview is the page
that will be published (its paper view and its record), without the scores. It is claimset's one dependency, imported
here alone, so that the rest of the package (and the copies bundled with the skills) runs on the standard library; the
format package itself draws no page.

    preview(path, folder=".", open_pages=False) -> {"paper": path, "record": path, "fingerprint": hex}
    previewed(doc, folder=".")                    -> whether this claimset has been previewed here
    fingerprint(doc)                              -> what a preview is recorded under

A preview is required before `claimset submit` (it refuses a claimset that was not previewed): the person who answers
for the paper should see it as readers will before it goes. It is recorded in .claimset/previews/<fingerprint>.json,
beside .claimset/submissions/, under a fingerprint of the claimset that `claimset package` does not change (the
checksums it writes into the artefacts aside), so a claimset previewed as a file can be submitted as its package.
"""

import datetime as dt
import hashlib
import json
import shutil
import webbrowser
import zipfile
from pathlib import Path

INSTALL = "pip install entrylib-pages (claimset installs it; this one is missing or broken)"
RECORDS = Path(".claimset") / "previews"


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


def preview(path, folder=".", open_pages=False):
    """Draw the claimset at `path` as EntryLib will show it: two pages, the paper view and the record, linked to each
    other, written beside the claimset (for a zip, in a folder made beside it, where its files are unpacked), so that
    its figures show; then record the preview. Raises PreviewError."""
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
    paper, record = f"{stem}.preview.html", f"{stem}.preview-record.html"
    note = ("<p class=\"muted\">Drawn by <code>claimset preview</code> on this machine, without the scores "
            "(<code>claimset score</code> gives them). Check every claim, its evidence and its figures as a reader "
            "will see them before submitting.</p>")
    pages = {}
    for view, name in (("paper", paper), ("record", record)):
        html = entrylib_pages.preview_html(doc, fmt=FORMAT, view=view, note=note, paper_href=paper,
                                           record_href=record)
        (Path(where) / name).write_text(html, encoding="utf-8")
        pages[view] = str(Path(where) / name)
    fp = fingerprint(doc)
    _record(fp, path, pages, getattr(entrylib_pages, "__version__", None), folder)
    if open_pages:
        try:
            webbrowser.open(Path(pages["paper"]).resolve().as_uri())
        except (OSError, webbrowser.Error):                 # no browser here (a sandbox): the paths are printed
            pass
    return {**pages, "fingerprint": fp, "warnings": len(rep.warnings)}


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
        raise PreviewError(f"the preview was drawn ({pages['paper']}) but cannot be recorded in {d}: "
                           f"`claimset submit` needs the record; run both in a folder you can write to") from None


def previewed(doc, folder="."):
    """Whether this claimset (as `fingerprint` names it) has been previewed in `folder`."""
    return (Path(folder) / RECORDS / f"{fingerprint(doc)}.json").is_file()


def describe(out):
    return (f"The paper as EntryLib will show it (without the scores):\n  paper view: {out['paper']}\n"
            f"  record:     {out['record']}\nOpen them in a browser and check them with the person who answers for "
            f"the paper; `claimset submit` takes this claimset now. A change to it needs a new preview.")
