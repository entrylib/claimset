"""The claims published on EntryLib: searching them, and reading one claim or definition by its versioned ID, so that a
claimset cites what an entry states instead of restating it (claimset spec §3.15).

    search(words, portal=None, limit=10, scores=True)
                       -> [{target, name, statement, entry_title, score, url}]: the claims of the entries' current
                          versions that EntryLib's public search (GET /api/search/claims) finds for the words, best
                          match first, each by its versioned ID; `score` is the claim's Support score there, or None
    try_search(words, …) -> (results, None), or ([], why) when EntryLib cannot be reached: for searches a tool runs
                          on its own (lab record §5.4), which never stop the work
    fetch_cited(target, portal=None)
                       -> the entry of `cited_claims` or `cited_definitions` for a versioned global ID, its words
                          copied from that version as published: {target, name, statement} or {target, term,
                          definition, symbol, short}
    describe(results)  -> what `claimset search` prints

Only the words searched and the identifiers read are sent. Standard library only (urllib, through submit._request).
"""

import re
import urllib.parse

from .submit import SubmitError, _request, portal_url

#: A versioned global ID of a claim or definition of an entry (§3.15): its entry's key and version, and the local ID.
TARGET = re.compile(r"^(?:entrylib:|doi:10\.\d{4,9}/claimset\.)(?P<key>\d{4}\.\d{6,})@v(?P<v>[1-9]\d*)"
                    r"#(?P<local>(?P<kind>[CD])[1-9]\d*)$")
BY_HAND = ("search EntryLib by hand (https://entrylib.org, or its MCP tool search_claims) and paste the versioned IDs "
           "of the claims that state the same (entrylib:<year>.<number>@v<n>#C<n>)")


class SearchError(Exception):
    """EntryLib could not be searched or read, or the ID is not one of a claim or definition of an entry."""


def _fail(what, base, exc):
    return SearchError(f"could not {what} EntryLib ({base}): {exc} Without the network, {BY_HAND}.")


def search(words, portal=None, limit=10, scores=True):
    """The claims EntryLib's search finds for `words` (its own search syntax: words, "quoted phrases", or, -word),
    best first, at most `limit`. Each with its versioned ID (`target`), its name and statement as published, its
    entry's title, its Support score there (None when not scored or `scores` is false) and its address. Raises
    SearchError when EntryLib cannot be reached."""
    base = portal_url(portal)
    words = " ".join(str(words or "").split())
    if not words:
        return []
    query = urllib.parse.urlencode({"q": words, "limit": max(1, min(int(limit), 50))})
    try:
        found = _request("GET", f"{base}/api/search/claims?{query}")
    except SubmitError as exc:
        raise _fail("search", base, exc) from None
    score_of = None
    if scores:
        from .score import published_scores
        score_of = published_scores(base)
    out = []
    for r in found.get("results") or []:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str):
            continue
        out.append({"target": r["id"], "name": _name(r), "statement": r.get("statement"),
                    "entry_title": r.get("entry_title"), "score": score_of(r["id"]) if score_of else None,
                    "url": r.get("bundle") or r.get("url")})
    return out


def _name(result):
    """A claim's name, from its bundle (the search gives the statement, not the name); None when unreadable."""
    url = result.get("bundle_json")
    if not isinstance(url, str) or not url.startswith(("https://", "http://localhost", "http://127.0.0.1")):
        return None
    try:
        bundle = _request("GET", url)
    except SubmitError:
        return None
    for c in bundle.get("claims") or []:
        if isinstance(c, dict) and c.get("id") == result.get("claim"):
            return c.get("name") if isinstance(c.get("name"), str) else None
    return None


def try_search(words, portal=None, limit=5, scores=False):
    """(results, None), or ([], why) when EntryLib could not be searched: for a search a tool runs on its own, which
    reports and never stops the work."""
    try:
        return search(words, portal, limit, scores), None
    except (SearchError, SubmitError) as exc:
        return [], str(exc)


def words_of(text):
    """The words of a statement or term to search for: marked terms by their words, mathematics and code left out."""
    text = re.sub(r"\[\[[^\]:]+:([^\]]*)\]\]", r"\1", str(text or ""))
    text = re.sub(r"\$\$.*?\$\$|\$[^$]*\$|`[^`]*`", " ", text, flags=re.S)
    seen = []
    for w in re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", text):
        if w.lower() not in seen:
            seen.append(w.lower())
    return seen[:30]


def fetch_cited(target, portal=None):
    """The entry of `cited_claims` or `cited_definitions` for a versioned global ID (§3.15), its words copied from
    that version of the entry as EntryLib publishes it. Raises SearchError when the ID has no version or names
    neither a claim nor a definition, when the version or the item does not exist, or when EntryLib cannot be
    reached."""
    m = TARGET.match(str(target or "").strip())
    if not m:
        raise SearchError(f"'{target}' is not the versioned ID of a claim or definition of an entry, such as "
                          f"entrylib:2026.000013@v6#C4: give the version you read (@v<n>)")
    base = portal_url(portal)
    try:
        doc = _request("GET", f"{base}/p/{m['key']}@v{m['v']}.json")
    except SubmitError as exc:
        if exc.status == 404:
            raise SearchError(f"EntryLib has no version {m['v']} of entrylib:{m['key']}") from None
        raise _fail("read", base, exc) from None
    target = str(target).strip()
    if m["kind"] == "C":
        c = next((c for c in doc.get("claims") or [] if isinstance(c, dict) and c.get("id") == m["local"]), None)
        if c is None:
            raise SearchError(f"version {m['v']} of entrylib:{m['key']} has no claim {m['local']}")
        out = {"target": target}
        out.update({k: c[k] for k in ("name", "statement") if isinstance(c.get(k), str)})
        return out
    d = next((d for d in doc.get("definitions") or [] if isinstance(d, dict) and d.get("id") == m["local"]), None)
    if d is None:
        raise SearchError(f"version {m['v']} of entrylib:{m['key']} has no definition {m['local']}")
    out = {"target": target}
    out.update({k: d[k] for k in ("term", "definition", "symbol", "short") if isinstance(d.get(k), str)})
    return out


def describe(results, words=""):
    """The results as `claimset search` prints them: each claim's versioned ID, name, score and statement."""
    if not results:
        return (f"EntryLib has no published claim matching \"{words}\". Try other words (a synonym, the method's "
                f"name); a search that finds nothing is still worth recording.")
    lines = [f"{len(results)} claim{'s' if len(results) != 1 else ''} published on EntryLib matching \"{words}\", "
             f"best first. Cite one the study rests on by its versioned ID (cited_claims, depends_on); relate to one "
             f"that states nearly the same, saying how the claim differs; never restate it as the study's own."]
    for r in results:
        name = f' "{" ".join(r["name"].split())}"' if r.get("name") else ""
        score = f" (Support {r['score']})" if isinstance(r.get("score"), int) else ""
        lines += ["", f"{r['target']}{name}{score}", f"  {' '.join(str(r.get('statement') or '').split())}"]
        if r.get("entry_title"):
            lines.append(f"  in: {' '.join(str(r['entry_title']).split())}")
    return "\n".join(lines)
