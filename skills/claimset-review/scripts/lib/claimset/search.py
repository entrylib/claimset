"""The claims published on EntryLib: searching them, and reading one claim or definition by its versioned ID, so that a
claimset cites what an entry states instead of restating it (claimset spec §3.15).

    search(words, portal=None, limit=10, scores=True)
                       -> [{target, name, statement, entry_title, score, url}]: the claims of the entries' current
                          versions that EntryLib's public search (GET /api/search/claims) finds for the words, best
                          match first, each by its versioned ID; `score` is the claim's Support score there, or None
    search_entries(words, …)
                       -> [{target, title, status, date, principal_claims, url}]: the entries whose current versions
                          match (GET /api/search/entries), each by its versioned ID (entrylib:2026.000013@v6)
    search_definitions(words, …)
                       -> [{target, term, definition, symbol, short, entry_title, url}]: the definitions of the
                          entries' current versions that match (GET /api/search/definitions), each by its versioned ID
    try_search(words, …) -> (results, None), or ([], why) when EntryLib cannot be reached: for searches a tool runs
                          on its own (lab record §5.4), which never stop the work
    fetch_cited(target, portal=None)
                       -> the entry of `cited_claims` or `cited_definitions` for a versioned global ID, its words
                          copied from that version as published: {target, name, statement} or {target, term,
                          definition, symbol, short}
    nearby(text, …)    -> (results, query, why): the published claims close to a statement (most of the words of the
                          shorter of the two in common), for the searches a tool runs on its own
    definitions_of(term, …)
                       -> (results, query, why): the published definitions of a term, read from the bundles of the
                          claims that use it: [{target, term, definition}]
    compare(doc, …)    -> what a claimset states that EntryLib already publishes: the completion items that ask the
                          writer to cite it or to say how theirs differs (`claimset lab export`, `claimset preview`)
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
    found = _get(base, "claims", words, limit)
    score_of = None
    if scores:
        from .score import published_scores
        score_of = published_scores(base)
    out = []
    for r in found:
        out.append({"target": r["id"], "name": _name(r), "statement": r.get("statement"),
                    "entry_title": r.get("entry_title"), "score": score_of(r["id"]) if score_of else None,
                    "url": r.get("bundle") or r.get("url")})
    return out


def _get(base, route, words, limit):
    """GET one of EntryLib's search routes for `words`: its results (dicts), or SearchError."""
    query = urllib.parse.urlencode({"q": words, "limit": max(1, min(int(limit), 50))})
    try:
        found = _request("GET", f"{base}/api/search/{route}?{query}")
    except SubmitError as exc:
        raise _fail("search", base, exc) from None
    return [r for r in found.get("results") or [] if isinstance(r, dict) and isinstance(r.get("id"), str)]


def search_entries(words, portal=None, limit=10):
    """The entries EntryLib's search finds for `words` (the same syntax as `search`), best first, at most `limit`: each
    by its current version's versioned ID (`target`), with its title, status, date, principal claims ({id, statement})
    and the address of its file. Raises SearchError when EntryLib cannot be reached."""
    words = " ".join(str(words or "").split())
    if not words:
        return []
    out = []
    for r in _get(portal_url(portal), "entries", words, limit):
        version = r.get("version")
        target = f"{r['id']}@v{version}" if isinstance(version, int) and "@" not in r["id"] else r["id"]
        out.append({"target": target, "title": r.get("title"), "status": r.get("status"), "date": r.get("date"),
                    "principal_claims": [c for c in r.get("principal_claims") or [] if isinstance(c, dict)],
                    "url": r.get("url")})
    return out


def search_definitions(words, portal=None, limit=10):
    """The definitions EntryLib's search finds for `words` (term first, then symbol and short name, then the
    definition), best first, at most `limit`: each by its versioned ID (`target`, entrylib:2026.000013@v6#D5), as
    published, with its entry's title and the address of its page. Raises SearchError when EntryLib cannot be reached
    or does not search definitions."""
    words = " ".join(str(words or "").split())
    if not words:
        return []
    out = []
    for r in _get(portal_url(portal), "definitions", words, limit):
        item = {"target": r["id"]}
        item.update({k: r[k] for k in ("term", "definition", "symbol", "short") if isinstance(r.get(k), str)})
        item.update({"entry_title": r.get("entry_title"), "url": r.get("page") or r.get("url")})
        out.append(item)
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


#: Words too common to say two statements are close.
STOP = frozenset("the and for with that this from are was were has have had not but its than then which when where "
                 "under over into onto per all any each both more most less such only also can may our their these "
                 "those been being between across within without does did".split())


def off():
    """Whether automatic searches are turned off ($CLAIMSET_SEARCH off, 0 or no: no network, as in tests)."""
    import os
    return os.environ.get("CLAIMSET_SEARCH", "").strip().lower() in ("off", "0", "no")


def _content(text):
    return {w for w in words_of(text) if w not in STOP}


def close(text, other, at=0.5):
    """Whether two statements are close: at least `at` of the content words of the shorter one are in the other."""
    a, b = _content(text), _content(other)
    return bool(a and b) and len(a & b) >= at * min(len(a), len(b))


def nearby(text, portal=None, limit=5):
    """(results, query, why): the published claims close to `text` (`close`), best first, at most `limit`; `why`
    says why EntryLib could not be searched (results empty), else None. The query is the text's content words, any of
    which may match; nothing is searched (([], None, None)) when the text has none."""
    words = [w for w in words_of(text) if w not in STOP]
    if not words:
        return [], None, None
    query = " or ".join(words)
    found, why = try_search(query, portal, limit=20)
    return [r for r in found if close(text, r.get("statement") or "")][:limit], query, why


def definitions_of(term, portal=None, limit=5):
    """(results, query, why): the definitions of `term` (the same words, case aside) that entries publish, each
    {target, term, definition}: by EntryLib's definition search, or, where the platform has none, through the claims
    that use them (a claim's bundle carries the definitions it uses). `why` says why EntryLib could not be searched,
    else None."""
    term = " ".join(str(term or "").split())
    if not term:
        return [], None, None
    base = portal_url(portal)
    query = f'"{term}"'
    try:
        found = search_definitions(query, base, limit=20)
        return [{k: r[k] for k in ("target", "term", "definition") if k in r} for r in found
                if str(r.get("term") or "").casefold() == term.casefold()][:limit], query, None
    except SearchError:
        pass                                        # a platform without definition search: through the claims
    try:
        found = _request("GET", f"{base}/api/search/claims?{urllib.parse.urlencode({'q': query, 'limit': 10})}")
    except SubmitError as exc:
        return [], query, str(_fail("search", base, exc))
    out = {}
    for r in found.get("results") or []:
        url = r.get("bundle_json") if isinstance(r, dict) else None
        entry = str(r.get("id") or "").split("#")[0] if isinstance(r, dict) else ""
        if not (isinstance(url, str) and url.startswith(("https://", "http://localhost", "http://127.0.0.1"))
                and "@v" in entry):
            continue
        try:
            bundle = _request("GET", url)
        except SubmitError:
            continue
        for d in bundle.get("definitions") or []:
            if (isinstance(d, dict) and isinstance(d.get("id"), str) and isinstance(d.get("term"), str)
                    and d["term"].casefold() == term.casefold()):
                target = f"{entry}#{d['id']}"
                out.setdefault(target, {"target": target, "term": d["term"], "definition": d.get("definition")})
    return list(out.values())[:limit], query, None


def compare(doc, unsearched=(), portal=None):
    """What a claimset states that EntryLib already publishes (claimset §3.15; lab record §9): (items, why).

    For each claim (not an assumption) whose statement is close to a published claim, and each definition whose term
    an entry defines, a completion item {where, what} naming them: cite the one the study rests on, or say how the
    claimset's differs (a relation, for a claim). What the claimset already cites is left out, and so is its own
    entry. A claim in `unsearched` (no search of EntryLib in the record, L43) with no close claim is labelled
    no_prior_found in `doc`, which this changes in place: the search has now been made. `why` says why EntryLib could
    not be searched (items empty, `doc` unchanged), or None. Nothing is searched when automatic searches are off."""
    if off():
        return [], "automatic searches are off ($CLAIMSET_SEARCH)"
    own = str(((doc.get("entry") or {}) if isinstance(doc.get("entry"), dict) else {}).get("id") or "")
    own = own.split("@")[0]
    cited = {str(x.get("target")) for k in ("cited_claims", "cited_definitions")
             for x in doc.get(k) or [] if isinstance(x, dict)}

    def new(results):
        return [r for r in results if r["target"] not in cited and not (own and r["target"].startswith(own + "@"))]

    from .validate import is_assumption
    items = []
    for c in doc.get("claims") or []:
        if not isinstance(c, dict) or is_assumption(c) or not isinstance(c.get("statement"), str):
            continue
        found, _query, why = nearby(c["statement"], portal, limit=3)
        if why:
            return [], why
        found = new(found)
        if found:
            items.append({"where": f"claims.{c.get('id')}", "what": (
                f"EntryLib publishes claims close to {c.get('id')}: " + "; ".join(
                    f"{r['target']} ({' '.join(str(r.get('statement') or '').split())[:200]})" for r in found)
                + f". If {c.get('id')} rests on one, cite it (cited_claims, depends_on) instead of stating it again; "
                  f"if one states the same or nearly, relate {c.get('id')} to it and say how it differs (a "
                  f"replication or extension of it, not no_prior_found)")})
        elif c.get("id") in unsearched and "novelty" not in c:
            c["novelty"] = "no_prior_found"
    for d in doc.get("definitions") or []:
        if not isinstance(d, dict) or not isinstance(d.get("term"), str):
            continue
        found, _query, why = definitions_of(d["term"], portal, limit=3)
        if why:
            return [], why
        found = new(found)
        if found:
            items.append({"where": f"definitions.{d.get('id')}", "what": (
                f"entries define \"{d['term']}\": " + "; ".join(
                    f"{r['target']} ({' '.join(str(r.get('definition') or '').split())[:200]})" for r in found)
                + f". If {d.get('id')} means the same, cite that definition (cited_definitions, marked "
                  f"[[<year>.<number>@v<n>#D<n>:…]]) instead of defining it again; if not, say in {d.get('id')} how it "
                  f"differs")})
    return items, None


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


def describe_entries(results, words=""):
    """The results as `claimset search --entries` prints them: each entry's versioned ID, title and principal claims."""
    if not results:
        return f"EntryLib has no published entry matching \"{words}\". Try other words, or search its claims."
    lines = [f"{len(results)} entr{'ies' if len(results) != 1 else 'y'} published on EntryLib matching \"{words}\", "
             f"best first. Read one with its reading view (the address below, .txt for .json); cite its claims by "
             f"their versioned IDs (claimset search \"…\" finds them)."]
    for r in results:
        status = f" ({r['status']})" if r.get("status") and r["status"] != "published" else ""
        lines += ["", f"{r['target']}{status}", f"  {' '.join(str(r.get('title') or '').split())}"]
        for c in r.get("principal_claims") or []:
            text = " ".join(str(c.get("statement") or "").split())
            lines.append(f"  {c.get('id')}: {text[:200]}{'…' if len(text) > 200 else ''}")
        if r.get("url"):
            lines.append(f"  {r['url']}")
    return "\n".join(lines)


def describe_definitions(results, words=""):
    """The results as `claimset search --definitions` prints them: each definition's versioned ID, term and words."""
    if not results:
        return (f"EntryLib has no published definition matching \"{words}\". Define the term in the claimset; a "
                f"search that finds nothing is still worth recording.")
    lines = [f"{len(results)} definition{'s' if len(results) != 1 else ''} published on EntryLib matching "
             f"\"{words}\", best first. If one means what the study means, cite it (claimset search --cite <ID>, "
             f"then cited_definitions, marked [[<year>.<number>@v<n>#D<n>:term]]) instead of defining it again."]
    for r in results:
        symbol = f" {r['symbol']}" if r.get("symbol") else ""
        lines += ["", f"{r['target']} \"{r.get('term')}\"{symbol}",
                  f"  {' '.join(str(r.get('definition') or '').split())}"]
        if r.get("entry_title"):
            lines.append(f"  in: {' '.join(str(r['entry_title']).split())}")
    return "\n".join(lines)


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
