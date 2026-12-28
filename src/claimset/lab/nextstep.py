"""What to do next in a lab record (lab record §2, principle 8): the steps still open, in order, each with the command
that does it. For an agent picking up the work, printed after every writing command, by `claimset setup` and by
`claimset studies` at the start of a session, so that a record is carried through every step of the lab skill's path
without the agent holding the whole skill in mind. Each step is short: what to do, the command, and the part of the
skill (claimset-lab) that says more.

    steps(events, actor=None, anchored=True, drafts=None) -> [(what, command)], the first being the next step; []
                                                 when the record has nothing left but export. `drafts` is
                                                 [(name, drafted events)] (lab record §3.6)
    line(events, ...) -> the next step in one line
"""

import re

from .core import State, plan_gaps, run_gaps, verdict_gaps
from .summary import build

FINAL = ("supported", "not_supported", "inconclusive", "revised", "abandoned")

#: The stages a question may begin in, each in a few words, as the person who supervises is asked to choose
#: (lab record §5.3): a stage is a matter of data, so a question with none has no choice to make.
STAGES = ("exploration, the default (you look; findings are candidates, not tested results); confirmation (a "
          "hypothesis or estimate fixed in a plan they approve before the data that decide it); or both in turn "
          "(the test's data set aside: --holdout). By proof or by argument alone: no stage to choose")
#: How the person's choice is recorded with the question (L48).
CHOSEN = "record their reply in their words (--on-behalf-of, --words), or --unconfirmed if nobody answers"

#: A note that lists the brief's requirements (the lab skill's path, step 2) begins with these words.
_BRIEF = re.compile(r"^\s*brief\b", re.I)


def _state(events):
    """The record's state, as the rules read it: what stands in the way of an action is asked of it (`*_gaps`), so
    that a step offered here is never one a rule of order refuses."""
    st = State()
    for e in events:
        st.apply(e)
    return st


def steps(events, actor=None, anchored=True, drafts=None):
    s = build(events)
    st = _state(events)
    drafts = [(n, d) for n, d in (drafts or []) if d]
    drafted = [e for _, d in drafts for e in d]
    dname = drafts[0][0] if drafts else "plan"
    you = actor or next((a["id"] for a in s["actors"] if a["kind"] == "agent"), None) or "<your actor ID>"
    by = f"--by {you}"
    humans = [a["id"] for a in s["actors"] if a["kind"] == "human"]
    human = humans[0] if humans else "<their actor ID>"
    staged = any(q.get("stage") for q in s["questions"]) or not s["questions"] and _staged(events)
    asked_question = bool(s["questions"]) or any(e["type"] == "question" for e in drafted)
    ran = bool(s["runs"]["total"])
    out = []
    if not any(a["kind"] == "agent" for a in s["actors"]):
        out.append(("register yourself as the agent doing the work, with the model your system prompt names "
                    "(claimset-lab, Starting)",
                    'claimset lab actor --kind agent --name "<your system, e.g. Claude Code>" --label "research" '
                    '--model "<provider>|<model name>|<version>|<identifier>" --record-source self_reported'))
    if not humans:
        first = "" if asked_question else (
            "ask the person who supervises, one at a time: (1) what the research question is; (2) the stage it "
            "begins in (the next step gives the choices); (3) their name and ORCID iD. Then ")
        out.append((first + "register the person who supervises with their reply giving their name (claimset-lab, "
                    "Starting)",
                    f'claimset lab actor --kind human --name "<their name>" --orcid <iD> --words "<their reply, '
                    f'verbatim>" {by}'))
    if not asked_question:
        if staged:
            out.append((f"draft the research question as {human} gave it, in exploration until they choose its "
                        f"stage (the next step) (claimset-lab, Starting)",
                        f'claimset lab question "<the question>" --stage exploration '
                        f'--on-behalf-of {human} --words "<their reply>" --draft {dname} {by}'))
            out.append((f"ask {human} the stage the question begins in: {STAGES}. Then {CHOSEN}. Show the draft "
                        f"and revise it until they agree (claimset-lab, exploring.md, Stages)",
                        f"claimset lab draft show {dname}"))
        else:
            out.append((f"agree the research question with the supervisor in a draft, with its hypotheses and how "
                        f"each is tested; show the draft and revise it until they agree (claimset-lab, exploring.md, Drafts)",
                        f'claimset lab question "<the question>" --draft {dname} {by}'))
    if asked_question and not ran and not _brief(events):
        out.append(("before any code, list in a note every requirement of the brief you were given (methods and "
                    "settings, data, measures, what to count or report), or say that the brief is the question "
                    "alone; once the script exists, name the line that meets each (claimset-lab, exploring.md, Fit the brief)",
                    f'claimset lab note "Brief requirements: <each, or: none beyond the question>" {by}'))
    for name, d in drafts:
        kinds = {}
        for e in d:
            kinds[e["type"]] = kinds.get(e["type"], 0) + 1
        held = ", ".join(f"{n} {t}{'s' if n > 1 else ''}" for t, n in kinds.items())
        out.append((f"show the draft {name} ({held}) to {human}, one topic at a time, and revise it (--draft {name} "
                    f"--supersedes ID) until they agree; commit the analysis code its plans will run before you "
                    f"record it, and run none of its plans before (claimset-lab, exploring.md, Drafts)",
                    f"claimset lab draft show {name}; once they agree: claimset lab draft record {name} {by} "
                    f'--on-behalf-of {human} --words "<their reply>"'))
    asked = {h["question"] for h in s["hypotheses"]} | {p["question"] for p in s["plans"] if p["kind"] == "estimation"}
    asked |= {(e.get("body") or {}).get("question") for e in drafted if e["type"] in ("hypothesis", "plan")}
    stage = {q["id"]: q.get("stage") for q in s["questions"]}
    protocol = any(isinstance(e, dict) and e.get("type") == "protocol" for e in list(events) + drafted)
    searched = protocol                         # a protocol recorded, as against one asked for below
    for q in s["questions"]:
        if q["id"] not in asked and q.get("stage") == "exploration":
            if not ran and not protocol:    # who searches the wider literature, asked once (lab record §5.3)
                protocol = True
                out.append((f"before exploring {q['id']}, ask {human} how the wider literature on it is searched: by "
                            f"you, by them, or both, and in which engines; or whether it waits until {q['id']} moves "
                            f"to confirmation (the tool asks again then). Record the answer as the review protocol "
                            f"(claimset-lab, sources.md)",
                            f'claimset lab protocol --question {q["id"]} --source "EntryLib (by the tool)" '
                            f'--source "<engine> (by {you}|by {human})" --include "<what a work must meet>" {by}'))
            if not ran:                     # a study that has explored may end there (lab record §5.3)
                out.append((f"explore {q['id']}. First propose a plan of the exploration to {human}: what you will "
                            f"look at, on which data, by which analyses, and when you stop. It is optional: if "
                            f"they want one, record it (claimset lab plan --kind exploratory …); if not, go on. "
                            f"Then: exploratory runs, and notes on what they suggest; when {human} agrees "
                            f"a hypothesis is ready to test, move {q['id']} to confirmation with their words "
                            f"(claimset-lab, exploring.md)",
                            f"claimset lab run {by} -- <the analysis>; later: claimset lab stage {q['id']} {by} "
                            f'--on-behalf-of {human} --words "<their reply>"'))
            continue
        if q["id"] not in asked:
            out.append((f"state what you expect for {q['id']}" + (
                            ", and whether a run suggested it (rule L31)" if ran else
                            ", before any run informs it; or plan an estimate to report a value instead "
                            "(claimset lab plan --kind estimation)") + " (claimset-lab, exploring.md, Hypotheses)",
                        f'claimset lab hypothesis "<the statement>" --question {q["id"]} --draft {dname} '
                        f'--subject <what it is about> --relation "<what it says of it>" --object <the outcome> '
                        + (('--basis literature|theory|supervisor|brief|review|other --basis-ref <where> '
                            + ('(or --basis exploration --prompted-by <the run or result that suggested it>) '
                               if ran else "")) if q.get("stage") else
                           ('--from-exploration --prompted-by <the run or result that suggested it> (or '
                            '--independence "<what it rests on instead>") ' if ran else ""))
                        + by))
    planned = {h for p in s["plans"] if p["kind"] != "exploratory" for h in p["hypotheses"]}
    planned |= {h for e in drafted if e["type"] == "plan" for h in (e.get("body") or {}).get("hypotheses") or []}
    loose = [h["id"] for h in s["hypotheses"] if h["status"] in ("proposed", "testing") and h["id"] not in planned]
    # what stands in the way of a planned test of each (L39, L40, L49), asked as the plan itself will be
    waits = {h: plan_gaps(st, {"hypotheses": [h], "new_data": "…"}, "confirmatory", [h]) for h in loose}
    exploring = {}
    for h in s["hypotheses"]:
        if any(g.need == "stage" for g in waits.get(h["id"], [])):
            exploring.setdefault(h["question"], []).append(h["id"])
    for q, hs in exploring.items():
        out.append((f"{', '.join(hs)} came out of the exploration of {q}: ask {human} whether {q} moves to "
                    f"confirmation, for a planned test on data the exploration did not see, or whether the study ends "
                    f"with the exploration" + ("" if searched else f". The search of the wider literature waited: ask "
                                                                  f"now how it is searched (claimset lab protocol)")
                    + " (claimset-lab, exploring.md, Stages)",
                    f'claimset lab stage {q} {by} --on-behalf-of {human} --words "<their reply>" --summary "<what '
                    f'the exploration found>"'))
    loose = [h for h in loose if h not in {x for hs in exploring.values() for x in hs}]
    for h in loose:                             # what the hypothesis must have before a plan names it
        needs = {g.need for g in waits[h]}
        if needs & {"basis", "atom"}:
            lacks = " and ".join(w for w, k in (("what it rests on (--basis)", "basis"),
                                                ("its atom, what it is about (--subject, --relation, --object)",
                                                 "atom")) if k in needs)
            out.append((f"{h} cannot be planned yet: give it {lacks} (claimset-lab, exploring.md, Hypotheses)",
                        f'claimset lab hypothesis "<its statement>" --supersedes {h} '
                        + ('--basis literature|theory|supervisor|brief|review|other --basis-ref <where> '
                           if "basis" in needs else "")
                        + ('--subject <what it is about> --relation "<what it says of it>" --object <the outcome> '
                           if "atom" in needs else "") + by))
    loose = [h for h in loose if not {g.need for g in waits[h]} & {"basis", "atom"}]
    if loose:
        out.append((f"agree the design of the test of {', '.join(loose)} with the supervisor, one topic at a time "
                    f"(what is compared, the data, the measures, the test and its level, what counts as supported), "
                    f"in a draft of its plan, with where each choice came from and its parts named as terms "
                    f"(claimset-lab, confirmation.md)",
                    f'claimset lab plan --kind confirmatory --hypotheses {" ".join(loose)} --draft {dname} --design "…" '
                    f'--studied TM… --cases TM… --lens TM… '
                    f'--analysis "…" --framework … --quantity NAME=… --supported "…" --not-supported "…" '
                    f'--choice "measure|…|supervisor" --requires-approval {by}'))
    proofs = {}                                 # a proof is checked, not sampled (§5.5, *Proofs*)
    for e in events:
        b = e.get("body") if isinstance(e, dict) and isinstance(e.get("body"), dict) else {}
        if e.get("type") == "status" and isinstance(b.get("proof"), dict) and isinstance(b.get("target"), str):
            proofs[st.root(b["target"])] = st.root(e["id"])
    checked = {st.root(c["target"]) for c in s["checks"] if isinstance(c.get("target"), str)}
    for h, status in proofs.items():
        if h not in checked and status not in checked:
            out.append((f"the proof of {h} ({status}) is unchecked: ask someone who did not write it to read or "
                        f"re-derive it, and record what they found (claimset-lab, exploring.md, Proofs)",
                        f'claimset lab check {status} --outcome confirmed|disputed|inconclusive --extent full|partial '
                        f'--notes "…" --on-behalf-of {human} --words "<their reply>" {by}'))
    for p in s["plans"]:                        # rehearsed before its deciding run (§5.7.2, *Rehearsals*)
        if p["kind"] in ("confirmatory", "estimation") and not p["runs"] and not p.get("rehearsals") \
                and not p.get("void"):
            out.append((f"rehearse {p['id']} before its deciding run: its command on data the exploration may read, "
                        f"never the hold-out (claimset-lab, confirmation.md, Rehearse the plan)",
                        f"claimset lab run --plan {p['id']} --rehearse --data <exploration data> {by} -- <the command>"))
    # what stands in the way of a deciding run of each planned test (L5, L16, L45, L23), as the run will be asked
    ways = {p["id"]: {g.need for g in run_gaps(st, p["id"])} for p in s["plans"] if p["kind"] != "exploratory"}
    for p in s["plans"]:
        if "approval" in ways.get(p["id"], ()) and not ways[p["id"]] & {"void", "decided", "repeat"}:
            shown = p.get("label") or p["id"]           # the revision shown is the revision approved (§4.3)
            out.append((f"show {shown} to {human} and ask whether they approve it as written; run nothing before "
                        f"they answer (claimset-lab, confirmation.md, Approvals)",
                        f'claimset lab approve {shown} {by} --on-behalf-of {human} --words "<their reply>"'))
    for p in s["plans"]:
        way = ways.get(p["id"])
        if way is None or "void" in way:
            continue
        if "repeat" in way:
            run = p["stopped"][0]
            out.append((f"deciding run {run} of {p['id']} failed without writing a result: run it no more. Record what "
                        f"went wrong, fix it, repeat the plan, make the repeat's runs, and make {p['id']} void on "
                        f"{human}'s word (claimset-lab, confirmation.md)",
                        f'claimset lab deviate --plan {p["id"]} --run {run} --text "<what went wrong>" --reason "<why>" {by}; then: claimset '
                        f'lab plan --repeat-of {p["id"]} --design "<the design>" {by}; after its runs: claimset lab '
                        f'void {p["id"]} --repeated-by <the repeat> --defect <the deviation> --why "…" {by} '
                        f'--on-behalf-of {human} --words "<their reply>"'))
            continue
        if not way and not (p["done"] and not st.strict):
            more = p.get("decided") is False and p["done"]          # a plan of several runs, some made
            out.append((f"run the test {p['id']} plans, exactly as planned, with the code committed when the plan was "
                        f"written; code changed since is flagged code_changed_after_plan, so correct the plan "
                        f"(--supersedes {p['id']}) and have it approved again first (claimset-lab, confirmation.md)"
                        + ("; it has runs still to make" if more else ""),
                        f"claimset lab run --plan {p['id']} {by} -- <the command>"))
    basis = {h["id"]: h.get("basis") for h in s["hypotheses"]}
    for p in s["plans"]:
        if p["kind"] != "confirmatory" or p["done"] or p.get("decided") or p.get("void"):
            continue                            # asked before the plan runs: what was decided is corrected (§4.3)
        for h in p["hypotheses"]:
            why = _prior_result(basis.get(h))
            if why:
                b = basis[h]
                out.append((f"{h}, which {p['id']} tests, rests on {why}: ask {human} whether that result was "
                            f"obtained before this record. If so, correct {h} with --obtained and test it on new data, "
                            f"or cite the result as a premise instead (lab record v0.26 §5.4)",
                            f'claimset lab hypothesis "<its statement>" --supersedes {h} --basis {b.get("kind")} '
                            f'--basis-ref {b.get("ref") or "<where it was obtained>"} --obtained {by}'))
    status = {h["id"]: h["status"] for h in s["hypotheses"]}
    for p in s["plans"]:
        open_ = [h for h in p["hypotheses"] if status.get(h) in ("proposed", "testing")]
        if p["kind"] == "exploratory" or p.get("void"):
            continue
        # a verdict is read once the plan is decided (L17): asked as the status will be
        open_ = [h for h in open_ if not verdict_gaps(st, p["id"], h)] if st.strict else (
            open_ if p["done"] or p.get("decided") else [])
        if open_:
            out.append((f"read the verdict of {p['id']} and record it for {', '.join(open_)}, whatever it is",
                        f"claimset lab verdict {p['id']}; then claimset lab status {open_[0]} <the verdict> "
                        f'--plan {p["id"]} --evidence {" ".join(p["runs"]) or "<its runs>"} --why "…" {by}'))
    if out and not ran and _current(events):    # who chose the stage, asked until the first run (lab record §5.3, L48)
        for q in s["questions"]:
            if not q.get("chosen") and not q.get("unconfirmed"):
                out.append((f"{q['id']} does not say who chose its stage ({q.get('stage')}): ask {human} whether it "
                            f"is the stage they want, and {CHOSEN} (claimset-lab, exploring.md, Stages)",
                            f'claimset lab question "<its text>" --supersedes {q["id"]} {by} '
                            f'--on-behalf-of {human} --words "<their reply>"'))
    if not anchored:
        out.append(("anchor the record, so its time is attested", "claimset lab anchor"))
    return out


#: Words in a basis's text that say its result already exists (lab record v0.26 §5.4, `claimset lab next`).
_PRIOR_WORDS = re.compile(r"\b(?:proved|proven|shown|established|known|derived|demonstrated|obtained)\b", re.I)
_DOI = re.compile(r"^(?:doi:|https?://(?:dx\.)?doi\.org/)?10\.\d{4,9}/\S+$", re.I)


def _prior_result(basis):
    """Why a hypothesis's basis looks like a result obtained before the record, when it does not say so
    (`obtained`): its `ref` names a claim of an entry or a DOI, or its text says the result was proved, shown,
    established or known. None otherwise."""
    if not isinstance(basis, dict) or basis.get("obtained") or basis.get("kind") == "exploration":
        return None
    ref = basis.get("ref") if isinstance(basis.get("ref"), str) else ""
    if "#C" in ref and ref.startswith("entrylib:"):
        return f"a published claim ({ref})"
    if _DOI.match(ref.strip()):
        return f"a published work ({ref})"
    m = _PRIOR_WORDS.search(basis.get("text") or "") if isinstance(basis.get("text"), str) else None
    if m:
        return f"a result its basis calls {m.group(0).lower()}"
    return None


def _current(events):
    """Whether the record was begun under the baseline or a later version: only such a record takes a
    question's kind of work (L48)."""
    from ..validate import BASELINE_VERSION
    from .core import version_tuple
    init = next((e for e in events if isinstance(e, dict) and e.get("type") == "init"), None)
    v = (init.get("body") or {}).get("lab_spec_version") if init else None
    return v is not None and version_tuple(v) >= version_tuple(BASELINE_VERSION)


def _brief(events):
    """Whether a note lists the brief's requirements (the lab skill's path, step 2)."""
    for e in events:
        if isinstance(e, dict) and e.get("type") == "note" and isinstance(e.get("body"), dict):
            text = e["body"].get("text")
            if isinstance(text, str) and _BRIEF.match(text):
                return True
    return False


def _staged(events):
    """Whether the record was begun under lab record v0.25 or later, whose questions have stages."""
    from .core import STAGES_VERSION, version_tuple
    init = next((e for e in events if isinstance(e, dict) and e.get("type") == "init"), None)
    v = (init or {}).get("body", {}).get("lab_spec_version") if isinstance((init or {}).get("body"), dict) else None
    return v is not None and version_tuple(v) >= STAGES_VERSION


#: What is left once the record holds nothing open, in order.
FINISH = ("nothing left to record. Finish in this order: (1) check every requirement of the brief against the record "
          "(a planned estimate, a test, a diagnostic its runs report, a note), and record in a note why one is not "
          "met; (2) claimset lab verify; (3) claimset lab export; (4) agree with the supervisor how each claim's "
          "evidence is shown, a figure wherever one fits, one per claim (claimset-submit); (5) claimset preview, and "
          "once the supervisor has checked it, claimset preview --checked \"<their words>\"")


def line(events, actor=None, anchored=True, drafts=None):
    """The next step in one line, or what is left when nothing is."""
    todo = steps(events, actor, anchored, drafts)
    if not todo:
        return FINISH
    what, command = todo[0]
    return f"{what}: {command}"
