"""What to do next in a lab record (lab record §2, principle 8): the steps still open, in order, each with the command
that does it. For an agent picking up the work, and printed after every writing command, so that a record is carried
through to its end without the agent holding the whole skill in mind.

    steps(events, actor=None, anchored=True, drafts=None) -> [(what, command)], the first being the next step; []
                                                 when the record has nothing left but export. `drafts` is
                                                 [(name, drafted events)] (lab record §3.6)
"""

import re

from .summary import build

FINAL = ("supported", "not_supported", "inconclusive", "revised", "abandoned")


def steps(events, actor=None, anchored=True, drafts=None):
    s = build(events)
    drafts = [(n, d) for n, d in (drafts or []) if d]
    drafted = [e for _, d in drafts for e in d]
    dname = drafts[0][0] if drafts else "plan"
    you = actor or next((a["id"] for a in s["actors"] if a["kind"] == "agent"), None) or "<your actor ID>"
    by = f"--by {you}"
    humans = [a["id"] for a in s["actors"] if a["kind"] == "human"]
    human = humans[0] if humans else "<their actor ID>"
    out = []
    if not any(a["kind"] == "agent" for a in s["actors"]):
        out.append(("register yourself as the agent doing the work, with the model your system prompt names",
                    'claimset lab actor --kind agent --name "<your system, e.g. Claude Code>" --label "research" '
                    '--model "<provider>|<model name>|<version>|<identifier>" --record-source self_reported'))
    if not humans:
        out.append(("register the person who supervises the study, with their own words",
                    f'claimset lab actor --kind human --name "<their name>" --orcid <iD> --words "<their reply, '
                    f'verbatim>" --given-at <when> --channel chat {by}'))
    staged = any(q.get("stage") for q in s["questions"]) or not s["questions"] and _staged(events)
    if not s["questions"] and not any(e["type"] == "question" for e in drafted):
        if staged:
            out.append(("agree the research questions with the supervisor in a draft, recorded only once they agree "
                        "(lab record §3.6): draft each question with the stage you propose, exploration unless the "
                        "study already holds a basis for a hypothesis on it (the literature, a theory, the "
                        "supervisor, the brief), and for a question in confirmation its hypotheses (--basis) and "
                        "their plans; show the draft, grouped by stage, and revise it until they agree",
                        f'claimset lab question "<the question>" --stage exploration --draft {dname} {by}'))
        else:
            out.append(("agree the research question with the supervisor, with what you expect and how each "
                        "expectation will be tested, in a draft that is recorded only once they agree (lab record "
                        "§3.6): draft the question, its terms, the hypotheses and their plans with --draft, show the "
                        "draft, and revise it until they agree",
                        f'claimset lab question "<the question>" --draft {dname} {by}'))
    for name, d in drafts:
        kinds = {}
        for e in d:
            kinds[e["type"]] = kinds.get(e["type"], 0) + 1
        held = ", ".join(f"{n} {t}{'s' if n > 1 else ''}" for t, n in kinds.items())
        out.append((f"show the draft {name} ({held}) to {human}, one topic at a time, and revise it with them (--draft "
                    f"{name} --supersedes ID) until they agree; then record it with their words. Do not run its "
                    f"plans before. Write and commit the analysis code its plans will run before you record it: each "
                    f"plan records the code commit, and a deciding run made with other code is flagged "
                    f"code_changed_after_plan",
                    f"claimset lab draft show {name}; once they agree: claimset lab draft record {name} {by} "
                    f'--on-behalf-of {human} --words "<their reply>" --given-at <when> --channel conversation'))
    asked = {h["question"] for h in s["hypotheses"]} | {p["question"] for p in s["plans"] if p["kind"] == "estimation"}
    asked |= {(e.get("body") or {}).get("question") for e in drafted if e["type"] in ("hypothesis", "plan")}
    ran = bool(s["runs"]["total"])
    stage = {q["id"]: q.get("stage") for q in s["questions"]}
    protocol = any(isinstance(e, dict) and e.get("type") == "protocol" for e in list(events) + drafted)
    searched = protocol                         # a protocol recorded, as against one asked for below
    for q in s["questions"]:
        if q["id"] not in asked and q.get("stage") == "exploration":
            if not ran and not protocol:    # who searches the wider literature, asked once (lab record §5.3)
                protocol = True
                out.append((f"before exploring {q['id']}, ask {human} how the wider literature on it is searched: by "
                            f"you (the tool searches EntryLib's published claims itself; you search the engines "
                            f"you can reach), by them (they search and give you what they find), or both; or whether "
                            f"it waits until {q['id']} moves to confirmation (then begin exploring: the tool asks "
                            f"again then). Record the answer as the review protocol, each source with who searches "
                            f"it, then each search as it is run, and capture each work read (claimset lab capture, "
                            f"screen, extract)",
                            f'claimset lab protocol --question {q["id"]} --source "EntryLib (by the tool)" '
                            f'--source "<engine> (by {you}|by {human})" --include "<what a work must meet>" {by}; '
                            f'then, for each search: claimset lab search --in "<engine>" --query "<as run>" '
                            f'--results <n> {by}'))
            if not ran:                     # a study that has explored may end there (lab record §5.3)
                out.append((f"explore {q['id']}: run the analyses as exploratory and record what they suggest (a note; "
                            f"a hypothesis --basis exploration --prompted-by <the run>); when the supervisor agrees that a hypothesis is ready "
                            f"to be tested, move {q['id']} to confirmation with their words",
                            f"claimset lab run {by} -- <the analysis>; then: claimset lab stage {q['id']} {by} "
                            f'--on-behalf-of {human} --words "<their reply>"'))
            continue
        if q["id"] not in asked:
            out.append((f"state what you expect for {q['id']}" + (
                            ": runs were made already, so say whether one suggested it (rule L31)" if ran else
                            ", before any run informs it; or, to report a value rather than decide a hypothesis, "
                            "plan its estimate (claimset lab plan --kind estimation)"),
                        f'claimset lab hypothesis "<the statement>" --question {q["id"]} --draft {dname} '
                        + (('--basis literature|theory|supervisor|brief|review|other --basis-ref <where> '
                            + ('(or --basis exploration --prompted-by <the run or result that suggested it>) '
                               if ran else "")) if q.get("stage") else
                           ('--from-exploration --prompted-by <the run or result that suggested it> (or '
                            '--independence "<what it rests on instead>") ' if ran else ""))
                        + by))
    planned = {h for p in s["plans"] if p["kind"] != "exploratory" for h in p["hypotheses"]}
    planned |= {h for e in drafted if e["type"] == "plan" for h in (e.get("body") or {}).get("hypotheses") or []}
    loose = [h["id"] for h in s["hypotheses"] if h["status"] in ("proposed", "testing") and h["id"] not in planned]
    exploring = {}
    for h in s["hypotheses"]:
        if h["id"] in loose and stage.get(h["question"]) == "exploration":
            exploring.setdefault(h["question"], []).append(h["id"])
    for q, hs in exploring.items():
        out.append((f"{', '.join(hs)} came out of the exploration of {q}. Ask {human} whether {q} moves to "
                    f"confirmation, for a planned test on data the exploration did not see; or record "
                    f"{', '.join(hs)} as exploration (a status, with the runs that suggest it), and the study may end "
                    f"there" + ("" if searched else f". The search of the wider literature waited: ask now how it is "
                                                   f"searched, before the test is planned (claimset lab protocol)"),
                    f'claimset lab stage {q} {by} --on-behalf-of {human} --words "<their reply>" --summary "<what '
                    f'the exploration found>"'))
    loose = [h for h in loose if h not in {x for hs in exploring.values() for x in hs}]
    if loose:
        out.append((f"agree the design of the test of {', '.join(loose)} with the supervisor, one topic at a time "
                    f"(what is compared, the data, the measures, the test and its level, what counts as supported), "
                    f"in a draft of its plan, recorded once they agree, with where each choice came from; record "
                    f"the earlier work it "
                    f"relies on as premises (a hypothesis stating each, supported by the passage of the work: "
                    f"claimset lab screen <work>, claimset lab extract <work> --for <premise>), and cite them in its "
                    f"status",
                    f'claimset lab plan --kind confirmatory --hypotheses {" ".join(loose)} --draft {dname} --design "…" '
                    f'--analysis "…" --framework … --quantity NAME=… --supported "…" --not-supported "…" '
                    f'--choice "measure|…|supervisor" --requires-approval {by}'))
    for p in s["plans"]:                        # rehearsed before its deciding run (§5.7.2, *Rehearsals*)
        if p["kind"] in ("confirmatory", "estimation") and not p["runs"] and not p.get("rehearsals") \
                and not p.get("void"):
            out.append((f"rehearse {p['id']} before its deciding run: run its command as planned on data the "
                        f"exploration may read (never the hold-out); the tool checks that every quantity binds one "
                        f"result, the diagnostics and exclusions are reported and the rule can be evaluated, and "
                        f"never says the verdict",
                        f"claimset lab run --plan {p['id']} --rehearse --data <exploration data> {by} -- <the command>"))
    for p in s["plans"]:
        if p["awaiting_approval"]:
            shown = p.get("label") or p["id"]           # the revision shown is the revision approved (§4.3)
            out.append((f"show {shown} to {human} and ask whether they approve it as written; do not run it before "
                        f"they answer",
                        f'claimset lab approve {shown} {by} --on-behalf-of {human} --words "<their reply>" '
                        f'--given-at <when> --channel conversation'))
    for p in s["plans"]:
        if p["kind"] != "exploratory" and p.get("stopped") and not p.get("decided") and not p.get("void"):
            run = p["stopped"][0]
            out.append((f"deciding run {run} of {p['id']} failed without writing a result, so the plan could be "
                        f"decided only with that result missing: do not spend more runs on it. Record what went wrong, "
                        f"fix it, repeat the plan, make the repeat's runs, and make {p['id']} void on {human}'s word "
                        f"(lab record §5.7.4)",
                        f'claimset lab deviate --plan {p["id"]} --run {run} --text "<what went wrong>" --reason "<why>" {by}; then: claimset '
                        f'lab plan --repeat-of {p["id"]} --design "<the design>" {by}; after its runs: claimset lab '
                        f'void {p["id"]} --repeated-by <the repeat> --defect <the deviation> --why "…" {by} '
                        f'--on-behalf-of {human} --words "<their reply>"'))
            continue
        if p["kind"] != "exploratory" and not p["awaiting_approval"] and not p["done"] and not p.get("decided") \
                and not p.get("void"):
            out.append((f"run the test {p['id']} plans, exactly as planned, with the code committed "
                        f"when the plan was written; if the code has to change, correct the plan (--supersedes "
                        f"{p['id']}) and have it approved again before any data it decides on is seen, since a "
                        f"deciding run with other code is flagged code_changed_after_plan",
                        f"claimset lab run --plan {p['id']} {by} -- <the command>"))
    basis = {h["id"]: h.get("basis") for h in s["hypotheses"]}
    for p in s["plans"]:
        if p["kind"] != "confirmatory" or p["done"] or p.get("decided") or p.get("void"):
            continue                            # asked before the plan runs: what was decided is corrected (§4.3)
        for h in p["hypotheses"]:
            why = _prior_result(basis.get(h))
            if why:
                b = basis[h]
                out.append((f"{h}, which {p['id']} tests, rests on {why}: ask {human} whether its result was obtained "
                            f"before this record (lab record v0.26 §5.4). If it was, correct the hypothesis with "
                            f"--obtained, then test it on new data or re-derive it; or cite the result as a premise "
                            f"instead of testing it again",
                            f'claimset lab hypothesis "<its statement>" --supersedes {h} --basis {b.get("kind")} '
                            f'--basis-ref {b.get("ref") or "<where it was obtained>"} --obtained {by}'))
    status = {h["id"]: h["status"] for h in s["hypotheses"]}
    for p in s["plans"]:
        open_ = [h for h in p["hypotheses"] if status.get(h) in ("proposed", "testing")]
        if p["kind"] != "exploratory" and (p["done"] or p.get("decided")) and not p.get("void") and open_:
            out.append((f"read the verdict of {p['id']} and record it for {', '.join(open_)}",
                        f"claimset lab verdict {p['id']}; then claimset lab status {open_[0]} <the verdict> "
                        f'--plan {p["id"]} --evidence {" ".join(p["runs"]) or "<its runs>"} --why "…" {by}'))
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


def _staged(events):
    """Whether the record was begun under lab record v0.25 or later, whose questions have stages."""
    from .core import STAGES_VERSION, version_tuple
    init = next((e for e in events if isinstance(e, dict) and e.get("type") == "init"), None)
    v = (init or {}).get("body", {}).get("lab_spec_version") if isinstance((init or {}).get("body"), dict) else None
    return v is not None and version_tuple(v) >= STAGES_VERSION


def line(events, actor=None, anchored=True, drafts=None):
    """The next step in one line, or what is left when nothing is."""
    todo = steps(events, actor, anchored, drafts)
    if not todo:
        return ("nothing left to record. Before you export, check that every goal of the brief is met: go through "
                "the requirements you listed when you fitted the brief, and for each one find what in the record "
                "meets it (a planned estimate, a test, a diagnostic its runs report, a note); if one is not met, "
                "record why in a note, or agree a plan for it with the supervisor. Then export the claimset "
                "(claimset lab export), agree with the supervisor how each claim's evidence will be shown (a figure "
                "wherever one fits, drawn from the recorded results), complete it with the claimset-submit skill, "
                "and preview it before submitting (claimset preview), for the supervisor to check (claimset preview "
                "--checked, with their words)")
    what, command = todo[0]
    return f"{what}: {command}"
