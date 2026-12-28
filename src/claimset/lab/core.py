"""The lab record: an append-only, hash-chained event log (lab record spec v0.6).

This module reads, writes and verifies `lab/lab.jsonl` and the per-agent logs
`lab/agents/<actor>.jsonl` (§3.5). Everything that writes goes through
`Lab.append` or `Lab.merge`, which take the lock, check the new events against
the log so far and refuse them if they break a rule.
"""

import hashlib
import math
import heapq
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from .. import LAB_SPEC_VERSION, __version__
from .. import validate as _claimset
BASELINE_VERSION = _claimset.BASELINE_VERSION
from . import decision as _decision
from . import results as _results

HEADER_FIELDS = ("seq", "id", "type", "at", "by", "prev", "content_hash", "supersedes", "origin")
#: The release of the tool, written in the header of each event it writes (§4.1, `tool`).
TOOL_RELEASE = __version__
#: The last release that writes records begun under an earlier version of the specification (L29).
LAST_EARLIER_RELEASE = "0.51.4"

PREFIX = dict(_claimset.LAB_EVENT_PREFIX)                # the core's event types; extensions add theirs below
INIT_ID = "INIT"


def _extension_modules():
    """Every registered extension version's module (claimset §2.7)."""
    from .. import extensions as _ext
    return [(name, version, _ext.module(name, version)) for name, versions in _ext.KNOWN.items()
            for version in versions]


#: Event types defined by extensions (lab record §2.1): type -> extension name. Their ID prefixes join PREFIX.
EXTENSION_EVENTS = {}
for _name, _version, _mod in _extension_modules():
    for _etype, _prefix in getattr(_mod, "LAB_EVENTS", {}).items():
        EXTENSION_EVENTS[_etype] = _name
        PREFIX[_etype] = _prefix

#: Event types whose bodies this version of the tool can write and fully check.
IMPLEMENTED = {"init", "actor", "question", "hypothesis", "status", "assumption",
               "decision", "check", "artefact", "note", "plan", "approval", "run", "result",
               "deviation", "merge", "paper", "claimset", "relocation", "term", "source",
               "extension", "stage"} | set(EXTENSION_EVENTS)

#: Event types that are written only to the main log, never to an agent log (§3.5).
MAIN_ONLY = {"init", "actor", "merge", "paper", "claimset", "relocation", "extension"}
AGENTS_DIR = "agents"
#: Where contributors' logs are kept (§3.7, from v0.23).
CONTRIBUTORS_DIR = "contributors"
#: The prefix of an ID written outside the main log: an agent's actor ID, or a contributor's key (§4.2); defined by
#: the claimset specification (§3.4, `lab_runs`), whose vocabulary the record uses.
LOG_PREFIX = _claimset.LAB_LOG_PREFIX
CONTRIBUTOR_KEY_RE = re.compile(rf"^{_claimset.CONTRIBUTOR_KEY}$")
#: The name of a side log: an agent's (`AC2`) or a contributor's (`0000-0002-1825-0097`, then `….2`, `….3`).
SIDE_LOG_RE = re.compile(rf"^(?:AC\d+|{_claimset.CONTRIBUTOR_KEY}(?:\.(?:[2-9]|[1-9]\d+))?)$")
GITHUB_ACCOUNT_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


def is_agent_log(name):
    return bool(re.match(r"^AC\d+$", str(name)))


def log_prefix(name):
    """The prefix the IDs of a side log carry: the agent's actor ID, or the contributor's key (§3.5, §3.7)."""
    return str(name).split(".")[0]


def log_segment(name):
    """1 for an agent log and a contributor's first log; n for their n-th log (`….n`)."""
    parts = str(name).split(".")
    return int(parts[1]) if len(parts) > 1 else 1


def side_log_rel(name):
    """A side log's path in the lab: `agents/AC2.jsonl`, `contributors/0000-0002-1825-0097.jsonl`."""
    return f"{AGENTS_DIR if is_agent_log(name) else CONTRIBUTORS_DIR}/{name}.jsonl"


def side_log_order(name):
    """Agent logs by actor number, then contributors' logs by key and number."""
    return (0, int(name[2:]), 0) if is_agent_log(name) else (1, log_prefix(name), log_segment(name))


def contributor_key(orcid=None, github=None):
    """A contributor's key (§3.7): their ORCID iD, or `github-` and their account name in lower case."""
    if orcid:
        if not ORCID_RE.match(str(orcid)):
            raise LabError("schema", "contribute: an ORCID iD looks like 0000-0002-1825-0097")
        return str(orcid)
    if github:
        if not GITHUB_ACCOUNT_RE.match(str(github)):
            raise LabError("schema", "contribute: a GitHub account name is letters, digits and hyphens")
        return f"github-{str(github).lower()}"
    raise LabError("schema", "contribute: give your ORCID iD (--orcid), or your GitHub account (--github)")

# The claimset specification is the record's vocabulary (§2.1): every list the two share is the claimset's.
_C = _claimset.ENUM
ENUM = {
    "actor_kind": _C["contributor_type"],
    "record_source": _C["record_source"],
    "origin": {"a_priori", "from_exploration"},
    "status_to": {"testing", "supported", "not_supported", "inconclusive", "revised", "abandoned"},
    "assumption_category": _C["assumption_category"],
    "assumption_check": _C["check"],
    "check_outcome": _C["check_outcome"],
    "check_extent": _C["check_extent"],
    "artefact_kind": _C["artefact_kind"],
    "withheld_reason": _C["reason"],
    "plan_kind": {"confirmatory", "estimation", "exploratory"},
    "run_label": {"confirmatory", "exploratory"},
    "exit_status": {"success", "failed", "crashed", "cancelled"},
    "status_rule": {"supported", "not_supported", "neither"},
    "source_method": {"saved", "browser", "fetched"},
    "source_visibility": {"public", "private"},
    "rights_holder": {"study", "third_party"},
    # `measure` (lab record v0.12) is read as `variable` (v0.13)
    "term_kind": _C["definition_kind"] | {"measure"},
    "stage": _C["stage"],
    "basis": _C["basis"],
}
SETUP_ROLES = _claimset.SETUP_ROLES
#: The slots of a hypothesis's atom (§5.4): the claimset's (claimset §3.3.5), and `conditions`, what narrows the
#: hypothesis, which export writes into the claim's scope (claimset §3.3.2).
ABOUT_SLOTS = _claimset.ABOUT_SLOTS + ("conditions",)
#: Kinds of the parts a plan's setup should name when a hypothesis it tests is about them (§5.7.6).
SETUP_PART_KINDS = _claimset.SETUP_PART_KINDS | {"measure"}
#: Term kinds of lab record v0.12 and their names since v0.13.
RENAMED_KINDS = {"measure": "variable"}
TERM_ID_RE = re.compile(rf"^(?:{_claimset.LAB_LOG_PREFIX}\.)?TM\d+$")
TERM_MARK_RE = re.compile(rf"\[\[((?:{_claimset.LAB_LOG_PREFIX}\.)?TM\d+):[^\]]+\]\]")

#: The first version of this specification with decision rules (L15-L17).
STRICT_VERSION = (0, 5)
#: The first version with extensions (§2.1, §5.22, L30) and results that name their `variable`; records begun
#: earlier have the qualitative extension from their start and keep the forms they were written in.
EXTENSIONS_VERSION = (0, 20)
IMPLICIT_EXTENSIONS = {"qualitative": "0.1"}
#: The first version with estimation plans, a plan's diagnostics and rule L31 (§5.4, §5.7, §5.7.8).
ESTIMATION_VERSION = (0, 22)
#: The first version whose results are rows of a run's results file, not events, and that has contributor logs
#: (§3.7, §5.10, L34-L36).
RESULTS_FILE_VERSION = (0, 23)
#: The first version whose event naming a claimset drawn from the record is `claimset` (prefix CS); records begun
#: earlier name it in a `paper` event (prefix PA) (§5.17).
CLAIMSET_EVENT_VERSION = (0, 24)
#: The first version whose questions have a stage, moved by `stage` events, and whose hypotheses give their basis
#: (§5.3, §5.4, §5.23, L38-L41).
STAGES_VERSION = (0, 25)
#: From v0.61 a proof is recorded on the status that decides the hypothesis, and no plan has a formal rule (L50).
PROOF_VERSION = (0, 61)
#: The fields of a status's `proof` (§5.5): those of the claimset's formal evidence, and the captured original.
PROOF_FIELDS = ("foundation", "steps", "proof_artefact", "checker", "source")
#: What a proof step's `by` may name beside earlier steps: the events that become objects of the claimset.
STEP_RESTS_ON = ("assumption", "term", "hypothesis", "source")
#: Lab record v0.26: a hypothesis whose result was obtained before the record (`basis.obtained`) is tested only by
#: a re-derivation or on new data (L44).
OBTAINED_VERSION = (0, 26)
#: Lab record v0.27: no confirmatory run is made under a plan one of whose deciding runs failed without writing a
#: result (L45); it is repeated and made void instead (L37).
STOPPED_VERSION = (0, 27)
#: The two kinds of the event that names a claimset drawn from the record (§5.17).
CLAIMSET_EVENTS = ("claimset", "paper")


def carry_results(source, event):
    """`event`, a copy of the run event `source` (merged, or rebuilt), with the rows of its results file."""
    if isinstance(source, RunEvent):
        event = RunEvent(event)
        event.results_rows, event.results_problem = source.results_rows, source.results_problem
    return event


class RunEvent(dict):
    """A run event as read from a log, with the rows of its results file (§5.10) when the record keeps its results
    in files and the file could be read: `results_rows` is the list of observations, or None (`results_problem`
    says why). The rows are not part of the event: they are never written back or hashed with it."""
    results_rows = None
    results_problem = None
#: Where a choice of a plan came from (§5.7, `choices`): the task the agent was given, the person who supervises,
#: good practice for planning a study, the literature, or the agent alone (not yet agreed with anyone).
CHOICE_SOURCES = ("brief", "supervisor", "good-practice", "literature", "agent")
#: Plan kinds whose runs carry out a plan fixed in advance: their runs are labelled confirmatory (L5, L16).
PLANNED_KINDS = ("confirmatory", "estimation")


def version_tuple(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)

HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
ORCID_RE = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
ID_RE = re.compile(rf"^(?:({_claimset.LAB_LOG_PREFIX})\.)?([A-Z]+)(\d+)$")
# a revision label (§4.3): ROOT.Rk is the k-th event of the correction chain whose root is ROOT (R1 is the root)
REVISION_RE = re.compile(rf"^((?:{_claimset.LAB_LOG_PREFIX}\.)?[A-Z]+\d+)\.R([1-9]\d*)$")
#: Names of studies and claimsets: lower-case letters, digits and hyphens, starting with a letter (§3).
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,59}$")
AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$")
LOCK_STALE_SECONDS = 60
LOCK_TIMEOUT_SECONDS = 10


class LabError(Exception):
    """A refused write or a failed check, tagged with the rule it concerns. `ask`: when the way on is the person's
    decision, not the agent's, the question to put to them, in plain words (printed as `claimset: ask: …`)."""

    def __init__(self, rule, message, ask=None):
        super().__init__(f"[{rule}] {message}")
        self.rule = rule
        self.message = message
        self.ask = ask


class Gap:
    """One thing that stands in the way of an action on the record now (§6, the rules of order): the rule that
    refuses it, the refusal in words, the question for the person when the way on is theirs (`ask`), and `need`,
    what supplies it, by which `claimset lab next` chooses its step. Each condition is written once, in a function
    named `<action>_gaps`: a check raises the first gap, and `next` offers the action when there is none."""

    __slots__ = ("rule", "text", "ask", "need", "about")

    def __init__(self, rule, text, need, ask=None, about=None):
        self.rule, self.text, self.need, self.ask, self.about = rule, text, need, ask, about

    def __repr__(self):
        return f"Gap({self.rule}, {self.need}, {self.about})"


def refuse(gaps):
    """Raise the first of `gaps` as the refusal it is; return when there is none."""
    for g in gaps:
        raise LabError(g.rule, g.text, ask=g.ask)


#: Questions for the person, where a refusal's way on is theirs to decide (LabError.ask).
ASK_FIRST_STAGE = ("Before I record this research question I need one choice from you: the stage it begins in. "
                   "Exploration, the default: I look, and what I find is a candidate, not a tested result. "
                   "Confirmation: a hypothesis or an estimate is fixed in a plan you approve before the data that "
                   "decide it. Or both in turn: I explore now, with the data for the test set aside. A question "
                   "answered by proof or by argument alone is not decided on data and has no stage to choose. "
                   "Please answer in your own words; I record them as you give them.")
ASK_APPROVAL = ("This test needs your approval of its plan before I run it. I will describe the plan: the test, the "
                "data and the rule that decides the outcome. Do you approve it? Please answer in your own words; I "
                "record them as you give them.")
ASK_VOID = ("A defect in the code made this plan's runs meaningless, and the new plan repeats it on the same data, with "
            "the same analysis and rule. I will show you the defect and both plans. Do you agree that the first plan "
            "is void, and its repeat gives the result? Please answer in your own words; I record them as you give "
            "them.")
ASK_REWORDED = ("The new plan's analysis is worded differently from the first plan's. I will show you both texts. Do they "
                "describe the same steps? If they do, and you agree that the first plan is void, please say so in your "
                "own words; I record them as you give them, and the claimset quotes both texts.")
ASK_STAGE = ("Moving this question from exploration to confirmation is your decision: from then on its hypotheses are "
             "fixed and tested by planned tests, and the move cannot be undone. I will describe what the exploration "
             "found and the hypotheses I propose to test. Shall I move it? Please answer in your own words; I record "
             "them as you give them.")
ASK_L6 = ("The result that suggested this hypothesis cannot also be the evidence that confirms it. Shall I plan a new "
          "test on new data, or report the finding as exploration?")


def report(exc, file=None):
    """Print a refusal as the tool does: the error for the agent, then the question for the person, if it has one."""
    import sys
    file = file or sys.stderr
    print(f"ERROR [{exc.rule}] {exc.message}", file=file)
    if getattr(exc, "ask", None):
        print(f"claimset: ask: {exc.ask}", file=file)


# ---------------------------------------------------------------- hashing

def canonical(value):
    """Canonical JSON bytes (spec §4.1)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def content_hash(body):
    return sha256(canonical(body))


def header_of(event):
    """The header of an event, which its hash covers (§4.1): the header fields, and `tool`, the release of the tool
    that wrote the event, in the events that give it (from v0.60)."""
    if not isinstance(event, dict):
        return event
    head = {k: event.get(k) for k in HEADER_FIELDS}
    if "tool" in event:
        head["tool"] = event["tool"]
    return head


def header_hash(event):
    return sha256(canonical(header_of(event)))


GENESIS_PREV = sha256(b"")


def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_withheld(event):
    return isinstance(event.get("body"), dict) and event["body"].get("withheld") is True


def result_run(event):
    """The run a result came from: its body's `run`, or, for a row of a results file whose values are not here,
    the run its ID names (§5.10). None for anything else."""
    if not isinstance(event, dict) or event.get("type") != "result":
        return None
    if isinstance(event.get("run_of"), str):
        return event["run_of"]
    body = event.get("body") if isinstance(event.get("body"), dict) else {}
    return body.get("run") if not is_withheld(event) and isinstance(body.get("run"), str) else None


# ---------------------------------------------------------------- state

class State:
    """Indexes of the log so far, used to check each new event against it.

    `owner` is None for the main log. For an agent log it is the agent's actor ID:
    the state then holds the main log up to where the agent started, followed by
    the agent's own events, and new IDs carry the actor prefix (§3.5).
    """

    def __init__(self, owner=None, log=None):
        self.owner = owner       # the prefix of this log's IDs: an agent's actor ID or a contributor's key
        self.log = log or owner  # the side log's name (`AC2`, `0000-0002-1825-0097.2`), None for the main log
        self.base = None
        self.agent_events = []
        self.merged = {}
        self._last_merge = None
        self.spec_version = None
        self.pos = {}            # event ID -> position in this state's events
        self.plan_runs = {}      # plan root -> confirmatory runs under it, in order, whatever their exit status
        self.plan_roots = []     # plan roots in order
        self.has_withheld = False
        self.checking = {}       # the event being checked: {"id", "supersedes"}
        self.results_of = {}     # run ID -> result events (or, from v0.23, the rows of its results file)
        self.file_results = []   # results read from runs' results files, in log order (§5.10)
        self.results_unread = {} # run ID -> why its results file could not be read
        self.events = []
        self.by_id = {}
        self.max_num = {}
        self.superseded_by = {}
        self.root_of = {}
        self.actors = set()
        self.study = None        # the study's name: from init, or the latest relocation that names one
        self.lab_path = None     # where the lab lives, as the latest relocation records it
        self.relocations = []    # relocation bodies, in order
        self.claimsets = {}      # root -> latest visible claimset (or paper) event
        self.extensions = {}     # extension name -> version declared (§5.22)

    # -- lookups
    def get(self, eid):
        return self.by_id.get(eid)

    def root(self, eid):
        return self.root_of.get(eid, eid)

    def chain(self, eid):
        """The IDs of the correction chain containing `eid`, from its root to its latest event."""
        ids = [self.root(eid)]
        while ids[-1] in self.superseded_by:
            ids.append(self.superseded_by[ids[-1]])
        return ids

    def label(self, eid):
        """How people name an event (§4.3): its ID, or ROOT.Rk once its chain has more than one event."""
        if self.get(eid) is None:
            return eid
        chain = self.chain(eid)
        return eid if len(chain) == 1 else f"{chain[0]}.R{chain.index(eid) + 1}"

    def resolve(self, ref):
        """The event ID a revision label names (ROOT.Rk); any other reference is returned as it is."""
        m = REVISION_RE.match(ref) if isinstance(ref, str) else None
        if not m:
            return ref
        root, k = m.group(1), int(m.group(2))
        if self.get(root) is None or self.root(root) != root:
            raise LabError("ref", f"{ref}: there is no event {root} that starts a correction chain")
        chain = self.chain(root)
        if k > len(chain):
            raise LabError("ref", f"{ref}: {root} has {len(chain)} revision{'s' if len(chain) > 1 else ''}, the latest "
                                  f"{self.label(chain[-1])}")
        return chain[k - 1]

    def latest(self, eid):
        """The latest event of the correction chain containing `eid`."""
        e = self.by_id.get(eid)
        while e is not None and e["id"] in self.superseded_by:
            e = self.by_id[self.superseded_by[e["id"]]]
        return e

    @property
    def legacy(self):
        """Whether the record was begun before v0.20: it keeps `quantity`, a term's `code`, a run's `codings` and
        count quantities in its decision rules (§5.10, qualitative extension)."""
        return self.spec_version is not None and self.spec_version < EXTENSIONS_VERSION

    def lab_extension(self, name):
        """The lab implementation of a declared extension (its module's LAB), or None."""
        from .. import extensions as _ext
        version = self.extensions.get(name)
        mod = _ext.module(name, version) if version else None
        lab = getattr(mod, "LAB", None) if mod else None
        if not lab:
            return None
        import importlib
        return importlib.import_module(lab)

    def declared(self):
        """[(name, lab implementation or None, extension module)] of the declared extensions."""
        from .. import extensions as _ext
        return [(n, self.lab_extension(n), _ext.module(n, v)) for n, v in self.extensions.items()]

    @property
    def current(self):
        """Whether the record was begun under the baseline (v0.60) or a later version: what the baseline added
        applies (the stage the person chooses, L48; the one form of a person's word, L22), and the tool writes to
        it. A rule a later version adds is asked of the records begun under that version (§5.1)."""
        return self.spec_version is not None and self.spec_version >= version_tuple(BASELINE_VERSION)

    @property
    def v022(self):
        """Whether the record was begun under v0.22 or later (or its version is withheld): estimation plans, a plan's
        diagnostics and rule L31 apply."""
        return self.spec_version is None or self.spec_version >= ESTIMATION_VERSION

    @property
    def v026(self):
        """Whether the record was begun under v0.26 or later: a confirmatory plan tests a hypothesis whose result was
        obtained before only by a re-derivation or on new data (L44)."""
        return self.spec_version is not None and self.spec_version >= OBTAINED_VERSION

    @property
    def v027(self):
        """Whether the record was begun under v0.27 or later: no confirmatory run is made under a plan one of whose
        deciding runs failed without writing a result (L45)."""
        return self.spec_version is not None and self.spec_version >= STOPPED_VERSION

    @property
    def v025(self):
        """Whether the record was begun under v0.25 or later: questions have stages and hypotheses tested in
        confirmation give their basis (L38-L41)."""
        return self.spec_version is not None and self.spec_version >= STAGES_VERSION

    @property
    def strict(self):
        """Whether rules L15-L18 apply: the record was begun under v0.5 or later (or its version is withheld)."""
        return self.spec_version is None or self.spec_version >= STRICT_VERSION

    def plan_rule_version(self, plan_id):
        """The version of a plan whose decision rule decides it: the latest version written before its
        first deciding run, or the latest version if it has none yet. None if withheld."""
        root = self.root(plan_id)
        runs = self.plan_runs.get(root, [])
        named = runs[0]["body"].get("plan_version") if runs else None
        if isinstance(named, str) and named in self.by_id:
            e = self.by_id[named]   # the version in force when the first deciding run was made
            return None if is_withheld(e) else e
        limit = self.pos[runs[0]["id"]] if runs else len(self.events)
        found = None
        for v in _chain(self, root):
            e = self.by_id.get(v)
            if e is not None and self.pos.get(v, limit) < limit:
                found = None if is_withheld(e) else e
        return found

    def deciding_runs(self, plan_id):
        """(rule version, deciding runs) of a decided plan, or None if it is not decided (§5.7.2)."""
        pv = self.plan_rule_version(plan_id)
        if pv is None or pv["body"].get("kind") not in PLANNED_KINDS:
            return None
        n = pv["body"].get("runs", 1)
        runs = self.plan_runs.get(self.root(plan_id), [])
        if not isinstance(n, int) or n < 1 or len(runs) < n:
            return None
        return pv, runs[:n]

    def counted_runs(self, plan_id):
        """The confirmatory runs made so far under a plan that count among its deciding runs: the first `runs` of
        them, across its versions (§5.7.2). [] for a plan of another kind, or withheld."""
        pv = self.plan_rule_version(plan_id)
        if pv is None or pv["body"].get("kind") not in PLANNED_KINDS:
            return []
        n = pv["body"].get("runs", 1)
        return self.plan_runs.get(self.root(plan_id), [])[:n if isinstance(n, int) and n > 0 else 1]

    def failed_without_results(self, run):
        """Whether a run failed (exit status `failed` or `crashed`) and recorded no result (§5.7.2, as amended on
        2026-12-10): it tells no one anything about the outcome."""
        b = run.get("body") if isinstance(run, dict) and not is_withheld(run) else None
        return isinstance(b, dict) and b.get("exit_status") in ("failed", "crashed") \
            and not self.results_of.get(run["id"])

    def stopped_runs(self, plan_id):
        """The deciding runs made so far under a plan that failed without writing a result (§5.7.2)."""
        return [r for r in self.counted_runs(plan_id) if self.failed_without_results(r)]

    def same_hypothesis(self, a, b):
        """Whether two hypothesis IDs are versions of one hypothesis."""
        return isinstance(a, str) and isinstance(b, str) and self.root(a) == self.root(b)

    def names(self, plan_version, hypothesis_id):
        hyps = plan_version["body"].get("hypotheses")
        h = self.root(hypothesis_id)
        return isinstance(hyps, list) and h in {self.root(x) for x in hyps if isinstance(x, str)}

    def committed_plans(self, hypothesis_id):
        """Confirmatory plans whose rule version names the hypothesis: {plan root: rule version}."""
        out = {}
        for root in self.plan_roots:
            pv = self.plan_rule_version(root)
            if pv is not None and pv["body"].get("kind") == "confirmatory" and self.names(pv, hypothesis_id):
                out[root] = pv
        return out

    def decided_plans_for(self, hypothesis_id):
        """Decided plans naming the hypothesis: {plan root: (rule version, deciding runs)}."""
        out = {}
        for root in self.committed_plans(hypothesis_id):
            d = self.deciding_runs(root)
            if d:
                out[root] = d
        return out


    def type_of(self, eid):
        e = self.by_id.get(eid)
        return e["type"] if e else None

    def next_id(self, etype):
        if etype == "init":
            return INIT_ID
        prefix = PREFIX[etype]
        n = self.max_num.get((self.owner, prefix), 0) + 1
        return f"{self.owner}.{prefix}{n}" if self.owner else f"{prefix}{n}"

    def head(self):
        return self.events[-1] if self.events else None

    # -- update
    def apply(self, event):
        self.events.append(event)
        if not (isinstance(event, dict) and isinstance(event.get("id"), str) and isinstance(event.get("type"), str)):
            return
        eid = event["id"]
        self.by_id[eid] = event
        self.pos[eid] = len(self.events) - 1
        body = event.get("body") if isinstance(event.get("body"), dict) else {}
        visible = not is_withheld(event)
        if not visible:
            self.has_withheld = True
        if event["type"] == "init" and visible:
            self.spec_version = version_tuple(body.get("lab_spec_version"))
            if self.spec_version < EXTENSIONS_VERSION:
                self.extensions.update(IMPLICIT_EXTENSIONS)
            if isinstance(body.get("study"), str):
                self.study = body["study"]
        if event["type"] == "extension" and visible and isinstance(body.get("name"), str):
            self.extensions.setdefault(body["name"], body.get("version"))
        if event["type"] == "relocation" and visible:
            self.relocations.append(body)
            if isinstance(body.get("study"), str):
                self.study = body["study"]
            if isinstance(body.get("to"), str):
                self.lab_path = body["to"]
        if event["type"] == "plan" and event.get("supersedes") is None:
            self.plan_roots.append(eid)
        if event["type"] == "run" and visible and body.get("label") == "confirmatory" \
                and isinstance(body.get("plan"), str):
            self.plan_runs.setdefault(self.root(body["plan"]), []).append(event)
        if event["type"] == "result" and visible and isinstance(body.get("run"), str):
            self.results_of.setdefault(body["run"], []).append(event)
        if event["type"] == "run" and visible and isinstance(body.get("results"), dict):
            self._apply_results(event, body)
        m = ID_RE.match(eid)
        if m:
            key, n = (m.group(1), m.group(2)), int(m.group(3))
            self.max_num[key] = max(self.max_num.get(key, 0), n)
        sup = event.get("supersedes")
        if isinstance(sup, str) and sup:
            self.superseded_by[sup] = eid
            self.root_of[eid] = self.root(sup)
        if event["type"] == "actor":
            self.actors.add(eid)
        if event["type"] in CLAIMSET_EVENTS:
            root = self.root(eid)
            if visible:
                self.claimsets[root] = event
            else:
                self.claimsets.pop(root, None)
        body = event.get("body")
        if event["type"] == "merge":
            self._last_merge = eid
            if isinstance(body, dict) and not is_withheld(event) and isinstance(body.get("agents"), list):
                for a in body["agents"]:
                    if isinstance(a, str):
                        self.merged[a] = eid
            if isinstance(body, dict) and not is_withheld(event) and isinstance(body.get("contributors"), list):
                for c in body["contributors"]:
                    if isinstance(c, str):
                        self.merged[Path(c).name[:-len(".jsonl")] if c.endswith(".jsonl") else c] = eid
        if isinstance(event.get("origin"), dict) and m and m.group(1):
            # A merged event marks its log as merged even if the merge event is unreadable.
            log = event["origin"].get("log")
            name = Path(log).name[:-len(".jsonl")] if isinstance(log, str) and log.endswith(".jsonl") else m.group(1)
            self.merged.setdefault(name, self._last_merge or "an earlier merge")

    def _apply_results(self, event, body):
        """The results of a run kept in its results file (§5.10): each row stands as a result event `RN4.k` at
        the run's position in the log."""
        rows = getattr(event, "results_rows", None)
        eid = event["id"]
        path = body["results"].get("path")
        if rows is None:
            # The file is not here (a log read without its run folders) or could not be read: each row the run
            # counts stands as a result whose content is not available, as withheld content is (§8), so that
            # references to it resolve and checks that need its values are not made.
            self.results_unread[eid] = getattr(event, "results_problem", None) or "its results file was not read"
            self.has_withheld = True                # checks that need the values are not made (§8)
            n = body["results"].get("rows")
            rows = [None] * (n if isinstance(n, int) and not isinstance(n, bool) and 0 < n <= 10_000_000 else 0)
        for k, row in enumerate(rows, start=1):
            rid = _results.result_id(eid, k)
            content = dict(row, run=eid, source=path) if row is not None else \
                {"withheld": True, "reason": "other", "comment": f"row {k} of runs/{eid}/{path}, not read"}
            res = {"seq": event.get("seq"), "id": rid, "type": "result", "at": event.get("at"),
                   "by": event.get("by"), "supersedes": None, "origin": event.get("origin"), "body": content,
                   "run_of": eid}
            self.by_id[rid] = res
            self.pos[rid] = self.pos[eid]
            self.results_of.setdefault(eid, []).append(res)
            self.file_results.append(res)

    def check_contributor_start(self, etype, eid, by, body):
        """Rule L34: a contributor's first log begins with their own registration, a person with the identifier
        their key comes from."""
        key = self.owner
        if any(isinstance(i, str) and i.startswith(key + ".") for i in self.by_id):
            return                                  # registered already, in this log or an earlier merged one
        if not self.results_in_files:
            raise LabError("L34", "contributor logs are from lab record v0.23; this record was begun under an "
                                  "earlier version")
        github = key[len("github-"):] if key.startswith("github-") else None
        ok = (etype == "actor" and by == eid and body.get("kind") == "human"
              and (body.get("orcid") == key if github is None else str(body.get("github", "")).lower() == github))
        if not ok:
            ident = f"orcid {key}" if github is None else f"github {github}"
            raise LabError("L34", f"a contributor's log begins with their own registration: a person ({ident}), "
                                  f"written by themselves (`claimset lab contribute`)")

    def result_events(self):
        """Every result of the log so far, in log order: result events, and from v0.23 the rows of runs' results
        files, each at its run's position (§5.10)."""
        events = [e for e in self.events if isinstance(e, dict) and e.get("type") == "result"]
        if not self.file_results:
            return events
        return sorted(events + self.file_results, key=lambda e: self.pos.get(e["id"], 0))

    @property
    def results_in_files(self):
        """True for records begun under v0.23 or later: results are rows of results files, not events (§5.10)."""
        return self.spec_version is not None and self.spec_version >= RESULTS_FILE_VERSION

    # -- checks for a new event (rules L6-L12 and body schemas)
    def check(self, etype, eid, by, body, supersedes):
        self.checking = {"id": eid, "supersedes": supersedes}
        self.check_header(etype, eid, by, supersedes)
        if not isinstance(body, dict):
            raise LabError("schema", "body must be an object")
        if self.owner is not None and not is_agent_log(self.owner):
            self.check_contributor_start(etype, eid, by, body)
        checker = BODY_CHECKS.get(etype)
        if checker:
            checker(self, body, by, eid)
        if etype in EXTENSION_EVENTS:
            name = EXTENSION_EVENTS[etype]
            if name not in self.extensions:
                raise LabError("L30", f"{etype} events are the {name} extension's: declare it first "
                                      f"(`claimset lab extension {name}`)")
            impl = self.lab_extension(name)
            if impl is not None:
                impl.check_event(self, etype, body, by, eid)
        if "ext" in body:
            self.check_blocks(etype, body, eid)

    def check_blocks(self, etype, body, eid):
        """An event's extension blocks (§2.1, L30)."""
        ext = body["ext"]
        if not isinstance(ext, dict):
            raise LabError("L30", f"{etype}: ext is an object {{extension name: block}}")
        for name, block in ext.items():
            if name not in self.extensions:
                raise LabError("L30", f"{etype}: the extension {name} is not declared in the record "
                                      f"(`claimset lab extension {name}`)")
            from .. import extensions as _ext
            mod = _ext.module(name, self.extensions[name])
            if mod is None or etype not in getattr(mod, "LAB_BLOCKS", ()):
                raise LabError("L30", f"{etype}: the extension {name} has no block on {etype} events")
            if not isinstance(block, dict):
                raise LabError("L30", f"{etype}: an extension's block is an object")
            impl = self.lab_extension(name)
            if impl is not None:
                impl.check_block(self, etype, body, block, eid)

    def check_header(self, etype, eid, by, supersedes):
        """The checks that need only the header; they apply to withheld events too."""
        if etype not in PREFIX and etype != "init":
            raise LabError("L12", f"unknown event type '{etype}'")
        if self.owner is not None and not is_agent_log(self.owner):       # a contributor's log (§3.7)
            if etype in MAIN_ONLY and etype != "actor":
                raise LabError("L35", f"{etype} events are written to the main log, by its owner, not to a "
                                      f"contributor's log")
            if not (isinstance(by, str) and by.startswith(self.owner + ".")):
                raise LabError("L35", f"the log of contributor {self.owner} is written only by its own actors "
                                      f"({self.owner}.AC1, …)")
            if supersedes is not None and not str(supersedes).startswith(self.owner + "."):
                raise LabError("L35", f"a contributor's log corrects only the contributor's events; {supersedes} is "
                                      f"corrected by its writer")
        elif self.owner is not None:
            if etype in MAIN_ONLY:
                raise LabError("L10", f"{etype} events are written to the main log, not to an agent log")
            if by != self.owner:
                raise LabError("L10", f"the agent log of {self.owner} is written only by {self.owner}")
            if supersedes is not None and not str(supersedes).startswith(self.owner + "."):
                raise LabError("L10", f"an agent log corrects only its own events; correct {supersedes} "
                                      f"in the main log after this log is merged")
        if etype == "init":
            if self.events:
                raise LabError("L12", "init must be the first event")
            if by is not None:
                raise LabError("L8", "init has by: null")
        else:
            if not self.events:
                raise LabError("L12", "the first event must be init")
            if not (by in self.actors or (etype == "actor" and by == eid)):
                raise LabError("L8", f"'{by}' is not a registered actor (register with `claimset lab actor`)")
        if supersedes is not None:
            old = self.get(supersedes)
            if old is None:
                raise LabError("L11", f"supersedes '{supersedes}', which does not exist")
            if old["type"] != etype:
                raise LabError("L11", f"a correction must have the same type as {supersedes} ({old['type']})")
            if supersedes in self.superseded_by:
                raise LabError("L11", f"{supersedes} is already superseded by {self.superseded_by[supersedes]}; "
                                      f"correct that one instead")


def record_forms(state, etype, body):
    """A body in the forms the record is written in (§5.10, §5.7.1; qualitative extension §2.1, §2.4), from the
    forms a writer gives: a term's `code` and a decision rule's count quantities go to the qualitative extension's
    block, and quantities bind by `variable`; records begun before v0.20 keep `code`, count quantities and
    `quantity`. Returns (body, the extensions the body needs)."""
    import copy
    body = copy.deepcopy(body)
    needs = set()
    if etype == "term" and body.get("code") is not None:
        needs.add("qualitative")
        if not state.legacy:
            body.setdefault("ext", {}).setdefault("qualitative", {})["code"] = body.pop("code")
    d = body.get("decision") if etype == "plan" else None
    quantities = d.get("quantities") if isinstance(d, dict) else None
    if isinstance(quantities, dict):
        from ..extensions.qualitative_count import result_variable
        old, new = ("variable", "quantity") if state.legacy else ("quantity", "variable")
        counts = {}
        for name, q in list(quantities.items()):
            if not isinstance(q, dict):
                continue
            if "count" in q:
                needs.add("qualitative")
                if not state.legacy:
                    counts[name] = q["count"]
                    q = dict({k: v for k, v in q.items() if k != "count"}, variable=result_variable(name))
            quantities[name] = {(new if k == old else k): v for k, v in q.items()}
        if counts:
            body.setdefault("ext", {}).setdefault("qualitative", {})["counts"] = counts
    return body, needs


def final_statuses(st):
    """{hypothesis root ID: its final status event}.

    The final status is the last status event for the hypothesis, a correction standing in
    its original's place: correcting an earlier status does not make it later.
    """
    out = {}
    for e in st.events:
        if e.get("type") != "status" or is_withheld(e) or e["id"] in st.superseded_by:
            continue
        target = e["body"].get("target") if isinstance(e.get("body"), dict) else None
        if not target:
            continue
        root = st.root(target)
        place = st.get(st.root(e["id"]))["seq"]
        if root not in out or place > out[root][0]:
            out[root] = (place, e)
    return {k: v[1] for k, v in out.items()}


# ---------------------------------------------------------------- body checks

def _req(body, field, etype):
    v = body.get(field)
    if v is None or (isinstance(v, str) and not v.strip()) or (isinstance(v, list) and not v):
        raise LabError("schema", f"{etype}: '{field}' is required")
    return v


def _enum(body, field, enum_name, etype, required=True):
    v = body.get(field)
    if v is None:
        if required:
            raise LabError("schema", f"{etype}: '{field}' is required")
        return None
    if not isinstance(v, str) or v not in ENUM[enum_name]:
        raise LabError("schema", f"{etype}: '{field}' must be one of {sorted(ENUM[enum_name])}, not '{v}'")
    return v


def _refs(state, ids, etype, field, types=None):
    if ids is None:
        return []
    if not isinstance(ids, list):
        raise LabError("schema", f"{etype}: '{field}' must be a list of event IDs")
    for i in ids:
        if not isinstance(i, str):
            raise LabError("schema", f"{etype}: '{field}' must name events by their IDs")
        e = state.get(i)
        if e is None:
            hint = ""
            if state.owner:
                hint = (f" visible to the agent log of {state.owner}, which sees the main log up to seq "
                        f"{state.base} and its own events; other events can be referred to after merging")
            raise LabError("L12", f"{etype}: '{field}' names '{i}', which is not an earlier event{hint}")
        if types and e["type"] not in types:
            raise LabError("schema", f"{etype}: '{field}' must name {' or '.join(sorted(types))} events; "
                                     f"'{i}' is a {e['type']}")
    return ids


def _ref(state, eid, etype, field, types=None):
    return _refs(state, [eid], etype, field, types)[0]


def _name(body, field, etype, required=True):
    v = body.get(field)
    if v is None and not required:
        return None
    if not isinstance(v, str) or not NAME_RE.match(v):
        raise LabError("schema", f"{etype}: '{field}' must be a name of lower-case letters, digits and hyphens, "
                                 f"starting with a letter (e.g. eigen-checker)")
    return v


def check_init(state, body, by, eid):
    _req(body, "lab_spec_version", "init")
    if version_tuple(body["lab_spec_version"]) > version_tuple(LAB_SPEC_VERSION):
        raise LabError("L29", f"the record was begun under lab record specification {body['lab_spec_version']}, "
                              f"newer than this tool ({LAB_SPEC_VERSION}), which does not know its rules. The "
                              f"record may be valid: read it with a current tool (update the claimset package)")
    _req(body, "working_title", "init")
    _name(body, "study", "init", required=False)
    cont = body.get("continues")
    if cont is not None:                                    # §5.1, from v0.23
        if version_tuple(body["lab_spec_version"]) < RESULTS_FILE_VERSION:
            raise LabError("schema", "init: continues is from lab record v0.23")
        if not (isinstance(cont, dict) and set(cont) <= {"record", "head", "study"}
                and isinstance(cont.get("record"), str) and re.match(r"^https?://\S+$", cont["record"])
                and HASH_RE.match(str(cont.get("head", "")))):
            raise LabError("schema", "init: continues is {record, head, study}: the address of the earlier "
                                     "record's log at a fixed version, the header hash of its last event "
                                     "(sha256:…), and optionally its study's name")
        _name(cont, "study", "init", required=False)


def claimset_event_type(state):
    """The kind of event that names a claimset drawn from this record: `claimset` in records begun under v0.24 or
    later (or whose version is withheld), `paper` in records begun earlier (§5.17)."""
    return "paper" if state.spec_version is not None and state.spec_version < CLAIMSET_EVENT_VERSION else "claimset"


def check_claimset(state, body, by, eid, kind="claimset"):
    """A claimset drawn from the record: its name and the questions it reports (rule L18). The event is `claimset`
    in records begun under v0.24 or later and `paper` in records begun earlier; a record keeps one kind (§5.17)."""
    if state.spec_version is not None and kind != claimset_event_type(state):      # a withheld version: either kind
        raise LabError("schema", f"{kind}: this record was begun under lab record "
                                 f"{'.'.join(map(str, state.spec_version or ()))}, and names a claimset drawn from it in "
                                 f"a '{claimset_event_type(state)}' event (§5.17)")
    name = _name(body, "name", kind)
    qs = _req(body, "questions", kind)
    if not isinstance(qs, list) or not qs:
        raise LabError("schema", f"{kind}: 'questions' must be a non-empty list of question IDs")
    _refs(state, qs, kind, "questions", {"question"})
    sup = state.checking.get("supersedes")
    replaced = state.root(sup) if sup else None
    for root, other in state.claimsets.items():
        if root == replaced:
            continue
        ob = other.get("body") or {}
        if ob.get("name") == name:
            raise LabError("L18", f"{kind}: '{name}' is already the name of {root}; correct that event instead")
        shared = sorted({state.root(q) for q in qs} & {state.root(q) for q in ob.get("questions") or []
                                                      if isinstance(q, str)})
        if shared:
            raise LabError("L18", f"{kind}: {', '.join(shared)} already belong to claimset '{ob.get('name')}' "
                                  f"({root}); a question is reported in one claimset")


def check_paper(state, body, by, eid):
    """The event of records begun before v0.24 that names a claimset drawn from the record (§5.17)."""
    check_claimset(state, body, by, eid, kind="paper")


def check_relocation(state, body, by, eid):
    """The lab moved (and possibly files the record names): from, to, optional study and moved files."""
    for f in ("from", "to"):
        v = _req(body, f, "relocation")
        if not isinstance(v, str) or not v.strip():
            raise LabError("schema", f"relocation: '{f}' must be a path")
    _name(body, "study", "relocation", required=False)
    if body.get("branch") is not None and not (isinstance(body["branch"], str) and body["branch"].startswith("claimset/")):
        raise LabError("schema", "relocation: 'branch' is the study branch the lab now lives on (claimset/<study>)")
    moved = body.get("moved")
    if moved is not None and not (isinstance(moved, list) and all(
            isinstance(m, dict) and isinstance(m.get("from"), str) and isinstance(m.get("to"), str) for m in moved)):
        raise LabError("schema", "relocation: 'moved' must be a list of {from, to} paths")


def check_actor(state, body, by, eid):
    kind = _enum(body, "kind", "actor_kind", "actor")
    _req(body, "name", "actor")
    _enum(body, "record_source", "record_source", "actor", required=False)
    if kind == "agent":
        models = body.get("models")
        if not isinstance(models, list) or not models:
            raise LabError("schema", "actor: an agent needs at least one model {provider, name, version}")
        for m in models:
            if not isinstance(m, dict) or not all(m.get(k) for k in ("provider", "name", "version")):
                raise LabError("schema", "actor: each model needs provider, name and version")
    if body.get("orcid") and not ORCID_RE.match(str(body["orcid"])):
        raise LabError("schema", "actor: orcid must look like 0000-0002-1825-0097")
    if body.get("github") is not None:                      # a contributor without an ORCID iD (§3.7)
        if kind == "agent" or not GITHUB_ACCOUNT_RE.match(str(body["github"])):
            raise LabError("schema", "actor: github is a person's GitHub account name (letters, digits, hyphens)")
    system = body.get("system")
    if system is not None:
        if kind != "agent":
            raise LabError("schema", "actor: system is the harness an agent runs in; only agents have one")
        if not (isinstance(system, dict) and isinstance(system.get("name"), str) and system["name"].strip()
                and set(system) <= {"name", "version", "uri"}
                and all(isinstance(system.get(k), str) and system[k].strip() for k in system)):
            raise LabError("schema", "actor: system is {name, version, uri}: the harness's name, and optionally its "
                                     "version and a link")
    label = body.get("label")
    if label is not None:                                   # as an agent contributor's label (claimset §3.11)
        if kind != "agent":
            raise LabError("schema", "actor: label says what an agent does; only agents have one")
        if not isinstance(label, str) or not 1 <= len(label.strip()) <= _claimset.LABEL_MAX:
            raise LabError("schema", f"actor: label is a text of 1 to {_claimset.LABEL_MAX} characters, e.g. \"drafting\"")
    _check_given(body, "actor", state)
    check_registration(state, body, by, eid)


REGISTRATION_VERSION = (0, 19)


def _check_given(body, what, state=None):
    """`words`: what a person said, as an agent records it (§5.8). A record of v0.60 gives no `given_at` or
    `channel` (L22): the event's own time is when the word was recorded, and the words say the rest."""
    if body.get("words") is not None and (not isinstance(body["words"], str) or not body["words"].strip()):
        raise LabError("schema", f"{what}: words must be the person's reply, as non-empty text")
    if state is not None and state.current:
        for f in ("given_at", "channel"):
            if body.get(f) is not None:
                raise LabError("L22", f"{what}: {f} is not recorded: a person's word is their words (--words), and "
                                      f"the event's time says when it was recorded")
    for f in ("given_at", "channel"):
        if body.get(f) is not None and (not isinstance(body[f], str) or not body[f].strip()):
            raise LabError("schema", f"{what}: {f} must be non-empty text")
    if body.get("given_at") is not None and not re.match(r"^\d{4}-\d{2}-\d{2}(T[0-9:.]+Z?)?$", body["given_at"]):
        raise LabError("schema", f"{what}: given_at is an ISO 8601 date or time (UTC), e.g. 2026-10-29T11:30:00Z")


def check_registration(state, body, by, eid):
    """Rule L28 (records begun under v0.19 or later): an actor is registered by itself, or by an actor already
    registered; an agent registering (or correcting) a person quotes the person's own words."""
    if state.spec_version is not None and state.spec_version < REGISTRATION_VERSION:
        return
    if by == eid:
        if body.get("words") is not None:
            raise LabError("L28", "actor: words record what a person told the agent registering them; an actor "
                                  "registering itself gives none")
        return
    writer = state.latest(by)
    kind = None if writer is None or is_withheld(writer) else writer["body"].get("kind")
    if body.get("kind") == "human" and kind == "agent":
        if not body.get("words"):
            raise LabError("L28", "actor: an agent registers a person only with the person's own words: their reply "
                                  "giving their name (and ORCID iD), verbatim (--words \"…\"); or the person runs "
                                  "`claimset lab actor --kind human` themselves",
                           ask="To add you to the study's record I need your name, and your ORCID iD if you have one, "
                               "in your own words. What are they?")
    elif body.get("words") is not None and kind != "agent":
        raise LabError("L28", "actor: words record what a person told the agent writing the event; a person "
                              "registering someone writes as themselves")


def actor_notes(state, events):
    """What verify says about the record's actors: no person registered yet, and (in records begun before v0.19)
    people who registered themselves before the agent that the lab skill then had type both registrations."""
    actors = [e for e in events if isinstance(e, dict) and e.get("type") == "actor" and not e.get("supersedes")]
    kinds = {e["id"]: (None if is_withheld(e) else (e.get("body") or {}).get("kind")) for e in actors}
    notes = []
    if actors and "human" not in kinds.values() and None not in kinds.values():
        notes.append("the record has no human actor: an agent works alone until the person responsible is "
                     "registered (they run `claimset lab actor --kind human`, or the agent registers them with "
                     "their words); approvals and export's guarantor need one")
    if state.spec_version is not None and state.spec_version < REGISTRATION_VERSION:
        typed = sorted({e["by"] for e in actors if kinds.get(e["id"]) == "agent" and kinds.get(e.get("by")) == "human"
                        and any(a["id"] == e["by"] and a.get("by") == a["id"] for a in actors)})
        if typed:
            notes.append(f"human actors {', '.join(typed)} registered themselves and then the agent, as the lab skill "
                         f"before v0.19 had the agent type both; the record cannot tell who typed them")
    return notes


def _before_v025(state, body, etype, fields):
    """Refuse fields from lab record v0.25 in a record begun under an earlier version."""
    if state.spec_version is not None and state.spec_version < STAGES_VERSION:
        for f in fields:
            if body.get(f) is not None:
                raise LabError("schema", f"{etype}: {f} is from lab record v0.25; this record was begun under an "
                                         f"earlier version")
        return True
    return False


def stage_moves(state, qid, upto=None):
    """The visible `stage` events that moved the question `qid` (any version of it), in order; with `upto` (a
    position in the log), only those written at or before it."""
    root = state.root(qid)
    out = []
    for e in state.events:
        if not isinstance(e, dict) or e.get("type") != "stage" or is_withheld(e):
            continue
        if upto is not None and state.pos.get(e.get("id"), 0) > upto:
            continue
        q = e["body"].get("question") if isinstance(e.get("body"), dict) else None
        if isinstance(q, str) and state.get(q) is not None and state.root(q) == root:
            out.append(e)
    return out


def question_stage(state, qid, upto=None):
    """The stage of a question (§5.3, L38): `confirmation` once a `stage` event moved it, otherwise the stage it
    began in (`exploration` when the record gives none). None when the question is withheld or unknown. With `upto`
    (a position in the log), the stage it was in then."""
    if stage_moves(state, qid, upto):
        return "confirmation"
    first = state.get(state.root(qid)) if isinstance(qid, str) else None
    if first is None or is_withheld(first) or first.get("type") != "question":
        return None
    latest = state.latest(qid)
    stage = latest["body"].get("stage") if not is_withheld(latest) else first["body"].get("stage")
    return stage if stage in ENUM["stage"] else "exploration"


def exploratory_inputs(state):
    """{hash: run ID} of the files the visible exploratory runs declared as input data (L41)."""
    out = {}
    for e in state.events:
        if isinstance(e, dict) and e.get("type") == "run" and not is_withheld(e) \
                and isinstance(e.get("body"), dict) and e["body"].get("label") == "exploratory":
            for d in e["body"].get("data") or []:
                if isinstance(d, dict) and isinstance(d.get("hash"), str):
                    out.setdefault(d["hash"], e["id"])
    return out


def held_out(state):
    """{hash: question root} of the files the questions hold out of their exploration (§5.3, L41): the latest visible
    version of each question."""
    out = {}
    for e in state.events:
        if not isinstance(e, dict) or e.get("type") != "question" or e.get("id") in state.superseded_by \
                or is_withheld(e) or not isinstance(e.get("body"), dict):
            continue
        for d in e["body"].get("holdout") or []:
            if isinstance(d, dict) and isinstance(d.get("hash"), str):
                out.setdefault(d["hash"], state.root(e["id"]))
    return out


def spent_holdouts(state):
    """{hash: [plan roots]} of the files a question holds out that are **spent** (§5.3, as amended on 2026-12-10):
    some confirmatory or estimation plan that declares the file (`data`, `holdout`) or whose confirmatory runs read
    it is decided, and every such plan is decided or void. The plans listed are the decided ones, in log order."""
    held = held_out(state)
    if not held:
        return {}
    users = {}
    for e in state.events:
        if not isinstance(e, dict) or is_withheld(e) or not isinstance(e.get("body"), dict):
            continue
        b = e["body"]
        if e.get("type") == "plan" and b.get("kind") in PLANNED_KINDS:
            for f in ("holdout", "data"):
                for d in b.get(f) or []:
                    if isinstance(d, dict) and d.get("hash") in held:
                        users.setdefault(d["hash"], set()).add(state.root(e["id"]))
        elif e.get("type") == "run" and b.get("label") == "confirmatory" and isinstance(b.get("plan"), str) \
                and state.get(b["plan"]) is not None:
            for d in b.get("data") or []:
                if isinstance(d, dict) and d.get("hash") in held:
                    users.setdefault(d["hash"], set()).add(state.root(b["plan"]))
    voids = void_decisions(state)
    out = {}
    for h, roots in users.items():
        decided = [r for r in roots if state.deciding_runs(r)]
        if decided and all(r in voids or state.deciding_runs(r) for r in roots):
            out[h] = sorted(decided, key=lambda r: state.pos.get(r, 0))
    return out


def spent_note(state, data):
    """What the tool says before an exploratory run that reads a spent hold-out (§5.3, as amended on 2026-12-10): ""
    when it reads none."""
    held, spent, seen = held_out(state), spent_holdouts(state), exploratory_inputs(state)
    out = []
    for d in data or []:
        h = d.get("hash") if isinstance(d, dict) else None
        if h in held and h in spent:
            plans = ", ".join(state.label(r) for r in spent[h])
            text = (f"exploration on a spent hold-out: {d.get('path')} was held out of {state.label(held[h])} and "
                    f"was the test set of {plans}, now decided.")
            if h not in seen:
                text += (f" From this run on, no confirmatory run reads it (L41): not a new test, and not a repeat of "
                         f"{plans} if a defect is found in it later.")
            out.append(text)
    return " ".join(out)


def _check_files(body, field, etype):
    """A list of {path, hash}, non-empty."""
    v = body.get(field)
    if not isinstance(v, list) or not v:
        raise LabError("schema", f"{etype}: {field} must be a non-empty list of {{path, hash}}")
    for d in v:
        if not isinstance(d, dict) or not isinstance(d.get("path"), str) or not d["path"].strip() \
                or not HASH_RE.match(str(d.get("hash", ""))):
            raise LabError("schema", f"{etype}: each {field} entry needs a path and a sha256 hash")
    return v


def check_question(state, body, by, eid):
    _req(body, "text", "question")
    if _before_v025(state, body, "question", ("stage", "holdout")):
        return
    stage = _enum(body, "stage", "stage", "question", required=False)
    if stage is None and state.v025:
        raise LabError("L38", "question: give the stage it begins in (--stage exploration|confirmation): "
                              "exploration, unless the study already holds a basis for a hypothesis on it (the "
                              "literature, a theory, the supervisor, the brief, a review comment)")
    sup = state.checking.get("supersedes")
    if stage is not None and isinstance(sup, str) and state.get(sup) is not None:
        now = question_stage(state, sup)
        if now is not None and stage != now:
            raise LabError("L38", f"question: {state.root(sup)} is in {now}, and a correction keeps the stage its "
                                  f"question is in; a question moves to confirmation by a stage event (`claimset lab "
                                  f"stage`), and never back")
    check_question_word(state, body, by, stage)
    if body.get("holdout") is not None:
        read = exploratory_inputs(state)
        kept = set()                            # a correction keeps what its question already held out
        if isinstance(sup, str) and state.get(sup) is not None and not is_withheld(state.get(sup)):
            kept = {d.get("hash") for d in state.get(sup)["body"].get("holdout") or [] if isinstance(d, dict)}
        for d in _check_files(body, "holdout", "question"):
            if d["hash"] in read and d["hash"] not in kept:
                raise LabError("L41", f"question: {d['path']} was read by exploratory run {read[d['hash']]}; data "
                                      f"the exploration has seen cannot be held out of it")


QUESTION_FIELDS = ("text", "stage", "holdout", "on_behalf_of", "words", "unconfirmed")


def check_question_word(state, body, by, stage):
    """Rule L48 (§5.3): the stage a question begins in is the choice of the person who supervises. When the question
    says how it was chosen, that is their word (a human actor's, or an agent's `on_behalf_of` with `words`) or
    `unconfirmed: true`, which only a question in exploration may give. A question that says neither is asked for
    it by `claimset lab next` until it is recorded or the first run is made."""
    given = [f for f in ("on_behalf_of", "words", "unconfirmed") if body.get(f) is not None]
    if not given:
        return
    if not state.current:
        raise LabError("schema", f"question: {', '.join(given)} are from lab record v0.60; this record was begun "
                                 f"under an earlier version")
    unconfirmed = body.get("unconfirmed")
    if unconfirmed is not None and unconfirmed is not True:
        raise LabError("L48", "question: unconfirmed is true, or left out")
    actor = state.latest(by)
    human = actor is not None and not is_withheld(actor) and actor["body"].get("kind") == "human"
    if unconfirmed:
        if body.get("on_behalf_of") is not None or body.get("words") is not None or human:
            raise LabError("L48", "question: unconfirmed says nobody chose the stage; a person's choice is recorded "
                                  "with their words instead")
        if stage != "exploration":
            raise LabError("L48", "question: a question whose stage nobody confirmed begins in exploration; moving "
                                  "it to confirmation is the supervisor's decision (claimset lab stage)")
        return
    try:
        _persons_word(state, body, by, "L48", "question", "the choice of the stage", ask=ASK_FIRST_STAGE)
    except LabError as exc:
        raise LabError("L48", exc.message + ". If nobody answers, record the question with --unconfirmed: it then "
                                            "begins in exploration, and the record says the choice was not "
                                            "confirmed", ask=exc.ask) from None


def stage_gaps(state, q):
    """What stands in the way of moving a question to confirmation (L38): it is in exploration, and moves once."""
    moved = stage_moves(state, q)
    if moved:
        return [Gap("L38", f"stage: {state.root(q)} was already moved to confirmation by {moved[0]['id']}", "moved",
                    about=state.root(q))]
    if question_stage(state, q) == "confirmation":
        return [Gap("L38", f"stage: {state.root(q)} began in confirmation; only a question in exploration moves",
                    "moved", about=state.root(q))]
    return []


def check_stage(state, body, by, eid):
    """Rule L38: a `stage` event moves a question in exploration to confirmation, once, by a person's word."""
    if state.spec_version is not None and state.spec_version < STAGES_VERSION:
        raise LabError("schema", "stage: stage events are from lab record v0.25; this record was begun under an "
                                 "earlier version")
    q = _ref(state, _req(body, "question", "stage"), "stage", "question", {"question"})
    if body.get("to") != "confirmation":
        raise LabError("L38", "stage: a question moves only to confirmation (to: confirmation)")
    if body.get("summary") is not None and (not isinstance(body["summary"], str) or not body["summary"].strip()):
        raise LabError("schema", "stage: summary must be non-empty text")
    if state.checking.get("supersedes") is not None:
        raise LabError("L38", "stage: a stage event is not corrected; a question moves once, and never back")
    refuse(stage_gaps(state, q))
    _persons_word(state, body, by, "L38", "stage", "stage events", ask=ASK_STAGE)


def check_term(state, body, by, eid):
    _req(body, "term", "term")
    src = body.get("source")
    if src is not None and (not isinstance(src, str) or not src.strip()):
        raise LabError("schema", "term: source must be non-empty text (a reference, identifier or citation)")
    check_entry_id(state, src, "term: source")
    if cited_capture(state, src) == "D":
        # a definition of an entry, as published (§5.19, L42): its words are the captured source's
        if body.get("definition") is not None:
            raise LabError("L42", f"term: {src} holds the definition as the entry publishes it; give no definition "
                                  f"of your own (a term that adapts it is defined in your words, its source the "
                                  f"entry's ID)")
    else:
        _req(body, "definition", "term")
    kind = _enum(body, "kind", "term_kind", "term")
    check_search(state, body, "term")
    if body.get("code") is not None:
        if not state.legacy:
            raise LabError("schema", "term: a code's criteria are the qualitative extension's since lab record "
                                     "v0.20: ext.qualitative.code (`claimset lab term … --include` writes them)")
        from .qualitative import check_code
        check_code(body["code"], kind)
    broader = body.get("broader")
    if broader is not None:
        if not isinstance(broader, list) or not broader:
            raise LabError("schema", "term: broader must be a list of term IDs")
        for t in broader:
            e = state.get(t) if isinstance(t, str) else None
            if e is None or e["type"] != "term":
                raise LabError("L21", f"term: broader names {t!r}, which is not a term recorded earlier")
            if eid is not None and state.root(t) == state.root(eid):
                raise LabError("schema", "term: a term is not broader than itself")


#: A claim or definition of an entry named by its global ID, with or without its version (§5.20, L42).
ENTRY_ITEM_RE = re.compile(rf"^{_claimset.CLAIMSET_ID}(?:@v[1-9]\d*)?#[CD][1-9]\d*$")


def check_entry_id(state, value, where):
    """L42 (records begun under v0.25 or later): a claim or definition of an entry is named by its versioned global ID,
    the version the study read (claimset §3.15)."""
    v = value.strip() if isinstance(value, str) else value
    if state.v025 and isinstance(v, str) and ENTRY_ITEM_RE.match(v) and not _claimset.cited_label(v):
        raise LabError("L42", f"{where}: {v} names a claim or definition of an entry without its version: name the "
                              f"version you read, {v.split('#')[0]}@v<n>#{v.split('#')[1]} (claimset search --cite "
                              f"shows it)")


def cited_capture(state, ref):
    """The kind of entry item a source event of the record captured (`C` a claim, `D` a definition, §5.20), or None
    when `ref` names no such source."""
    e = state.get(ref) if isinstance(ref, str) else None
    if e is None or e["type"] != "source":
        return None
    m = _claimset.CITED_TARGET_RE.match(str(state.latest(e["id"])["body"].get("uri") or ""))
    return m["kind"] if m else None


#: How a search of EntryLib is recorded on a hypothesis or a term (§5.4, L43).
SEARCH_FIELDS = {"by", "at", "query", "matches", "unreachable"}


def check_search(state, body, etype):
    """L43: a hypothesis's or term's `search`, when present: {by, at, query, matches, unreachable}."""
    s_ = body.get("search")
    if s_ is None:
        return
    if not isinstance(s_, dict) or set(s_) - SEARCH_FIELDS:
        raise LabError("L43", f"{etype}: search is {{by, at, query, matches, unreachable}}: how EntryLib was "
                              f"searched for what it states")
    if s_.get("by") not in ("tool", "person"):
        raise LabError("L43", f"{etype}: search.by is tool (the tool searched) or person (a person searched by hand)")
    if not (isinstance(s_.get("at"), str) and AT_RE.match(s_["at"])):
        raise LabError("L43", f"{etype}: search.at is a UTC time (YYYY-MM-DDTHH:MM:SSZ)")
    if not (isinstance(s_.get("query"), str) and s_["query"].strip()):
        raise LabError("L43", f"{etype}: search.query is the words searched for")
    if "unreachable" in s_:
        if s_["by"] != "tool" or not (isinstance(s_["unreachable"], str) and s_["unreachable"].strip()) \
                or "matches" in s_:
            raise LabError("L43", f"{etype}: search.unreachable says why the tool could not search, without "
                                  f"matches")
    matches = s_.get("matches", [])
    if not isinstance(matches, list) or not all(isinstance(m, str) and _claimset.cited_label(m) for m in matches):
        raise LabError("L43", f"{etype}: search.matches lists the versioned IDs of the claims or definitions found "
                              f"(entrylib:2026.000013@v6#C4)")


def searched(state, hypothesis_id):
    """Whether EntryLib was searched for a hypothesis, at any version of it (L43): by the tool, which reached it, or
    by a person."""
    for v in [x for x in state.events if x["type"] == "hypothesis" and state.root(x["id"]) == state.root(
            hypothesis_id)]:
        s_ = v["body"].get("search")
        if isinstance(s_, dict) and "unreachable" not in s_:
            return True
    return False


def _term_marks(state, text, etype):
    """The term IDs marked in a text ([[TM3:…]]); each must name a term event (L21)."""
    marks = TERM_MARK_RE.findall(text) if isinstance(text, str) else []
    for m in marks:
        e = state.get(m)
        if e is None or e["type"] != "term":
            raise LabError("L21", f"{etype}: [[{m}:…]] does not name a term recorded earlier")
    return set(marks)


def check_about(state, about, statement, etype="hypothesis"):
    """A hypothesis's `about` (L21; claimset §3.3.5): slots of term IDs or text, every term ID marked."""
    if not isinstance(about, dict):
        raise LabError("schema", f"{etype}: about must be an object {{subject, relation, object, comparator, "
                                 f"conditions}}")
    extra = set(about) - set(ABOUT_SLOTS)
    if extra:
        raise LabError("schema", f"{etype}: about has only {', '.join(ABOUT_SLOTS)}, not {sorted(extra)}")
    for f in ("subject", "relation"):
        if not isinstance(about.get(f), str) or not about[f].strip():
            raise LabError("schema", f"{etype}: about.{f} must be non-empty text or a term ID")
    if TERM_ID_RE.match(about["relation"].strip()):
        raise LabError("schema", f"{etype}: about.relation is text, what is asserted of the subject; never an ID")
    values = [about["subject"]]
    for f in ("object", "comparator"):
        v = about.get(f)
        if v is None:
            continue
        if f == "object" and isinstance(v, list) and v and all(isinstance(x, str) and x.strip() for x in v):
            values += v
        elif isinstance(v, str) and v.strip():
            values.append(v)
        else:
            raise LabError("schema", f"{etype}: about.{f} must be null, a term ID or text"
                                     + (", or a list of variable term IDs" if f == "object" else ""))
    conds = about.get("conditions", [])
    if not isinstance(conds, list) or not all(isinstance(x, str) and x.strip() for x in conds):
        raise LabError("schema", f"{etype}: about.conditions must be a list of term IDs or texts")
    values += conds
    marked = _term_marks(state, statement, etype)
    if isinstance(about.get("object"), list):
        for x in about["object"]:
            e = state.latest(x) if TERM_ID_RE.match(x) else None
            if e is None or e["type"] != "term" or (not is_withheld(e) and RENAMED_KINDS.get(e["body"].get("kind"), e["body"].get("kind")) != "variable"):
                raise LabError("L21", f"{etype}: a list in about.object holds only terms of kind variable")
    for v in values:
        v = v.strip()
        if TERM_ID_RE.match(v):
            _ref(state, v, etype, "about", {"term"})
            if v not in marked:
                raise LabError("L21", f"{etype}: {v} is named in about but not marked in the statement "
                                      f"([[{v}:term]])")


def check_hypothesis(state, body, by, eid):
    _req(body, "statement", "hypothesis")
    if body.get("about") is not None:
        check_about(state, body["about"], body["statement"])
    else:
        _term_marks(state, body["statement"], "hypothesis")
    _ref(state, _req(body, "question", "hypothesis"), "hypothesis", "question", {"question"})
    origin = _enum(body, "origin", "origin", "hypothesis")
    prompted = body.get("prompted_by") or []
    if origin == "from_exploration" and not prompted:
        raise LabError("schema", "hypothesis: a hypothesis from exploration names what suggested it (--prompted-by "
                                 "<the run or result>)")
    _refs(state, prompted, "hypothesis", "prompted_by")
    check_search(state, body, "hypothesis")
    independence = body.get("independence")
    if independence is not None and (not isinstance(independence, str) or not independence.strip()):
        raise LabError("schema", "hypothesis: independence must be non-empty text")
    basis = body.get("basis")
    staged = not _before_v025(state, body, "hypothesis", ("basis",))
    if staged and basis is not None:
        check_basis(state, basis, origin)
    rests_elsewhere = isinstance(basis, dict) and basis.get("kind") not in (None, "exploration")
    if state.v022 and origin != "from_exploration" and independence is None and not rests_elsewhere:
        runs = runs_before_hypothesis(state)
        if runs:
            shown = ", ".join(runs[:5]) + (", …" if len(runs) > 5 else "")
            raise LabError("L31", f"hypothesis: runs were made before it ({shown}). Say where it comes from: "
                                  f"from them ({'--basis exploration' if state.v025 else '--from-exploration'} "
                                  f"--prompted-by <the run or result that suggested it>), or, if it does not rest "
                                  f"on them, what it rests on instead "
                                  + ("(--basis literature|theory|supervisor|brief|review|other, with --basis-ref or "
                                     "--basis-text)" if state.v025 else
                                     "and why the runs did not shape it (--independence \"…\")"))
    if staged and basis is None and state.v025 and question_stage(state, body["question"]) == "confirmation":
        raise LabError("L40", f"hypothesis: {state.root(body['question'])} is in confirmation, so the hypothesis "
                              f"says what it rests on: --basis literature|theory|supervisor|brief|review|"
                              f"exploration|other, with --basis-ref (where) or --basis-text (what)")


def is_record_id(state, ref):
    """Whether `ref` has the form of an ID of this record (an event type's prefix and a number, §4.2)."""
    m = ID_RE.match(ref) if isinstance(ref, str) else None
    return bool(m) and m.group(2) in set(PREFIX.values())


def derive_origin(state, etype, body):
    """Lab record v0.25: where a hypothesis comes from is said once, by `basis.kind`; the tool writes `origin` from it
    (§5.4): `from_exploration` for a basis of kind exploration, `a_priori` for any other. A body that gives only
    `origin: from_exploration` gets the basis it implies. Records begun before v0.25 keep `origin` as given."""
    if etype != "hypothesis" or not isinstance(body, dict) or \
            (state.spec_version is not None and state.spec_version < STAGES_VERSION):
        return body
    basis = body.get("basis")
    if isinstance(basis, dict) and basis.get("kind") in ENUM["basis"]:
        body = dict(body, origin="from_exploration" if basis["kind"] == "exploration" else "a_priori")
    elif basis is None and body.get("origin") == "from_exploration":
        body = dict(body, basis={"kind": "exploration"})
    return body


def check_basis(state, basis, origin, what="hypothesis"):
    """What a hypothesis rests on (§5.4, L40): {kind, ref, text, obtained}; a decision's design choice (§5.11, L47)
    rests on the same, `what` naming it in messages."""
    rule = "L40" if what == "hypothesis" else "L47"
    if not isinstance(basis, dict) or not basis or set(basis) - {"kind", "ref", "text", "obtained"}:
        raise LabError(rule, f"{what}: basis is {{kind, ref, text, obtained}}: what the {what} rests on")
    if basis.get("kind") not in ENUM["basis"]:
        raise LabError(rule, f"{what}: basis.kind is one of {', '.join(sorted(ENUM['basis']))}, not "
                             f"{basis.get('kind')!r}")
    for f in ("ref", "text"):
        if f in basis and (not isinstance(basis[f], str) or not basis[f].strip()):
            raise LabError(rule, f"{what}: basis.{f} must be non-empty text")
    if basis["kind"] == "other" and "text" not in basis:
        raise LabError(rule, f"{what}: a basis of kind other says in words what the {what} rests on "
                             f"(--basis-text)")
    ref = basis.get("ref")
    if is_record_id(state, ref) and state.get(ref) is None:
        raise LabError(rule, f"{what}: basis.ref names {ref}, which is not an earlier event of the record")
    check_entry_id(state, ref, f"{what}: basis.ref")
    if "obtained" in basis:
        check_obtained(state, basis)


def check_obtained(state, basis):
    """A basis whose result was obtained before the record (§5.4, from v0.26): `obtained: true` (the result the
    hypothesis states), or `"special_case"` (from v0.26 as amended on 2026-12-10: a result the hypothesis contains as
    a special case, the hypothesis stating it under wider conditions), with a `ref` naming where, so that export can
    relate the claim to it (claimset §3.7, `replicates` or `extends`): a captured source (a claim of an entry, or a
    work), a claim of an entry by its versioned ID, or a DOI. A result the study's own exploration obtained is a basis
    of kind exploration."""
    if basis.get("obtained") not in OBTAINED:
        raise LabError("L40", "hypothesis: basis.obtained is true (the result the hypothesis states was obtained "
                              "before), \"special_case\" (a result it contains as a special case), or left out")
    if basis.get("kind") == "exploration":
        raise LabError("L40", "hypothesis: a result the study's own exploration obtained is a basis of kind "
                              "exploration, without --obtained; --obtained is for a result obtained before the "
                              "record, by another study or in a publication")
    ref = basis.get("ref")
    if not isinstance(ref, str) or not ref.strip():
        raise LabError("L40", "hypothesis: a result obtained before says where (--basis-ref): the source that "
                              "captured it (claimset lab capture), a claim of an entry by its versioned ID, or a DOI")
    if is_record_id(state, ref) and (state.get(ref) or {}).get("type") != "source":
        raise LabError("L40", f"hypothesis: a result obtained before is named where it was obtained, a captured "
                              f"source, not {ref}; a result of this record's exploration is a basis of kind "
                              f"exploration")


def obtained(hypothesis):
    """Whether a hypothesis restates a result obtained before the record (§5.4, `basis.obtained`, from v0.26)."""
    b = hypothesis["body"].get("basis") if isinstance(hypothesis, dict) and isinstance(hypothesis.get("body"), dict) \
        else None
    return isinstance(b, dict) and any(b.get("obtained") is v for v in OBTAINED)


#: The values of `basis.obtained` (§5.4): the result the hypothesis states was obtained before the record (true), or
#: a result it contains as a special case ("special_case", from v0.26 as amended on 2026-12-10).
OBTAINED = (True, "special_case")


def runs_before_hypothesis(state):
    """Rule L31: the runs recorded before the hypothesis being written, when it is new or corrects a hypothesis
    first written after a run; [] for a correction of a hypothesis first written before any run."""
    runs = [e for e in state.events if isinstance(e, dict) and e.get("type") == "run"]
    if not runs:
        return []
    sup = state.checking.get("supersedes")
    if isinstance(sup, str) and state.get(sup) is not None:
        first = state.pos.get(state.root(sup), -1)
        if all(state.pos.get(r["id"], 0) > first for r in runs):
            return []
    return [r["id"] for r in runs]


def check_status(state, body, by, eid):
    target = _ref(state, _req(body, "target", "status"), "status", "target", {"hypothesis"})
    to = _enum(body, "to", "status_to", "status")
    rationale = body.get("rationale")
    if not isinstance(rationale, str) or not rationale.strip():
        raise LabError("L7", "status: a rationale is required for every status change")
    evidence = body.get("evidence") or []
    _refs(state, evidence, "status", "evidence")
    proved = body.get("proof") is not None
    if proved:
        check_proof(state, body, target, to)
        _check_behalf(state, body, by, "status")
    elif body.get("on_behalf_of") is not None or body.get("words") is not None:
        raise LabError("schema", "status: on_behalf_of and words say whose proof a status records (--proof)")
    if to in ("supported", "not_supported", "inconclusive") and not evidence and not proved:
        raise LabError("L7", f"status: '{to}' requires evidence (run, result or other event IDs)")
    if to == "revised":
        _ref(state, _req(body, "revised_to", "status"), "status", "revised_to", {"hypothesis"})
    if body.get("rule") is not None:
        _enum(body, "rule", "status_rule", "status")
    if body.get("plan") is not None:
        _ref(state, body["plan"], "status", "plan", {"plan"})
    if state.strict:
        _check_verdict(state, body, target, to, evidence)
    if to == "supported" and not proved:        # a proof does not rest on the examples that suggested the statement
        hyp = state.latest(target)
        prompted = set(hyp["body"].get("prompted_by") or []) if not is_withheld(hyp) else set()
        prompted_runs = {p for p in prompted if state.type_of(p) == "run"}
        for e in evidence:
            if e in prompted:
                raise LabError("L6", f"status: {e} suggested hypothesis {target} and cannot also confirm it; "
                                     f"confirm it with a new run", ask=ASK_L6)
            ev = state.get(e)
            if ev and result_run(ev) in prompted_runs:
                raise LabError("L6", f"status: {e} comes from run {result_run(ev)}, which suggested "
                                     f"hypothesis {target}; confirm it with a new run", ask=ASK_L6)


def check_proof(state, body, target, to):
    """Rule L50: a status that decides its hypothesis by a proof (§5.5, *Proofs*). The proof has the form of the
    claimset's formal evidence (claimset §3.5): a foundation, and steps or a machine-checkable artefact."""
    proof = body["proof"]
    if state.spec_version is not None and state.spec_version < PROOF_VERSION:
        raise LabError("schema", "status: `proof` is from lab record v0.61; this record was begun under an earlier "
                                 "version, where a proof is a plan whose rule has framework formal")
    if not isinstance(proof, dict):
        raise LabError("schema", "status: 'proof' must be an object {foundation, steps} or {foundation, "
                                 "proof_artefact, checker}")
    extra = sorted(set(proof) - set(PROOF_FIELDS))
    if extra:
        raise LabError("schema", f"status: proof has no field {', '.join(extra)}; its fields are "
                                 f"{', '.join(PROOF_FIELDS)}")
    if to not in ("supported", "not_supported"):
        raise LabError("L50", f"status: a proof decides its hypothesis: supported (proved) or not_supported "
                              f"(refuted), not '{to}'")
    if body.get("plan") is not None:
        raise LabError("L50", "status: a status with a proof names no plan: a proof is not a planned test")
    voids = void_decisions(state)
    planned = sorted(r for r in state.committed_plans(target) if r not in voids)
    if planned:
        raise LabError("L50", f"status: {target} is tested by {', '.join(planned)}, so that plan's verdict decides "
                              f"it; a proof decides a hypothesis that no plan names")
    if not isinstance(proof.get("foundation"), str) or not proof["foundation"].strip():
        raise LabError("L50", "status: a proof names its foundation, the standard system it works in (ZFC, "
                              "Kolmogorov probability axioms, Lean 4 / dependent type theory)")
    steps, artefact = proof.get("steps"), proof.get("proof_artefact")
    if not steps and not artefact:
        raise LabError("L50", "status: a proof gives its steps, or a machine-checkable proof (proof_artefact, with "
                              "its checker)")
    if steps is not None:
        if not isinstance(steps, list) or not all(isinstance(s, dict) for s in steps):
            raise LabError("schema", "status: proof.steps must be a list of {id, statement, by, rule}")
        seen = set()
        for i, s in enumerate(steps, 1):
            missing = [f for f in ("id", "statement", "by", "rule") if not s.get(f) and not (f == "by" and f in s)]
            if missing or not all(isinstance(s.get(f), str) for f in ("id", "statement", "rule")) \
                    or not isinstance(s.get("by"), list):
                raise LabError("L50", f"status: proof step {i} needs an id, a statement, a rule and `by`, the list "
                                      f"of what it rests on" + (f" (missing: {', '.join(missing)})" if missing else ""))
            if s["id"] in seen:
                raise LabError("L50", f"status: two proof steps are called '{s['id']}'")
            for b in s["by"]:
                if isinstance(b, str) and b in seen:
                    continue
                e = state.get(b) if isinstance(b, str) else None
                if e is None or e["type"] not in STEP_RESTS_ON:
                    raise LabError("L50", f"status: proof step '{s['id']}' rests on '{b}', which is neither an "
                                          f"earlier step nor an assumption, term, hypothesis or captured source of "
                                          f"the record")
            seen.add(s["id"])
    if artefact is not None:
        a = state.latest(_ref(state, artefact, "status", "proof.proof_artefact", {"artefact"}))
        if not is_withheld(a) and a["body"].get("kind") != "proof":
            raise LabError("L50", f"status: proof_artefact {artefact} is an artefact of kind "
                                  f"'{a['body'].get('kind')}'; a machine-checkable proof is of kind proof")
        if not isinstance(proof.get("checker"), str) or not proof["checker"].strip():
            raise LabError("L50", "status: a machine-checkable proof names its checker (the proof assistant and its "
                                  "version)")
    if proof.get("source") is not None:
        _ref(state, proof["source"], "status", "proof.source", {"source"})


def check_no_formal_plan(state, body, hyps):
    """Rule L50, the plan's part: in a record begun under v0.61 or later no plan decides by a rule of framework
    `formal`; a proof is recorded on the status that decides the hypothesis."""
    d = body.get("decision")
    if state.spec_version is None or state.spec_version < PROOF_VERSION or not isinstance(d, dict):
        return
    frameworks = {d.get("framework")} | {_decision.effective(d, h, state.same_hypothesis).get("framework")
                                         for h in hyps or [] if isinstance(h, str)}
    if "formal" in frameworks:
        raise LabError("L50", "plan: a proof is not a planned test. State the result (`claimset lab hypothesis`), "
                              "and record its proof on the status that decides it: `claimset lab status H… "
                              "supported --proof proof.json --why \"…\"`; then have it checked (`claimset lab "
                              "check`)")


def run_gaps(state, plan_id, version=None):
    """What stands in the way of a confirmatory run under a plan (L5, L16, L45, L23), in the order the rules are
    read. `version`: the plan version the run names; the latest when none."""
    plan = state.get(version) if version is not None else state.latest(plan_id)
    if plan is None or is_withheld(plan):
        return []       # the plan's kind is withheld (§8); the run was checked when it was written
    if plan["body"].get("kind") not in PLANNED_KINDS:
        return [Gap("L5", f"run: {plan_id} is not a confirmatory or estimation plan, so the run is exploratory",
                    "exploratory", about=plan_id)]
    out = []
    if state.strict:
        out += _confirmatory_run_gaps(state, plan_id)
    if plan["body"].get("requires_approval") and not plan_approved(state, plan["id"]):
        out.append(Gap("L23", f"run: plan {plan['id']} requires approval and has none since it was written: ask "
                              f"the supervisor, wait for their answer, and record it (`claimset lab approve "
                              f"{state.root(plan['id'])} --on-behalf-of … --words \"…\"`)", "approval",
                       ask=ASK_APPROVAL, about=plan["id"]))
    return out


def _confirmatory_run_gaps(state, plan_id):
    """Rules L16 and L45 for a new confirmatory run under a plan."""
    if state.owner is not None and not state.root(plan_id).startswith(state.owner + "."):
        return [Gap("L16", f"run: a confirmatory run in the agent log of {state.owner} is made under a plan "
                           f"written in that log; {plan_id} is not", "own_plan", about=plan_id)]
    voids = void_decisions(state)
    if state.root(plan_id) in voids:
        return [Gap("L16", f"run: plan {plan_id} is void ({voids[state.root(plan_id)]['id']}); its repeat "
                           f"{voids[state.root(plan_id)]['body']['void'].get('repeated_by')} is run instead",
                    "void", about=plan_id)]
    stopped = state.stopped_runs(plan_id)
    if stopped and state.v027 and not state.deciding_runs(plan_id):
        names = ", ".join(r["id"] for r in stopped)
        return [Gap("L45", f"run: deciding run {names} of plan {plan_id} failed without writing a result, so the "
                           f"plan could be decided only with that result missing. Repeat it instead: record what "
                           f"went wrong (claimset lab deviate --plan {plan_id} --run {stopped[0]['id']} --text … --reason …), plan "
                           f"the repeat (claimset lab plan --repeat-of {plan_id} …), make its runs, and make "
                           f"{plan_id} void on the supervisor's word (claimset lab void {plan_id} --repeated-by PL… "
                           f"--defect DV… --why …)", "repeat",
                    ask=f"A planned run of {plan_id} failed before it wrote any result, so nothing about the "
                        f"outcome was seen. Shall I record the defect, fix it and repeat the plan, and make "
                        f"{plan_id} void once the repeat is done? I need your word for the void.", about=plan_id)]
    d = state.deciding_runs(plan_id)
    if d:
        return [Gap("L16", f"run: plan {plan_id} already has its deciding runs "
                           f"({', '.join(r['id'] for r in d[1])}); to test again, write a new plan, or "
                           f"run it as exploratory", "decided",
                    ask="This planned test has already been run, and a planned test gets one attempt. Shall I plan "
                        "a new test on new data, or run this again only as exploration, which cannot confirm the "
                        "hypothesis?", about=plan_id)]
    return []


# A review comment's global ID (revision spec §2.2), named by plans that run its resolution test (§5.7.7)
COMMENT_ID_RE = re.compile(r"^\S+@v[1-9]\d*/RV[1-9]\d*\.c[1-9]\d*$")

#: The core's test flags, in the order they are reported (their meanings: claimset §3.3.3).
FLAGS = ("code_changed_after_plan", "holdout_used_elsewhere", "reproduces_prompting_result", "sources_captured_after_plan",
         "diagnostic_missing", "exploration_data_reused", "obtained_data_reused")
assert set(FLAGS) == _C["test_flag"]


def record_paths(state, lab):
    """The paths the record identifies as itself in the code repository (§5.7.5): its folder now, and the folders
    its relocations moved it from and, for a move within the code repository, to (`lab move`; an adoption's `to`
    is on the study branch). The code moved with it (`moved`) is code, and is not among them."""
    from .layout import repo_top
    paths = []
    tops = [t for t in (repo_top(lab.root),) if t]
    if tops and repo_top(tops[0].parent):
        tops.append(repo_top(tops[0].parent))                   # a study checkout inside the code checkout
    for top in tops:
        try:
            paths.append(Path(lab.root).resolve().relative_to(Path(top).resolve()).as_posix())
        except ValueError:
            pass
    for body in state.relocations:
        for key in ("from", "to"):
            if key == "to" and body.get("branch"):
                continue
            if isinstance(body.get(key), str) and body[key].strip().strip("/") not in ("", "."):
                paths.append(body[key].strip().strip("/"))
    return list(dict.fromkeys(p for p in paths if p not in ("", ".")))


def code_changed(state, lab, before, after):
    """Whether files other than the record's own differ between two commits of the code (§5.7.5): True or False;
    None when they cannot be compared here (a commit this repository does not have, no git)."""
    if not (isinstance(before, str) and isinstance(after, str) and before and after):
        return None
    from .layout import repo_top
    from .record import git
    tops = [t for t in (repo_top(lab.root),) if t]
    if tops and repo_top(tops[0].parent):
        tops.append(repo_top(tops[0].parent))
    for top in tops:
        try:
            have = all(git(["cat-file", "-e", f"{c}^{{commit}}"], cwd=top, check=False).returncode == 0
                       for c in (before, after))
        except (OSError, LabError):
            continue
        if not have:
            continue
        exclude = [f":(exclude,literal){p}" for p in record_paths(state, lab)]
        out = git(["diff", "--name-only", before, after, "--", "."] + exclude, cwd=top, check=False)
        if out.returncode != 0:
            return None
        return bool(out.stdout.strip())
    return None


def plan_flags(state, plan_version, runs, lab=None, notes=None):
    """Warnings about a decided plan's test (§5.7.5): they do not refuse anything, they are reported. With `lab`,
    a deciding run on another commit than the plan's counts as a change of code only when files other than the
    record's own differ between the two (a record kept in the code checkout commits itself when the plan is
    written); when the commits cannot be compared, the flag stands and `notes` (a list) says why."""
    flags = []
    b = plan_version["body"]
    commit = b.get("code_version")
    visible = [r for r in runs if not is_withheld(r)]
    # a run of an extension's counter runs the tool's own code, whose version it records: the study's analysis code
    # is not what decides it
    analysed = [r for r in visible if not (r["body"].get("parameters") or {}).get("counter")]
    changed = bool(analysed) and (b.get("dirty") or any(r["body"].get("dirty") for r in analysed))
    if analysed and commit is not None and not changed:
        for r in analysed:
            other = r["body"].get("code_version")
            if other == commit:
                continue
            diff = code_changed(state, lab, commit, other) if lab is not None else True
            if diff is None:
                if notes is not None:
                    notes.append(f"{plan_version['id']}: the commit of run {r['id']} ({str(other)[:12]}) could not be "
                                 f"compared with the plan's ({commit[:12]}) in this repository, so "
                                 f"code_changed_after_plan stands")
                diff = True
            if diff:
                changed = True
                break
    if changed:
        flags.append("code_changed_after_plan")
    sealed = {d.get("hash") for d in b.get("holdout") or [] if isinstance(d, dict)}
    deciding = {r["id"] for r in runs}
    if sealed:
        # only runs made before the test's last deciding run could have informed it (errata 2026-12-10); the runs of
        # a plan made void and repeated by this one are named by the void's limitation instead (§5.7.5)
        last = max((state.pos.get(r["id"], 0) for r in runs), default=None)
        voids = void_decisions(state)
        root = state.root(plan_version["id"])
        repeated = {v for v in voids if v != root and root in _repeat_chain(state, v, voids)}
        deciding |= {r["id"] for v in repeated for r in state.plan_runs.get(v, [])}
        for e in state.events:
            body = e.get("body") if isinstance(e, dict) and isinstance(e.get("body"), dict) else {}
            if last is not None and state.pos.get(e.get("id"), 0) >= last:
                break
            if e.get("type") == "run" and e.get("id") not in deciding and not is_withheld(e) and \
                    sealed & {d.get("hash") for d in body.get("data") or [] if isinstance(d, dict)}:
                flags.append("holdout_used_elsewhere")
                break
    if reproduced_results(state, plan_version, runs):
        flags.append("reproduces_prompting_result")
    if sources_after_plan(state, plan_version, runs):
        flags.append("sources_captured_after_plan")
    if missing_diagnostics(state, plan_version, runs):
        flags.append("diagnostic_missing")
    if state.v025 and exploration_reused(state, plan_version, runs):
        flags.append("exploration_data_reused")
    if state.v025 and obtained_reused(state, plan_version):
        flags.append("obtained_data_reused")
    for _name, impl, _mod in state.declared():
        if impl is not None and hasattr(impl, "plan_flags"):
            flags += impl.plan_flags(state, plan_version, runs)
    return flags


def explored(state, hypothesis):
    """Whether the study's own exploration suggested a hypothesis (its basis, or its origin)."""
    if hypothesis is None or is_withheld(hypothesis):
        return False
    b = hypothesis["body"]
    return b.get("origin") == "from_exploration" or (isinstance(b.get("basis"), dict)
                                                     and b["basis"].get("kind") == "exploration")


def exploration_reused(state, plan_version, runs):
    """Flag `exploration_data_reused` (§5.7.5, from v0.25): the plan tests a hypothesis its exploration suggested,
    says no `new_data`, and no deciding run read a file held out from the exploration (by the plan, or by the
    hypothesis's question) that no exploratory run read."""
    b = plan_version["body"]
    if b.get("kind") != "confirmatory" or b.get("new_data"):
        return False
    hyps = [state.latest(h) for h in b.get("hypotheses") or [] if isinstance(h, str) and state.get(h) is not None]
    hyps = [h for h in hyps if explored(state, h)]
    if not hyps:
        return False
    held = {d.get("hash") for d in b.get("holdout") or [] if isinstance(d, dict)}
    questions = {state.root(h["body"]["question"]) for h in hyps
                 if isinstance(h["body"].get("question"), str) and state.get(h["body"]["question"]) is not None}
    held |= {k for k, q in held_out(state).items() if q in questions}
    unseen = held - set(exploratory_inputs(state))
    used = {d.get("hash") for r in runs if not is_withheld(r) for d in r["body"].get("data") or []
            if isinstance(d, dict)}
    return not (used & unseen)


def tested_on_obtained(state, body):
    """The hypotheses a confirmatory plan tests on data whose result was obtained before the record (§5.7.5, L44): a
    hypothesis with `basis.obtained`, decided by a rule that is not formal, by a plan that says no `new_data`."""
    if body.get("kind") != "confirmatory" or body.get("new_data"):
        return []
    d = body.get("decision") if isinstance(body.get("decision"), dict) else {}
    out = []
    for h in body.get("hypotheses") or []:
        hyp = state.latest(h) if isinstance(h, str) and state.get(h) is not None else None
        if hyp is None or is_withheld(hyp) or not obtained(hyp):
            continue
        if _decision.effective(d, h, state.same_hypothesis).get("framework") != "formal":
            out.append(h)
    return out


def obtained_reused(state, plan_version):
    """Flag `obtained_data_reused` (§5.7.5, from v0.26): the plan tests a hypothesis whose result was obtained before
    the record, on data it does not say are new (a record begun under v0.26 refuses such a plan, L44)."""
    return bool(tested_on_obtained(state, plan_version["body"]))


def sources_after_plan(state, plan_version, runs):
    """Sources a deciding run used (declared input files with a source file's hash) that were captured after the
    plan was written (§5.7.5): the test's material was chosen once the plan existed, so the plan did not fix it.
    Returns their IDs."""
    used = {d.get("hash") for r in runs if not is_withheld(r) for d in r["body"].get("data") or []
            if isinstance(d, dict)}
    out = []
    for e in state.events:
        if e.get("type") != "source" or is_withheld(e) or state.pos.get(e["id"], 0) <= state.pos[plan_version["id"]]:
            continue
        if used & {f.get("hash") for f in e["body"].get("files") or [] if isinstance(f, dict)}:
            out.append(e["id"])
    return out


def prompting_runs(state, hypothesis_ids):
    """Runs that suggested the hypotheses recorded from exploration among these: the runs they name in
    prompted_by, and the runs of the results they name."""
    out = set()
    for h in hypothesis_ids:
        hyp = state.latest(h) if isinstance(h, str) else None
        if hyp is None or is_withheld(hyp) or hyp["body"].get("origin") != "from_exploration":
            continue
        for ref in hyp["body"].get("prompted_by") or []:
            e = state.get(ref) if isinstance(ref, str) else None
            if e is None or is_withheld(e):
                continue
            if e["type"] == "run":
                out.add(e["id"])
            elif e["type"] == "result" and isinstance(e["body"].get("run"), str):
                out.add(e["body"]["run"])
    return out


def _conditions(body):
    return body.get("conditions") if isinstance(body.get("conditions"), dict) else {}


def reproduced_results(state, plan_version, runs):
    """[(result of a deciding run, result of a prompting run)] with the same quantity, the same conditions and
    the same value (§5.7.5): the confirmatory run may have repeated the exploration rather than tested it
    on anything new. Under a computed rule only the results its quantities bind are compared; under text
    rules every result is. Zeros are not compared: a count of zero (no mismatches, no failures) is what a
    correct method gives on any data."""
    b = plan_version["body"]
    prompting = prompting_runs(state, b.get("hypotheses") or [])
    earlier = [r for p in sorted(prompting) for r in state.results_of.get(p, []) if not is_withheld(r)]
    if not earlier:
        return []
    rule = b.get("decision") if isinstance(b.get("decision"), dict) else {}
    specs = None
    if _decision.computed(rule):
        qs = rule.get("quantities") if isinstance(rule.get("quantities"), dict) else {}
        specs = [q for q in qs.values() if isinstance(q, dict)]
    out = []
    for run in runs:
        for r in state.results_of.get(run["id"], []):
            if is_withheld(r):
                continue
            rb = r["body"]
            if rb.get("value") == 0:
                continue
            if specs is not None and not any(_decision.observed(rb) == _decision.bound_variable(q) and
                         all(_conditions(rb).get(k) == v for k, v in _conditions(q).items()) for q in specs):
                continue
            for e in earlier:
                eb = e["body"]
                if _decision.observed(eb) == _decision.observed(rb) and eb.get("value") == rb.get("value") and \
                        _conditions(eb) == _conditions(rb):
                    out.append((r["id"], e["id"]))
                    break
    return out


EXCLUSION_WORDS = {"edge", "band", "exclude", "exclusion", "excluded", "trim", "trimmed", "outlier", "outliers",
                   "cutoff"}


def plan_warnings(state, body):
    """Warnings about a plan as it is written (§5.7.6); they do not refuse it."""
    out = []
    hyps = [h for h in body.get("hypotheses") or [] if isinstance(h, str)]
    explored = [h for h in hyps if state.latest(h) is not None and not is_withheld(state.latest(h))
                and state.latest(h)["body"].get("origin") == "from_exploration"]
    if explored and not body.get("new_data"):
        runs = sorted(prompting_runs(state, explored), key=lambda x: state.pos.get(x, 0))
        via = f" ({', '.join(runs)})" if runs else ""
        out.append(f"{', '.join(explored)} came from exploration{via}; say with --new-data what "
                   f"this test uses that those runs did not (new data, a new seed that changes the sample, "
                   f"new models), or the confirmatory run may only repeat them")
    if body.get("kind") in PLANNED_KINDS:
        choices = [c for c in body.get("choices") or [] if isinstance(c, dict)]
        if not choices:
            out.append("no choices recorded: for each choice that can change the conclusion (what is compared, the "
                       "data and what is held out, the measures, the test and its level, what counts as supported), "
                       "say where it came from with --choice \"WHAT|CHOICE|SOURCE|REF\" (source: "
                       + ", ".join(CHOICE_SOURCES) + ")")
        mine = [c.get("what") for c in choices if c.get("source") == "agent"]
        if mine:
            out.append(f"chosen by you alone, not yet agreed: {', '.join(map(str, mine))}. Ask the supervisor about "
                       f"each before the plan is approved, and record their answer as the source (supervisor)")
    if body.get("setup"):
        planned = setup_terms(state, body["setup"])
        for h in hyps:
            hv = state.latest(h)
            if hv is None or is_withheld(hv):
                continue
            missing = [t for t, k in about_terms(state, hv["body"].get("about")).items()
                       if k in SETUP_PART_KINDS and t not in planned]
            if missing:
                out.append(f"{h} is about {', '.join(missing)}, which the plan's setup does not name: the test would "
                           f"decide a hypothesis about something it does not study or measure (add them to the "
                           f"setup, or revise the hypothesis)")
    rule = body.get("decision") if isinstance(body.get("decision"), dict) else {}
    params = dict(rule.get("parameters")) if isinstance(rule.get("parameters"), dict) else {}
    for own in (rule.get("rules") or {}).values() if isinstance(rule.get("rules"), dict) else ():
        if isinstance(own, dict) and isinstance(own.get("parameters"), dict):
            params.update(own["parameters"])
    if not body.get("exclusions"):
        hits = [k for k in params if EXCLUSION_WORDS & set(re.split(r"[_\-\s]+", str(k).lower()))]
        if hits:
            out.append(f"parameter {', '.join(hits)} looks like it leaves units out of the analysis; declare the "
                       f"rule with --exclusion name=\"rule\" and have the runs report how many units it "
                       f"excluded")
    return out


def uncounted_exclusions(state, plan_version, runs):
    """Names of the plan's exclusions that no result of the deciding runs counts (§5.7.6): a result whose
    variable contains "excluded" or the exclusion's name."""
    out = []
    quantities = [str(_decision.observed(r["body"]) or "").lower() for run in runs
                  for r in state.results_of.get(run["id"], []) if not is_withheld(r)]
    for ex in plan_version["body"].get("exclusions") or []:
        if not isinstance(ex, dict) or not isinstance(ex.get("name"), str):
            continue
        name = ex["name"].lower()
        words = {name, name.replace("_", " "), name.replace("-", " ")}
        if not any("excluded" in q or any(w in q for w in words) for q in quantities):
            out.append(ex["name"])
    return out


def duplicate_runs(state, run):
    """Confirmatory runs of other plans with the same command, code version, seeds and parameters as this
    one (§5.7.6): the same computation recorded twice."""
    b = run["body"]
    if b.get("label") != "confirmatory" or b.get("code_version") is None:
        return []
    key = (b.get("command"), b.get("code_version"), b.get("seeds"), b.get("parameters"))
    root = state.root(b["plan"]) if isinstance(b.get("plan"), str) else None
    out = []
    for other, rs in state.plan_runs.items():
        if other == root:
            continue
        for r in rs:
            rb = r["body"]
            if r["id"] != run["id"] and not is_withheld(r) and r["body"].get("exit_status") == "success" and \
                    (rb.get("command"), rb.get("code_version"), rb.get("seeds"), rb.get("parameters")) == key:
                out.append(r["id"])
    return out


def _cited_runs(state, evidence):
    """Run IDs cited as evidence, directly or through their results."""
    out = set()
    for ref in evidence:
        e = state.get(ref) if isinstance(ref, str) else None
        if e is not None and result_run(e):
            out.add(result_run(e))
        if e is None or is_withheld(e):
            continue
        if e["type"] == "run":
            out.add(e["id"])
    return out


def verdict_gaps(state, plan_id, target):
    """What stands in the way of a verdict on a hypothesis under a plan (L17): the plan names it and has had its
    deciding runs."""
    if state.root(plan_id) in state.decided_plans_for(target) or state.has_withheld:
        return []
    pv = state.plan_rule_version(plan_id)
    if pv is not None and not state.names(pv, target):
        return [Gap("L17", f"status: plan {plan_id} does not name {target}", "other_plan", about=plan_id)]
    return [Gap("L17", f"status: plan {plan_id} has not had its deciding runs yet", "runs", about=plan_id)]


def _check_verdict(state, body, target, to, evidence):
    """Rule L17: a status reporting a planned test agrees with the plan's rule."""
    named = body.get("plan")
    decided = state.decided_plans_for(target)
    cited = _cited_runs(state, evidence)
    if named is None:
        for root, (pv, runs) in sorted(decided.items()):
            if cited & {r["id"] for r in runs}:
                raise LabError("L17", f"status: {', '.join(sorted(cited & {r['id'] for r in runs}))} decided "
                                      f"plan {root}; this status is its verdict, so name the plan (--plan {root})")
        return
    if state.root(named) not in decided:
        refuse(verdict_gaps(state, named, target))
        return  # withheld runs may decide plans this check cannot see (§8)
    if to not in _decision.OUTCOMES:
        raise LabError("L17", f"status: a verdict on plan {named} is supported, not_supported or inconclusive")
    pv, runs = decided[state.root(named)]
    for r in runs:
        if r["id"] not in cited:
            raise LabError("L17", f"status: cite the deciding run {r['id']} of {named}, or its results")
    rule = pv["body"].get("decision")
    if not isinstance(rule, dict) or _decision.problems(rule, pv["body"].get("runs", 1),
                                                        pv["body"].get("hypotheses"), state.same_hypothesis):
        return  # the plan itself breaks L15, which is reported on the plan
    rule = _decision.effective(rule, target, state.same_hypothesis)
    if _decision.computed(rule):
        if state.has_withheld:
            return  # the verdict may rest on withheld results (§8)
        out = _decision.verdict(rule, [[x["body"] for x in state.results_of.get(r["id"], [])] for r in runs])
        if to != out["verdict"]:
            shown = ", ".join(f"{k} = {v}" for k, v in out["values"].items())
            why = "; ".join(out["problems"]) or f"with {shown}, the rule of {pv['id']} gives {out['verdict']}"
            raise LabError("L17", f"status: {to} does not follow from plan {pv['id']}: {why}")
    else:
        stated = body.get("rule")
        if stated is None:
            raise LabError("L17", f"status: plan {pv['id']} has text rules; say which one the evidence met "
                                  f"(--rule supported, not_supported or neither)")
        if _decision.TEXT_RULE_OUTCOME[stated] != to:
            raise LabError("L17", f"status: rule '{stated}' gives {_decision.TEXT_RULE_OUTCOME[stated]}, not {to}")


def check_assumption(state, body, by, eid):
    _req(body, "statement", "assumption")
    _enum(body, "category", "assumption_category", "assumption")
    chk = _enum(body, "check", "assumption_check", "assumption")
    if chk in ("tested", "sensitivity_analysed"):
        _ref(state, _req(body, "check_evidence", "assumption"), "assumption", "check_evidence")
    if body.get("category") == "axiom" and chk != "untestable":
        raise LabError("schema", "assumption: an axiom has check 'untestable'")


def check_decision(state, body, by, eid):
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        raise LabError("L7", "decision: the decision and its reason are required in 'text'")
    _refs(state, body.get("prompted_by"), "decision", "prompted_by")
    _refs(state, body.get("affects"), "decision", "affects")
    if body.get("void") is not None:
        check_void(state, body, by)
    if body.get("moved") is not None:
        check_moved(state, body, by)
    check_choice(state, body)


#: The fields of a decision that states a design choice (§5.11, as amended on 2026-12-19; L47).
CHOICE_FIELDS = ("statement", "alternatives", "basis", "premises")


def check_choice(state, body):
    """Rule L47: a decision that states a design choice, which export reports as a prescriptive claim (§5.11, as
    amended on 2026-12-19): its statement, what it rests on (`basis`, a hypothesis's), the options not chosen and
    the sources and hypotheses it rests on. Checked only when one of these fields is given."""
    given = [f for f in CHOICE_FIELDS if body.get(f) is not None]
    if not given:
        return
    s = body.get("statement")
    if not isinstance(s, str) or not s.strip():
        raise LabError("L47", f"decision: {', '.join(given)} belong to a design choice, which states the choice "
                              f"(--statement \"…\"), as the claim reporting it will state it")
    if body.get("void") is not None or body.get("moved") is not None:
        raise LabError("L47", "decision: a design choice is a decision of its own, not one that makes a plan void or "
                              "moves results")
    basis = body.get("basis")
    if basis is None:
        raise LabError("L47", "decision: a design choice says what it rests on (--basis literature --basis-ref SR3, "
                              "--basis theory --basis-ref H2, …): published work, a claim of an entry, a proof, the "
                              "supervisor, the brief")
    if isinstance(basis, dict) and "obtained" in basis:
        raise LabError("L47", "decision: a choice states what is done, not a result obtained before: no "
                              "basis.obtained")
    check_basis(state, basis, None, what="decision")
    if basis.get("kind") == "exploration":
        raise LabError("L47", "decision: a choice the study's own runs suggested is reported by the claims of those "
                              "runs; name them in --prompted-by and give the basis the choice rests on otherwise, or "
                              "state what the runs showed as a hypothesis")
    alts = body.get("alternatives")
    if alts is not None:
        if not isinstance(alts, list) or not alts or any(
                not isinstance(a, dict) or set(a) != {"option", "reason"}
                or not all(isinstance(a.get(k), str) and a[k].strip() for k in ("option", "reason")) for a in alts):
            raise LabError("L47", "decision: alternatives is a non-empty list of {option, reason}: each option "
                                  "considered and not chosen, and why (--alternative \"option|reason\")")
        keys = [" ".join(a["option"].split()).casefold() for a in alts]
        if len(set(keys)) != len(keys):
            raise LabError("L47", "decision: an option is given twice in alternatives")
    _refs(state, body.get("premises"), "decision", "premises", {"source", "hypothesis"})


def moved_hypotheses(state, skip=None):
    """{hypothesis root: (decision, source ID)} of the formal results the record moved to another study, which
    states them in its entry (§5.7.4, *Moved results*; §5.11): the latest version of each decision chain, not
    withheld. `skip`: an event whose chain is left out (the one a correction replaces)."""
    out = {}
    for e in state.events:
        if not isinstance(e, dict) or e.get("type") != "decision" or e.get("id") in state.superseded_by \
                or is_withheld(e) or not isinstance(e.get("body"), dict):
            continue
        if skip is not None and state.get(skip) is not None and state.root(e["id"]) == state.root(skip):
            continue
        for x in e["body"].get("moved") or []:
            if isinstance(x, dict) and isinstance(x.get("hypothesis"), str) and state.get(x["hypothesis"]) \
                    is not None:
                out.setdefault(state.root(x["hypothesis"]), (e, x.get("claim")))
    return out


def formal_plans_for(state, hypothesis_id):
    """The decided plans whose rule for the hypothesis is formal: {plan root: (rule version, deciding runs)}."""
    return {root: d for root, d in state.decided_plans_for(hypothesis_id).items()
            if not is_withheld(d[0]) and _decision.effective(d[0]["body"].get("decision") or {}, hypothesis_id,
                                                             state.same_hypothesis).get("framework") == "formal"}


ASK_MOVE = ("These results were proved here and are now stated, re-derived, in another study's entry. Do you agree "
            "that this study's claimset lists them as moved there and cites that entry's claims, instead of stating "
            "them again? Please answer in your own words; I record them as you give them.")


def check_moved(state, body, by):
    """Rule L46: a decision that moves formal results of the record to another study, whose entry states them: each
    hypothesis decided by a formal rule, once, with the source that captured the claim stating it (§5.7.4, *Moved
    results*; §5.11), on a person's word."""
    m = body["moved"]
    if not isinstance(m, list) or not m or any(not isinstance(x, dict) or set(x) != {"hypothesis", "claim"}
                                               or not isinstance(x.get("hypothesis"), str)
                                               or not isinstance(x.get("claim"), str) for x in m):
        raise LabError("L46", "decision: moved is a non-empty list of {hypothesis, claim}: each hypothesis whose "
                              "result another study states, and the source that captured the claim of that study's "
                              "entry stating it (claimset lab capture --cite entrylib:…@v…#C…)")
    done = moved_hypotheses(state, skip=state.checking.get("supersedes"))
    hidden = any(isinstance(e, dict) and is_withheld(e) and e.get("type") in ("plan", "run", "source")
                 for e in state.events)
    seen = set()
    for x in m:
        _ref(state, x["hypothesis"], "decision", "moved.hypothesis", {"hypothesis"})
        root = state.root(x["hypothesis"])
        if root in seen or root in done:
            raise LabError("L46", f"decision: {state.label(root)} is moved once; "
                                  f"{'it is named twice here' if root in seen else 'it was moved by ' + done[root][0]['id']}")
        seen.add(root)
        if not formal_plans_for(state, x["hypothesis"]) and not hidden:
            raise LabError("L46", f"decision: {state.label(root)} has no result decided by a proof (a decided plan "
                                  f"whose rule for it is formal); only a proved result moves to another study, whose "
                                  f"reader can check the proof. A statistical test's verdict stays a claim of the "
                                  f"study that ran it")
        _ref(state, x["claim"], "decision", "moved.claim", {"source"})
        src = state.latest(x["claim"])
        if not is_withheld(src):
            label = _claimset.cited_label(src["body"].get("uri"))
            if not label or "#C" not in label:
                raise LabError("L46", f"decision: {x['claim']} did not capture a claim of an entry; capture the "
                                      f"claim that states the result by its versioned ID (claimset lab capture --cite "
                                      f"entrylib:…@v…#C…) and name that source")
    _persons_word(state, body, by, "L46", "decision", "moves", ask=ASK_MOVE)


def void_decisions(state, skip=None):
    """{void plan root: the decision that makes it void} (§5.7.4, *Void plans*): the latest version of each decision
    chain, not withheld, whose `void` names a plan. `skip`: an event whose chain is left out (the one a correction
    replaces)."""
    out = {}
    for e in state.events:
        if not isinstance(e, dict) or e.get("type") != "decision" or e.get("id") in state.superseded_by \
                or is_withheld(e) or not isinstance(e.get("body"), dict):
            continue
        if skip is not None and state.root(e["id"]) == state.root(skip):
            continue
        v = e["body"].get("void")
        if isinstance(v, dict) and isinstance(v.get("plan"), str) and state.get(v["plan"]) is not None:
            out.setdefault(state.root(v["plan"]), e)
    return out


def _repeat_chain(state, plan_id, voids):
    """The roots of the plans that repeat `plan_id`, in order, through repeats that are void themselves."""
    out, cur = [], state.root(plan_id)
    while cur in voids:
        nxt = voids[cur]["body"]["void"].get("repeated_by")
        if not isinstance(nxt, str) or state.get(nxt) is None or state.root(nxt) in out:
            break
        cur = state.root(nxt)
        out.append(cur)
    return out


def final_repeat(state, plan_id, voids=None):
    """The plan whose claims stand for `plan_id`: the plan itself if it is not void, else its repeat, followed through
    repeats that are void themselves (§9, *Void plans*). None if the chain is broken."""
    voids = void_decisions(state) if voids is None else voids
    cur, seen = state.root(plan_id), set()
    while cur in voids:
        if cur in seen:
            return None
        seen.add(cur)
        nxt = voids[cur]["body"]["void"].get("repeated_by")
        if not isinstance(nxt, str) or state.get(nxt) is None:
            return None
        cur = state.root(nxt)
    return cur


#: The parts of a plan its repeat keeps (L37): what is tested, on what, by which analysis and rule, and, in a
#: record of the current version, the setup that names its parts. Only the design, choices and the code may differ. A plan's extension block holds part of its rule (the qualitative
#: extension's counts), so it is compared too.
REPEAT_FIELDS = ("analysis", "decision", "runs", "data", "holdout", "exclusions", "diagnostics", "ext")


def repeat_differences(state, original, repeat):
    """The fields in which a plan version `repeat` does not repeat `original` (L37): [field]."""
    a, b = original["body"], repeat["body"]

    def roots(ids):
        return sorted({state.root(x) for x in ids if isinstance(x, str)}) if isinstance(ids, list) else ids

    def norm(field, body):
        v = body.get(field)
        if field == "runs":
            return 1 if v is None else v
        if field == "decision" and isinstance(v, dict) and isinstance(v.get("rules"), dict):
            v = dict(v, rules={state.root(k) if isinstance(k, str) else k: r for k, r in v["rules"].items()})
        if v in (None, [], {}):
            return None
        return canonical(v)

    out = []
    if b.get("kind") != a.get("kind"):
        out.append("kind")
    if roots(a.get("hypotheses") or []) != roots(b.get("hypotheses") or []):
        out.append("hypotheses")
    if a.get("kind") == "estimation":
        q = [state.root(x) if isinstance(x, str) and state.get(x) is not None else x
             for x in (a.get("question"), b.get("question"))]
        if q[0] != q[1]:
            out.append("question")
        if norm("estimands", a) != norm("estimands", b):
            out.append("estimands")
    out += [f for f in REPEAT_FIELDS if norm(f, a) != norm(f, b)]
    if state.current:                       # a repeat studies and measures the same parts, each by its term (L49)
        parts = [{role: roots(ids) for role, ids in (x.get("setup") or {}).items()} if isinstance(x.get("setup"), dict)
                 else None for x in (a, b)]
        if parts[0] != parts[1]:
            out.append("setup")
    return out


def check_void(state, body, by):
    """Rule L37: a decision that makes a decided plan void, repeated by a later plan that asks the same question of
    the same data in the same way, for defects recorded before the repeat was planned, on a person's word
    (§5.7.4, *Void plans*; §5.11)."""
    v = body["void"]
    if not isinstance(v, dict) or set(v) - {"plan", "repeated_by", "defects", "analysis_reworded"} \
            or not isinstance(v.get("plan"), str) or not isinstance(v.get("repeated_by"), str) \
            or v.get("analysis_reworded") not in (None, True):
        raise LabError("L37", "decision: void is {plan, repeated_by, defects, analysis_reworded}: the void plan, the "
                              "plan that repeats it, the deviations that record its defects, and, only when the "
                              "repeat words its analysis differently, analysis_reworded: true")
    reworded = v.get("analysis_reworded") is True
    _ref(state, v["plan"], "decision", "void.plan", {"plan"})
    _ref(state, v["repeated_by"], "decision", "void.repeated_by", {"plan"})
    p, r = state.root(v["plan"]), state.root(v["repeated_by"])
    if p == r:
        raise LabError("L37", f"decision: {p} cannot repeat itself; a void plan is repeated by a new plan, written "
                              f"after its runs (the record keeps one attempt per plan)")
    readable = {}
    hidden = any(isinstance(e, dict) and is_withheld(e) and e.get("type") in ("plan", "run") for e in state.events)
    early = False
    for root in (p, r):
        decided = state.deciding_runs(root)
        if decided is not None:
            readable[root] = decided
            continue
        if root == p and state.stopped_runs(p):
            # a plan one of whose deciding runs failed without writing a result is made void before it is decided
            # (§5.7.4, as amended on 2026-12-10): nothing about its outcome was seen
            readable[p] = (state.plan_rule_version(p), state.counted_runs(p))
            early = True
            continue
        if hidden:                              # a withheld plan or run: whether it is decided cannot be checked (§8)
            continue
        pv = state.plan_rule_version(root)
        kind = pv["body"].get("kind") if pv is not None else None
        if kind not in PLANNED_KINDS:
            raise LabError("L37", f"decision: {state.label(root)} is a plan of kind {kind}; only a confirmatory or "
                                  f"estimation plan, decided by its runs, is made void or repeats one")
        if root == r:
            raise LabError("L37", f"decision: {state.label(r)}, the repeat, is not decided; a plan is made void once "
                                  f"its repeat has made its deciding runs")
        raise LabError("L37", f"decision: {state.label(root)} is not decided; a plan is made void, and repeated, "
                              f"once its deciding runs have been made, or as soon as one of them failed without "
                              f"writing a result")
    if p in readable and r in readable:
        pv, runs = readable[p]
        rv, _ = readable[r]
        if pv["body"].get("kind") != rv["body"].get("kind"):
            raise LabError("L37", f"decision: {state.label(r)} is a plan of kind {rv['body'].get('kind')} and "
                                  f"{state.label(p)} of kind {pv['body'].get('kind')}; a repeat is of the same kind")
        if state.pos.get(r, -1) <= state.pos[runs[0]["id"]]:
            raise LabError("L37", f"decision: {state.label(r)} was written before {runs[0]['id']}, the first deciding "
                                  f"run of {state.label(p)}; a repeat is planned after the void runs, when their defect "
                                  f"is known")
        diffs = repeat_differences(state, pv, rv)
        if reworded and "analysis" not in diffs:
            raise LabError("L37", f"decision: {state.label(r)}'s analysis is word for word {state.label(pv['id'])}'s; "
                                  f"leave out --analysis-reworded")
        if diffs == ["analysis"] and not reworded:
            raise LabError("L37", f"decision: {state.label(r)} words its analysis differently from "
                                  f"{state.label(pv['id'])}.\n  {state.label(pv['id'])}: {pv['body'].get('analysis')}\n"
                                  f"  {state.label(r)}: {rv['body'].get('analysis')}\nIf the two describe the same "
                                  f"steps, show both to the person giving their word for the void, and record it with "
                                  f"--analysis-reworded; the claimset then quotes both texts. If they differ in what is "
                                  f"computed, {state.label(r)} is a different test and the void plan's verdict stays a "
                                  f"claim. Never edit a plan after its runs to make the texts match.",
                           ask=ASK_REWORDED)
        if reworded:
            diffs = [d for d in diffs if d != "analysis"]
        if diffs:
            raise LabError("L37", f"decision: {state.label(r)} does not repeat {state.label(pv['id'])}: its "
                                  f"{', '.join(diffs)} differ{'s' if len(diffs) == 1 else ''}. A repeat asks the same "
                                  f"question of the same data in the same way: only the design, choices and the "
                                  f"code may differ. A different test is a new plan, and the void plan's verdict stays "
                                  f"a claim")
    voids = void_decisions(state, skip=state.checking.get("supersedes"))
    if p in voids:
        raise LabError("L37", f"decision: {state.label(p)} is already void, by {voids[p]['id']}")
    if p in _repeat_chain(state, r, voids):
        raise LabError("L37", f"decision: {state.label(r)} is void, and its repeats lead back to {state.label(p)}")
    defects = v.get("defects")
    if not isinstance(defects, list) or not defects:
        raise LabError("L37", f"decision: name the defects (--defect DV…): the deviations, recorded for "
                              f"{state.label(p)} and its deciding runs before its repeat was planned, that say what "
                              f"went wrong (claimset lab deviate --plan {state.label(p)} --run RN… …)")
    _refs(state, defects, "decision", "void.defects", {"deviation"})
    for d in defects:
        dv = state.get(d)
        if is_withheld(dv):
            continue
        b = dv["body"]
        if not isinstance(b.get("plan"), str) or state.get(b["plan"]) is None or state.root(b["plan"]) != p:
            raise LabError("L37", f"decision: {d} is a deviation of {b.get('plan')}, not of {state.label(p)}")
        if p in readable and b.get("run") not in {x["id"] for x in readable[p][1]}:
            raise LabError("L37", f"decision: {d} names {b.get('run')}, which is not a deciding run of "
                                  f"{state.label(p)} ({', '.join(x['id'] for x in readable[p][1])})")
        if state.pos[d] >= state.pos.get(r, len(state.events)):
            raise LabError("L37", f"decision: {d} was written after {state.label(r)}; the defects are recorded before "
                                  f"the repeat is planned")
    if early:
        stopped = {x["id"] for x in state.stopped_runs(p)}
        named = {(state.get(d) or {}).get("body", {}).get("run") for d in defects if not is_withheld(state.get(d))}
        if not named & stopped:
            raise LabError("L37", f"decision: {state.label(p)} is not decided, and is made void before it is only "
                                  f"for a deciding run that failed without writing a result "
                                  f"({', '.join(sorted(stopped))}): name the deviation that records that run's defect")
    _persons_word(state, body, by, "L37", "decision", "void decisions", ask=ASK_VOID)


def _repeat_chain(state, root, voids):
    """The plans a void plan's repeats pass through, from `root` on."""
    out, cur = [], state.root(root)
    while cur in voids and cur not in out:
        out.append(cur)
        nxt = voids[cur]["body"]["void"].get("repeated_by")
        if not isinstance(nxt, str) or state.get(nxt) is None:
            break
        cur = state.root(nxt)
    return out + [cur]


def check_check(state, body, by, eid):
    target = _ref(state, _req(body, "target", "check"), "check", "target")
    _enum(body, "outcome", "check_outcome", "check")
    _enum(body, "extent", "check_extent", "check")
    if body.get("outcome") == "disputed" and not (body.get("notes") or "").strip():
        raise LabError("schema", "check: a disputed check needs notes saying what failed")
    checker = _check_behalf(state, body, by)
    authors = {state.get(x)["by"] for x in _chain(state, target)}
    # a proof a person made, recorded by an agent on their behalf, is theirs (§5.5, *Proofs*)
    authors |= {state.get(x)["body"].get("on_behalf_of") for x in _chain(state, target)
                if state.get(x)["type"] == "status" and not is_withheld(state.get(x))} - {None}
    if checker in authors:
        raise LabError("L9", f"check: {checker} wrote {target} and cannot check it; use an independent actor")


def _check_behalf(state, body, by, what="check"):
    """Rule L33: a person's check written by an agent on their behalf names the person and gives their words. Returns
    the checking actor: the person, or the writer."""
    behalf = body.get("on_behalf_of")
    if behalf is None:
        if body.get("words") is not None:
            raise LabError("L33", f"{what}: words are a person's reply, recorded with --on-behalf-of (their actor ID)")
        return by
    actor = state.latest(by)
    if actor is None or is_withheld(actor) or actor["body"].get("kind") != "agent":
        raise LabError("L33", f"{what}: a person checking writes as themselves; on_behalf_of is for an agent recording "
                              "a person's check")
    _ref(state, behalf, what, "on_behalf_of", {"actor"})
    h = state.latest(behalf)
    if not is_withheld(h) and h["body"].get("kind") != "human":
        raise LabError("L33", f"{what}: {behalf} is not a human actor; on_behalf_of records a person's word")
    if not isinstance(body.get("words"), str) or not body["words"].strip():
        raise LabError("L33", f"{what}: give the person's words, as they gave them (--words)")
    _check_given(body, what, state)
    return behalf


def _chain(state, eid):
    """All IDs in the correction chain containing eid."""
    root = state.root(eid)
    out, cur = [root], root
    while cur in state.superseded_by:
        cur = state.superseded_by[cur]
        out.append(cur)
    return out


def check_artefact(state, body, by, eid):
    _enum(body, "kind", "artefact_kind", "artefact")
    _req(body, "path_or_uri", "artefact")
    if body.get("hash") and not HASH_RE.match(str(body["hash"])):
        raise LabError("schema", "artefact: hash must be sha256: followed by 64 hex digits")


def check_source(state, body, by, eid):
    """A captured source (§5.20): its files, how it was obtained, whose it is and whether it may be published."""
    method = _enum(body, "method", "source_method", "source")
    _req(body, "format", "source")
    vis = _enum(body, "visibility", "source_visibility", "source")
    for f in ("author", "title", "venue", "uri", "archive_uri"):
        v = body.get(f)
        if v is not None and (not isinstance(v, str) or not v.strip()):
            raise LabError("schema", f"source: {f} must be non-empty text")
    files = body.get("files")
    if not isinstance(files, list) or not files or not all(
            isinstance(f, dict) and isinstance(f.get("path"), str) and f["path"] and "/" not in f["path"]
            and HASH_RE.match(str(f.get("hash", ""))) and f.get("role") in ("original", "text") for f in files):
        raise LabError("schema", "source: files must be a list of {path, hash, role: original|text}, the file names "
                                 "in the source's folder")
    if [f["role"] for f in files].count("original") != 1:
        raise LabError("schema", "source: exactly one file is the original")
    if method == "fetched" and not body.get("uri"):
        raise LabError("schema", "source: a fetched source names its URI")
    check_entry_id(state, body.get("uri"), "source: uri")
    for f in ("retrieved_at", "published_at"):
        v = body.get(f)
        if v is not None and not (isinstance(v, str) and (AT_RE.match(v) or re.match(r"^\d{4}-\d{2}-\d{2}$", v))):
            raise LabError("schema", f"source: {f} must be a UTC time (YYYY-MM-DDTHH:MM:SSZ) or a date (YYYY-MM-DD)")
    rights = body.get("rights")
    if not isinstance(rights, dict):
        raise LabError("schema", "source: rights {holder, licence, terms} are required")
    holder = _enum(rights, "holder", "rights_holder", "source rights")
    if vis == "public" and holder == "third_party" and not (rights.get("licence") or rights.get("terms")):
        raise LabError("L26", "source: content written by others is published only under its own licence or terms "
                              "that permit it; give --licence or --terms, or keep it private",
                       ask="This source was written by someone else. May it be published with the claimset, and under "
                           "which licence or terms? If you are not sure, I will keep it private.")


def check_extension(state, body, by, eid):
    """An extension the record uses from here on (§5.22, L30)."""
    from .. import extensions as _ext
    name, version = _req(body, "name", "extension"), _req(body, "version", "extension")
    if eid is not None and state.checking.get("supersedes"):
        raise LabError("L30", "extension: a declaration is not corrected")
    if not _ext.module(name, version):
        known = sorted(_ext.KNOWN.get(name, {}))
        what = f"version {version} of the extension {name} (it knows {', '.join(known)})" if known else \
            f"the extension {name}"
        raise LabError("L30", f"extension: this tool does not know {what}. The record may be valid: use a current "
                              f"tool (update the claimset package); spec/extensions/README.md lists the extensions")
    if name in state.extensions:
        raise LabError("L30", f"extension: {name} is declared already, at version {state.extensions[name]}")


def check_note(state, body, by, eid):
    _req(body, "text", "note")
    _refs(state, body.get("refers_to"), "note", "refers_to")


def check_setup(state, setup, etype="plan"):
    """A plan's `setup` (L21; claimset §3.4): roles naming term events."""
    if not isinstance(setup, dict) or not setup:
        raise LabError("schema", f"{etype}: setup must be an object of roles ({', '.join(SETUP_ROLES)}) naming terms")
    for role, ids in setup.items():
        if role not in SETUP_ROLES:
            raise LabError("schema", f"{etype}: setup roles are {', '.join(SETUP_ROLES)}, not '{role}'")
        if not isinstance(ids, list) or not ids:
            raise LabError("schema", f"{etype}: setup.{role} must be a non-empty list of term IDs")
        _refs(state, ids, etype, f"setup.{role}", {"term"})


def setup_terms(state, setup):
    """The term roots a setup names."""
    out = set()
    for ids in (setup or {}).values() if isinstance(setup, dict) else []:
        out |= {state.root(i) for i in ids if isinstance(i, str) and state.get(i) is not None}
    return out


def about_terms(state, about):
    """The term roots an `about` names, with their kinds."""
    if not isinstance(about, dict):
        return {}
    vals = [about.get("subject"), about.get("comparator")] + list(about.get("conditions") or [])
    obj = about.get("object")
    vals += obj if isinstance(obj, list) else [obj]
    out = {}
    for v in vals:
        if isinstance(v, str) and TERM_ID_RE.match(v.strip()) and state.get(v.strip()) is not None:
            e = state.latest(v.strip())
            out[state.root(v.strip())] = None if is_withheld(e) else e["body"].get("kind")
    return out


def check_plan(state, body, by, eid):
    kind = _enum(body, "kind", "plan_kind", "plan")
    if not state.v022:
        for f in ("estimands", "diagnostics", "question"):
            if body.get(f) is not None:
                raise LabError("schema", f"plan: {f} is from lab record v0.22; this record was begun under an earlier "
                                         f"version")
        if kind == "estimation":
            raise LabError("schema", "plan: estimation plans are from lab record v0.22; this record was begun under "
                                     "an earlier version")
    diagnostics = body.get("diagnostics")
    if diagnostics is not None:
        if not isinstance(diagnostics, list) or not diagnostics or not all(
                isinstance(d, str) and d.strip() for d in diagnostics) or len(set(diagnostics)) != len(diagnostics):
            raise LabError("schema", "plan: diagnostics is a list of distinct variable names, each a result every "
                                     "deciding run reports (a convergence check, a residual test, a coverage count)")
        if kind == "exploratory":
            raise LabError("schema", "plan: diagnostics are required of deciding runs; an exploratory plan has none")
    if kind == "estimation":
        check_estimation_plan(state, body)
    if body.get("setup") is not None:
        check_setup(state, body["setup"])
    _req(body, "design", "plan")
    _req(body, "analysis", "plan")
    hyps = body.get("hypotheses") or []
    _refs(state, hyps, "plan", "hypotheses", {"hypothesis"})
    if kind == "confirmatory":
        if not hyps:
            raise LabError("schema", "plan: a confirmatory plan names the hypotheses it tests")
    check_plan_names_what_it_tests(state, body, kind, hyps)
    if kind == "confirmatory":
        if state.strict:
            if body.get("decision") is None:
                raise LabError("L15", "plan: a confirmatory plan needs a decision rule (--framework, its parameters, "
                                      "--quantity, --supported and --not-supported), fixed before any run")
            runs = body.get("runs", 1)
            if not isinstance(runs, int) or isinstance(runs, bool) or runs < 1:
                raise LabError("L15", "plan: runs must be a positive integer")
            probs = _decision.problems(body["decision"], runs, hyps, state.same_hypothesis)
            if probs:
                raise LabError("L15", "plan: " + "; ".join(probs))
            quantities = body["decision"].get("quantities") if isinstance(body["decision"], dict) else None
            for name, q in (quantities or {}).items():
                if state.legacy or not isinstance(q, dict):
                    continue
                if "quantity" in q:
                    raise LabError("L15", f"plan: quantity {name} binds a result by its variable since lab record "
                                          f"v0.20: {{\"variable\": …}}")
                if "count" in q:
                    raise LabError("L15", f"plan: a count is the qualitative extension's since lab record v0.20: "
                                          f"the plan's ext.qualitative.counts, bound by {{\"variable\": \"count: "
                                          f"{name}\"}} (`--quantity {name}='{{\"count\": …}}'` writes both)")
            if state.legacy:
                from .qualitative import count_specs, is_code
                for name, code in count_specs(body).items():
                    for c in code.get("codes") or []:
                        if state.get(c) is None or not is_code(state, c):
                            raise LabError("L27", f"plan: the count '{name}' names {c}, which is not a code of the "
                                                  f"codebook (a term with --include)")
        else:
            _req(body, "criterion", "plan")
    if kind in PLANNED_KINDS:
        refuse(plan_gaps(state, body, kind, hyps))
    if kind != "estimation" and (body.get("estimands") is not None or body.get("question") is not None):
        raise LabError("schema", f"plan: estimands and question belong to an estimation plan, not a {kind} one")
    for d in body.get("data") or []:
        if not isinstance(d, dict) or not d.get("description"):
            raise LabError("schema", "plan: each data entry needs a description")
        if d.get("hash") and not HASH_RE.match(str(d["hash"])):
            raise LabError("schema", "plan: data hash must be sha256: followed by 64 hex digits")
    addresses = body.get("addresses")
    if addresses is not None:
        if not isinstance(addresses, list) or not addresses or not all(
                isinstance(a, str) and COMMENT_ID_RE.match(a) for a in addresses):
            raise LabError("schema", "plan: addresses must be a list of review comments' global IDs "
                                     "(<claimset>@v<n>/RV<k>.c<m>)")
    if body.get("requires_approval") is not None and not isinstance(body["requires_approval"], bool):
        raise LabError("schema", "plan: requires_approval must be true or false")
    if body.get("new_data") is not None and (not isinstance(body["new_data"], str) or not body["new_data"].strip()):
        raise LabError("schema", "plan: new_data must be non-empty text")
    exclusions = body.get("exclusions")
    if exclusions is not None:
        if not isinstance(exclusions, list):
            raise LabError("schema", "plan: exclusions must be a list of {name, rule}")
        names = []
        for ex in exclusions:
            if not isinstance(ex, dict) or not isinstance(ex.get("name"), str) or not ex["name"].strip() \
                    or not isinstance(ex.get("rule"), str) or not ex["rule"].strip():
                raise LabError("schema", "plan: each exclusion needs a name and a rule (text)")
            names.append(ex["name"])
        if len(set(names)) != len(names):
            raise LabError("schema", "plan: exclusion names must be distinct")
    choices = body.get("choices")
    if choices is not None:
        if not isinstance(choices, list) or not choices:
            raise LabError("schema", "plan: choices is a list of {what, choice, source, ref}")
        seen = set()
        for c in choices:
            if not isinstance(c, dict) or not all(isinstance(c.get(k), str) and c[k].strip()
                                                  for k in ("what", "choice", "source")):
                raise LabError("schema", "plan: each choice has what (the part of the design), choice and source")
            if c["source"] not in CHOICE_SOURCES:
                raise LabError("schema", f"plan: a choice's source is one of {', '.join(CHOICE_SOURCES)}, not "
                                         f"{c['source']!r}")
            if c.get("ref") is not None and (not isinstance(c["ref"], str) or not c["ref"].strip()):
                raise LabError("schema", "plan: a choice's ref is non-empty text (an entry of good practice, a DOI, a claim)")
            if set(c) - {"what", "choice", "source", "ref"}:
                raise LabError("schema", "plan: a choice has only what, choice, source and ref")
            if c["what"].strip().lower() in seen:
                raise LabError("schema", f"plan: the choice of {c['what']!r} is given twice")
            seen.add(c["what"].strip().lower())
    holdout = body.get("holdout")
    if holdout is not None:
        if not isinstance(holdout, list):
            raise LabError("schema", "plan: holdout must be a list of {path, hash}")
        for d in holdout:
            if not isinstance(d, dict) or not d.get("path") or not HASH_RE.match(str(d.get("hash", ""))):
                raise LabError("schema", "plan: each holdout entry needs a path and a sha256 hash")


def check_plan_names_what_it_tests(state, body, kind, hyps):
    """Rule L49, the plan's part: a confirmatory or estimation plan names its setup, so that a later change of what
    is studied, measured or compared is seen. A plan decided by proof alone is exempt: a proof studies no cases and
    takes no measures. (That each hypothesis it names has its atom is a matter of the record: `plan_gaps`.)"""
    check_no_formal_plan(state, body, hyps)
    if not state.current or kind not in PLANNED_KINDS or decided_by_proof(state, body, hyps):
        return
    if not body.get("setup"):
        raise LabError("L49", "plan: a plan that tests or estimates names its setup, the parts of the test as terms "
                              "by role (--studied, --cases, --procedure, --lens, --context): record each part with "
                              "`claimset lab term`, then name it here")


def decided_by_proof(state, body, hyps):
    """Whether every hypothesis a confirmatory plan names is decided by a rule of framework `formal` (L39)."""
    d = body.get("decision")
    if not isinstance(d, dict) or not hyps:
        return False
    return all(_decision.effective(d, h, state.same_hypothesis).get("framework") == "formal" for h in hyps)


ASK_CONFIRMATION = ("This question is still being explored. A planned test or estimate answers a question in confirmation, "
            "and moving it there is your decision. I will describe what the exploration found and what I propose to "
            "test. Shall I move it to confirmation? Please answer in your own words; I record them as you give them.")


def plan_gaps(state, body, kind, hyps):
    """What in the record stands in the way of a confirmatory or estimation plan (L39, L44, L40, L49): the stage of
    its question, and what the hypotheses it names must have first. What the plan itself must hold (its rule, its
    setup) is checked on the plan."""
    out = []
    if kind == "estimation":
        q = body.get("question")
        if state.v025 and isinstance(q, str) and state.get(q) is not None \
                and question_stage(state, q) == "exploration":
            out.append(Gap("L39", f"plan: {state.root(q)} is in exploration; an estimation plan answers a question in "
                                  f"confirmation. Move it with the supervisor's word (`claimset lab stage "
                                  f"{state.root(q)} --on-behalf-of … --words \"…\"`), or estimate in an exploratory "
                                  f"plan", "stage", ask=ASK_CONFIRMATION, about=state.root(q)))
        return out
    if kind != "confirmatory":
        return out
    if state.v025 and state.v026:
        again = tested_on_obtained(state, dict(body, kind="confirmatory", hypotheses=hyps))
        if again:
            out.append(Gap("L44", f"plan: {', '.join(again)} {'states a result' if len(again) == 1 else 'state results'} "
                                  f"obtained before the record (basis.obtained). Testing it again on the data that "
                                  f"obtained it confirms nothing. Test it on new data (say what is new: --new-data "
                                  f"\"…\"), re-derive it (a formal rule), or cite it as a premise instead (claimset "
                                  f"lab capture --cite …, then name it in a status)", "new_data", about=again[0]))
    if decided_by_proof(state, body, hyps):
        return out
    for h in hyps:
        hyp = state.latest(h) if isinstance(h, str) and state.get(h) is not None else None
        if hyp is None or is_withheld(hyp):
            continue
        q = hyp["body"].get("question")
        if state.v025 and isinstance(q, str) and question_stage(state, q) == "exploration":
            out.append(Gap("L39", f"plan: {h} answers {state.root(q)}, which is in exploration; a confirmatory plan "
                                  f"tests hypotheses of a question in confirmation. Move it with the supervisor's "
                                  f"word (`claimset lab stage {state.root(q)} --on-behalf-of … --words \"…\"`), or "
                                  f"run the analysis as exploration (--kind exploratory)", "stage", ask=ASK_CONFIRMATION,
                           about=state.root(q)))
        if state.v025 and hyp["body"].get("basis") is None:
            out.append(Gap("L40", f"plan: {h} gives no basis; a hypothesis tested in confirmation says what it rests "
                                  f"on. Correct it with --basis (`claimset lab hypothesis … --supersedes "
                                  f"{hyp['id']} --basis …`)", "basis", about=hyp["id"]))
        about = hyp["body"].get("about")
        if state.current and (not isinstance(about, dict) or not about.get("subject")):
            out.append(Gap("L49", f"plan: {h} has no atom, so the plan cannot say what it tests: revise it with what "
                                  f"it is about (`claimset lab hypothesis '<its statement>' --supersedes {h} "
                                  f"--subject … --relation '…' --object …`), then plan the test", "atom",
                           about=hyp["id"]))
    return out


def check_estimation_plan(state, body):
    """Rule L32: an estimation plan fixes what it estimates, for one question, with no hypotheses and no decision
    rule (§5.7.8)."""
    if not isinstance(body.get("question"), str) or not body["question"]:
        raise LabError("L32", "plan: an estimation plan names the question whose values it estimates (--question)")
    _ref(state, body["question"], "plan", "question", {"question"})
    if body.get("hypotheses"):
        raise LabError("L32", "plan: an estimation plan tests no hypothesis; a plan that decides one is confirmatory")
    if body.get("decision") is not None or body.get("criterion") is not None:
        raise LabError("L32", "plan: an estimation plan has no decision rule: it fixes what is estimated, how and on "
                              "what, and reports the values. A rule for deciding makes it a confirmatory plan of a "
                              "hypothesis")
    estimands = body.get("estimands")
    if not isinstance(estimands, dict) or not estimands:
        raise LabError("L32", "plan: an estimation plan names its estimands (--estimand NAME=\"variable\" or "
                              "NAME='{\"variable\": …, \"conditions\": {…}}'), fixed before any run")
    runs = body.get("runs", 1)
    if not isinstance(runs, int) or isinstance(runs, bool) or runs < 1:
        raise LabError("L32", "plan: runs must be a positive integer")
    for name, q in estimands.items():
        if not isinstance(name, str) or not NAME_TOKEN_RE.match(name):
            raise LabError("L32", f"plan: estimand name {name!r}: letters, digits and _, starting with a letter")
        if not isinstance(q, dict) or not isinstance(q.get("variable"), str) or not q["variable"].strip():
            raise LabError("L32", f"plan: estimand {name} binds a result by its variable: {{\"variable\": …}}")
        extra = set(q) - {"variable", "conditions", "statistic", "field", "run", "table"}
        if extra:
            raise LabError("L32", f"plan: estimand {name} has {', '.join(sorted(extra))}; an estimand has variable, "
                                  f"conditions, statistic, field, run and table")
        if "table" in q and not isinstance(q["table"], bool):
            raise LabError("L32", f"plan: estimand {name}: table is true (a table estimand: every result with its "
                                  f"variable and conditions) or false")
        if q.get("conditions") is not None and not isinstance(q["conditions"], dict):
            raise LabError("L32", f"plan: estimand {name}: conditions is an object")
        if q.get("field", "value") not in _claimset.QUANTITY_FIELDS:
            raise LabError("L32", f"plan: estimand {name}: field is one of {', '.join(_claimset.QUANTITY_FIELDS)}")
        r = q.get("run")
        if r is not None and (not isinstance(r, int) or isinstance(r, bool) or not 1 <= r <= runs):
            raise LabError("L32", f"plan: estimand {name}: run is a deciding run's number, 1 to {runs}")
        if runs > 1 and r is None:
            raise LabError("L32", f"plan: estimand {name}: with {runs} deciding runs, say which run it reads (run)")


NAME_TOKEN_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def estimand_matches(state, plan_version, runs):
    """{name: [result events]}: every result of the deciding runs that each estimand of an estimation plan matches
    (§5.7.8): its variable, its conditions, its statistic, in its run."""
    out = {}
    est = plan_version["body"].get("estimands") if isinstance(plan_version["body"].get("estimands"), dict) else {}
    for name, q in est.items():
        if not isinstance(q, dict):
            out[name] = []
            continue
        pool = runs if not isinstance(q.get("run"), int) else runs[q["run"] - 1:q["run"]]
        out[name] = [r for run in pool for r in state.results_of.get(run["id"], [])
                     if not is_withheld(r) and _decision.observed(r["body"]) == q.get("variable")
                     and all(_conditions(r["body"]).get(k) == v for k, v in _conditions(q).items())
                     and (q.get("statistic") is None or r["body"].get("statistic") == q.get("statistic"))]
    return out


def is_table_estimand(q, matches):
    """Whether an estimand reports a table (§5.7.8, as amended on 2026-11-16): it says so (table: true), or it matches
    several results of the deciding runs, all of which it then reports."""
    return isinstance(q, dict) and (q.get("table") is True or len(matches) > 1)


def bind_estimands(state, plan_version, runs):
    """{name: (result event or None, value or None)} for each estimand of a decided estimation plan (§5.7.8): the one
    result of the deciding runs it binds, as a decision rule's quantity binds; None when it binds none or several
    (a table estimand: estimand_matches gives all its results)."""
    out = {}
    est = plan_version["body"].get("estimands") if isinstance(plan_version["body"].get("estimands"), dict) else {}
    matches = estimand_matches(state, plan_version, runs)
    for name, q in est.items():
        if not isinstance(q, dict):
            out[name] = (None, None)
            continue
        hits = matches.get(name, [])
        if len(hits) != 1:
            out[name] = (None, None)
            continue
        v = _claimset.read_field(hits[0]["body"], q.get("field") or "value")
        out[name] = (hits[0], v if _claimset.rule_number(v) else None)
    return out


def missing_diagnostics(state, plan_version, runs):
    """[(run ID, diagnostic)] for each diagnostic the plan requires that a deciding run reports no result of
    (§5.7.5): a visible result whose variable is the diagnostic's name."""
    out = []
    for run in runs:
        if is_withheld(run):
            continue
        reported = {_decision.observed(r["body"]) for r in state.results_of.get(run["id"], []) if not is_withheld(r)}
        for d in plan_version["body"].get("diagnostics") or []:
            if isinstance(d, str) and d not in reported:
                out.append((run["id"], d))
    return out


def rehearsal(state, plan_id, run):
    """What a rehearsal of a plan found (§5.7.2, *Rehearsals*, as amended on 2026-12-10): an exploratory run under a
    confirmatory or estimation plan, checked as if it were each of the plan's deciding runs. Returns (problems, values):
    the problems a deciding run like it would meet (a failed command, a quantity or an estimand that binds no result or
    several, a missing diagnostic or exclusion count, a rule that cannot be evaluated), and the value each quantity
    or estimand binds. Never the verdict: a rehearsal checks that the test can be decided, not how it comes out."""
    pv = state.plan_rule_version(plan_id)
    problems, values = [], {}
    if pv is None or pv["body"].get("kind") not in PLANNED_KINDS:
        return problems, values
    b = run["body"]
    if b.get("exit_status") != "success":
        problems.append(f"the command ended {b.get('exit_status')} (exit code {b.get('exit_code')}): a deciding run "
                        f"that ends so leaves its results missing")
    rows = [r["body"] for r in state.results_of.get(run["id"], []) if not is_withheld(r)]
    if not rows:
        problems.append("the run wrote no results (results.json, §5.10.1)")
    body = pv["body"]
    n = body.get("runs") if isinstance(body.get("runs"), int) and body.get("runs") > 0 else 1
    if body.get("kind") == "estimation":
        for name, hits in estimand_matches(state, pv, [run]).items():
            q = (body.get("estimands") or {}).get(name)
            if not hits:
                problems.append(f"estimand '{name}' matches no result")
            elif len(hits) == 1 or is_table_estimand(q, hits):
                v = [_claimset.read_field(h["body"], (q or {}).get("field") or "value") for h in hits]
                values[name] = v[0] if len(v) == 1 else f"{len(v)} values"
    else:
        rule = body.get("decision") if isinstance(body.get("decision"), dict) else {}
        hyps = [h for h in body.get("hypotheses") or [] if isinstance(h, str)]
        rules = ([(h, _decision.effective(rule, h, state.same_hypothesis)) for h in hyps]
                 if _decision.per_hypothesis(rule) else [(None, rule)])
        for h, eff in rules:
            if not _decision.computed(eff):
                continue                            # a judged rule: nothing to compute
            got = _decision.verdict(eff, [rows] * n)     # the rehearsal stands for each deciding run
            values.update(got["values"])
            problems += [f"{h}: {x}" if h else x for x in got["problems"]]
    problems += [f"diagnostic '{d}' is not reported" for _, d in missing_diagnostics(state, pv, [run])]
    problems += [f"exclusion '{x}' is not counted (a result whose variable names it or says excluded)"
                 for x in uncounted_exclusions(state, pv, [run])]
    return list(dict.fromkeys(problems)), values


def rehearsed(state, plan_id):
    """The exploratory runs under a plan: its rehearsals (§5.7.2)."""
    root = state.root(plan_id)
    return [e for e in state.events if e.get("type") == "run" and not is_withheld(e)
            and e["body"].get("label") == "exploratory" and isinstance(e["body"].get("plan"), str)
            and state.get(e["body"]["plan"]) is not None and state.root(e["body"]["plan"]) == root]


def first_run_notice(state, run):
    """The notice for the first run of a record made before any confirmatory or estimation plan (§5.7.6), or None."""
    if not isinstance(run, dict) or run.get("type") != "run" or run["body"].get("label") != "exploratory":
        return None
    if any(e.get("type") == "run" and e["id"] != run["id"] for e in state.events if isinstance(e, dict)):
        return None
    if any(not is_withheld(e) and e["body"].get("kind") in PLANNED_KINDS
           for e in state.events if isinstance(e, dict) and e.get("type") == "plan"):
        return None
    return (f"{run['id']} is exploratory, and the record has no planned test yet. Anything it shows can suggest a "
            f"hypothesis (recorded {'--basis exploration' if state.v025 else '--from-exploration'} "
            f"--prompted-by {run['id']}), never confirm one: a hypothesis or "
            f"estimate you mean to report as planned is planned before the run that decides it (claimset lab plan "
            f"--kind confirmatory, or --kind estimation)")


def check_approval(state, body, by, eid):
    """Rule L22: an approval is written by a human, or by an agent on a human's behalf with the human's words."""
    _ref(state, _req(body, "target", "approval"), "approval", "target")
    _persons_word(state, body, by, "L22", "approval", "approvals", ask=ASK_APPROVAL)


def _persons_word(state, body, by, rule, what, plural, ask=None):
    """A person's word (L22 for an approval, L37 for a void decision): written by a human actor as themselves, or by
    an agent with `on_behalf_of` naming a human actor and the person's non-empty `words`."""
    actor = state.latest(by)
    kind = None if actor is None or is_withheld(actor) else actor["body"].get("kind")
    behalf = body.get("on_behalf_of")
    if kind == "human":
        if behalf is not None:
            raise LabError(rule, f"{what}: a human writes {plural} as themselves; on_behalf_of is for an agent "
                                 f"recording a human's word")
        return
    if kind != "agent":
        raise LabError(rule, f"{what}: {plural} are written by a human, or by an agent on a human's behalf")
    if behalf is None:
        raise LabError(rule, f"{what}: {plural} are a person's; an agent never writes them on its own judgement. "
                             f"Record the supervisor's word with --on-behalf-of (their actor ID) and --words (their "
                             f"reply, verbatim)", ask=ask)
    _ref(state, behalf, what, "on_behalf_of", {"actor"})
    h = state.latest(behalf)
    if not is_withheld(h) and h["body"].get("kind") != "human":
        raise LabError(rule, f"{what}: {behalf} is not a human actor; {plural} are given by people")
    if not isinstance(body.get("words"), str) or not body["words"].strip():
        raise LabError(rule, f"{what}: give the human's words, as they gave them (--words)", ask=ask)
    _check_given(body, what, state)


def plan_approved(state, plan_version_id):
    """Whether an approval of a plan was written after the given version of it (rule L23). A withheld approval
    is counted: its target cannot be checked (§8)."""
    root, pos = state.root(plan_version_id), state.pos.get(plan_version_id, -1)
    for e in state.events:
        if e["type"] != "approval" or state.pos.get(e["id"], -1) <= pos:
            continue
        if is_withheld(e):
            return True
        t = e["body"].get("target")
        if isinstance(t, str) and state.get(t) is not None and state.root(t) == root:
            return True
    return False


def check_run(state, body, by, eid):
    label = _enum(body, "label", "run_label", "run")
    _enum(body, "exit_status", "exit_status", "run")
    cmd = body.get("command")
    if not isinstance(cmd, list) or not cmd or not all(isinstance(c, str) for c in cmd):
        raise LabError("schema", "run: command must be a non-empty list of strings")
    cod = body.get("codings")
    if cod is not None and not state.legacy:
        raise LabError("schema", "run: the codings a run read are the qualitative extension's since lab record "
                                 "v0.20 (ext.qualitative.codings), written by the tool")
    if cod is not None and not (isinstance(cod, dict) and isinstance(cod.get("path"), str)
                                and HASH_RE.match(str(cod.get("hash", ""))) and isinstance(cod.get("count"), int)):
        raise LabError("schema", "run: codings is {path, hash, count}, written by the tool")
    for f in ("outputs", "data"):
        for o in body.get(f) or []:
            if not isinstance(o, dict) or not o.get("path") or not HASH_RE.match(str(o.get("hash", ""))):
                raise LabError("schema", f"run: each {f} entry needs a path and a sha256 hash")
    res = body.get("results")
    if res is not None:
        if not state.results_in_files:
            raise LabError("schema", "run: results files are from lab record v0.23; this record keeps its results "
                                     "as result events")
        if not (isinstance(res, dict) and set(res) == {"path", "rows"} and isinstance(res.get("path"), str)
                and isinstance(res.get("rows"), int) and not isinstance(res.get("rows"), bool) and res["rows"] > 0):
            raise LabError("schema", "run: results is {path, rows}, the run's results file and its number of rows, "
                                     "written by the tool (§5.10)")
        if res["path"] not in {o.get("path") for o in body.get("outputs") or [] if isinstance(o, dict)}:
            raise LabError("L36", f"run: its results file {res['path']} is not among its outputs")
    if label == "exploratory" and state.v025:
        held, spent = held_out(state), None
        for d in body.get("data") or []:
            if d["hash"] in held:
                spent = spent_holdouts(state) if spent is None else spent
                if d["hash"] not in spent:
                    raise LabError("L41", f"run: {d['path']} is held out of the exploration of {held[d['hash']]}; "
                                          f"an exploratory run does not read it until it is spent, once every plan "
                                          f"that reads it is decided (§5.3). Run on the data the exploration may see")
    elif label == "confirmatory" and state.v025:
        held, seen = held_out(state), None
        for d in body.get("data") or []:
            if d["hash"] in held:
                seen = exploratory_inputs(state) if seen is None else seen
                if d["hash"] in seen:
                    raise LabError("L41", f"run: {d['path']} was held out of the exploration of {held[d['hash']]}, "
                                          f"and exploratory run {seen[d['hash']]} has read it since it was spent; "
                                          f"no confirmatory run reads it again, a repeat included (§5.3). Test on "
                                          f"data the exploration has not seen")
    plan_id = body.get("plan")
    if plan_id is not None:
        _ref(state, plan_id, "run", "plan", {"plan"})
    version = body.get("plan_version")
    if version is not None:
        if plan_id is None:
            raise LabError("schema", "run: plan_version without plan")
        _ref(state, version, "run", "plan_version", {"plan"})
        if state.root(version) != state.root(plan_id):
            raise LabError("L12", f"run: {version} is not a version of plan {plan_id}")
    if label == "confirmatory":
        if plan_id is None:
            raise LabError("L5", "run: a confirmatory run names the confirmatory or estimation plan it carries out")
        refuse(run_gaps(state, plan_id, version))


def check_result(state, body, by, eid):
    if state.results_in_files:
        raise LabError("L4", "result: in records begun under lab record v0.23 or later, a run's results are the rows "
                             "of its results file, written by `claimset lab run`; no result event is written")
    run_id = _ref(state, _req(body, "run", "result"), "result", "run", {"run"})
    _req(body, "quantity" if state.legacy else "variable", "result")
    v = body.get("value")
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        raise LabError("schema", "result: value must be a finite number")
    src = _req(body, "source", "result")
    run = state.get(run_id)
    if not is_withheld(run) and src not in {o.get("path") for o in run["body"].get("outputs") or []}:
        raise LabError("L4", f"result: source '{src}' is not an output of {run_id}")


def check_deviation(state, body, by, eid):
    _ref(state, _req(body, "plan", "deviation"), "deviation", "plan", {"plan"})
    _ref(state, _req(body, "run", "deviation"), "deviation", "run", {"run"})
    _req(body, "text", "deviation")
    reason = body.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise LabError("L7", "deviation: a reason is required")


def check_merge(state, body, by, eid):
    agents = body.get("agents")
    if not isinstance(agents, list) or not all(isinstance(a, str) for a in agents):
        raise LabError("schema", "merge: 'agents' must be a list of actor IDs")
    if not agents and not body.get("contributors"):
        raise LabError("schema", "merge: 'agents' is required: the agent logs merged")
    for a in agents:
        if a not in state.actors:
            raise LabError("L12", f"merge: '{a}' is not a registered actor")
        if a in state.merged:
            raise LabError("L10", f"merge: the log of {a} was already merged by {state.merged[a]}")
    contributors = body.get("contributors")
    if contributors is not None:
        if not state.results_in_files:
            raise LabError("schema", "merge: contributor logs are from lab record v0.23")
        if not isinstance(contributors, list) or not contributors:
            raise LabError("schema", "merge: 'contributors' is a list of the contributor logs merged, by path")
        for c in contributors:
            name = c[len(CONTRIBUTORS_DIR) + 1:-len(".jsonl")] if isinstance(c, str) and \
                c.startswith(CONTRIBUTORS_DIR + "/") and c.endswith(".jsonl") else None
            if name is None or not SIDE_LOG_RE.match(name) or is_agent_log(name):
                raise LabError("schema", f"merge: '{c}' is not a contributor log (contributors/<key>.jsonl)")
            if name in state.merged:
                raise LabError("L10", f"merge: {c} was already merged by {state.merged[name]}")
    n = body.get("events_merged")
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise LabError("schema", "merge: 'events_merged' must be a non-negative integer")


BODY_CHECKS = {
    "init": check_init, "actor": check_actor, "question": check_question,
    "hypothesis": check_hypothesis, "status": check_status, "assumption": check_assumption,
    "decision": check_decision, "check": check_check, "artefact": check_artefact, "note": check_note,
    "plan": check_plan, "approval": check_approval, "run": check_run, "result": check_result,
    "deviation": check_deviation, "merge": check_merge, "paper": check_paper,
    "claimset": check_claimset, "relocation": check_relocation,
    "term": check_term, "source": check_source, "extension": check_extension,
    "stage": check_stage,
}


# ---------------------------------------------------------------- the lab

class Lab:
    """A lab directory holding `lab.jsonl`."""

    def __init__(self, root, clock=utc_now):
        self.root = Path(root)
        self.log_path = self.root / "lab.jsonl"
        self.lock_path = self.root / ".lock"
        self.clock = clock
        self.writes_earlier = False       # see _current

    # -- creation and reading
    @classmethod
    def create(cls, root, title, repository=None, clock=utc_now, study=None, lab_spec_version=None, continues=None):
        """A new record. `lab_spec_version`: begin it under an earlier version of the specification than the
        tool's, whose rules it then follows (for tests, and for tools that write records of that version)."""
        lab = cls(root, clock=clock)
        lab.writes_earlier = bool(lab_spec_version)
        if lab.log_path.exists():
            raise LabError("init", f"{lab.log_path} already exists")
        lab.root.mkdir(parents=True, exist_ok=True)
        (lab.root / "runs").mkdir(exist_ok=True)
        (lab.root / "agents").mkdir(exist_ok=True)
        # Receipts from several working copies are combined when their branches are merged (§7.1).
        (lab.root / ".gitattributes").write_text("anchors.jsonl merge=union\n", encoding="utf-8")
        now = clock()
        if study is None and lab.root.resolve().parent.parent.name == "claimset" and lab.root.name == "lab":
            study = lab.root.resolve().parent.name          # claimset/<study>/lab (§3)
        body = {"lab_spec_version": lab_spec_version or LAB_SPEC_VERSION, "working_title": title,
                "repository": repository,
                "started_at": now}
        if study is not None:
            body["study"] = study
        if continues:
            body["continues"] = continues                   # §5.1: the record this one carries on
        lab.append("init", body, by=None)
        return lab

    def exists(self):
        return self.log_path.exists()

    @staticmethod
    def _read_path(path, label):
        events = []
        with open(path, encoding="utf-8") as fh:
            for n, line in enumerate(fh, start=1):
                if not line.strip():
                    continue
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise LabError("L2", f"{label} line {n} is not valid JSON: {exc}") from None
        return events

    def read(self):
        """All events in the main log, parsed. Raises LabError on unreadable lines."""
        if not self.log_path.exists():
            raise LabError("init", f"no lab record at {self.log_path}; create one with `claimset lab init --study "
                                   f"NAME --title …`, or name the lab with --study or --lab")
        return self.attach_results(self._read_path(self.log_path, "lab.jsonl"))

    def attach_results(self, events):
        """Give each run event that names a results file (§5.10) the file's rows, read from its run's folder."""
        out = []
        for e in events:
            body = e.get("body") if isinstance(e, dict) else None
            if isinstance(body, dict) and e.get("type") == "run" and isinstance(body.get("results"), dict) \
                    and isinstance(e.get("id"), str) and isinstance(body["results"].get("path"), str):
                e = RunEvent(e)
                path = self.root / "runs" / e["id"] / body["results"]["path"]
                try:
                    e.results_rows = self._rows(path)
                except (OSError, ValueError) as exc:
                    e.results_problem = f"its results file {path} could not be read ({exc})"
            out.append(e)
        return out

    def _rows(self, path):
        cache = self.__dict__.setdefault("_rows_cache", {})
        st = path.stat()
        key = (str(path), st.st_mtime_ns, st.st_size)
        if key not in cache:
            cache[key] = _results.read(path)
        return cache[key]

    def state(self):
        """State of the main log."""
        st = State()
        for e in self.read():
            st.apply(e)
        return st

    # -- agent logs (§3.5)
    def agent_log_path(self, actor):
        return self.root / AGENTS_DIR / f"{actor}.jsonl"

    def agent_log_name(self, actor):
        return side_log_rel(actor)

    def side_log_path(self, name):
        return self.root / side_log_rel(name)

    def agent_logs(self):
        """Actor IDs that have an agent log, in actor order."""
        d = self.root / AGENTS_DIR
        names = [p.stem for p in d.glob("*.jsonl")] if d.is_dir() else []
        return sorted((n for n in names if re.match(r"^AC\d+$", n)), key=lambda a: int(a[2:]))

    def contributor_logs(self):
        """The names of the contributors' logs (§3.7), by key and number."""
        d = self.root / CONTRIBUTORS_DIR
        names = [p.name[:-len(".jsonl")] for p in d.glob("*.jsonl")] if d.is_dir() else []
        return sorted((n for n in names if SIDE_LOG_RE.match(n) and not is_agent_log(n)), key=side_log_order)

    def side_logs(self):
        """Every agent log and contributor log, agents first (§3.5, §3.7)."""
        return self.agent_logs() + self.contributor_logs()

    def read_side(self, name):
        path = self.side_log_path(name)
        if not path.exists():
            raise LabError("L10", f"{name} has no log" if is_agent_log(name) else f"there is no log {side_log_rel(name)}")
        return self.attach_results(self._read_path(path, side_log_rel(name)))

    def read_agent(self, actor):
        return self.read_side(actor)

    def open_log(self, by, st):
        """The side log `by` writes to (its name), or None for the main log. An agent with an open agent log
        writes there; a contributor's actor writes to the contributor's open log, and to no other (L35)."""
        if not isinstance(by, str):
            return None
        if is_agent_log(by):
            return by if by not in st.merged and self.agent_log_path(by).exists() else None
        key = by.split(".")[0] if "." in by else None
        if key is None or not CONTRIBUTOR_KEY_RE.match(key):
            return None
        mine = [n for n in self.contributor_logs() if log_prefix(n) == key]
        open_ = [n for n in mine if n not in st.merged]
        if not open_:
            raise LabError("L35", f"{by} is a contributor's actor, and {key} has no open log: open your next one "
                                  f"with `claimset lab contribute`")
        return open_[-1]

    def view(self, by=None, main=None):
        """The state a writer sees: its open side log (an agent's, or a contributor's) on top of the main log where
        it started, or the main log if `by` writes to the main log."""
        main = self.read() if main is None else main
        st = State()
        for e in main:
            st.apply(e)
        name = self.open_log(by, st) if by is not None else None
        if name is None:
            return st
        return self.side_state(main, name)

    def side_state(self, main, name):
        """The state of a side log: the main log up to its base, and its own events."""
        side = self.read_side(name)
        base = agent_base(main, side)
        if base is None:
            raise LabError("L10", f"the log {side_log_rel(name)} does not start from an event of the main log")
        v = State(owner=log_prefix(name), log=name)
        for e in main[:base]:
            v.apply(e)
        for e in side:
            v.apply(e)
        v.base, v.agent_events = base, side
        return v

    def open_agent_logs(self, main=None):
        """The side logs not yet merged: agents' and contributors'."""
        st = self.view(main=main)
        return [a for a in self.side_logs() if a not in st.merged]

    def contribute(self, orcid=None, github=None, name=None):
        """Open a contributor's next log (§3.7); for their first, register them in it. Returns (log name, the
        registration event or None)."""
        key = contributor_key(orcid, github)
        with self._lock():
            main = self.read()
            st = State()
            for e in main:
                st.apply(e)
            if not st.results_in_files:
                raise LabError("L34", f"contributor logs are from lab record v0.23; this record was begun under "
                                      f"{'.'.join(map(str, st.spec_version or ()))}")
            mine = [n for n in self.contributor_logs() if log_prefix(n) == key]
            if any(n not in st.merged for n in mine):
                open_ = next(n for n in mine if n not in st.merged)
                raise LabError("L35", f"{key} already has an open log, {side_log_rel(open_)}: write there until the "
                                      f"owner merges it")
            n = len(mine) + 1
            log = key if n == 1 else f"{key}.{n}"
            registered = any(isinstance(i, str) and i.startswith(key + ".AC") for i in st.by_id)
            if not registered and not name:
                raise LabError("schema", "contribute: give your name (--name) for your registration")
            path = self.side_log_path(log)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        event = None
        if not registered:
            body = {"kind": "human", "name": name}
            body.update({"orcid": key} if orcid else {"github": github})
            try:
                event = self.append("actor", body, by=f"{key}.AC1")
            except LabError:
                path.unlink()
                raise
        return log, event

    def start_agent(self, actor):
        """Start an agent log for `actor`; its writes go there until it is merged."""
        with self._lock():
            st = self.state()
            if actor not in st.actors:
                raise LabError("L8", f"'{actor}' is not a registered actor; register it in the main log first")
            if actor in st.merged:
                raise LabError("L10", f"the log of {actor} was merged by {st.merged[actor]}; an agent log is used "
                                      f"once, so register a new actor for new concurrent work")
            path = self.agent_log_path(actor)
            if path.exists():
                raise LabError("L10", f"{actor} already has an agent log at {path}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
            return path

    # -- writing
    def append(self, etype, body, by, supersedes=None):
        """Check and append one event to the writer's log; return it. Raises LabError if refused.

        Events by an actor with an open agent log go to that log (§3.5); all others to the main log.
        """
        with self._lock():
            main = self.read() if self.log_path.exists() else []
            st = self.view(by, main) if main else State()
            eid = st.next_id(etype)
            body = derive_origin(st, etype, body)
            self._current(st, main)
            st.check(etype, eid, by, body, supersedes)
            head = st.head()
            path = self.side_log_path(st.log) if st.owner else self.log_path
            seq = len(st.agent_events) + 1 if st.owner else len(st.events) + 1
            event = {
                "seq": seq,
                "id": eid,
                "type": etype,
                "at": self.clock(),
                "by": by,
                "prev": header_hash(head) if head else GENESIS_PREV,
                "content_hash": content_hash(body),
                "supersedes": supersedes,
                "origin": None,
                "tool": TOOL_RELEASE,
                "body": body,
            }
            self._write_lines(path, [event])
            return event

    def check_current(self):
        """Refuse a record begun under an earlier version of the specification (L29), for a command that writes or
        exports; a record not yet begun passes."""
        if self.log_path.exists():
            main = self.read()
            self._current(self.view(main=main), main)

    def _current(self, st, main):
        """Refuse to write to a record begun under an earlier version of the specification (§2, L29): the tool writes
        records of its own version, and such a record is continued with the release that wrote it. It stays
        readable here (`view`, `summary`, `verify`). `writes_earlier`: set for a record created under an earlier
        version on purpose (`Lab.create(lab_spec_version=…)`: tests of how such records are read and checked)."""
        if not main or st.spec_version is None or self.writes_earlier:
            return
        if st.spec_version < version_tuple(BASELINE_VERSION):
            begun = ".".join(map(str, st.spec_version))
            raise LabError("L29", f"the record was begun under lab record specification {begun}; this tool writes "
                                  f"records of v{BASELINE_VERSION} and later only. Continue the study with the release that "
                                  f"wrote it (`pip install 'claimset=={LAST_EARLIER_RELEASE}'`), and export it "
                                  f"there; `claimset migrate` then brings the exported claimset to the current "
                                  f"format. The record stays readable here: `claimset lab view`, `summary`, "
                                  f"`verify`")

    def merge(self, by, actors=None):
        """Merge agent logs into the main log (§3.5). Returns the merge event.

        The merge event is written first, followed by the merged events in order of `at`
        (each agent's own order kept; ties broken by actor, then seq). Either all of them
        are written or none.
        """
        with self._lock():
            main = self.read()
            st = State()
            for e in main:
                st.apply(e)
            available = [a for a in self.side_logs() if a not in st.merged]
            names = []
            for a in (list(actors) if actors else available):
                if not is_agent_log(a) and CONTRIBUTOR_KEY_RE.match(a):     # a contributor's key: their open log
                    open_ = [n for n in available if log_prefix(n) == a]
                    if not open_:
                        raise LabError("merge", f"{a} has no open log to merge")
                    a = open_[-1]
                names.append(a)
            if not names:
                raise LabError("merge", "there are no unmerged agent or contributor logs")
            logs = {}
            for a in names:
                if a in st.merged:
                    raise LabError("L10", f"the log of {a} was already merged by {st.merged[a]}")
                events = self.read_side(a)
                problems = verify_agent_log(main, a, events)
                if problems:
                    p = problems[0]
                    raise LabError(p["rule"] if p["rule"] in ("L34", "L35") else "L10",
                                   f"the log {side_log_rel(a)} does not verify (seq {p['seq']} {p['id'] or ''}: "
                                   f"[{p['rule']}] {p['message']}); nothing was merged")
                logs[a] = events
            names = sorted(set(names), key=side_log_order)
            rank = {a: i for i, a in enumerate(names)}
            streams = [[(e["at"], rank[a], e["seq"], a, i) for i, e in enumerate(logs[a])] for a in names]
            order = [(a, logs[a][i]) for _, _, _, a, i in heapq.merge(*streams)]

            agents = [a for a in names if is_agent_log(a)]
            contributors = [side_log_rel(a) for a in names if not is_agent_log(a)]
            body = {"agents": agents, "events_merged": len(order)}
            if contributors:
                body["contributors"] = contributors
            mid = st.next_id("merge")
            st.check("merge", mid, by, body, None)
            out = [{"seq": len(st.events) + 1, "id": mid, "type": "merge", "at": self.clock(), "by": by,
                    "prev": header_hash(st.head()), "content_hash": content_hash(body), "supersedes": None,
                    "origin": None, "body": body}]
            st.apply(out[0])
            for a, e in order:
                try:
                    st.check(e["type"], e["id"], e["by"], e["body"], e["supersedes"])
                except LabError as exc:
                    raise LabError(exc.rule, f"cannot merge {e['id']}: {exc.message}; nothing was merged") from None
                m = {"seq": len(st.events) + 1, "id": e["id"], "type": e["type"], "at": e["at"], "by": e["by"],
                     "prev": header_hash(st.head()), "content_hash": e["content_hash"],
                     "supersedes": e["supersedes"],
                     "origin": {"log": side_log_rel(a), "seq": e["seq"], "header_hash": header_hash(e)},
                     "body": e["body"]}
                m = carry_results(e, m)
                st.apply(m)
                out.append(m)
            self._write_lines(self.log_path, out)
            return out[0]

    @staticmethod
    def _write_lines(path, events):
        data = "".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n" for e in events)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())

    def _lock(self):
        lab = self

        class _Lock:
            def __enter__(self_inner):
                deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
                lab.root.mkdir(parents=True, exist_ok=True)
                while True:
                    try:
                        fd = os.open(lab.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                        os.write(fd, f"{os.getpid()} {time.time()}".encode())
                        os.close(fd)
                        return self_inner
                    except FileExistsError:
                        try:
                            if time.time() - lab.lock_path.stat().st_mtime > LOCK_STALE_SECONDS:
                                lab.lock_path.unlink()
                                continue
                        except FileNotFoundError:
                            continue
                        if time.monotonic() > deadline:
                            raise LabError("lock", f"{lab.lock_path} is held by another writer")
                        time.sleep(0.05)

            def __exit__(self_inner, *exc):
                try:
                    lab.lock_path.unlink()
                except FileNotFoundError:
                    pass
                return False

        return _Lock()


# ---------------------------------------------------------------- verification

def agent_base(main, agent):
    """Number of main-log events an agent log starts from (its first event's prev), or None."""
    if not agent:
        return len(main)
    first_prev = agent[0].get("prev") if isinstance(agent[0], dict) else None
    for i in range(len(main), 0, -1):
        if header_hash(main[i - 1]) == first_prev:
            return i
    return None


def verify_events(events, base=(), owner=None, log=None):
    """Check a sequence of parsed events against rules L2 and L8-L12 and the body checks.

    For an agent log, `owner` is its actor and `base` the main-log events it started from.
    Returns a report: {"ok", "events", "withheld", "unchecked_types", "errors": [{seq, id, rule, message}]}.
    """
    errors = []
    st = State(owner=owner)
    for e in base:
        st.apply(e)
    st.base = len(base)
    prev = header_hash(base[-1]) if base else GENESIS_PREV
    withheld = 0
    unchecked = set()
    group = None  # the merge being read: {"id", "agents", "left"}

    def close_group(seq):
        if not group:
            return
        if group["left"] > 0:
            errors.append({"seq": seq, "id": group["id"], "rule": "L10",
                           "message": f"{group['id']} announces {group['n']} merged events but "
                                      f"{group['n'] - group['left']} follow it"})
        errors.extend(_merge_order_errors(group))

    for i, e in enumerate(events, start=1):
        if not isinstance(e, dict):
            errors.append({"seq": i, "id": None, "rule": "L2", "message": "event is not an object"})
            continue
        eid = e.get("id")

        def err(rule, msg):
            errors.append({"seq": e.get("seq"), "id": eid, "rule": rule, "message": msg})

        missing = [k for k in HEADER_FIELDS + ("body",) if k not in e]
        if missing:
            err("L2", f"missing fields {missing}")
            prev = header_hash(e)
            continue
        if e["seq"] != i:
            err("L2", f"seq is {e['seq']}, expected {i}: an event was removed, added or reordered")
        if e["prev"] != prev:
            err("L2", "prev does not match the previous event's header: the chain is broken here")
        prev = header_hash(e)
        malformed = [k for k, ok in (
            ("seq", isinstance(e["seq"], int) and not isinstance(e["seq"], bool)),
            ("id", isinstance(eid, str)), ("type", isinstance(e["type"], str)),
            ("at", isinstance(e["at"], str) and AT_RE.match(e["at"])),
            ("by", e["by"] is None or isinstance(e["by"], str)),
            ("supersedes", e["supersedes"] is None or isinstance(e["supersedes"], str)),
            ("body", isinstance(e["body"], dict))) if not ok]
        if malformed:
            err("L2", f"malformed fields {malformed} (at is a UTC time like 2026-10-15T10:00:00Z)")
            st.apply(e)
            continue
        if is_withheld(e):
            withheld += 1
            b = e["body"]
            if b.get("reason") not in ENUM["withheld_reason"]:
                err("L2", "withheld body needs a reason from the allowed list")
        elif content_hash(e["body"]) != e["content_hash"]:
            err("L2", "content_hash does not match the body: the body was changed after writing")
        etype = e["type"]
        expected_prefix = INIT_ID if etype == "init" else PREFIX.get(etype)
        m = ID_RE.match(str(eid))
        ns = m.group(1) if m else None
        if etype == "init":
            if eid != INIT_ID:
                err("L12", "the init event's ID is INIT")
        elif expected_prefix is None:
            err("L12", f"unknown event type '{etype}'")
        elif not m or m.group(2) != expected_prefix:
            err("L12", f"ID '{eid}' does not have the prefix {expected_prefix} of type {etype}")
        if eid in st.by_id:
            err("L12", f"duplicate ID '{eid}'")

        origin = e.get("origin")
        if owner is not None:
            if ns != owner:
                err("L10" if is_agent_log(owner) else "L34",
                    f"events in the {'agent' if is_agent_log(owner) else 'contributor'} log of {owner} have IDs "
                    f"starting {owner}.")
            if origin is not None:
                err("L10", "events in an agent log have origin null")
        else:
            if origin is None:
                close_group(e["seq"])
                group = None
                if ns is not None:
                    err("L10", f"'{eid}' has an agent-log ID but no origin: only merged events carry one")
            else:
                olog = origin.get("log") if isinstance(origin, dict) else None
                oname = olog.split("/", 1)[1][:-len(".jsonl")] if isinstance(olog, str) and "/" in olog \
                    and olog.endswith(".jsonl") else None
                ok = (isinstance(origin, dict) and isinstance(origin.get("seq"), int)
                      and HASH_RE.match(str(origin.get("header_hash", ""))) and ns is not None
                      and oname is not None and SIDE_LOG_RE.match(oname) and log_prefix(oname) == ns
                      and olog == side_log_rel(oname))
                if not ok:
                    err("L10", "origin must be {log: agents/<actor>.jsonl or contributors/<key>.jsonl, seq, "
                               "header_hash} matching the ID")
                if group is None or group["left"] <= 0 or ns not in group["agents"]:
                    err("L10", f"merged event '{eid}' does not belong to the merge before it")
                else:
                    group["left"] -= 1
                    group["items"].append((e, ns, origin.get("seq") if ok else None))

        if etype == "merge" and is_withheld(e):
            err("L10", "merge events are never withheld: they hold no content, only which logs were merged")
        if is_withheld(e) and etype in PREFIX:
            try:
                st.check_header(etype, eid, e["by"], e["supersedes"])
            except LabError as exc:
                err(exc.rule, exc.message)
        if is_withheld(e) or etype not in IMPLEMENTED:
            if etype not in IMPLEMENTED and etype in PREFIX:
                unchecked.add(etype)
            st.apply(e)
            continue
        try:
            st.check(etype, eid, e["by"], e["body"], e["supersedes"])
        except LabError as exc:
            err(exc.rule, exc.message)
        if etype == "merge" and owner is None:
            n = e["body"].get("events_merged") if isinstance(e["body"].get("events_merged"), int) else 0
            agents = e["body"].get("agents") if isinstance(e["body"].get("agents"), list) else []
            contribs = e["body"].get("contributors") if isinstance(e["body"].get("contributors"), list) else []
            members = {a for a in agents if isinstance(a, str)}
            members |= {log_prefix(c.split("/")[-1][:-len(".jsonl")]) for c in contribs
                        if isinstance(c, str) and c.endswith(".jsonl")}
            group = {"id": eid, "agents": members, "left": n, "n": n, "items": []}
        st.apply(e)
    if owner is None:
        close_group(len(events))
    if log:
        for x in errors:
            x["log"] = log
    return {"ok": not errors, "events": len(events), "withheld": withheld,
            "unchecked_types": sorted(unchecked), "errors": errors}


def _actor_num(actor):
    return int(actor[2:]) if re.match(r"^AC\d+$", str(actor)) else 0


def _merge_order_key(e, actor, seq):
    return (e.get("at") or "", side_log_order(actor) if SIDE_LOG_RE.match(str(actor)) else (2, str(actor), 0), seq)


def _merge_order_errors(group):
    """The merged events of one merge: each log complete from seq 1 in its own order, interleaved as §3.5 says."""
    items = group["items"]
    if any(not isinstance(s, int) for _, _, s in items):
        return []  # reported already as a malformed origin
    errors, streams = [], {}
    for e, actor, s in items:
        streams.setdefault(actor, []).append((e, s))
    for actor, xs in streams.items():
        if [s for _, s in xs] != list(range(1, len(xs) + 1)):
            errors.append({"seq": xs[0][0]["seq"], "id": group["id"], "rule": "L10",
                           "message": f"{group['id']} does not merge the log of {actor} whole and in its own order"})
    if errors:
        return errors
    expected = [e["id"] for _, _, _, e in heapq.merge(
        *[[(*_merge_order_key(e, a, s), e) for e, s in xs] for a, xs in sorted(
            streams.items(), key=lambda kv: _merge_order_key({}, kv[0], 0)[1])], key=lambda t: t[:3])]
    if expected != [e["id"] for e, _, _ in items]:
        errors.append({"seq": items[0][0]["seq"], "id": group["id"], "rule": "L10",
                       "message": f"the events merged by {group['id']} are not in the order of §3.5 "
                                  f"(by time, each agent's own order kept)"})
    return errors


def verify_agent_log(main, actor, events, log=None):
    """Errors in one side log, an agent's or a contributor's (`actor`: the log's name), checked on its own (rules
    L10, L34, L35 and L2-L12 within the log)."""
    log = log or side_log_rel(actor)
    base = agent_base(main, events)
    if base is None:
        return [{"seq": 1, "id": None, "rule": "L10", "log": log,
                 "message": "the first event's prev is not the header of any main-log event"}]
    return verify_events(events, base=main[:base], owner=log_prefix(actor), log=log)["errors"]


def verify_agents(lab, main, check_files=True):
    """Rules L10, L34 and L35 across logs: every agent and contributor log verifies, and merged events match the
    log they came from."""
    errors = []
    st = State()
    for e in main:
        if isinstance(e, dict):
            st.apply(e)
    merged_events = {}
    for e in main:
        o = e.get("origin") if isinstance(e, dict) else None
        if isinstance(o, dict):
            olog = o.get("log")
            name = olog.split("/", 1)[1][:-len(".jsonl")] if isinstance(olog, str) and "/" in olog \
                and olog.endswith(".jsonl") else str(e.get("id")).split(".")[0]
            merged_events.setdefault(name, []).append(e)
    present = set(lab.side_logs())
    for actor in sorted((a for a in set(st.merged) - present if SIDE_LOG_RE.match(a)), key=side_log_order):
        errors.append({"seq": None, "id": None, "rule": "L10", "log": side_log_rel(actor),
                       "message": f"the log of {actor} was merged by {st.merged[actor]} but is missing"})
    for actor in sorted(present, key=side_log_order):
        log = lab.agent_log_name(actor)
        try:
            events = lab.read_agent(actor)
        except LabError as exc:
            errors.append({"seq": None, "id": None, "rule": exc.rule, "log": log, "message": exc.message})
            continue
        if is_agent_log(actor) and actor not in st.actors:
            errors.append({"seq": None, "id": None, "rule": "L10", "log": log,
                           "message": f"{actor} is not a registered actor, so it cannot have an agent log"})
        errors += verify_agent_log(main, actor, events, log)
        if actor in st.merged:
            done = merged_events.get(actor, [])
            merge_event = st.get(st.merged[actor])
            base = agent_base(main, events) if events else None
            if merge_event is not None and base is not None and merge_event.get("seq", 0) <= base:
                errors.append({"seq": merge_event.get("seq"), "id": merge_event.get("id"), "rule": "L10",
                               "message": f"{merge_event.get('id')} comes before the main-log event "
                                          f"the log of {actor} started from"})
            for m in done:
                o = m["origin"]
                if not isinstance(o.get("seq"), int):
                    continue  # reported by verify_events
                a = events[o["seq"] - 1] if 1 <= o["seq"] <= len(events) else None
                same = a is not None and header_hash(a) == o.get("header_hash") and all(
                    a.get(k) == m.get(k) for k in ("id", "type", "at", "by", "content_hash", "supersedes"))
                if not same:
                    errors.append({"seq": m["seq"], "id": m["id"], "rule": "L10",
                                   "message": f"merged event does not match event {o['seq']} of {log}"})
            if len(events) != len(done):
                errors.append({"seq": None, "id": None, "rule": "L10", "log": log,
                               "message": f"{len(events)} events in the agent log but {len(done)} were merged"
                                          f" by {st.merged[actor]}: the log changed after it was merged"})
        elif check_files:
            for x in verify_run_files(lab, events):
                x["log"] = log
                errors.append(x)
    return errors


def verify_run_files(lab, events):
    """Rule L13: each run directory holds exactly the files recorded in the run's outputs."""
    errors = []
    for e in events:
        if not isinstance(e, dict) or e.get("type") != "run" or is_withheld(e) or not isinstance(e.get("body"), dict):
            continue
        if not isinstance(e.get("id"), str) or not ID_RE.match(e["id"]):
            continue
        outputs = e["body"].get("outputs")
        if not isinstance(outputs, list) or not all(isinstance(o, dict) and isinstance(o.get("path"), str)
                                                    for o in outputs):
            continue  # reported by the run body check
        rdir = lab.root / "runs" / e["id"]
        recorded = {o["path"]: o.get("hash") for o in outputs}
        if not rdir.is_dir():
            if recorded:
                errors.append({"seq": e["seq"], "id": e["id"], "rule": "L13",
                               "message": f"run directory {rdir} is missing"})
            continue
        present = {str(p.relative_to(rdir)).replace(os.sep, "/") for p in rdir.rglob("*") if p.is_file()}
        for path, h in recorded.items():
            if path not in present:
                errors.append({"seq": e["seq"], "id": e["id"], "rule": "L13", "message": f"output {path} is missing"})
            elif file_hash(rdir / path) != h:
                errors.append({"seq": e["seq"], "id": e["id"], "rule": "L13",
                               "message": f"output {path} was changed after the run"})
        for path in sorted(present - set(recorded)):
            errors.append({"seq": e["seq"], "id": e["id"], "rule": "L13",
                           "message": f"file {path} was added to the run directory after the run"})
        res = e["body"].get("results")
        if isinstance(res, dict) and isinstance(res.get("path"), str) and res["path"] in present:
            try:
                n = len(_results.read(rdir / res["path"]))
            except (OSError, ValueError) as exc:
                errors.append({"seq": e["seq"], "id": e["id"], "rule": "L36",
                               "message": f"results file {res['path']}: {exc}"})
                continue
            if n != res.get("rows"):
                errors.append({"seq": e["seq"], "id": e["id"], "rule": "L36",
                               "message": f"results file {res['path']} has {n} rows, the run records {res.get('rows')}"})
    return errors


def verify_layout(lab, st):
    """L19: a lab in claimset/<study>/lab belongs to that study."""
    folder = lab.root.resolve()
    if folder.name == "lab" and folder.parent.parent.name == "claimset":
        name = folder.parent.name
        if st.study is None and (st.spec_version or (0, 0)) >= (0, 6):
            return [{"seq": 1, "id": INIT_ID, "rule": "L19",
                     "message": f"the lab is in claimset/{name}/ but names no study"}]
        if st.study is not None and st.study != name:
            return [{"seq": None, "id": None, "rule": "L19",
                     "message": f"the lab is in claimset/{name}/ but its study is '{st.study}': move it with "
                                f"`claimset lab move` or name the study in a relocation"}]
    return []


def layout_notes(lab, st):
    """Hypotheses with a result that no claimset reports, once the record names claimsets; build files that would
    ship the studies inside a package."""
    from .layout import missing_ignores, studies_top
    notes = []
    if st.claimsets:
        covered = set()
        for p in st.claimsets.values():
            covered |= {st.root(q) for q in (p.get("body") or {}).get("questions") or [] if isinstance(q, str)}
        finals = final_statuses(st)
        for root in [e["id"] for e in st.events if e.get("type") == "hypothesis" and e["id"] == st.root(e["id"])]:
            h = st.latest(root)
            q = (h.get("body") or {}).get("question") if h else None
            final = (finals.get(root) or {}).get("body") or {}
            decided = final.get("to") in ("supported", "not_supported", "inconclusive") \
                or bool(st.strict and st.decided_plans_for(root))
            if decided and (not isinstance(q, str) or st.root(q) not in covered):
                notes.append(f"{root} has a result but its question {q} is in no claimset: it is reported nowhere")
    top = studies_top(lab.root)
    if top is not None:
        for name, line in missing_ignores(top):
            notes.append(f"{name} does not leave the studies out of package builds: add the line '{line}'")
    return notes


def verify(lab, check_files=True, remote=False):
    try:
        events = lab.read()
    except LabError as exc:
        return {"ok": False, "events": 0, "withheld": 0, "unchecked_types": [],
                "errors": [{"seq": None, "id": None, "rule": exc.rule, "message": exc.message}]}
    from .anchor import verify_anchors, verify_confirmatory_anchoring, verify_remote

    rep = verify_events(events)
    rep.setdefault("warnings", [])
    if check_files:
        rep["errors"] += verify_run_files(lab, events)
    if check_files:
        from .sources import verify_source_files
        rep["errors"] += verify_source_files(lab, events)
        seen = State()
        for e in events:
            if isinstance(e, dict):
                seen.apply(e)
        for _name, impl, _mod in seen.declared():
            if impl is not None and hasattr(impl, "verify"):
                rep["errors"] += impl.verify(lab, events)
    rep["errors"] += verify_anchors(lab, events)
    rep["errors"] += verify_confirmatory_anchoring(lab, events)
    rep["errors"] += verify_agents(lab, events, check_files)
    st = State()
    for e in events:
        if isinstance(e, dict):
            st.apply(e)
    rep["agents"] = {}
    for a in lab.side_logs():                         # agents' and contributors' logs (§3.5, §3.7)
        try:
            n = len(lab.read_side(a))
        except LabError:
            n = None
        rep["agents"][a] = {"events": n, "merged_by": st.merged.get(a)}
        if a not in st.merged:
            try:
                view = lab.side_state(events, a)
            except LabError:
                continue
            for x in verify_confirmatory_anchoring(lab, view.events, owner=a):
                x["log"] = lab.agent_log_name(a)
                rep["errors"].append(x)
    rep["notes"] = []
    st = State()
    for e in events:
        st.apply(e)
    rep["errors"] += verify_layout(lab, st)
    rep["notes"] += layout_notes(lab, st)
    rep["notes"] += actor_notes(st, events)
    signed = [e.get("id") for e in events if isinstance(e, dict) and "signature" in e]
    for name in lab.side_logs():
        try:
            signed += [e.get("id") for e in lab.read_side(name) if isinstance(e, dict) and "signature" in e]
        except LabError:
            pass
    if signed:                                      # §4.7: kept, not checked
        rep["notes"].append(f"{len(signed)} event(s) carry a signature ({', '.join(map(str, signed[:5]))}"
                            f"{', …' if len(signed) > 5 else ''}): this version of the specification defines no "
                            f"signature algorithm, so they are kept and not checked (§4.7)")
    if check_files:
        from .sources import source_notes
        rep["notes"] += source_notes(lab, events)
    for root in st.plan_roots:
        d = st.deciding_runs(root)
        if d:
            unclear = []
            for f in plan_flags(st, d[0], d[1], lab=lab, notes=unclear):
                rep["notes"].append(f"plan {root}: {f.replace('_', ' ')}")
            rep["notes"] += unclear
    for root, runs in st.plan_runs.items():
        for r in runs:
            dup = [x for x in duplicate_runs(st, r) if st.pos[x] < st.pos[r["id"]]]
            if dup and not is_withheld(r):
                rep["notes"].append(f"run {r['id']} repeats {', '.join(dup)}: same command, code version, seeds and "
                                    f"parameters under another plan")
    if remote:
        r = verify_remote(lab)
        rep["errors"] += r["errors"]
        rep["notes"] += r["notes"]
        rep["warnings"] += r.get("warnings", [])
    rep["ok"] = not rep["errors"]
    return rep


def deciding_note(state, plan_id, correcting=False):
    """What a plan's deciding runs are so far (§5.7.2, as amended on 2026-12-10): said before each confirmatory run,
    and when a plan that already has confirmatory runs is corrected. "" for a plan of another kind or without runs
    yet when `correcting`."""
    pv = state.plan_rule_version(plan_id)
    if pv is None or pv["body"].get("kind") not in PLANNED_KINDS:
        return ""
    n = pv["body"].get("runs", 1)
    runs = state.counted_runs(plan_id)
    if correcting and not runs:
        return ""
    label = state.label(state.root(plan_id))

    def shown(r):
        b = r["body"]
        results = "no results" if not state.results_of.get(r["id"]) else "results"
        return f"{r['id']} ({b.get('exit_status')}, {results})"

    made = f"{len(runs)} of its {n} deciding runs" + (f": {', '.join(shown(r) for r in runs)}" if runs else "")
    if correcting:
        out = (f"{label} has {made}. A correction gives it no new deciding runs, and the version that decides it is "
               f"{state.label(pv['id'])}, the one its first deciding run named: this correction changes neither "
               f"(§5.7.2).")
    else:
        k = len(runs) + 1
        out = (f"this is deciding run {k} of {n} of {label}" + (", the last" if k == n else "")
               + (f"; counted so far: {', '.join(shown(r) for r in runs)}" if runs else "") + ".")
    stopped = state.stopped_runs(plan_id)
    if stopped:
        out += (f" {', '.join(r['id'] for r in stopped)} failed without writing a result: repeat the plan "
                f"(plan --repeat-of {label}) and make it void, rather than spend further runs on it (§5.7.4).")
    return out
