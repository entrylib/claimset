"""Export a lab record to a draft claimset submission (lab record spec §9).

The draft holds only what the record states. Decisions the record cannot make
(licence, guarantor, principal claims, claim types, wording of negative
results...) are left at neutral defaults or left out, and listed in a separate
completion list: a claimset never contains instructions.
"""

import copy
import json
import re
import subprocess
from pathlib import Path

from .. import LAB_SPEC_VERSION, SPEC_VERSION, __version__
from .. import migrate as _migrate
from .. import validate as _claimset
from ..validate import has_paper_object, study_of
from .anchor import covers, read_anchors
from . import decision as _decision
from . import tables as _tables
from . import record as _record
from .core import (FLAGS, OBTAINED, RENAMED_KINDS, SETUP_ROLES, TERM_ID_RE, TERM_MARK_RE, LabError, State, agent_base,
                   bind_estimands, estimand_matches, file_hash, final_statuses, is_table_estimand, is_withheld,
                   final_repeat, held_out, moved_hypotheses, plan_flags, question_stage, searched, spent_holdouts, stage_moves, verify,
                   void_decisions)

FINAL = {"supported", "not_supported", "inconclusive", "revised", "abandoned"}
OUTCOMES = ("supported", "not_supported", "inconclusive")
ARTEFACT_KINDS = _claimset.ENUM["artefact_kind"]


BLOB_PATTERNS = (
    (("github.com",), "{repo}/blob/{commit}/{path}"),
    (("gitlab.com",), "{repo}/-/blob/{commit}/{path}"),
    (("codeberg.org", "gitea.com"), "{repo}/src/commit/{commit}/{path}"),
    (("bitbucket.org",), "{repo}/src/{commit}/{path}"),
)


def _blob_pattern(repo):
    """The URL pattern of a file at a commit on a repository's host, or None if the host is not known. Hosts are
    matched by name: a self-hosted GitLab whose name contains "gitlab", or a Gitea or Forgejo whose name contains
    "gitea" or "forgejo", are recognised too."""
    if not isinstance(repo, str) or not repo.startswith("https://"):
        return None
    host = repo[len("https://"):].split("/", 1)[0].lower()
    for hosts, pattern in BLOB_PATTERNS:
        if host in hosts:
            return pattern
    if "gitlab" in host:
        return "{repo}/-/blob/{commit}/{path}"
    if "gitea" in host or "forgejo" in host:
        return "{repo}/src/commit/{commit}/{path}"
    return None


def _repo_path(path):
    """`path` relative to the top of its git repository, or None."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=Path(path).parent,
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if top.returncode != 0:
        return None
    try:
        return Path(path).resolve().relative_to(Path(top.stdout.strip()).resolve()).as_posix()
    except ValueError:
        return None


def select_claimset(lab, name=None):
    """The body of the claimset event (or, in records begun before v0.24, paper event) to export: the named one, the
    only one, or None (the whole record)."""
    st = lab.state()
    named = {(e.get("body") or {}).get("name"): e for e in st.claimsets.values()}
    if name:
        if name not in named:
            known = ", ".join(sorted(n for n in named if n)) or "none recorded"
            raise LabError("export", f"no claimset '{name}' in the record (claimsets: {known}); record it with "
                                     f"`claimset lab claimset {name} --questions …`")
        return dict(named[name]["body"], _id=st.root(named[name]["id"]))
    if len(named) == 1:
        e = next(iter(named.values()))
        return dict(e["body"], _id=st.root(e["id"]))
    if len(named) > 1:
        raise LabError("export", f"the record names several claimsets ({', '.join(sorted(named))}): choose one "
                                 f"with --claimset NAME")
    return None


def _column_order(ref):
    """A column reference, E<n>.T<m>.c<k>, in the order of its table and column."""
    e, tb, c = ref.split(".")
    return int(e[1:]), int(tb[1:]), int(c[1:])


#: Stands for the artefact of the results CSV until the artefacts are numbered
RESULTS_CSV = "__results_csv__"
#: A table of more rows than this is held in a file (claimset §3.4, *Tables held in a file*; lab record §9).
TABLE_ROWS_INLINE = 10


def suggested_by_exploration(body):
    """Whether exploration suggested a hypothesis (claimset §3.1.1, `from_exploration`): its basis is of kind
    `exploration`, or, with no basis (a record begun before lab record v0.25), its `origin` is `from_exploration`."""
    body = body if isinstance(body, dict) else {}
    basis = body.get("basis")
    if isinstance(basis, dict) and basis.get("kind"):
        return basis.get("kind") == "exploration"
    return body.get("origin") == "from_exploration"


class _Exporter:
    def __init__(self, lab, chosen=None, results_path=None):
        self.lab = lab
        self.results_path = results_path or "files/results.csv"
        self.files = {}
        rep = verify(lab)
        if not rep["ok"]:
            first = rep["errors"][0]
            raise LabError("export", f"the record does not verify ({len(rep['errors'])} error(s); first: "
                                     f"[{first['rule']}] {first['message']}); run `claimset lab verify`")
        self.events = lab.read()
        st = self.st = State()
        for e in self.events:
            st.apply(e)
        unmerged = [a for a in lab.side_logs() if a not in st.merged and lab.read_side(a)]
        if unmerged:
            raise LabError("export", f"the logs of {', '.join(unmerged)} are not merged; run `claimset lab merge`")
        self.roots = [e for e in st.events if e["id"] == st.root(e["id"])]
        self.all_hyps = [e for e in self.roots if e["type"] == "hypothesis"]
        self.chosen = chosen                # the claimset event's body, when the record names the claimsets
        if chosen:
            self.questions = [st.root(q) for q in chosen.get("questions") or []]
            self.hyps = [h for h in self.all_hyps if st.root(str((st.latest(h["id"]) or h).get("body", {})
                                                                 .get("question"))) in self.questions]
        else:
            self.questions = None
            self.hyps = self.all_hyps
        self.statuses = final_statuses(st)
        # Verdicts: the latest status naming each (hypothesis, plan), corrections in their original's place.
        self.verdicts = {}
        for e in st.events:
            b = e.get("body") if isinstance(e.get("body"), dict) else {}
            if e["type"] != "status" or is_withheld(e) or e["id"] in st.superseded_by \
                    or not isinstance(b.get("plan"), str) or not isinstance(b.get("target"), str):
                continue
            key = (st.root(b["target"]), st.root(b["plan"]))
            place = st.pos[st.root(e["id"])]
            if key not in self.verdicts or place > self.verdicts[key][0]:
                self.verdicts[key] = (place, e)
        self.verdicts = {k: v[1] for k, v in self.verdicts.items()}
        missing = [(h["id"], root) for h in (self.hyps if st.strict else [])
                   for root in st.decided_plans_for(h["id"]) if (h["id"], root) not in self.verdicts]
        if missing and not st.has_withheld:
            h, root = missing[0]
            raise LabError("export", f"the planned test of {h} under {root} has run but its verdict is not recorded; "
                                     f"see `claimset lab verdict {root}` and record it with "
                                     f"`claimset lab status {h} … --plan {root}`. Every planned test that ran is "
                                     f"reported")
        self.anchors = read_anchors(lab)
        self.voids = void_decisions(st)     # plans made void (§5.7.4, *Void plans*): {plan root: decision}
        self.void_limitations = {}          # void plan root -> the limitation its repeat's claims carry
        # Where each merged agent log started in the main log (§3.5), to know what its agent saw.
        self.bases = {}
        for a in st.merged:
            try:
                agent = lab.read_agent(a)
            except LabError:
                continue
            if agent:
                self.bases[a] = agent_base(self.events, agent)
        self.completion, self.mapping = [], {}
        self.contributors, self.models, self.claims, self.evidence = [], [], [], []
        self.cell_columns = {}                  # result event ID: its column, E<n>.T<m>.c<k> (claimset §4, v0.51)
        self.warrants = []
        self.limitations, self.artefacts, self.references = [], [], []
        # the claims and definitions of entries the study rests on (§5.20; claimset §3.15): target -> entry
        self.cited_claims, self.cited_definitions = {}, {}
        self.unsearched_ids = []        # claims whose novelty waits for a search of EntryLib (L43)
        self.person, self.evidence_of_run = {}, {}
        self.results_of = {}
        for e in st.result_events():          # result events, or from v0.23 the rows of results files (§5.10)
            if not is_withheld(e):
                self.results_of.setdefault(e["body"].get("run"), []).append(e)

    # -- helpers
    def todo(self, where, what):
        self.completion.append({"where": where, "what": what})

    def cited_of(self, ref):
        """The cited_claims or cited_definitions entry a source event captured (capture --cite, §5.20), or None."""
        e = self.st.get(ref) if isinstance(ref, str) else None
        if e is None or e["type"] != "source":
            return None
        cur = self.st.latest(e["id"])
        if is_withheld(cur):
            return None
        from .sources import cited_item
        return cited_item(self.lab, cur)

    def cite(self, item):
        """List a claim or definition of an entry once, by its target (claimset §3.15); its target."""
        t = item["target"]
        into = self.cited_claims if "#C" in t else self.cited_definitions
        into.setdefault(t, item)
        return t

    def versions(self, eid):
        st = self.st
        cur = st.root(eid)
        out = [cur]
        while cur in st.superseded_by:
            cur = st.superseded_by[cur]
            out.append(cur)
        return out

    def body(self, eid):
        e = self.st.latest(eid)
        return {} if e is None or is_withheld(e) else e["body"]

    def actor_of(self, by):
        return self.st.root(by) if by else None

    def visible(self, v, run):
        """Whether event v was visible to whoever wrote `run` when it was written."""
        o = run.get("origin")
        if not isinstance(o, dict):
            return v["seq"] < run["seq"]
        agent = run["id"].split(".")[0]
        log = o.get("log")
        base = self.bases.get(log.split("/")[-1][:-len(".jsonl")] if isinstance(log, str) else agent)
        if base is not None and v["seq"] <= base:
            return True
        vo = v.get("origin")
        return isinstance(vo, dict) and v["id"].startswith(agent + ".") and vo.get("seq", 0) < o.get("seq", 0)

    def version_before(self, eid, run):
        """The latest version of eid's chain that the run's writer could see (not withheld), or None."""
        named = run["body"].get("plan_version") if isinstance(run.get("body"), dict) else None
        if isinstance(named, str) and self.st.get(named) is not None \
                and self.st.root(named) == self.st.root(eid):
            e = self.st.get(named)
            return None if is_withheld(e) else e
        found = None
        for v in self.versions(eid):
            e = self.st.get(v)
            if self.visible(e, run) and not is_withheld(e):
                found = e
        return found

    # -- parts of the draft
    def export_contributors(self):
        st = self.st
        writes, active, credited = {}, {}, {}
        for e in st.events:
            a = self.actor_of(e["by"])
            if a:
                writes.setdefault(a, set()).add(e["type"])
                first, last = active.get(a, (e["at"], e["at"]))
                active[a] = (min(first, e["at"]), max(last, e["at"]))
            role = credit_role(e)
            if role is not None:                      # §9, Credit: an approval or check on a person's behalf is theirs
                body = e.get("body") if isinstance(e.get("body"), dict) else {}
                who = self.actor_of(body.get("on_behalf_of")) if body.get("on_behalf_of") else a
                if who:
                    credited.setdefault(who, set()).add(role)
        self.writes = writes
        model_ids = {}
        self.withheld_actors = []
        for a in (e for e in self.roots if e["type"] == "actor"):
            cur = st.latest(a["id"])
            if is_withheld(cur):
                self.withheld_actors.append(a["id"])
                self.todo("contributors", f"actor {a['id']} is withheld in the record and is not exported; add it as "
                                          f"a contributor if it should be listed")
                continue
            b = cur["body"]
            pid = f"P{len(self.contributors) + 1}"
            self.person[a["id"]] = pid
            self.mapping[pid] = cur["id"]
            kind = b.get("kind")
            c = {"id": pid, "type": kind, "name": b.get("name")}
            roles = [r for r in CREDIT_ORDER if r in credited.get(a["id"], set())]
            if roles:
                c["credit_roles"] = roles
            if kind == "agent":
                authored = writes.get(a["id"], set()) - {"check", "actor"}
                c["positions"] = ["author"] if authored else ["contributor"]
                c["models"] = []
                period = active.get(a["id"])
                for m in b.get("models") or []:
                    key = (m.get("provider"), m.get("name"), m.get("version"), m.get("identifier"))
                    if key not in model_ids:
                        model_ids[key] = f"M{len(self.models) + 1}"
                        self.models.append({k: v for k, v in (("id", model_ids[key]), ("provider", key[0]),
                                                              ("name", key[1]), ("version", key[2]),
                                                              ("identifier", key[3])) if v})
                    mdef = next(x for x in self.models if x["id"] == model_ids[key])
                    if period and (mdef.get("accessed") is None or period[0][:10] < mdef["accessed"]):
                        mdef["accessed"] = period[0][:10]
                    c["models"].append({"model": model_ids[key]})
                if len(c["models"]) == 1:
                    c["models"][0]["role"] = "sole"
                if period:
                    c["run_period"] = {"start": period[0][:10], "end": period[1][:10]}
                if "run" in writes.get(a["id"], set()):
                    c["tools"] = ["code_execution"]
                if not authored and "check" in writes.get(a["id"], set()):
                    c["ai_tasks"] = [{"task": "review", "extent": "full"}]
                if b.get("system"):
                    c["system"] = dict(b["system"])
                if b.get("label"):
                    c["label"] = b["label"]
                if b.get("record_source"):
                    c["record_source"] = b["record_source"]
            else:
                c["positions"] = ["contributor"]
                if b.get("orcid"):
                    c["orcid"] = b["orcid"]
                elif b.get("github"):
                    self.todo(f"contributors.{pid}", f"{c['name']} is registered by their GitHub account "
                                                     f"({b['github']}); a claimset records a person by their ORCID iD: "
                                                     f"ask for it")
                if roles:
                    self.todo(f"contributors.{pid}.credit_roles",
                              f"{c['name']}'s credit roles ({', '.join(roles)}) are drawn from the events they wrote "
                              f"or that were written on their behalf; ask them to confirm, and to add the roles no "
                              f"event shows (writing, funding acquisition, project administration)")
                self.todo(f"contributors.{pid}", f"{c['name']} ({a['id']}) is exported as a contributor; ask whether "
                                                 f"they supervised the work and whether they are the guarantor")
            self.contributors.append(c)

    def make_evidence(self, run_ids, keep=None, quantities=None):
        """One evidence object for the given runs. Its results are grouped into tables (§9; claimset §3.4, *Tables
        are the standard form*). `keep`: the result events a status names, with those the test's `quantities` bind;
        None for every result of the runs. Returns (evidence ID, {result event ID: "E<n>.T<m>.r<k>" or "E<n>.R<m>"},
        the references of the whole evidence: its tables and its result entries)."""
        st = self.st
        runs = sorted((st.get(r) for r in set(run_ids)), key=lambda e: e["seq"])
        eid = f"E{len(self.evidence) + 1}"
        self.mapping[eid] = [r["id"] for r in runs]
        events = []
        for r in runs:
            self.evidence_of_run.setdefault(r["id"], eid)
            for res in self.results_of.get(r["id"], []):
                if keep is None or res["id"] in keep or any(
                        _tables.binds(q, res["body"]) for q in (quantities or {}).values()):
                    events.append(res)
        cols = {}
        tables, results, refs = _tables.tabulate(events, eid, RESULTS_CSV if events else None, columns=cols)
        self.cell_columns.update(cols)          # each result's column, cited beside its row (claimset §4, v0.51)
        whole = [f"{eid}.{t['id']}" for t in tables] + [f"{eid}.{x['id']}" for x in results]
        visible = [r for r in runs if not is_withheld(r)]
        plans = []
        for r in visible:
            pv = self.version_before(r["body"]["plan"], r) if r["body"].get("plan") else None
            if pv and pv["id"] not in [p["id"] for p in plans]:
                plans.append(pv)
        parts = [f"Lab runs {', '.join(r['id'] for r in runs)}"
                 + (f" under plan {', '.join(p['id'] for p in plans)}." if plans else ".")]
        parts += [f"Design: {p['body'].get('design')} Analysis: {p['body'].get('analysis')}" for p in plans]
        if not plans:
            parts += [f"Command: {' '.join(r['body'].get('command') or [])}" for r in visible]
        ev = {"id": eid, "profile": "quant", "design": "other", "description": " ".join(parts),
              "availability": {"level": "public"}, "lab_runs": [r["id"] for r in runs]}
        if results:
            ev["results"] = results
        if tables:
            ev["tables"] = tables
            self.todo(f"evidence.{eid}.tables", f"check the tables of {eid}: a self-contained description of each, "
                                                f"rows the compared units and columns the variables (name each "
                                                f"column by a variable term where the study defines one), and the "
                                                f"conditions that set columns apart (claimset §3.4, Tables are the "
                                                f"standard form)")
        if events:
            ev["artefacts"] = [RESULTS_CSV]
        setup = {}
        for p in plans:
            for role, ids in (p["body"].get("setup") or {}).items():
                for i in ids:
                    if i not in setup.setdefault(role, []):
                        setup[role].append(i)
        if setup:
            ev["setup"] = {role: setup[role] for role in SETUP_ROLES if setup.get(role)}
        execution = {}
        commits = {r["body"].get("code_version") for r in visible}
        if len(commits) == 1 and None not in commits and len(visible) == len(runs):
            execution["code_version"] = commits.pop()
        software = [(r["body"].get("environment") or {}).get("software") for r in visible]
        if software and software[0] and all(s == software[0] for s in software) and len(visible) == len(runs):
            execution["software"] = software[0]
        dirty = [r["id"] for r in visible if r["body"].get("dirty")]
        if dirty:
            execution["notes"] = (f"Runs {', '.join(dirty)} ran with uncommitted changes in the working tree, "
                                  f"so their code version is not exactly the recorded commit.")
        if execution:
            ev["execution"] = execution
        coded = self.coded_sources(visible)
        if coded is not None:                   # runs that read the codings: a content analysis of documents
            ev["profile"] = "qual"
            ev.pop("design", None)
            ev.update(data_sources=["document"], analytic_approach="content_analysis",
                      n_participants_or_cases=len(coded))
            ev["_sources"] = coded
            self.todo(f"evidence.{eid}", f"{eid} counts coded sources (exported as qual, content_analysis, documents): "
                                         f"confirm, give its sampling, and make its description self-contained")
        else:
            self.todo(f"evidence.{eid}", f"choose the profile and design of {eid} (exported as quant, design other) "
                                         f"and make its description self-contained")
        self.evidence.append(ev)
        return eid, refs, whole

    def coded_sources(self, runs):
        """The sources whose codings the runs read (from their codings.json), or None if none read codings."""
        out, any_coded = [], False
        from .qualitative import run_codings
        for r in runs:
            codings = run_codings(r["body"])
            if not isinstance(codings, dict):
                continue
            any_coded = True
            path = self.lab.root / "runs" / r["id"] / str(codings.get("path"))
            try:
                snap = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for c in snap.get("codings") or []:
                if c.get("source") not in out:
                    out.append(c.get("source"))
        return out if any_coded else None

    def hypothesis_at(self, hypothesis_id, pos):
        """The latest version of a hypothesis written before position `pos` (not withheld), or None."""
        found = None
        for v in self.versions(hypothesis_id):
            e = self.st.get(v)
            if self.st.pos[v] < pos and not is_withheld(e):
                found = e
        return found

    def claim_from(self, version, status, outcome, extra_runs=(), quantities=None):
        """A claim for a hypothesis version, with the evidence its status cites. Returns (claim, cited runs)."""
        st = self.st
        cid = f"C{len(self.claims) + 1}"
        self.mapping[cid] = version["id"]
        claim = {"id": cid, "type": "descriptive", "novelty": "no_prior_found", "support": [],
                 "hypothesis": {"lab_event": version["id"], "outcome": outcome}}
        if is_withheld(version):
            self.todo(f"claims.{cid}.statement", f"hypothesis {version['id']} is withheld; write the statement of {cid}")
        else:
            claim = dict({"id": cid, "statement": version["body"].get("statement")}, **{k: v for k, v in claim.items()
                                                                                       if k != "id"})
            if isinstance(version["body"].get("about"), dict):
                claim = dict({k: claim[k] for k in ("id", "statement")}, about=dict(version["body"]["about"]),
                             **{k: v for k, v in claim.items() if k not in ("id", "statement")})
        cited_runs, cited_results, other, premises, entries = [], [], [], [], []
        for ref in list(status["body"].get("evidence") or []):
            ev = st.get(ref)
            item = self.cited_of(ref)
            if item is not None and "#C" in item["target"]:     # a claim of an entry it rests on (§5.20, §9)
                entries.append(self.cite(item))
                continue
            if ev is not None and ev["type"] == "hypothesis":     # a premise: linked once every claim exists (§9)
                if st.root(ev["id"]) not in premises:
                    premises.append(st.root(ev["id"]))
            elif ev is not None and ev["type"] == "run":
                if ev["id"] not in cited_runs:
                    cited_runs.append(ev["id"])
            elif ev is not None and ev["type"] == "result" and not is_withheld(ev):
                cited_results.append(ev["id"])
                if ev["body"].get("run") not in cited_runs:
                    cited_runs.append(ev["body"]["run"])
            else:
                other.append(ref + (" (withheld)" if ev is not None and is_withheld(ev) else ""))
        for r in extra_runs:
            if r not in cited_runs:
                cited_runs.append(r)
        if other:
            self.todo(f"claims.{cid}.support", f"status {status['id']} also cites {', '.join(other)}, which are not "
                                               f"exported as evidence")
        if cited_runs:
            # A status that names results is the record of what the claim rests on: the other results of its runs
            # are left to the CSV of every result (§9), with those the test reads
            eid, refs, whole = self.make_evidence(cited_runs, keep=set(cited_results) if cited_results else None,
                                                  quantities=quantities)
            profile = next((e.get("profile") for e in self.evidence if e["id"] == eid), "quant")
            support = {"kind": "empirical_qual" if profile == "qual" else "empirical_quant", "evidence": eid}
            # the rows of the results the status names, and of those the test reads, so a reader can check its rule
            read = [res["id"] for r in cited_runs for res in self.results_of.get(r, [])
                    if any(_tables.binds(q, res["body"]) for q in (quantities or {}).values())]
            named = list(cited_results) + (read if cited_results else [])
            cited = list(dict.fromkeys([refs[x] for x in named if x in refs]
                                       + sorted({self.cell_columns[x] for x in named if x in self.cell_columns}, key=_column_order)))
            if cited or whole:
                support["results"] = cited or whole
            claim["support"].append(support)
        elif not premises and not entries:
            self.todo(f"claims.{cid}.support", f"no run lies behind status {status['id']}; give {cid} its support")
        if premises or entries:
            claim["_premises"] = (premises, status)
        if entries:
            claim["depends_on"] = list(dict.fromkeys(list(claim.get("depends_on") or []) + entries))
        claim["_targets"] = set(self.versions(version["id"])) | set(self.versions(status["id"])) | set(cited_runs) | {
            x["id"] for r in cited_runs for x in self.results_of.get(r, [])}
        if outcome == "not_supported":
            self.todo(f"claims.{cid}.statement", f"{cid} is a negative result: rewrite the statement of "
                                                 f"{version['id']} to say plainly what was not found, and under what "
                                                 f"conditions")
        self.todo(f"claims.{cid}", f"confirm the type (exported as descriptive) of {cid}, list it in "
                                   f"study.contributions if it is a principal claim, and give its scope; its novelty is exported as no_prior_found: look for the closest earlier "
                                   f"result and cite it (a relation with a note on the difference), or relabel the "
                                   f"claim a replication or extension of it")
        if st.v025 and not searched(st, version["id"]):
            self.unsearched(claim)
        return claim, cited_runs

    def unsearched(self, claim):
        """L43 (records begun under v0.25 or later): a claim is labelled no_prior_found only once EntryLib was searched
        for a claim stating it. With no search recorded, export leaves its novelty out, and the completion list asks for
        the search; the search export runs itself (`claimset lab export`, §9) labels it when it can reach EntryLib."""
        if claim.get("novelty") != "no_prior_found":
            return
        del claim["novelty"]
        cid = claim["id"]
        self.unsearched_ids.append(cid)
        self.todo(f"claims.{cid}.novelty", f"EntryLib was not searched for a published claim stating {cid} (rule L43): "
                                           f"search it (claimset search \"<the claim's words>\"; without the network, "
                                           f"by hand on https://entrylib.org), then cite a claim that states it "
                                           f"(cited_claims, depends_on), relate to one that is close, or label the "
                                           f"claim no_prior_found")

    def mark_synthesis(self, claim, why):
        """The claim states what earlier work establishes (claimset v0.43 §3.7): its novelty is `synthesis`, and the
        completion item on its novelty says why."""
        if claim.get("novelty") == "synthesis":
            return
        claim["novelty"] = "synthesis"
        cid = claim["id"]
        self.completion = [c for c in self.completion
                           if not (c["where"] == f"claims.{cid}" and "novelty is exported as" in c["what"])]
        self.todo(f"claims.{cid}", f"confirm the type (exported as {claim.get('type')}) of {cid}, list it in "
                                   f"study.contributions if it is a principal claim, and give its scope; its novelty is exported as synthesis: {why}")

    def synthesis_from_premises(self):
        """A claim whose only support is an argument from claims that are syntheses is one too (§9), unless the rule
        it draws goes beyond them, which the completion list asks about."""
        by_id = {c["id"]: c for c in self.claims}
        changed = True
        while changed:
            changed = False
            for c in self.claims:
                deps = c.get("depends_on") or []
                if (c.get("novelty") == "synthesis" or not deps or not c["support"]
                        or any(s.get("kind") != "argument" for s in c["support"])):
                    continue
                if all((by_id.get(d) or {}).get("novelty") == "synthesis" for d in deps):
                    self.mark_synthesis(c, "it rests, by an argument, on claims that state what earlier work "
                                           "establishes. If the rule it draws goes beyond what those works state, "
                                           "label it extension, with an extends relation to the work it carries "
                                           "further")
                    changed = True

    def ask_background(self):
        """A claim resting on runs and on no premise: ask what earlier work it relies on (§9)."""
        for c in self.claims:
            if c.pop("_linked", False) or c.get("depends_on"):
                continue
            if any(s.get("kind") in ("empirical_quant", "empirical_qual") for s in c["support"]):
                self.todo(f"claims.{c['id']}.depends_on",
                          f"say what earlier work {c['id']} relies on (a method's conditions, an instrument's "
                          f"calibration, a result it builds on): state each premise as a hypothesis supported by the "
                          f"passage of the work (claimset lab screen, extract, status), "
                          + (f"cite the hypotheses in the status of {c['hypothesis']['lab_event']}, and export again"
                             if c.get("hypothesis") else f"and name their claims in the depends_on of {c['id']}")
                          + "; or leave it if it relies on none")

    def link_premises(self):
        """A status whose evidence names hypotheses (§9): the claim depends on their claims; with no run behind it,
        its support is an argument from them, the status's rationale its warrant."""
        by_root = {self.st.root(c["hypothesis"]["lab_event"]): c["id"] for c in self.claims if c.get("hypothesis")}
        for c in self.claims:
            premises, status = c.get("_premises") or ((), None)
            entries = [d for d in c.get("depends_on") or [] if d in self.cited_claims]
            if not premises and not entries:
                continue
            ids = [by_root[h] for h in premises if h in by_root and by_root[h] != c["id"]]
            moved = [self.moved_to[h] for h in premises if h not in by_root and self.moved_to.get(h)]
            if moved:                       # a premise moved to another study: its claim there (§9, *Moved results*)
                c["depends_on"] = list(dict.fromkeys(list(c.get("depends_on") or []) + moved))
                entries = list(dict.fromkeys(entries + moved))
            missing = [h for h in premises if h not in by_root and h not in self.moved_to]
            if missing:
                self.todo(f"claims.{c['id']}.depends_on", f"status {status['id']} cites {', '.join(missing)}, "
                                                          f"which have no claim (no final status); give them one or "
                                                          f"drop them")
            if not ids and not entries:
                continue
            c["depends_on"] = list(dict.fromkeys(list(c.get("depends_on") or []) + ids))
            c["_linked"] = True
            if not any(s.get("kind") != "argument" for s in c["support"]):
                wid = f"W{len(self.warrants) + 1}"
                warrant = {"id": wid, "reasoning": "deductive", "premises": ids,
                           "text": status["body"].get("rationale") or ""}
                if not ids:                     # it rests on cited claims alone, which its depends_on names
                    del warrant["premises"]
                self.warrants.append(warrant)
                c["support"].append({"kind": "argument", "warrant": wid})
                self.todo(f"warrants.{wid}", f"check the reasoning of {wid} ({c['id']} from "
                                             f"{', '.join(ids + entries)}): exported as deductive, with the "
                                             f"rationale of {status['id']} as its text")
                self.done_support(c)

    # -- for the lab parts of extensions (their `export(exporter)`, called once the claimset is drafted)
    def study_object(self):
        """The draft's study object."""
        return self._study

    def reference(self, rid):
        """The references entry with ID `rid`."""
        return next(r for r in self.references if r["id"] == rid)

    def reference_for(self, work):
        """The ID of the references entry for a work {target, id_type}, added if the draft has none (a DOI is
        compared case-insensitively)."""
        def key(t, k):
            return (k, str(t).strip().lower() if k == "doi" else str(t).strip())
        want = key(work["target"], work["id_type"])
        for r in self.references:
            if key(r.get("target"), r.get("id_type")) == want:
                return r["id"]
        rid = f"B{max([int(r['id'][1:]) for r in self.references if r['id'][1:].isdigit()] + [0]) + 1}"
        self.references.append({"id": rid, "target": work["target"], "id_type": work["id_type"]})
        return rid

    def mapping_back(self, eid):
        """The ID of the claimset object exported from lab event `eid` (any version of it), or None."""
        root = self.st.root(eid) if self.st.get(eid) else eid
        for oid, ev in self.mapping.items():
            if isinstance(ev, str) and self.st.get(ev) is not None and self.st.root(ev) == root:
                return oid
        return None

    def retarget_artefact(self, aid, rid):
        """Point artefact `aid` at the cited work `rid`; a reference only it pointed to (a captured page's URL)
        is dropped, with what the completion list asked about it."""
        art = next((a for a in self.artefacts if a["id"] == aid), None)
        if art is None or art.get("reference") == rid:
            return
        old, art["reference"] = art.get("reference"), rid
        if old and not any(a.get("reference") == old for a in self.artefacts) and \
                old not in json.dumps([self.claims, self.evidence]):
            self.references = [r for r in self.references if r["id"] != old]
            self.completion = [c for c in self.completion if not c["where"].startswith(f"references.{old}.")]

    def done_support(self, claim):
        """An extension gave the claim its support: what the completion list asked about its support is done."""
        where = f"claims.{claim['id']}.support"
        self.completion = [c for c in self.completion if c["where"] != where]

    def ext_block(self, obj, name):
        """The block of extension `name` on a claimset object, created if needed."""
        return obj.setdefault("ext", {}).setdefault(name, {})

    def flag_owner(self, flag):
        """The declared extension whose test flag this is."""
        for name, _impl, mod in self.st.declared():
            if mod is not None and flag in getattr(mod, "TEST_FLAGS", ()):
                return name
        raise LabError("schema", f"export: no declared extension has the test flag {flag}")

    def test_quantities(self, claim, pv):
        """A claim's test quantities bind results by `variable` (claimset §3.3.3); counts of coded material go to
        the qualitative block of the claim (qualitative §2.7), their codes renamed with the definitions."""
        quantities = claim["test"].get("quantities")
        if not isinstance(quantities, dict):
            return
        from ..extensions.qualitative_count import result_variable
        from .qualitative import count_specs
        counts = count_specs(pv["body"])
        out = {}
        for name, q in quantities.items():
            if not isinstance(q, dict):
                out[name] = q
                continue
            q = {("variable" if k == "quantity" else k): v for k, v in q.items() if k != "count"}
            if name in counts:
                q["variable"] = result_variable(name)
                self.ext_block(claim, "qualitative").setdefault("counts", {})[name] = json.loads(
                    json.dumps(counts[name]))
            out[name] = q
        claim["test"]["quantities"] = out

    def add_deviation_limitation(self, claim, run, plan_version, dv):
        lid = f"L{len(self.limitations) + 1}"
        self.limitations.append({
            "id": lid, "category": "deviation",
            "statement": f"Lab run {run['id']} deviated from plan {plan_version['id']}: {dv['body'].get('text')} "
                         f"Reason: {dv['body'].get('reason')}",
            "affects": [claim["id"]], "impact": "could_bias_magnitude", "mitigation": "none"})
        self.todo(f"limitations.{lid}", f"review the category, impact and wording of {lid}, exported from "
                                        f"deviation {dv['id']}")

    def void_entry(self, root, pv, runs, lab_event, statement, outcome=None, hypothesis=None):
        """The `not_claimed` entry of a void plan's verdict, or of its estimate (§9, *Void plans*): `because:
        defective`, its deciding runs, the decision's text followed by the deviations', and the claim of the plan
        that stands for it, resolved once every claim exists."""
        dc = self.voids[root]
        texts = [dc["body"].get("text")]
        for d in dc["body"]["void"].get("defects") or []:
            if is_withheld(self.st.latest(d) or {}):
                self.todo("study.exploration.not_claimed", f"the defect {d} of void plan {root} is withheld; say in "
                                                           f"the entry of {lab_event} under {pv['id']} what it was")
            texts.append(self.body(d).get("text"))
        void = dc["body"]["void"]
        if void.get("analysis_reworded") is True:      # both texts, for the reader to compare (§9, *Void plans*)
            repeat = self.st.root(void["repeated_by"]) if isinstance(void.get("repeated_by"), str) else None
            rv = self.st.plan_rule_version(repeat) if repeat else None
            texts.append(f"The repeat words the analysis differently, as the person who confirmed the void read: "
                         f"{self.st.label(pv['id'])} planned \"{pv['body'].get('analysis')}\"; "
                         f"{self.st.label(rv['id']) if rv else repeat} planned "
                         f"\"{rv['body'].get('analysis') if rv else '(withheld)'}\".")
        entry = {"lab_event": lab_event, "lab_plan": pv["id"]}
        if outcome is not None:
            entry["outcome"] = outcome
        entry.update(because="defective", runs=[r["id"] for r in runs],
                     why=" ".join(t.strip() for t in texts if isinstance(t, str) and t.strip()),
                     _statement=statement, _repeat=final_repeat(self.st, root, self.voids), _hypothesis=hypothesis)
        return entry

    def add_void_limitations(self, claim, root):
        """The limitation a repeat's claims carry for each void plan it stands for (§9, *Void plans*): the void plan,
        its defect and the repeat, planned after the void runs and before its own."""
        st = self.st
        for void, dc in self.voids.items():
            if void == root or final_repeat(st, void, self.voids) != root:
                continue
            lid = self.void_limitations.get(void)
            if lid is not None:
                lim = next(x for x in self.limitations if x["id"] == lid)
                lim["affects"].append(claim["id"])
                continue
            v = dc["body"]["void"]
            decided = st.deciding_runs(void)
            runs = ", ".join(r["id"] for r in decided[1]) if decided else "its runs"
            defects = " ".join(f"{d}: {self.body(d).get('text') or '(withheld)'}" for d in v.get("defects") or [])
            direct = st.root(v["repeated_by"]) if isinstance(v.get("repeated_by"), str) else root
            through = "" if direct == root else f", through {st.label(direct)}, itself void"
            lid = f"L{len(self.limitations) + 1}"
            made = st.counted_runs(void) if decided is None else []
            if decided is None and made and not any(st.results_of.get(r["id"]) for r in made):
                # made void before it was decided, and none of its runs wrote a result (§5.7.4, as amended on
                # 2026-12-10): nothing about the outcome was seen before the repeat was planned
                stopped = ", ".join(r["id"] for r in st.stopped_runs(void))
                lim = {"id": lid, "category": "deviation",
                       "statement": f"Lab plan {st.label(void)} was made void ({dc['id']}) before it was decided: its "
                                    f"deciding run {stopped} failed without writing a result. {defects} This claim is "
                                    f"from plan {st.label(root)}, which repeats it{through} with the same "
                                    f"{'analysis, reworded (both texts are in the exploration summary), ' if v.get('analysis_reworded') else 'analysis '}"
                                    f"and decision rule on the same data; no run of {st.label(void)} had written a "
                                    f"result when {st.label(root)} was planned.",
                       "affects": [claim["id"]], "impact": "could_bias_magnitude", "mitigation": "addressed"}
                evidence = next((x.get("evidence") for x in claim.get("support") or [] if x.get("evidence")), None)
                if evidence:
                    lim["mitigation_evidence"] = evidence
                else:
                    self.todo(f"limitations.{lid}", f"give the evidence of {st.label(root)}'s runs as the mitigation "
                                                    f"evidence of {lid}")
                self.limitations.append(lim)
                self.void_limitations[void] = lid
                continue
            if decided is None and made:
                runs = ", ".join(r["id"] for r in made)
            lim = {"id": lid, "category": "deviation",
                   "statement": f"Lab plan {st.label(void)} was made void ({dc['id']}): a defect made its runs "
                                f"({runs}) meaningless. {defects} This claim is from plan {st.label(root)}, which "
                                f"repeats it{through} with the same "
                                f"{'analysis, reworded (both texts are in the exploration summary), ' if v.get('analysis_reworded') else 'analysis '}"
                                f"and decision rule on the same data. "
                                f"{st.label(root)} was planned after the void runs and before its own, so what the "
                                f"void runs showed could have shaped it.",
                   "affects": [claim["id"]], "impact": "could_bias_magnitude", "mitigation": "partial"}
            evidence = next((x.get("evidence") for x in claim.get("support") or [] if x.get("evidence")), None)
            if evidence:
                lim["mitigation_evidence"] = evidence
            else:
                self.todo(f"limitations.{lid}", f"give the evidence of {st.label(root)}'s runs as the mitigation "
                                                f"evidence of {lid}")
            self.limitations.append(lim)
            self.void_limitations[void] = lid
            self.todo(f"limitations.{lid}", f"say in {lid} what the void runs of {st.label(void)} ({runs}) could have "
                                            f"shown the authors before {st.label(root)} was planned (the results they "
                                            f"gave, anything seen in them), so a reader can judge whether the repeat "
                                            f"was shaped by them")

    def export_hypotheses(self):
        st = self.st
        deviations, self.withheld_deviations = {}, []
        for e in self.roots:
            if e["type"] != "deviation":
                continue
            cur = st.latest(e["id"])
            if is_withheld(cur):
                self.withheld_deviations.append(cur["id"])
            elif cur["body"].get("plan") and cur["body"].get("run"):
                deviations[(st.root(cur["body"]["plan"]), cur["body"]["run"])] = cur
        self.test_counts = {o: 0 for o in OUTCOMES}
        self.not_claimed = []
        self.moved_to = {}                  # hypothesis root -> the cited claim stating its result (§9)
        mine = {st.root(h["id"]) for h in self.hyps}
        for root, (dc, src) in moved_hypotheses(st).items():
            if root not in mine:                # a hypothesis of another claimset of the record
                continue
            item = self.cited_of(src)
            if item is None:
                self.todo("cited_claims", f"{dc['id']} moves {st.label(root)} to the claim {src} captured, which "
                                          f"cannot be read (withheld, or its files are missing): list that claim in "
                                          f"cited_claims and name it in the not_claimed entry's into")
                self.moved_to[root] = None
            else:
                self.moved_to[root] = self.cite(item)
        for h in self.hyps:
            decided = st.decided_plans_for(h["id"]) if st.strict else {}
            # Formal tests (§5.7.4, as amended on 2026-11-17): one claim, from the latest formal verdict, unless the
            # hypothesis was revised into another or abandoned; the other formal verdicts are listed, not claimed
            formal = {root for root, (pv, _) in decided.items() if root not in self.voids
                      and _decision.effective(pv["body"].get("decision") or {}, h["id"], st.same_hypothesis)
                      .get("framework") == "formal" and (h["id"], root) in self.verdicts}
            dropped = self.withdrawn(h["id"]) if formal else None
            chosen = None if dropped or not formal else max(
                formal, key=lambda r: st.pos[self.verdicts[(h["id"], r)]["id"]])
            for root, (pv, runs) in sorted(decided.items(), key=lambda kv: st.pos[kv[1][1][0]["id"]]):
                verdict = self.verdicts.get((h["id"], root))
                if verdict is None:
                    self.todo("claims", f"the verdict of {root} on {h['id']} is not readable (withheld); add its claim")
                    continue
                outcome = verdict["body"]["to"]
                self.test_counts[outcome] += 1
                version = self.hypothesis_at(h["id"], st.pos[pv["id"]]) or st.latest(h["id"])
                if root in self.voids:             # a void plan gives no claim (§9, *Void plans*)
                    self.not_claimed.append(self.void_entry(root, pv, runs, version["id"],
                                                            version["body"].get("statement"), outcome, h["id"]))
                    continue
                if root in formal and st.root(h["id"]) in self.moved_to:
                    # moved to another study, whose entry states it (§9, *Moved results*): listed, not claimed
                    dc = moved_hypotheses(st)[st.root(h["id"])][0]
                    self.not_claimed.append({"lab_event": version["id"], "lab_plan": pv["id"], "outcome": outcome,
                                             "because": "moved", "_cited": self.moved_to[st.root(h["id"])],
                                             "why": dc["body"].get("text"),
                                             "_statement": version["body"].get("statement")})
                    continue
                if root in formal and root != chosen:
                    entry = {"lab_event": version["id"], "lab_plan": pv["id"], "outcome": outcome,
                             "_statement": version["body"].get("statement")}
                    if dropped:
                        entry.update(because=dropped["body"]["to"], why=dropped["body"].get("rationale"),
                                     _into=dropped["body"].get("revised_to"))
                    else:
                        latest = st.label(st.decided_plans_for(h["id"])[chosen][0]["id"])
                        entry.update(because="reworded", _into=h["id"],
                                     why=f"The statement was reworded after this verdict and decided again under "
                                         f"{latest}, whose verdict is the claim's. This verdict: "
                                         f"{verdict['body'].get('rationale') or '(no rationale)'}")
                    self.not_claimed.append(entry)
                    continue
                if root == chosen:
                    version = self.hypothesis_at(h["id"], st.pos[verdict["id"]]) or st.latest(h["id"])
                whole = pv["body"].get("decision") or {}
                rule = _decision.effective(whole, h["id"], st.same_hypothesis)
                bound = {k: ({("variable" if a == "quantity" else a): b for a, b in q.items()}
                             if isinstance(q, dict) else q) for k, q in (rule.get("quantities") or {}).items()}
                claim, _ = self.claim_from(version, verdict, outcome, [r["id"] for r in runs], quantities=bound)
                if rule.get("framework") == "formal":   # decided by a proof: a formal claim (errata 2026-12-10)
                    claim["type"] = "formal"
                devs = [(r, deviations[(root, r["id"])]) for r in runs if (root, r["id"]) in deviations]
                claim["planned_at"] = pv["at"]
                claim["planned_at_anchor"] = self.anchor_before(pv, runs[0])
                claim["test"] = {k: rule[k] for k in ("framework", "parameters", "quantities", "supported",
                                                      "not_supported") if rule.get(k) is not None}
                if _decision.per_hypothesis(whole) and isinstance(claim["test"].get("quantities"), dict):
                    used = _decision.names_used(rule)   # this hypothesis's quantities, not its neighbours'
                    claim["test"]["quantities"] = {k: v for k, v in claim["test"]["quantities"].items()
                                                   if k in used}
                claim["test"].update({"runs": pv["body"].get("runs", 1), "lab_plan": pv["id"]})
                self.test_quantities(claim, pv)
                self.flags_onto(claim, claim["test"], pv, runs, "test")
                if pv["body"].get("addresses"):
                    claim["test"]["addresses"] = list(pv["body"]["addresses"])
                for r, dv in devs:
                    self.add_deviation_limitation(claim, r, pv, dv)
                self.add_void_limitations(claim, root)
                self.claims.append(claim)
            if decided:
                continue
            status = self.statuses.get(h["id"])
            if status is None or status["body"].get("to") not in OUTCOMES:
                continue
            claim, cited_runs = self.claim_from(st.latest(h["id"]), status, status["body"]["to"])
            if isinstance(status["body"].get("proof"), dict):       # decided by a proof (§5.5, *Proofs*; L50)
                self.proved(claim, status)
                self.claims.append(claim)
                continue
            if not st.strict:
                self.legacy_planning(claim, h, cited_runs, deviations)
            else:                                       # claimset v0.46 §3.3.3
                self.planning_change(claim, h)
                self.designed_exploration(claim, cited_runs)
            self.spent_holdout_limitation(claim, cited_runs)
            self.claims.append(claim)
        if self.withheld_deviations:
            self.todo("limitations", f"deviations {', '.join(self.withheld_deviations)} are withheld, so no "
                                     f"limitation is exported for them; add one of category deviation to each claim "
                                     f"whose planned test they affect (its planning follows, claimset §3.3.3)")

    def proved(self, claim, status):
        """A hypothesis decided by a proof (§5.5, *Proofs*): a formal claim whose evidence is the proof the status
        carries, in the form of the claimset's formal evidence. What its steps rest on is rewritten to the
        claimset's IDs once every object exists (`link_proofs`)."""
        proof = status["body"]["proof"]
        eid = f"E{len(self.evidence) + 1}"
        self.mapping[eid] = [status["id"]]
        ev = {"id": eid, "profile": "formal", "availability": {"level": "public"},
              "foundation": proof.get("foundation")}
        if proof.get("steps"):
            ev["steps"] = [dict(s, by=list(s.get("by") or [])) for s in proof["steps"]]
        if proof.get("proof_artefact"):
            ev["_proof_artefact"] = proof["proof_artefact"]
            ev["checker"] = proof.get("checker")
        self.evidence.append(ev)
        claim["type"] = "formal"
        claim["support"].insert(0, {"kind": "formal_proof", "evidence": eid})
        where = f"claims.{claim['id']}.support"         # the proof is its support: nothing is asked
        self.completion = [t for t in self.completion
                           if not (t["where"] == where and t["what"].startswith("no run lies behind"))]
        if proof.get("source"):
            self.todo(f"evidence.{eid}.steps", f"the steps restate the derivation captured as {proof['source']}; a "
                                               f"check of {status['id']} that compares the two is its first check")

    def link_proofs(self, definitions):
        """The objects a proof's steps rest on, by their claimset IDs (§9): an assumption or a hypothesis by its
        claim, a term by its definition, a captured claim of an entry by its versioned ID; and the assumption claims
        among them as the evidence's `assumptions`."""
        st = self.st
        claim_of = {st.root(lab): cid for cid, lab in self.mapping.items()
                    if cid.startswith("C") and isinstance(lab, str)}
        assumptions = {c["id"] for c in self.claims if any(s.get("kind") == "assumption" for s in c["support"])}
        dmap = getattr(self, "dmap", {})
        for ev in self.evidence:
            if ev.get("profile") != "formal" or "steps" not in ev:
                continue
            steps, rests, unknown = {s.get("id") for s in ev["steps"]}, [], []
            for s in ev["steps"]:
                out = []
                for b in s["by"]:
                    if b in steps:
                        out.append(b)
                        continue
                    item = self.cited_of(b)
                    new = (self.cite(item) if item is not None and "#C" in item["target"]
                           else dmap.get(b) or dmap.get(st.root(b)) or claim_of.get(st.root(b)))
                    if new is None:
                        unknown.append(b)
                        new = b
                    elif new in assumptions and new not in rests:
                        rests.append(new)
                    out.append(new)
                s["by"] = out
            if rests:
                ev["assumptions"] = rests
            if unknown:
                self.todo(f"evidence.{ev['id']}.steps", f"the steps rest on {', '.join(dict.fromkeys(unknown))}, "
                                                        f"which the claimset does not hold; name what they rest on")

    def planning_change(self, claim, h):
        """A hypothesis a confirmatory plan was to test, though no plan decided it, gives an exploratory claim that
        was created confirmatory: `planning_changed` says so and why (claimset v0.46, rule 111; lab record §9)."""
        st = self.st
        committed = st.committed_plans(h["id"])
        if not committed:
            return
        root = min(committed, key=lambda r: st.pos[committed[r]["id"]])
        pv = committed[root]
        n = pv["body"].get("runs", 1)
        made = len(st.plan_runs.get(root, []))
        why = (f"only {made} of its {n} planned runs were made" if made
               else "no run was made under it as planned")
        claim["planning_changed"] = {
            "from": "confirmatory",
            "reason": f"{st.label(pv['id'])} was planned to test it, but decided nothing: {why}. The claim rests on "
                      f"exploratory runs."}

    def spent_holdout_limitation(self, claim, cited_runs):
        """An exploratory claim whose runs read a spent hold-out (§5.3, as amended on 2026-12-10) says so: its data
        were the test set of decided plans, and it was found on them, not on data of its own (§9)."""
        st = self.st
        held, spent = held_out(st), spent_holdouts(st)
        hits = {}
        for rid in cited_runs:
            r = st.get(rid)
            if r is None or is_withheld(r) or r["body"].get("label") != "exploratory":
                continue
            for d in r["body"].get("data") or []:
                if isinstance(d, dict) and d.get("hash") in spent:
                    hits.setdefault(d["hash"], (d.get("path"), []))[1].append(rid)
        for h, (path, runs) in hits.items():
            q = st.latest(held[h])                      # the file as the question names it
            path = next((d.get("path") for d in (q["body"].get("holdout") or [] if not is_withheld(q) else [])
                         if isinstance(d, dict) and d.get("hash") == h), path)
            plans = spent[h]
            tested = []
            for p in plans:
                pv = st.plan_rule_version(p)
                tested += [st.label(x) for x in (pv["body"].get("hypotheses") or []) if isinstance(x, str)] \
                    if pv is not None and not is_withheld(pv) else []
            lid = f"L{len(self.limitations) + 1}"
            self.limitations.append({
                "id": lid, "category": "other",
                "statement": f"Exploration on a spent hold-out: lab run{'s' if len(runs) > 1 else ''} "
                             f"{', '.join(dict.fromkeys(runs))} read {path}, which question {st.label(held[h])} held "
                             f"out of its exploration and which was the test set of plan "
                             f"{', '.join(st.label(p) for p in plans)}"
                             + (f" (hypotheses {', '.join(dict.fromkeys(tested))})" if tested else "")
                             + ", decided before these runs. This claim was found on data already used to test "
                               "those hypotheses, which makes it comparable with their results, but it was not "
                               "found on data of its own: it confirms nothing, and a test of it needs new data.",
                "affects": [claim["id"]], "impact": "reduces_transferability", "mitigation": "none"})

    def designed_exploration(self, claim, cited_runs):
        """An exploratory claim whose runs all belong to one plan of kind exploratory, recorded before them, names
        that plan (`exploration`), with when it was recorded and its anchor (claimset v0.46, rule 112; lab record
        §9). Runs outside the plan, or under several plans, leave it out: not every try was designed."""
        st = self.st
        runs = [st.get(r) for r in cited_runs]
        if not runs or any(r is None or is_withheld(r) for r in runs):
            return
        plans = {st.root(r["body"]["plan"]) if isinstance(r["body"].get("plan"), str) else None for r in runs}
        if len(plans) != 1 or None in plans:
            return
        first = min(runs, key=lambda r: r["seq"])
        pv = self.version_before(plans.pop(), first)
        if pv is None or pv["body"].get("kind") != "exploratory" or pv["seq"] >= first["seq"]:
            return
        claim["exploration"] = {"lab_plan": pv["id"]}
        claim["planned_at"] = pv["at"]
        claim["planned_at_anchor"] = self.anchor_before(pv, first)

    def withdrawn(self, hypothesis_id):
        """The latest status (not superseded, not withheld) marking the hypothesis `revised` or `abandoned`, or None."""
        st, found = self.st, None
        for e in st.events:
            b = e.get("body") if isinstance(e.get("body"), dict) else {}
            if e["type"] == "status" and not is_withheld(e) and e["id"] not in st.superseded_by \
                    and isinstance(b.get("target"), str) and st.get(b["target"]) is not None \
                    and st.root(b["target"]) == st.root(hypothesis_id) and b.get("to") in ("revised", "abandoned"):
                found = e
        return found

    def resolve_not_claimed(self):
        """`into` of each formal verdict that gives no claim: the claim of the hypothesis it went into, following
        further revisions (§9, as amended on 2026-11-17); and of each void plan's verdict or estimate (as amended on
        2026-11-20)."""
        st = self.st
        claim_of, claim_of_test = {}, {}
        for c in self.claims:
            ev = (c.get("hypothesis") or {}).get("lab_event")
            if ev and st.get(ev) is not None:
                claim_of.setdefault(st.root(ev), c["id"])
            plan = (c.get("test") or c.get("estimate") or {}).get("lab_plan")
            if plan and st.get(plan) is not None:
                key = (st.root(ev) if ev and st.get(ev) is not None else None, st.root(plan))
                claim_of_test.setdefault(key, c["id"])
        out = []
        for x in self.not_claimed:
            if x["because"] == "defective":
                out.append(self.resolve_void(x, claim_of, claim_of_test))
                continue
            if x["because"] == "moved":
                entry = {k: x[k] for k in ("lab_event", "lab_plan", "outcome", "because")}
                if x.get("_cited"):
                    entry["into"] = x["_cited"]
                out.append(self.finish_not_claimed(entry, x))
                continue
            target, seen = x.pop("_into", None), set()
            while target and st.get(target) is not None and st.root(target) not in claim_of \
                    and st.root(target) not in seen:
                seen.add(st.root(target))
                nxt = self.withdrawn(target)
                target = nxt["body"].get("revised_to") if nxt is not None else None
            cid = claim_of.get(st.root(target)) if target and st.get(target) is not None else None
            entry = {k: x[k] for k in ("lab_event", "lab_plan", "outcome", "because")}
            if cid and x["because"] != "abandoned":
                entry["into"] = cid
            out.append(self.finish_not_claimed(entry, x))
        return out

    def resolve_void(self, x, claim_of, claim_of_test):
        """A void plan's entry (§9, *Void plans*): `into` the claim of the same hypothesis's verdict, or the estimate,
        under the plan that stands for it (its repeat, followed through repeats that are void themselves)."""
        st = self.st
        repeat, h = x.pop("_repeat", None), x.pop("_hypothesis", None)
        hroot = st.root(h) if h else None
        cid = claim_of_test.get((hroot, repeat)) if repeat else None
        if cid is None and hroot is not None:
            cid = claim_of.get(hroot)
        entry = {k: x[k] for k in ("lab_event", "lab_plan", "outcome", "because") if k in x}
        if cid:
            entry["into"] = cid
        else:
            self.todo("study.exploration.not_claimed", f"void plan {x['lab_plan']} names no claim of its repeat "
                                                       f"{repeat or '(not found)'} for {x['lab_event']}: name it in "
                                                       f"`into`")
        entry["runs"] = x["runs"]
        return self.finish_not_claimed(entry, x)

    def finish_not_claimed(self, entry, x):
        """`why` and `statement` of a `not_claimed` entry: the wording its verdict decided, without term marks, on one
        line (claimset §3.1.1, as amended on 2026-11-20)."""
        entry["why"] = x.get("why") or ""
        said = " ".join(re.sub(r"\[\[[^\]:]+:([^\]]*)\]\]", r"\1", str(x.get("_statement") or "")).split())
        what = "estimate" if "outcome" not in entry else "verdict"
        if said:
            entry["statement"] = said
            if len(said) > 200:
                self.todo("study.exploration.not_claimed", f"shorten the statement of {x['lab_event']}'s {what} "
                                                           f"under {x['lab_plan']} to one line of at most 200 "
                                                           f"characters: what it decided, in a few words")
        if not entry["why"]:
            self.todo("study.exploration.not_claimed", f"say why {x['lab_event']}'s {what} under "
                                                       f"{x['lab_plan']} gives no claim")
        return entry

    def anchor_before(self, pv, first_run):
        """The service of the earliest anchor that covers plan version `pv` and was made before the first deciding
        run started, or none (§9)."""
        started = first_run["body"].get("started_at") or first_run["at"]
        usable = sorted((a for a in self.anchors if isinstance(a, dict) and covers(a, pv)
                         and isinstance(a.get("at"), str) and a["at"] <= started), key=lambda a: a["at"])
        return usable[0].get("service", "none") if usable else "none"

    def flags_onto(self, claim, block, pv, runs, field):
        """The flags of a decided plan (§5.7.5): the core's into `block` (the claim's test or estimate), an
        extension's into its block on the claim."""
        unclear = []
        flags = plan_flags(self.st, pv, runs, lab=self.lab, notes=unclear)
        for note in unclear:
            self.todo(f"claims.{claim['id']}.{field}.flags", note)
        core = [f for f in flags if f in FLAGS]
        if core:
            block["flags"] = core
        for f in flags:
            if f not in core:                 # an extension's flag goes into its block on the claim
                self.ext_block(claim, self.flag_owner(f)).setdefault("test_flags", []).append(f)

    def export_estimates(self):
        """A claim for each decided estimation plan of the study's questions (§5.7.8, §9): planning confirmatory,
        the plan's estimands, the evidence of its deciding runs, and a statement drafted from the values."""
        st = self.st
        deviations = {}
        for e in self.roots:
            cur = st.latest(e["id"]) if e["type"] == "deviation" else None
            if cur is not None and not is_withheld(cur) and cur["body"].get("plan") and cur["body"].get("run"):
                deviations[(st.root(cur["body"]["plan"]), cur["body"]["run"])] = cur
        decided = []
        for root in st.plan_roots:
            d = st.deciding_runs(root)
            if not d or d[0]["body"].get("kind") != "estimation":
                continue
            q = d[0]["body"].get("question")
            if self.questions is not None and st.root(str(q)) not in self.questions:
                continue
            decided.append((root, d))
        for root, (pv, runs) in sorted(decided, key=lambda x: st.pos[x[1][1][0]["id"]]):
            if root in self.voids:                 # a void plan gives no estimate (§9, *Void plans*)
                q = pv["body"].get("question")
                self.not_claimed.append(self.void_entry(root, pv, runs, q, self.body(q).get("text")))
                continue
            cid = f"C{len(self.claims) + 1}"
            self.mapping[cid] = pv["id"]
            estimands = json.loads(json.dumps(pv["body"].get("estimands") or {}))
            bound = bind_estimands(st, pv, runs)
            matches = estimand_matches(st, pv, runs)
            # a table estimand (lab record §5.7.8, as amended on 2026-11-16): it says so, or it matches several results
            # of the deciding runs, all of which it reports (claimset v0.44 §3.3.3)
            tables = {n: matches.get(n, []) for n, q in estimands.items() if is_table_estimand(q, matches.get(n, []))}
            for n in tables:
                estimands[n]["table"] = True
            missing = [n for n, (res, value) in bound.items() if n not in tables and (res is None or value is None)]
            missing += [n for n, hits in tables.items() if not hits]
            parts = []
            for n, q in estimands.items():
                res, value = bound.get(n, (None, None))
                cond = q.get("conditions") or {}
                where = f" ({', '.join(f'{k} {v}' for k, v in cond.items())})" if cond else ""
                field = f" {q['field']}" if q.get("field") not in (None, "value") else ""
                if n in tables and tables[n]:
                    vals = [v for v in (_claimset.read_field(r["body"], q.get("field") or "value") for r in tables[n])
                            if _claimset.rule_number(v)]
                    # no range: a draft that gives one is kept as it is (claimset v0.45 §3.3.3, as amended 2026-11-30)
                    parts.append(f"{q.get('variable')}{field}{where} was obtained as a table of {len(tables[n])} "
                                 f"values")
                    continue
                parts.append(f"{q.get('variable')}{field}{where} " + (f"was {value:g}" if value is not None
                                                                      else "was not obtained"))
            statement = "Under plan " + pv["id"] + ", " + "; ".join(parts) + "."
            claim = {"id": cid, "statement": statement, "type": "descriptive",
                     "novelty": "no_prior_found", "support": [],
                     "planned_at": pv["at"],
                     "planned_at_anchor": self.anchor_before(pv, runs[0])}
            estimate = {"estimands": estimands, "runs": pv["body"].get("runs", 1), "lab_plan": pv["id"]}
            if missing:
                estimate["not_obtained"] = missing
            self.flags_onto(claim, estimate, pv, runs, "estimate")
            claim["estimate"] = estimate
            run_ids = [r["id"] for r in runs]
            eid, refs, whole = self.make_evidence(run_ids, quantities=estimands)
            read = [res["id"] for res, _v in bound.values() if res is not None] + [
                r["id"] for hits in tables.values() for r in hits]
            cited = list(dict.fromkeys([refs[x] for x in read if x in refs]
                                       + sorted({self.cell_columns[x] for x in read if x in self.cell_columns}, key=_column_order)))
            support = {"kind": "empirical_quant", "evidence": eid}
            if cited or whole:
                support["results"] = cited or whole
            claim["support"].append(support)
            claim["_targets"] = set(self.versions(pv["id"])) | set(run_ids) | {
                x["id"] for r in run_ids for x in self.results_of.get(r, [])}
            for r in runs:
                dv = deviations.get((root, r["id"]))
                if dv is not None:
                    self.add_deviation_limitation(claim, r, pv, dv)
            self.add_void_limitations(claim, root)
            self.todo(f"claims.{cid}.statement",
                      f"{cid} reports the planned estimate of {pv['id']}: rewrite its statement as a sentence a "
                      f"reader understands alone, with each value, its uncertainty and the scope the plan fixed; it "
                      f"reports values, so it calls them large or small only by a standard the claimset states and "
                      f"cites" + (f"; say that {', '.join(missing)} was not obtained, and why" if missing else "")
                      + (f"; {', '.join(n for n in tables if tables[n])} "
                         f"{'is a table estimand' if len([n for n in tables if tables[n]]) == 1 else 'are table estimands'}"
                         f" (every result of the variable under the plan's conditions): say what its values show, at "
                         f"the level of a conclusion (which arm, method or setting is higher or lower, how the values "
                         f"change across the grid, where a pattern holds and where it does not), not the values "
                         f"themselves or their range, and name the tables of the evidence that hold them; write each "
                         f"further pattern a reader needs as an exploratory claim of its own, citing the rows that "
                         f"show it (claimset spec §3.3.3, §3.4 Tables and claims); if the plan meant one value, its "
                         f"estimand was ambiguous: say so"
                         if any(tables.values()) else ""))
            self.todo(f"claims.{cid}", f"confirm the type (exported as descriptive) of {cid}, list it in "
                                       f"study.contributions if it is a principal claim, and give its scope; its novelty is exported as no_prior_found: look for the closest "
                                       f"earlier estimate and cite it")
            if st.v025:                 # an estimate has no hypothesis, and so no search of its own (L43)
                self.unsearched(claim)
            self.claims.append(claim)

    def legacy_planning(self, claim, h, cited_runs, deviations):
        """The planned test of a claim of a record begun under v0.4: a confirmatory run in the status's evidence under a
        plan naming the hypothesis gives `planned_at`, its anchor and a deviation's limitation; the claim's planning
        follows from the `test` the authors state (claimset v0.48 §3.3.3)."""
        st = self.st
        hyp_ids = set(self.versions(h["id"]))
        tests = []
        for r in sorted((st.get(x) for x in cited_runs), key=lambda e: e["seq"]):
            if is_withheld(r) or r["body"].get("label") != "confirmatory" or not r["body"].get("plan"):
                continue
            pv = self.version_before(r["body"]["plan"], r)
            if pv and hyp_ids & set(pv["body"].get("hypotheses") or []):
                tests.append((r, pv, deviations.get((st.root(pv["id"]), r["id"]))))
        clean = [t for t in tests if t[2] is None]
        chosen = clean[0] if clean else (tests[0] if tests else None)
        if not chosen:
            return
        r, pv, _ = chosen
        claim["planned_at"] = pv["at"]
        self.todo(f"claims.{claim['id']}.test", f"plan {pv['id']} has no decision rule (it was written under lab "
                                                f"record v0.4 with the criterion: {pv['body'].get('criterion')}); "
                                                f"state the rule in {claim['id']}.test as it was fixed before the run")
        started = r["body"].get("started_at") or r["at"]
        usable = sorted((a for a in self.anchors if isinstance(a, dict) and covers(a, pv)
                         and isinstance(a.get("at"), str) and a["at"] <= started), key=lambda a: a["at"])
        claim["planned_at_anchor"] = usable[0].get("service", "none") if usable else "none"
        for r, pv, dv in tests:
            if dv is not None:
                self.add_deviation_limitation(claim, r, pv, dv)

    def pinned_lab_uri(self, repo, rel):
        """A URI of exactly this version of the log: the git anchor commit of its last event, on the repository's
        host (GitHub, GitLab, Codeberg and other Gitea or Forgejo hosts, Bitbucket). None if the last event is not
        anchored by a git commit, or the host is not known."""
        pattern = _blob_pattern(repo)
        if pattern is None:
            return None
        lines = [l for l in self.lab.log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        if not lines:
            return None
        head = json.loads(lines[-1]).get("seq")
        for a in reversed(read_anchors(self.lab)):
            commit = (a.get("receipt") or {}).get("commit") if isinstance(a, dict) else None
            if a.get("service") == "git_remote" and a.get("seq") == head and isinstance(commit, str) and commit:
                return pattern.format(repo=repo.rstrip("/").removesuffix(".git"), commit=commit, path=rel)
        return None

    def export_checks(self):
        st = self.st
        for e in self.roots:
            if e["type"] != "check":
                continue
            cur = st.latest(e["id"])
            if is_withheld(cur):
                self.todo("claims[].checks", f"check {cur['id']} is withheld and is not exported")
                continue
            b = cur["body"]
            target = b.get("target")
            matched = [c for c in self.claims if target in c.get("_targets", set())]
            if not matched:
                self.todo("claims[].checks", f"check {cur['id']} targets {target}, which no exported claim rests on; "
                                             f"it is not exported")
                continue
            made_by = b.get("on_behalf_of") or cur["by"]          # a person's check recorded by an agent is theirs
            by = self.person.get(self.actor_of(made_by))
            checker = next((x for x in self.contributors if x["id"] == by), None)
            if checker is None or "author" in checker["positions"]:
                self.todo("claims[].checks", f"check {cur['id']} was made by {made_by}, who is an author or not "
                                             f"exported; a claimset check comes from a non-author, so it is not "
                                             f"exported")
                continue
            for c in matched:
                entry = {"by": by, "outcome": b.get("outcome"), "extent": b.get("extent")}
                entry.update({k: b[k] for k in ("notes", "resolution") if b.get(k)})
                c.setdefault("checks", []).append(entry)

    def export_assumptions(self):
        st = self.st
        if self.chosen and any(a["type"] == "assumption" for a in self.roots):
            self.todo("claims[] (assumptions)", "assumptions are exported from the whole record; remove those that "
                                                "no claim of this claimset rests on")
        for a in self.roots:
            if a["type"] != "assumption":
                continue
            cid = f"C{len(self.claims) + 1}"
            cur = st.latest(a["id"])
            self.mapping[cid] = cur["id"]
            if is_withheld(cur):
                self.claims.append({"id": cid, "type": "descriptive",
                                    "support": [{"kind": "assumption"}]})
                self.todo(f"claims.{cid}", f"assumption {cur['id']} is withheld; write the statement, category and "
                                           f"check of {cid}")
                continue
            b = cur["body"]
            claim = {"id": cid, "statement": b.get("statement"), "type": "descriptive",
                     "support": [{"kind": "assumption"}], "assumption_category": b.get("category"),
                     }
            if b.get("category") != "axiom":            # an axiom is untestable (claimset v0.48 §3.8)
                claim["check"] = b.get("check")
            ce = b.get("check_evidence")
            if ce:
                ce_event = st.get(ce)
                run_id = None
                if ce_event is not None and ce_event["type"] == "run":
                    run_id = ce
                elif ce_event is not None and ce_event["type"] == "result" and not is_withheld(ce_event):
                    run_id = ce_event["body"].get("run")
                if run_id is None:
                    self.todo(f"claims.{cid}.check_evidence", f"assumption {cur['id']} was checked by {ce}, which is "
                                                              f"not a run or result; give {cid} its check_evidence")
                else:
                    if run_id not in self.evidence_of_run:
                        self.make_evidence([run_id])
                    claim["check_evidence"] = self.evidence_of_run[run_id]
            self.claims.append(claim)
        if any("assumption_category" in c for c in self.claims) or any(
                self.mapping.get(c["id"], "").startswith("AS") for c in self.claims):
            self.todo("claims[].assumptions", "link each claim to the assumption claims it relies on")

    def export_choices(self):
        """Design choices (§5.11 as amended on 2026-12-19, rule L47; claimset v0.51 §3.3.1): each decision that states
        a choice is a `prescriptive` claim, with the options not chosen; what it rests on is linked once the
        artefacts and the extensions' references are drafted (`link_choices`)."""
        st = self.st
        self.choices = {}                   # claim ID -> the decision it reports
        for d in self.roots:
            if d["type"] != "decision":
                continue
            cur = st.latest(d["id"])
            if is_withheld(cur) or not isinstance(cur["body"].get("statement"), str):
                continue
            b = cur["body"]
            cid = f"C{len(self.claims) + 1}"
            self.mapping[cid] = cur["id"]
            self.choices[cid] = cur["id"]
            claim = {"id": cid, "statement": b["statement"], "type": "prescriptive", "support": [],
                     }
            if b.get("alternatives"):
                claim["alternatives"] = [{"option": a["option"], "reason": a["reason"]} for a in b["alternatives"]]
            self.claims.append(claim)
            self.todo(f"claims.{cid}", f"{cid} reports the design choice of {cur['id']}: confirm its type "
                                       f"(prescriptive), list it in study.contributions if it is a principal claim, "
                                       f"give its scope, and its novelty: synthesis when the works it cites make the "
                                       f"same choice, otherwise search EntryLib for a claim stating it (claimset "
                                       f"search \"<the claim's words>\") and label it")
        if self.chosen and self.choices:
            self.todo("claims[] (design choices)", "design choices are exported from the whole record; remove those "
                                                   "this claimset does not report")

    def link_choices(self):
        """What each design choice rests on (§9): its basis's `ref` and its premises. A claim of an entry is cited
        (cited_claims) and depended on; a hypothesis's claim is depended on; a captured work or a DOI is a `cited`
        support entry. With claims to depend on, the support is also an argument from them, the decision's reason
        its warrant."""
        st = self.st
        by_root = {st.root(c["hypothesis"]["lab_event"]): c["id"] for c in self.claims if c.get("hypothesis")}
        for c in self.claims:
            ev = self.choices.get(c["id"])
            if ev is None:
                continue
            b = st.latest(ev)["body"]
            refs = [b["basis"].get("ref")] if isinstance(b.get("basis"), dict) else []
            refs = [r.strip() for r in refs + list(b.get("premises") or []) if isinstance(r, str) and r.strip()]
            deps, works = [], []
            for ref in dict.fromkeys(refs):
                item = self.cited_of(ref)
                e = st.get(ref)
                if item is not None and "#C" in item["target"]:
                    deps.append(self.cite(item))
                elif _claimset.cited_label(ref) and "#C" in ref:
                    deps.append(self.cite({"target": ref}))
                    self.todo(f"cited_claims.{ref}", f"{ref} is cited by its ID alone: copy its name and statement "
                                                     f"into cited_claims (claimset search --cite {ref})")
                elif e is not None and e["type"] == "hypothesis":
                    root = st.root(ref)
                    if root in by_root:
                        deps.append(by_root[root])
                    elif self.moved_to.get(root):
                        deps.append(self.moved_to[root])
                    else:
                        self.todo(f"claims.{c['id']}.depends_on", f"{ev} rests on {ref}, which has no claim (no final "
                                                                  f"status); give it one or drop it")
                elif e is not None and e["type"] == "source":
                    art = next((a for a in self.artefacts if self.mapping.get(a["id"]) and
                                st.root(self.mapping[a["id"]]) == st.root(ref)), None)
                    rid = art and (art.get("reference") or self.reference_of(art, ref))
                    if rid:
                        works.append(rid)
                elif re.match(r"^(?:doi:|https?://(?:dx\.)?doi\.org/)?10\.\d{4,9}/\S+$", ref, re.I):
                    works.append(self.reference_for({"target": re.sub(r"^(?:doi:|https?://(?:dx\.)?doi\.org/)", "",
                                                                      ref, flags=re.I), "id_type": "doi"}))
                else:
                    self.todo(f"claims.{c['id']}.support", f"{ev} rests on {ref}: cite it (a reference, with a cited "
                                                           f"support entry)")
            for rid in dict.fromkeys(works):
                if not any(s.get("kind") == "cited" and s.get("reference") == rid for s in c["support"]):
                    c["support"].append({"kind": "cited", "reference": rid})
            if deps:
                c["depends_on"] = list(dict.fromkeys(list(c.get("depends_on") or []) + deps))
                wid = f"W{len(self.warrants) + 1}"
                local = [d for d in deps if d not in self.cited_claims]
                warrant = {"id": wid, "reasoning": "deductive", "text": b.get("text") or ""}
                if local:
                    warrant["premises"] = local
                self.warrants.append(warrant)
                c["support"].append({"kind": "argument", "warrant": wid})
                self.todo(f"warrants.{wid}", f"check the reasoning of {wid} ({c['id']} from {', '.join(deps)}): "
                                             f"exported as deductive, with the reason of {ev} as its text")
            if c["support"]:
                self.done_support(c)
            else:
                self.todo(f"claims.{c['id']}.support", f"{ev} names no work, claim or proof it rests on (basis "
                                                       f"{(b.get('basis') or {}).get('kind')}): give {c['id']} its "
                                                       f"support (cited, expert_judgement, argument)")

    def export_artefacts(self):
        st = self.st
        for a in self.roots:
            if a["type"] != "artefact":
                continue
            cur = st.latest(a["id"])
            if is_withheld(cur):
                self.todo("artefacts", f"artefact {cur['id']} is withheld and is not exported; add it if it should be "
                                       f"listed")
                continue
            b = cur["body"]
            aid = f"A{len(self.artefacts) + 1}"
            self.mapping[aid] = cur["id"]
            art = {"id": aid, "kind": b.get("kind") if b.get("kind") in ARTEFACT_KINDS else "other",
                   "uri": b.get("path_or_uri"), "availability": {"level": "public"}}
            art.update({k: v for k, v in (("version", b.get("hash")), ("licence", b.get("licence")),
                                          ("description", b.get("description"))) if v})
            if art["kind"] in ("figure", "table") and "description" not in art:
                self.todo(f"artefacts.{aid}.description", f"describe what {aid} shows, self-contained")
            if isinstance(cur["body"].get("ext"), dict):
                art["ext"] = json.loads(json.dumps(cur["body"]["ext"]))   # an event's blocks are its artefact's (§9)
            self.artefacts.append(art)
        self.export_sources()
        self.export_results_csv()
        lab_aid = f"A{len(self.artefacts) + 1}"
        init = self.body("INIT")
        rel = _repo_path(self.lab.log_path) or f"{self.lab.root.name}/{self.lab.log_path.name}"
        repo = init.get("repository")
        pinned = self.pinned_lab_uri(repo, rel)
        art = {"id": lab_aid, "kind": "lab_record",
               "uri": pinned or (f"{repo.rstrip('/')}/{rel}" if repo else rel),
               "version": file_hash(self.lab.log_path), "availability": {"level": "public"},
               "description": "Lab record of the study: questions, hypotheses, plans, runs, results and decisions, "
                              "as an append-only, hash-chained event log (Claimset lab record specification "
                              f"v{init.get('lab_spec_version') or LAB_SPEC_VERSION}, begun "
                              f"{str(init.get('started_at') or '')[:10]}; exported with claimset {__version__})."
                              + (" Kept in desk mode, without a remote: the hash chain fixes the order of events, "
                                 "their times are the recording tool's clock, and nothing is anchored."
                                 if _record.desk(self.lab) else "")}
        withheld = [{"event": e["id"], "reason": e["body"].get("reason"), "comment": e["body"].get("comment")}
                    for e in self.st.events if is_withheld(e)]
        if withheld:
            art["withheld_events"] = [{k: v for k, v in w.items() if v is not None} for w in withheld]
        self.artefacts.append(art)
        self.mapping[lab_aid] = "lab.jsonl"
        if not repo:
            self.todo(f"artefacts.{lab_aid}.uri", "give the public URI of the lab record (the record names no "
                                                  "repository)")
        elif not pinned:
            self.todo(f"artefacts.{lab_aid}.uri",
                      f"the URI names no fixed version of the lab record, and the file there changes as the record "
                      f"grows, so it will not match the version hash: anchor the record (`claimset lab anchor`) "
                      f"and export again, or give a URI of this version ({art['version']})")
        for x in self.artefacts:
            if "licence" not in x and not (x.get("reference") and x["availability"]["level"] != "public"):
                self.todo(f"artefacts.{x['id']}.licence",
                          f"give the licence of {x['id']} itself, which is not necessarily the claimset's: the study's "
                          f"own code and data take the licence their owners choose; content written by others "
                          f"(downloaded issues, posts, pages) keeps its authors' terms and cannot take the claimset's "
                          f"licence; say whose it is and under what terms it is shared, or leave it out of the "
                          f"package")
        return lab_aid

    def export_sources(self):
        """Captured sources (§5.20) as artefacts: content written by others is a cited work (`reference`), never
        under the claimset's licence; a private source is listed with its hash and left out of the package."""
        st = self.st
        for e in self.roots:
            if e["type"] != "source":
                continue
            cur = st.latest(e["id"])
            if is_withheld(cur):
                self.todo("artefacts", f"source {cur['id']} is withheld and is not exported")
                continue
            if self.cited_of(cur["id"]) is not None:     # an entry's claim or definition: cited, not data (§3.15)
                continue
            b = cur["body"]
            files = {f.get("role"): f for f in b.get("files") or [] if isinstance(f, dict)}
            original = files.get("original") or {}
            rights = b.get("rights") if isinstance(b.get("rights"), dict) else {}
            third = rights.get("holder") == "third_party"
            aid = f"A{len(self.artefacts) + 1}"
            self.mapping[aid] = cur["id"]
            how = {"saved": "saved by hand", "browser": "captured from a browser",
                   "fetched": "fetched by the lab tool"}.get(b.get("method"), b.get("method"))
            when = f" on {str(b['retrieved_at'])[:10]}" if b.get("retrieved_at") else ""
            text = (f"{b.get('title') or 'Captured source'} ({b.get('format')}), {how}{when}; recorded in the lab "
                    f"record as {cur['id']} on {str(cur.get('at', ''))[:10]}.")
            facts = [f"{k}: {b[k]}" for k, label in (("venue", "venue"), ("published_at", "published"),
                                                    ("author", "author")) if b.get(k)]
            if facts:                           # what counts distinct by venue, year or author read
                text += " " + "; ".join(f.replace("published_at:", "published:") for f in facts) + "."
            if third:
                text += " Written by others" + (f"; shared under: {rights['terms']}." if rights.get("terms") else ".")
            if b.get("description"):
                text += " " + b["description"]
            art = {"id": aid, "kind": "data", "version": original.get("hash"), "description": text}
            if b.get("visibility") == "public":
                from .sources import source_dir
                path = source_dir(self.lab, cur) / str(original.get("path"))
                art["uri"] = _repo_path(path) or f"{self.lab.root.name}/sources/{cur['id']}/{original.get('path')}"
                art["availability"] = {"level": "public"}
            else:
                if b.get("uri"):
                    art["uri"] = b["uri"]
                art["availability"] = {"level": "author_only", "reason": "legal", "content_hash": original.get("hash")}
                self.todo(f"artefacts.{aid}.availability",
                          f"{cur['id']} is private: it is listed with its hash and not packaged; check the level "
                          f"(author_only, audit, platform) and the reason (legal for others' copyright, personal_data)")
            if rights.get("licence"):
                art["licence"] = rights["licence"]
            if third and b.get("uri"):
                bid = f"B{len(self.references) + 1}"
                ref = {"id": bid, "target": b["uri"], "id_type": "url"}
                if b.get("archive_uri"):
                    ref["archive_uri"] = b["archive_uri"]
                else:
                    self.todo(f"references.{bid}.archive_uri",
                              f"{cur['id']} ({b['uri']}) has no archived copy; give one (a web archive snapshot), "
                              f"since a page at a URL can change or disappear")
                self.references.append(ref)
                art["reference"] = bid
            if isinstance(cur["body"].get("ext"), dict):
                art["ext"] = json.loads(json.dumps(cur["body"]["ext"]))   # an event's blocks are its artefact's (§9)
            self.artefacts.append(art)
        art_of = {sr: aid for aid, sr in self.mapping.items() if isinstance(sr, str) and sr.startswith("SR")}
        self.exported_quotes = set()
        for ev in self.evidence:
            srcs = ev.pop("_sources", None)
            if srcs is None:
                continue
            arts = [art_of[s] for s in srcs if s in art_of]
            if arts:
                ev["artefacts"] = list(dict.fromkeys(list(ev.get("artefacts") or []) + arts))
            self.coded_evidence(ev, srcs, art_of)
        self.excerpt_todo()

    def coded_evidence(self, ev, srcs, art_of):
        """Evidence from runs that read codings: the quoted passages of its sources as excerpts, how the coding
        was done as a limitation, and what did the counting (§9)."""
        from .qualitative import current_codings
        dmap = getattr(self, "dmap", {})
        codings = [c for c in current_codings(self.st) if c["body"].get("source") in srcs]
        results = ev.setdefault("results", [])
        for c in codings:
            q = c["body"].get("quote")
            if not isinstance(q, dict) or c["body"]["source"] not in art_of:
                continue
            code = self.st.root(c["body"]["codes"][0])
            results.append({"id": f"R{len(results) + 1}", "variable": dmap.get(code, code),
                            "value": {"text": q.get("exact"),
                                      "locator": {"artefact": art_of[c["body"]["source"]], "start": q.get("start"),
                                                  "end": q.get("end"), "lab_event": c["id"]}}})
            self.exported_quotes.add(c["id"])
        if not results:
            ev.pop("results", None)
        coders = {c.get("by") for c in codings}
        passes = {str(c["body"].get("pass")) for c in codings if c["body"].get("pass") is not None}
        if codings and len(coders) == 1 and len(passes) <= 1:
            lid = f"L{len(self.limitations) + 1}"
            affects = [cl["id"] for cl in self.claims
                       if any(s.get("evidence") == ev["id"] for s in cl.get("support") or [])]
            self.limitations.append({
                "id": lid, "category": "measurement", "affects": affects, "impact": "could_bias_magnitude",
                "mitigation": "none",
                "statement": f"The {len(srcs)} sources of {ev['id']} were coded by one coder in one pass; agreement "
                             f"between coders was not assessed."})
            self.todo(f"limitations.{lid}", f"review {lid}: exported because one coder coded the sources in one pass")
        counters = [self.st.get(r) for r in ev.get("lab_runs") or []]
        versions = sorted({(r["body"].get("parameters") or {}).get("counter") for r in counters
                           if r and (r["body"].get("parameters") or {}).get("counter")})
        if versions:
            ex = ev.setdefault("execution", {})
            note = (f"Counted by the counter of the lab record tool ({', '.join(versions)}, claimset/lab/count.py) "
                    f"from the codings in force, recorded with the run (codings.json); the code version is the "
                    f"study's code checkout, not the counter's.")
            ex["notes"] = f"{ex['notes']} {note}" if ex.get("notes") else note

    def excerpt_todo(self):
        """Codings with a quote, as the excerpts a claim can give (claimset §3.4, rule 78)."""
        from .qualitative import current_codings
        art_of = {sr: aid for aid, sr in self.mapping.items() if isinstance(sr, str) and sr.startswith("SR")}
        quoted = [c for c in current_codings(self.st) if isinstance(c["body"].get("quote"), dict)
                  and c["id"] not in getattr(self, "exported_quotes", set())]
        if getattr(self, "exported_quotes", None):
            self.todo("evidence", f"{len(self.exported_quotes)} quoted codings are exported as excerpts of the evidence "
                                  f"whose runs read them; keep those the claims rely on and remove the rest")
        if not quoted:
            return
        lines = []
        for c in quoted[:10]:
            q = c["body"]["quote"]
            loc = {"artefact": art_of.get(c["body"]["source"]), "start": q.get("start"), "end": q.get("end"),
                   "lab_event": c["id"]}
            lines.append(json.dumps({"text": q.get("exact"), "locator": loc}, ensure_ascii=False))
        more = f" (and {len(quoted) - 10} more)" if len(quoted) > 10 else ""
        self.todo("evidence", f"the record has {len(quoted)} quoted codings{more}: counts from codings come from the "
                              f"runs that read them; an excerpt a claim gives is a result of a qual evidence object "
                              f"whose value is the coding's quote with a structured locator, e.g. "
                              + "; ".join(lines))

    def hypothesis_counts(self, hyps):
        counts = {k: 0 for k in ("supported", "not_supported", "inconclusive", "revised", "abandoned", "open")}
        for h in hyps:
            final = self.statuses.get(h["id"])
            to = final["body"].get("to") if final else None
            counts[to if to in FINAL else "open"] += 1
        out = dict(counts)
        latest = [self.st.latest(h["id"]) or h for h in hyps]
        out["from_exploration"] = sum(1 for h in latest if not is_withheld(h) and suggested_by_exploration(h.get("body")))
        return out

    def test_counts_of(self, hyps):
        st, counts = self.st, {o: 0 for o in OUTCOMES}
        for h in hyps:
            for root in (st.decided_plans_for(h["id"]) if st.strict else {}):
                v = self.verdicts.get((h["id"], root))
                if v is not None and v["body"].get("to") in counts:
                    counts[v["body"]["to"]] += 1
        return counts

    def export_study(self, lab_aid):
        runs = [e for e in self.st.events if e["type"] == "run"]
        visible = [r for r in runs if not is_withheld(r)]
        confirmatory = sum(r["body"].get("label") == "confirmatory" for r in visible)
        if len(visible) < len(runs):
            self.todo("study.exploration.runs", f"{len(runs) - len(visible)} runs are withheld; they are counted as "
                                                f"exploratory and not failed; correct the counts if needed")
        all_questions = sum(1 for e in self.roots if e["type"] == "question")
        # claimset v0.48 §3.1.1: the questions are those of `stages` (export_stages), the tests are counted from the
        # claims and `not_claimed`, and no total is written
        exploration = {
            "lab_record": lab_aid,
            "hypotheses": self.hypothesis_counts(self.hyps),
            "runs": {"confirmatory": confirmatory, "exploratory": len(runs) - confirmatory,
                     "failed": sum(r["body"].get("exit_status") != "success" for r in visible)},
        }
        if self.chosen:
            others = [{"name": (e.get("body") or {}).get("name"),
                       "questions": [self.st.root(q) for q in (e.get("body") or {}).get("questions") or []]}
                      for root, e in self.st.claimsets.items() if root != self.chosen.get("_id")]
            exploration["covers"] = {
                "lab": {"questions": all_questions, "hypotheses": self.hypothesis_counts(self.all_hyps),
                        "tests": self.test_counts_of(self.all_hyps)},
            }
            if others:
                exploration["covers"]["other_claimsets"] = sorted(others, key=lambda x: x["name"] or "")
        study = {"contributions": [], "autonomy": "unknown",
                 "contribution_record": "partial" if self.withheld_actors else "complete",
                 "exploration": exploration}
        if self.st.study:
            study["lab_study"] = self.st.study
        title = (self.chosen or {}).get("title") or self.body("INIT").get("working_title")
        if title:
            study = dict({"title": title}, **study)
        else:
            self.todo("study.title", "give the title (the record's working title is withheld)")
        self.completion[:0] = [
            {"where": "study.title", "what": "propose three titles that say what the study found or asked, each "
                                             "putting a different thing first, and ask the guarantor to choose (spec §3.1): the title written here is "
                                             "the record's working title, a placeholder set before the results"},
            {"where": "study.licence", "what": "ask the supervisor or guarantor which licence applies "
                                               "(SPDX identifier)"},
            {"where": "contributors", "what": "ask who the guarantor is: one person, with an ORCID iD, who submits "
                                              "the claimset; give them the guarantor position"},
            {"where": "study.contributions", "what": "choose the principal claims and list them in priority order "
                                                     "(a claim listed here is principal; claimset §3.1)"},
            {"where": "study.highlights", "what": "propose up to five principal claims and terms the claimset "
                                                 "introduces, in priority order, with a line on why each; ask the "
                                                 "guarantor to choose and record what they decide, or leave the "
                                                 "field out if they prefer none (claimset §3.1, W39)"},
            {"where": "claims[].name, claims[].summary",
             "what": "give each claim a name, what it is called in a few words, and a summary, the claim in one or "
                     "two plain sentences, both written from its statement; give each definition the symbol the "
                     "claimset writes for its term; ask the guarantor to approve them with the claimset (claimset §3.2, "
                     "§3.3; optional)"},
            {"where": "study.autonomy", "what": "set autonomy (exported as unknown): autonomous, human_supervised or "
                                                "human_assisted"},
            {"where": "study.classification.keywords", "what": "propose keywords"},
            {"where": "study.classification.subfield",
             "what": "propose the claimset's OpenAlex subfield (`claimset subfields <words>` lists them) and have the "
                     "guarantor agree to it by name before the claimset is submitted (claimset §3.1, W55)"},
            {"where": "definitions", "what": "check the definitions exported from the record's terms, and add any "
                                             "the claims need that the record lacks, each with its kind; each method "
                                             "or model of the study's own that a planned test compares gives every "
                                             "equation that defines it as the code of the runs implements it (a "
                                             "variant with its own equations in full), checked against that code "
                                             "(claimset §3.2, W26); remove definitions this claimset does not use; the "
                                             "supervisor's approval covers the definitions too; list them in "
                                             "the order a reader needs them, what the claimset is about first and in "
                                             "full, a term built on another after it (claimset §3.2, W58)"},
            {"where": "study.sections",
             "what": "for a claimset of more than a handful of claims, propose the sections the claims are read in, "
                     "each a short title and its claims in reading order, and ask the guarantor to approve them "
                     "with the claimset (claimset §3.1; optional)"},
            {"where": "study.contribution_record", "what": "confirm that every contributor is listed (exported from "
                                                           "everyone who wrote to the lab record)"},
        ]
        return study

    def export_terms(self):
        """Definitions from the record's terms (§5.19), in record order, and the term IDs in statements, abouts
        and setups replaced by definition IDs."""
        st = self.st
        dmap, definitions, cited_terms = {}, [], {}
        for e in self.roots:
            if e["type"] != "term":
                continue
            cur = st.latest(e["id"])
            if is_withheld(cur):
                self.todo("definitions", f"term {cur['id']} is withheld; define it if a claim needs it")
                continue
            item = self.cited_of(cur["body"].get("source"))
            if item is not None and "#D" in item["target"]:      # an entry's definition, as published (§3.15)
                target = self.cite(item)
                for v in self.versions(e["id"]):
                    dmap[v] = _claimset.cited_label(target)
                    cited_terms[_claimset.cited_label(target)] = target
                self.mapping[_claimset.cited_label(target)] = cur["id"]
                continue
            did = f"D{len(definitions) + 1}"
            for v in self.versions(e["id"]):
                dmap[v] = did
            kind = cur["body"].get("kind")
            d = {"id": did, "term": cur["body"].get("term"), "kind": RENAMED_KINDS.get(kind, kind),
                 "definition": cur["body"].get("definition")}
            from .qualitative import code_of
            if isinstance(cur["body"].get("ext"), dict):
                d["ext"] = json.loads(json.dumps(cur["body"]["ext"]))   # a term's blocks are its definition's (§9)
            code = code_of(cur["body"])
            if isinstance(code, dict):          # a code of the codebook (records before v0.20 had it on the term)
                self.ext_block(d, "qualitative")["code"] = code
            if cur["body"].get("broader"):
                d["_broader"] = list(cur["body"]["broader"])
            if cur["body"].get("source"):
                d["source"] = cur["body"]["source"]
                self.todo(f"definitions.{did}.source", f"{did} ({d['term']}) is borrowed: list its source "
                                                        f"({cur['body']['source']}) in references and point source "
                                                        f"at that entry (B1, …)")
            definitions.append(d)
            self.mapping[did] = cur["id"]

        def swap(v):
            """A term ID as its definition's ID; a cited definition's as its target (an `about` slot, §3.15)."""
            if not (isinstance(v, str) and TERM_ID_RE.match(v.strip())):
                return v
            d = dmap.get(v.strip(), v)
            return cited_terms.get(d, d)
        self.dmap = dmap

        for d in definitions:
            if "_broader" in d:
                d["broader"] = [dmap[b] for b in d.pop("_broader") if b in dmap]
                if not d["broader"]:
                    del d["broader"]

        def marks(text):
            return TERM_MARK_RE.sub(lambda m: m.group(0).replace(m.group(1), dmap.get(m.group(1), m.group(1)), 1),
                                    text) if isinstance(text, str) else text

        for c in self.claims:
            c["statement"] = marks(c.get("statement"))
            for spec in (((c.get("ext") or {}).get("qualitative") or {}).get("counts") or {}).values():
                if isinstance(spec, dict):
                    spec["codes"] = [swap(x) for x in spec.get("codes") or []]
            ab = c.get("about")
            if isinstance(ab, dict):
                c["about"] = {"subject": swap(ab.get("subject")), "relation": ab.get("relation"),
                              "object": [swap(x) for x in ab["object"]] if isinstance(ab.get("object"), list)
                              else swap(ab.get("object")),
                              "comparator": swap(ab.get("comparator")),
                              "conditions": [swap(x) for x in ab.get("conditions") or []]}
            elif "assumption" not in {s.get("kind") for s in c.get("support") or []}:
                self.todo(f"claims.{c['id']}.about", f"give the about of {c['id']}: its atom as subject, relation, "
                                                     f"object, comparator and conditions (required if it is "
                                                     f"principal; record it on the hypothesis next time)")
        by_name = {d["term"].strip().lower(): d["id"] for d in definitions
                   if isinstance(d.get("term"), str) and d.get("kind") == "variable"}

        def named(var):
            """A variable by its term's definition ID, when a term of kind variable has its name."""
            return by_name.get(var.strip().lower(), var) if isinstance(var, str) else var
        for c in self.claims:          # a test's quantities and an estimate's estimands bind by the same names
            for q in list(((c.get("test") or {}).get("quantities") or {}).values()) + list(
                    ((c.get("estimate") or {}).get("estimands") or {}).values()):
                if isinstance(q, dict) and isinstance(q.get("variable"), str) and not q["variable"].startswith("count:"):
                    q["variable"] = named(q["variable"])
                    if isinstance(q.get("conditions"), dict):
                        q["conditions"] = {swap(k): swap(v) for k, v in q["conditions"].items()}
        for ev in self.evidence:
            if isinstance(ev.get("description"), str):     # term IDs written in a plan's design or analysis
                ev["description"] = re.sub(r"\b(?:AC\d+\.)?TM\d+\b", lambda m: dmap.get(m.group(0), m.group(0)),
                                           TERM_MARK_RE.sub(lambda m: m.group(0).replace(
                                               m.group(1), dmap.get(m.group(1), m.group(1)), 1), ev["description"]))
            for res in ev.get("results") or []:
                res["variable"] = named(res.get("variable"))
                if isinstance(res.get("conditions"), dict):
                    res["conditions"] = {swap(k): swap(v) for k, v in res["conditions"].items()}
            for tb in ev.get("tables") or []:
                if isinstance(tb.get("conditions"), dict):
                    tb["conditions"] = {swap(k): swap(v) for k, v in tb["conditions"].items()}
                tb["row_labels"] = [swap(k) for k in tb.get("row_labels") or []]
                tb["columns"] = [named(c) if isinstance(c, str) else dict(
                    c, variable=named(c.get("variable")),
                    **({"conditions": {swap(k): swap(v) for k, v in c["conditions"].items()}}
                       if isinstance(c.get("conditions"), dict) else {})) for c in tb.get("columns") or []]
                for row in tb.get("rows") or []:
                    row["label"] = [swap(x) for x in row.get("label") or []]
            if isinstance(ev.get("setup"), dict):
                ev["setup"] = {role: [swap(i) for i in ids] for role, ids in ev["setup"].items()}
            elif ev.get("profile") != "formal":
                self.todo(f"evidence.{ev['id']}.setup", f"give the setup of {ev['id']}: the definitions of what it "
                                                        f"studied, on what cases, by what procedure, through what "
                                                        f"lens (record it on the plan next time)")
        return definitions

    def run(self):
        self.export_contributors()
        self.export_hypotheses()
        self.export_estimates()
        self.export_checks()
        self.export_assumptions()
        self.export_choices()
        self.link_premises()
        self.ask_background()
        definitions = self.export_terms()
        self.link_proofs(definitions)
        for c in self.claims:
            c.pop("_targets", None)
            c.pop("_premises", None)
            c.pop("_linked", None)
        lab_aid = self.export_artefacts()
        artefact_of = {self.st.root(lab): aid for aid, lab in self.mapping.items()
                       if aid.startswith("A") and isinstance(lab, str)}
        for ev in self.evidence:                        # a machine-checkable proof, by its artefact (§5.5, *Proofs*)
            named = ev.pop("_proof_artefact", None)
            if named is not None and self.st.root(named) in artefact_of:
                ev["proof_artefact"] = artefact_of[self.st.root(named)]
            elif named is not None:
                self.todo(f"evidence.{ev['id']}.proof_artefact", f"the proof file {named} is not exported; name the "
                                                                 f"artefact that holds it")
        self.round_values()
        self.tables_to_files()
        study = self.export_study(lab_aid)
        self.export_stages(study)
        not_claimed = self.resolve_not_claimed()
        if not_claimed:
            study["exploration"]["not_claimed"] = not_claimed
        self._study = study
        for _name, impl, _mod in self.st.declared():       # the lab parts of extensions (§2.1)
            if impl is not None and hasattr(impl, "export"):
                impl.export(self)
        self.link_choices()
        self.synthesis_from_premises()
        draft = {"schema_version": SPEC_VERSION, "study": study, "contributors": self.contributors,
                 "models": self.models, "definitions": definitions, "claims": self.claims, "evidence": self.evidence,
                 "warrants": self.warrants, "limitations": self.limitations, "artefacts": self.artefacts}
        if self.references:
            draft["references"] = self.references
        for key, items in (("cited_definitions", self.cited_definitions), ("cited_claims", self.cited_claims)):
            if items:                           # claimset §3.15: what the study uses of entries, as published
                draft[key] = list(items.values())
        # claimset v0.48 §3.3.3: each plan written once, in plans, and named by the claims it decided
        moved, conflicts = [], []
        _migrate.plans_once(draft, moved, conflicts)
        for what in conflicts:
            self.todo("plans", what)
        # claimset v0.49: the blocks are written in the extensions' current versions, each fact once (review 0.2 §2.7,
        # qualitative 0.2 §2.7): extracts in the support entries they quote, counts on the plans of their tests
        moved, left = [], []
        _migrate.review_blocks(draft, moved, left)
        _migrate.counts_to_plans(draft, moved, left)
        for what in left:
            self.todo("ext", what)
        # claimset v0.60: a claim's conditions are its scope's (§3.3.2), and nothing a reader can derive is written
        # (a support entry's kind, §4)
        _migrate.v060(draft, [], [])
        used = self.extensions_used(draft)
        if used:
            draft["extensions"] = used
        return {"draft": draft, "completion": self.completion, "mapping": self.mapping, "files": self.files,
                "unsearched": self.unsearched_ids}

    def replication(self, c, hyp, obtained):
        """A claim whose hypothesis restates a result obtained before the record (lab record v0.26 §5.4,
        `basis.obtained`): a relation to that result, `replicates`, or `fails_to_replicate` when the test refuted it
        (claimset §3.7), which gives the claim's novelty. A hypothesis that contains the earlier result as a special
        case (`obtained: "special_case"`, as amended on 2026-12-10) `extends` it when supported; refuted or
        inconclusive, it says nothing of the earlier result, and the author relates the claim. The basis's `ref` names
        it: a captured claim of an entry, a claim of an entry by its versioned ID, a captured work (its reference; an
        unpublished one gets a reference as printed, `reference_of`), or a DOI."""
        ref = hyp["basis"].get("ref")
        ref = ref.strip() if isinstance(ref, str) else ref
        outcome = hyp.get("outcome")
        # re-derived: decided by a proof (the plan's rule for it is formal), not tested on new data
        formal = c.get("type") == "formal" or (c.get("test") or {}).get("framework") == "formal"
        if obtained == "special_case":
            if outcome != "supported":
                self.todo(f"claims.{c['id']}.relations", f"its hypothesis states a result obtained before ({ref}) "
                                                         f"under wider conditions, and was not supported: relate the "
                                                         f"claim to that result if it bears on it (qualifies, when it "
                                                         f"shows where the result stops holding; claimset §3.7)")
                return
            rel = {"type": "extends"}
        else:
            rel = {"type": "fails_to_replicate" if outcome == "not_supported" else "replicates"}
        item = self.cited_of(ref)
        art = next((a for a in self.artefacts if self.mapping.get(a["id"]) == ref), None)
        if item is not None and "#C" in item["target"]:
            rel.update(target=self.cite(item), id_type="claimset")
        elif isinstance(ref, str) and _claimset.cited_label(ref) and "#C" in ref:
            rel.update(target=ref, id_type="claimset")
        elif isinstance(ref, str) and re.match(r"^(?:doi:|https?://(?:dx\.)?doi\.org/)?10\.\d{4,9}/\S+$", ref, re.I):
            rel.update(target=re.sub(r"^(?:doi:|https?://(?:dx\.)?doi\.org/)", "", ref, flags=re.I), id_type="doi")
        elif art is not None and (art.get("reference") or self.reference_of(art, ref)):
            rel["reference"] = art["reference"]
            if self.own_source(ref):
                rel["self"] = True
        else:
            self.todo(f"claims.{c['id']}.relations", f"its hypothesis restates a result obtained before ({ref}): "
                                                     f"relate the claim to the work that obtained it ({rel['type']}, "
                                                     f"claimset §3.7)")
            return
        rel["note"] = NOTES[rel["type"], formal]
        if c.get("novelty") == "no_prior_found":        # the relation gives its novelty (claimset §3.7)
            del c["novelty"]
        if c["id"] in self.unsearched_ids:             # nor need it wait for a search (L43)
            self.unsearched_ids.remove(c["id"])
            self.completion[:] = [t for t in self.completion if t["where"] != f"claims.{c['id']}.novelty"]
        rels = c.setdefault("relations", [])
        if not any(r.get("type") == rel["type"] and r.get("target", r.get("reference")) ==
                   rel.get("target", rel.get("reference")) for r in rels if isinstance(r, dict)):
            rels.append(rel)

    def own_source(self, ref):
        """Whether `ref` names a captured source the study holds the rights to (`capture --own`): the authors' own
        work, so that a relation to it is `self` (claimset §3.7)."""
        e = self.st.latest(ref) if isinstance(ref, str) else None
        rights = ((e or {}).get("body") or {}).get("rights")
        return isinstance(rights, dict) and rights.get("holder") == "study"

    def reference_of(self, art, ref):
        """A captured work that has no reference (the authors' own unpublished work, captured with --own): a
        reference as printed, `id_type: reference` (claimset §3.13: an unpublished work), written from the capture's
        author (when given as written, not a pseudonym), year and title and marked unpublished; its artefact keeps
        the copy's hash. Returns its ID."""
        e = self.st.latest(ref)
        b = (e or {}).get("body") or {}
        if not b:
            return None
        year = str(b.get("published_at") or "")[:4]
        title = str(b.get("title") or "").strip().rstrip(".")
        from .sources import PSEUDONYM_RE
        author = str(b.get("author") or "").strip()
        author = "" if PSEUDONYM_RE.match(author) else author             # a pseudonym is not a name (§5.20)
        parts = [" ".join(x for x in (author, f"({year})" if year else "") if x)] if author or year else []
        parts += [title or f"Captured source {e['id']}", "Unpublished"]
        bid = f"B{len(self.references) + 1}"
        self.references.append({"id": bid, "target": ". ".join(x.rstrip(".") for x in parts) + ".",
                                "id_type": "reference"})
        art["reference"] = bid
        self.todo(f"references.{bid}.target",
                  f"{e['id']} is unpublished work: write its reference as the authors would print it (authors, "
                  f"year, title, 'unpublished' or where it is held); its artefact {art['id']} keeps the copy's hash")
        return bid

    def export_stages(self, study):
        """Stages (lab record §9, from v0.25): each claim's hypothesis's `basis`, and the stage of each question the
        claimset covers, since when and under which anchor (`exploration.stages`). The stage is the question's, written
        once; a claim gives none of its own (claimset v0.48 §3.3.3). `stages` lists every question the claimset
        covers, which it counts (claimset v0.48 §3.1.1): a question of a record begun before v0.25, or a withheld one,
        with its ID alone."""
        st = self.st
        for c in self.claims if st.v025 else ():
            hyp = c.get("hypothesis") if isinstance(c.get("hypothesis"), dict) else None
            # the basis as corrected (§4.3: a record already written corrects a hypothesis's basis by a new
            # version), while the statement stays the version the plan tested
            h = st.latest(hyp.get("lab_event")) if hyp and isinstance(hyp.get("lab_event"), str) else None
            if h is not None and not is_withheld(h) and isinstance(h["body"].get("basis"), dict):
                hyp["basis"] = dict(h["body"]["basis"])
                obtained = hyp["basis"].pop("obtained", None)
                if obtained in OBTAINED:                            # lab record v0.26 §5.4: a relation says it
                    self.replication(c, hyp, obtained)
                ref = hyp["basis"].get("ref")
                if hyp["basis"].get("kind") == "review" and "ref" in hyp["basis"]:
                    # The comment a test answers is named once, in its addresses (claimset v0.48 §3.3.3).
                    del hyp["basis"]["ref"]
                    addressed = _claimset.as_list((c.get("test") or {}).get("addresses"))
                    if not any(a == ref or (isinstance(a, str) and isinstance(ref, str) and a.endswith("/" + ref))
                               for a in addressed):
                        self.todo(f"claims.{c['id']}.hypothesis.basis", f"its basis names the review comment "
                                                                        f"{ref}, which the test's plan does not "
                                                                        f"address: name it in the plan's addresses")
                    continue
                item = self.cited_of(ref)
                if item is not None and "#C" in item["target"]:     # a claim of an entry: by its ID (§3.15)
                    hyp["basis"]["ref"] = self.cite(item)
                elif isinstance(ref, str) and _claimset.cited_label(ref.strip()) and "#C" in ref:
                    self.cite({"target": ref.strip()})
                    self.todo(f"claims.{c['id']}.hypothesis.basis", f"{ref.strip()} is cited by its ID alone: copy "
                                                                    f"its name and statement into cited_claims "
                                                                    f"(claimset search --cite {ref.strip()})")
        roots = self.questions if self.questions is not None else \
            [e["id"] for e in self.roots if e["type"] == "question"]
        stages = []
        for q in roots:
            first = st.get(q)
            stage = question_stage(st, q) if st.v025 else None
            if first is None or stage is None or is_withheld(first):
                stages.append({"question": q})
                continue
            moves = stage_moves(st, q)
            entry = {"question": q, "stage": stage, "since": moves[0]["at"] if moves else first["at"]}
            if stage == "confirmation":
                ev = moves[0] if moves else first
                usable = sorted((a for a in self.anchors if isinstance(a, dict) and covers(a, ev)
                                 and isinstance(a.get("at"), str)), key=lambda a: a["at"])
                entry["since_anchor"] = usable[0].get("service", "none") if usable else "none"
            stages.append(entry)
        if stages:
            study["exploration"]["stages"] = stages

    def export_results_csv(self):
        """Every result of the record, at full precision, as a CSV beside the claimset (§9), named by the evidence
        objects and tables that hold results; or nothing, when no evidence holds a result."""
        import hashlib
        events = [e for e in self.st.result_events() if not is_withheld(e)]
        users = [ev for ev in self.evidence if RESULTS_CSV in (ev.get("artefacts") or [])]
        aid = None
        if events and users:
            text = _tables.csv_text(events)
            self.files[self.results_path] = text
            aid = f"A{len(self.artefacts) + 1}"
            runs = {e["body"].get("run") for e in events}
            self.artefacts.append({
                "id": aid, "kind": "data", "uri": self.results_path,
                "version": "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "availability": {"level": "public"},
                "description": f"Every result of the lab record ({len(events)} results of {len(runs)} runs) at full "
                               f"precision: the lab result's ID, its run, the quantity as the run's script named it, "
                               f"its conditions and its value (both as JSON). The evidence's tables give the values "
                               f"to four significant digits.",
                "columns": json.loads(json.dumps(_tables.CSV_COLUMNS))})
            self.mapping[aid] = self.results_path
        for ev in self.evidence:
            if RESULTS_CSV in (ev.get("artefacts") or []):
                ev["artefacts"] = [x for x in (aid if x == RESULTS_CSV else x for x in ev["artefacts"]) if x]
                if not ev["artefacts"]:
                    del ev["artefacts"]
            for tb in ev.get("tables") or []:
                if tb.get("artefact") == RESULTS_CSV:
                    if aid:
                        tb["artefact"] = aid
                    else:
                        del tb["artefact"]

    def tables_to_files(self):
        """A table of more than TABLE_ROWS_INLINE rows is held in a file (claimset §3.4, *Tables held in a file*;
        from v0.51 also one a test's quantity binds): its rows go to files/<name>.<evidence>.<table>.csv, an artefact
        of kind data, and the table gives rows_file and n_rows in place of rows (§9). A table with a cell a CSV field
        cannot hold (an excerpt, a limit, a range) keeps its rows."""
        stem = self.results_path[:-len(".results.csv")] if self.results_path.endswith(".results.csv") \
            else self.results_path.rsplit(".", 1)[0]
        for ev in self.evidence:
            for tb in ev.get("tables") or []:
                if not _tables.to_file(tb, TABLE_ROWS_INLINE):
                    continue
                path = f"{stem}.{ev['id']}.{tb['id']}.csv"
                aid = f"A{len(self.artefacts) + 1}"
                text, artefact = _tables.table_file(tb, ev["id"], path)
                self.files[path] = text
                self.artefacts.append(dict({"id": aid}, **artefact))
                self.mapping[aid] = path
                n = len(tb.pop("rows"))
                tb["rows_file"], tb["n_rows"] = aid, n
                ev["artefacts"] = list(dict.fromkeys((ev.get("artefacts") or []) + [aid]))

    def round_values(self):
        """Table values and results to four significant digits, except those a test's quantity binds, which keep the
        precision the verdict was computed at (claimset §3.4, *Tables are the standard form*)."""
        evidence = {ev["id"]: ev for ev in self.evidence}
        exact = set()
        for c in self.claims:
            quantities = list(((c.get("test") or {}).get("quantities") or {}).values()) + list(
                ((c.get("estimate") or {}).get("estimands") or {}).values())
            for s in c.get("support") or []:
                ev = evidence.get(s.get("evidence"))
                if not ev or not quantities:
                    continue
                for where, var, conds, _value, _unit in _claimset.observations(ev):
                    if any(isinstance(q, dict) and q.get("variable") == var and all(
                            k in conds and conds[k] == v for k, v in (q.get("conditions") or {}).items())
                           for q in quantities):
                        exact.add((ev["id"], where))
        for ev in self.evidence:
            for i, res in enumerate(ev.get("results") or []):
                if (ev["id"], f"results[{i}]") not in exact:
                    res["value"] = _tables.rounded(res.get("value"))
            for i, tb in enumerate(ev.get("tables") or []):
                for j, row in enumerate(tb.get("rows") or []):
                    row["values"] = [v if (ev["id"], f"tables[{i}].rows[{j}].values[{k}]") in exact
                                     else _tables.rounded(v) for k, v in enumerate(row.get("values") or [])]

    def extensions_used(self, draft):
        """{name: version} of the extensions whose blocks the draft has, each at the latest version a claimset of
        this version may declare (claimset rule 129), whatever version the record declared: an extension's lab part
        is the same in its versions (lab record §9, amended 2026-12-08)."""
        names = set()

        def walk(x):
            if isinstance(x, dict):
                if isinstance(x.get("ext"), dict):
                    names.update(x["ext"])
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(draft)
        from .. import extensions as _ext
        return {n: _ext.current(n, SPEC_VERSION) or self.st.extensions.get(n) for n in sorted(names)}


#: Lab record §9, Credit: the CRediT role the events of each type show, in the order roles are listed.
CREDIT_BY_TYPE = {"question": "conceptualization", "hypothesis": "conceptualization", "plan": "methodology",
                  "term": "methodology", "assumption": "methodology", "run": "formal_analysis",
                  "source": "data_curation", "coding": "investigation", "check": "validation",
                  "approval": "supervision"}
CREDIT_ORDER = ("conceptualization", "methodology", "formal_analysis", "data_curation", "investigation",
                "validation", "supervision")


def credit_role(event):
    """The CRediT role an event shows for whoever it is credited to (§9), or None. A withheld event shows none."""
    if not isinstance(event, dict) or is_withheld(event):
        return None
    if event.get("type") == "artefact":
        body = event.get("body") if isinstance(event.get("body"), dict) else {}
        return "data_curation" if body.get("kind") == "data" else None
    return CREDIT_BY_TYPE.get(event.get("type"))


def export(lab, chosen=None, results_path=None):
    """Return {"draft", "completion", "mapping", "files"}. Raises LabError if a precondition of §9 fails.
    `chosen`: the body of a claimset event (see select_claimset): only its questions are exported. `files`: {path
    relative to the claimset: text} of the files to write beside it (the CSV of every result, at `results_path`, by default
    files/results.csv)."""
    return _Exporter(lab, chosen, results_path).run()


#: What a completed claimset keeps exactly as export wrote it from the record (lab record §9): the record decides
#: them, and completing the claimset never changes them.
RECORD_FIELDS = ("hypothesis", "planning", "planned_at", "planned_at_anchor")
TEST_FIELDS = ("framework", "parameters", "supported", "not_supported", "flags", "verdict", "registration")
#: The note of a relation to a result obtained before the record (lab record §9): by its type, and whether the claim
#: re-derives it (a formal claim) or tests it on new data.
NOTES = {("replicates", True): "The result this claim re-derives, obtained before the study.",
         ("replicates", False): "The result this claim tests again on new data, obtained before the study.",
         ("fails_to_replicate", True): "The result this claim fails to re-derive, obtained before the study.",
         ("fails_to_replicate", False): "The result this claim tests again on new data and does not find, obtained "
                                        "before the study.",
         ("extends", True): "An earlier result that this claim contains as a special case and re-derives.",
         ("extends", False): "An earlier result that this claim contains as a special case and states under wider "
                             "conditions."}

ESTIMATE_FIELDS = ("runs", "lab_plan", "flags", "not_obtained")


def _model_keys(doc, kind="agent"):
    """{(provider, name, version)} of the models the claimset's agent contributors name."""
    models = {m.get("id"): m for m in doc.get("models") or [] if isinstance(m, dict)}
    out = set()
    for c in doc.get("contributors") or []:
        if isinstance(c, dict) and c.get("type") == kind:
            for ref in c.get("models") or []:
                m = models.get(ref.get("model") if isinstance(ref, dict) else ref) or {}
                out.add((m.get("provider"), m.get("name"), m.get("version")))
    return out


def _by_event(exploration, doc):
    """The exploration summary with each `not_claimed[].into` named by its claim's lab event, and `lab_record` by the
    kind of the artefact it names, so renumbering claims and artefacts while completing the claimset does not read
    as a change of what the record gives (a new version keeps the IDs its earlier versions published, claimset §9),
    and without each entry's `statement`, which completing it shortens (claimset §3.1.1, as amended on
    2026-11-20), or its `plan`, read as the plan's `lab_plan` (claimset v0.48 §3.3.3)."""
    if not isinstance(exploration, dict):
        return exploration
    kinds = {a.get("id"): a.get("kind") for a in doc.get("artefacts") or [] if isinstance(a, dict)}
    if kinds.get(exploration.get("lab_record")) == "lab_record":
        exploration = dict(exploration, lab_record="the lab record artefact")
    if not isinstance(exploration.get("not_claimed"), list):
        return exploration

    def field(c, block, name):
        return c[block].get(name) if isinstance(c.get(block), dict) else None
    # a claim named by what the record gives it from: its hypothesis and plan, or the plan of its estimate
    events = {c.get("id"): [field(c, "hypothesis", "lab_event"),
                            field(c, "test", "lab_plan") or field(c, "estimate", "lab_plan")]
              for c in doc.get("claims") or [] if isinstance(c, dict)}

    def entry(x):
        if not isinstance(x, dict):
            return x
        x = {k: v for k, v in x.items() if k not in ("statement", "plan")}
        return dict(x, into=events.get(x["into"], x["into"])) if "into" in x else x
    return dict(exploration, not_claimed=[entry(x) for x in exploration["not_claimed"]])


def _at_least(version, least):
    """Whether a schema version ("0.46") is at least `least`."""
    try:
        return tuple(int(x) for x in str(version).split(".")) >= tuple(int(x) for x in least.split("."))
    except ValueError:
        return False


def _without_stages(c):
    """A claim without what v0.48 added to it: its hypothesis's `basis`."""
    c = dict(c)
    if isinstance(c.get("hypothesis"), dict):
        c["hypothesis"] = {k: v for k, v in c["hypothesis"].items() if k != "basis"}
    return c


def check(lab, doc, chosen=None):
    """What a completed claimset changed of what export takes from the record (lab record §9): the claims of the
    record's planned tests, hypotheses and planned estimates, their outcome, planning, test and estimate, the
    exploration counts, and the models of the agents that did the work. [message]; empty when it keeps them all.
    Both are read with the values a file of v0.48 derives (planning, a test's verdict, the exploration's counts)
    filled in, and each claim with its plan's test, estimate or exploration and time (`plans`, from v0.48), so a
    file of any version is compared with what the record gives, whatever its plans' IDs."""
    draft = export(lab, chosen)["draft"]
    fresh = _claimset.with_derived_values(draft)
    doc = _claimset.with_derived_values(doc)
    out = []

    def key(c):
        if isinstance(c.get("hypothesis"), dict):
            return ("hypothesis", c["hypothesis"].get("lab_event"), (c.get("test") or {}).get("lab_plan"))
        if isinstance(c.get("estimate"), dict):
            return ("estimate", c["estimate"].get("lab_plan"), None)
        return None
    mine = {key(c): c for c in doc.get("claims") or [] if isinstance(c, dict) and key(c)}
    # a claim's type is the author's: the planning the record gives is derived with it (a formal claim has none,
    # claimset v0.50 §3.3.3; errata 2026-12-10)
    typed = {c["id"]: mine[key(c)]["type"] for c in fresh["claims"] if key(c) in mine
             and isinstance(mine[key(c)].get("type"), str) and mine[key(c)]["type"] != c.get("type")}
    if typed:
        draft = copy.deepcopy(draft)
        for c in draft["claims"]:
            if c.get("id") in typed:
                c["type"] = typed[c["id"]]
        fresh = _claimset.with_derived_values(draft)
    designed_fields = _at_least(doc.get("schema_version"), "0.46")
    for c in fresh["claims"]:
        k = key(c)
        if not k or not k[1]:
            continue
        got = mine.get(k)
        if got is None:
            what = (f"hypothesis {k[1]}" + (f" under {k[2]}" if k[2] else "") if k[0] == "hypothesis"
                    else f"the planned estimate of {k[1]}")
            out.append(f"the claim of {what} ({c['id']} in the export) is gone: a result of the record stays in the "
                       f"claimset, whatever its outcome")
            continue
        if not designed_fields:                 # a file of an earlier claimset version cannot hold them
            c = {k: v for k, v in c.items() if k not in ("exploration", "planning_changed")
                 and not (k in ("planned_at", "planned_at_anchor") and "exploration" in c)}
        if not _at_least(doc.get("schema_version"), "0.48"):       # nor the stages (v0.48)
            c, got = _without_stages(c), _without_stages(got)
        for f in RECORD_FIELDS + ("exploration",):
            if got.get(f) != c.get(f):
                out.append(f"{got.get('id')}.{f} is {json.dumps(got.get(f))}, but the record gives "
                           f"{json.dumps(c.get(f))}")
        if (got.get("planning_changed") or {}).get("from") != (c.get("planning_changed") or {}).get("from"):
            out.append(f"{got.get('id')}.planning_changed.from is "
                       f"{json.dumps((got.get('planning_changed') or {}).get('from'))}, but the record gives "
                       f"{json.dumps((c.get('planning_changed') or {}).get('from'))}")
        for block, fields in (("test", TEST_FIELDS), ("estimate", ESTIMATE_FIELDS)):
            for f in fields:
                a, b = (got.get(block) or {}).get(f), (c.get(block) or {}).get(f)
                if a != b:
                    out.append(f"{got.get('id')}.{block}.{f} is {json.dumps(a)}, but the record gives "
                               f"{json.dumps(b)}")
    # the claimset's study (its paper before v0.47), and the record's, with other_papers named other_claimsets
    a, b = study_of(doc).get("exploration"), study_of(fresh).get("exploration")
    if isinstance(a, dict) and isinstance(a.get("covers"), dict) and "other_papers" in a["covers"]:
        covers = dict(a["covers"])
        covers["other_claimsets"] = covers.pop("other_papers")
        a = dict(a, covers=covers)
    if not _at_least(doc.get("schema_version"), "0.48"):         # a file before v0.48 has no stages
        a, b = ({k: v for k, v in x.items() if k != "stages"} if isinstance(x, dict) else x for x in (a, b))
    a, b = _by_event(a, doc), _by_event(b, fresh)
    if a != b:
        where = "paper" if has_paper_object(doc) else "study"
        out.append(f"{where}.exploration is {json.dumps(a)}, but the record gives {json.dumps(b)}")
    for provider, name, version in sorted(_model_keys(fresh) - _model_keys(doc), key=str):
        out.append(f"the model {provider} {name} {version} of an agent that did the work is gone from the "
                   f"contributors: keep the models the record names; add your own as another agent contributor")
    return out
