"""Current state of a lab record, for whoever picks up the work (spec §2, principle 8)."""

from .core import (State, final_statuses, is_withheld, plan_approved, question_stage,
                   spent_holdouts, void_decisions)

OPEN_STATUSES = ("proposed", "testing")


def _text(event):
    if event is None or is_withheld(event):
        return "(withheld)"
    b = event["body"]
    for k in ("statement", "text", "working_title", "name", "path_or_uri"):
        if b.get(k):
            return b[k]
    if event["type"] == "status":
        return f"{b.get('target')} -> {b.get('to')}: {b.get('rationale', '')}"
    if event["type"] == "check":
        if b.get("on_behalf_of"):
            return (f"{b.get('target')}: {b.get('outcome')} ({b.get('extent')}), checked by {b['on_behalf_of']}, "
                    f"recorded by agent {event.get('by')}: \"{b.get('words', '')}\"")
        return f"{b.get('target')}: {b.get('outcome')} ({b.get('extent')})"
    if event["type"] == "run":
        return f"[{b.get('label')}, {b.get('exit_status')}] {' '.join(b.get('command') or [])}"
    if event["type"] == "result":
        return f"{b.get('variable', b.get('quantity'))} = {b.get('value')} ({b.get('run')})"
    if event["type"] == "plan":
        return f"[{b.get('kind')}] {b.get('design', '')}"
    if event["type"] == "approval":
        if b.get("on_behalf_of"):
            return (f"{b.get('target')} approved by {b['on_behalf_of']} at {b.get('given_at') or event.get('at')}, "
                    f"recorded by agent {event.get('by')}: \"{b.get('words', '')}\"")
        return f"approves {b.get('target')}"
    if event["type"] == "deviation":
        return f"{b.get('run')} vs {b.get('plan')}: {b.get('text', '')}"
    if event["type"] == "merge":
        return f"{b.get('events_merged')} events from {', '.join(b.get('agents') or [])}"
    if event["type"] == "term":
        from .qualitative import code_of
        code = code_of(b)
        crit = f"; coded when: {code.get('include')}" if isinstance(code, dict) else ""
        return f"{b.get('term')} [{b.get('kind')}]{crit}"
    if event["type"] == "source":
        bits = [b.get("title") or b.get("uri") or (b.get("files") or [{}])[0].get("path", "")]
        bits += [x for x in (b.get("venue"), b.get("published_at"), b.get("visibility")) if x]
        return " · ".join(str(x) for x in bits if x)
    if event["type"] == "coding":
        if b.get("withdrawn"):
            return f"{b.get('source')}: withdrawn"
        if b.get("none_apply"):
            return f"{b.get('source')}: no code applies"
        quote = f' "{b["quote"].get("exact")}"' if isinstance(b.get("quote"), dict) else " (whole source)"
        return f"{b.get('source')} {', '.join(b.get('codes') or [])}:{quote}"
    if event["type"] == "protocol":
        return f"sources {', '.join(b.get('sources') or [])}; include: {'; '.join(b.get('include') or [])}"
    if event["type"] == "search":
        return f"{b.get('source')}: {b.get('query')} ({b.get('results')} records)"
    if event["type"] in ("screening", "extract"):
        w = b.get("work") if isinstance(b.get("work"), dict) else {}
        name = f"{w.get('id_type')}:{w.get('target')}"
        if event["type"] == "screening":
            return f"{name} {b.get('stage')}: {b.get('decision')}" + (f", read {b['read']}" if b.get("read") else "") \
                + (f" ({b['reason']})" if b.get("reason") else "")
        passage = (b.get("quote") or {}).get("exact") if isinstance(b.get("quote"), dict) else b.get("text")
        return f"{name} {b.get('locator') or ''} for {', '.join(b.get('for') or [])}: \"{passage}\""
    return ""


def build(events):
    """Summarise a list of events into a plain dict."""
    st = State()
    for e in events:
        st.apply(e)

    roots = [e for e in st.events if e["id"] == st.root(e["id"])]

    def by_type(t):
        return [e for e in roots if e["type"] == t]

    hyp_status = final_statuses(st)

    hypotheses = []
    for h in by_type("hypothesis"):
        cur = st.latest(h["id"])
        s = hyp_status.get(h["id"])
        body = {} if is_withheld(cur) else cur["body"]
        hypotheses.append({
            "id": h["id"],
            "statement": _text(cur),
            "question": body.get("question"),
            "origin": body.get("origin"),
            "basis": body.get("basis") if isinstance(body.get("basis"), dict) else None,
            "status": s["body"]["to"] if s else "proposed",
            "status_event": s["id"] if s else None,
            "rationale": s["body"].get("rationale") if s else None,
            "evidence": s["body"].get("evidence", []) if s else [],
            "revised_to": s["body"].get("revised_to") if s else None,
            "corrected_by": cur["id"] if cur["id"] != h["id"] else None,
            "label": st.label(cur["id"]),
        })

    checks = []
    for c in by_type("check"):
        cur = st.latest(c["id"])
        if not is_withheld(cur):
            b = cur["body"]
            checks.append({"id": c["id"], "target": b.get("target"), "outcome": b.get("outcome"),
                           "extent": b.get("extent"), "by": b.get("on_behalf_of") or cur["by"]})

    counts = {}
    for e in st.events:
        counts[e["type"]] = counts.get(e["type"], 0) + 1

    init = st.get("INIT")

    def items(t, last=None):
        rows = [{"id": e["id"], "text": _text(st.latest(e["id"])), "by": e["by"], "at": e["at"]}
                for e in by_type(t)]
        return rows[-last:] if last else rows

    runs = [e for e in st.events if e["type"] == "run" and not is_withheld(e)]
    spent_now = spent_holdouts(st)
    spent = []
    for q in [e for e in st.events if e["type"] == "question" and e["id"] not in st.superseded_by
              and not is_withheld(e)]:
        for d in q["body"].get("holdout") or []:
            if isinstance(d, dict) and d.get("hash") in spent_now:
                spent.append({"path": d.get("path"), "hash": d["hash"], "question": st.label(st.root(q["id"])),
                              "plans": [st.label(p) for p in spent_now[d["hash"]]],
                              "explored_by": [r["id"] for r in runs if r["body"].get("label") == "exploratory"
                                              and d["hash"] in {x.get("hash") for x in r["body"].get("data") or []
                                                                if isinstance(x, dict)}]})
    approvals = {e["body"].get("target") for e in st.events
                 if e["type"] == "approval" and not is_withheld(e)}
    plans = []
    voids = void_decisions(st)
    for p in by_type("plan"):
        cur = st.latest(p["id"])
        if is_withheld(cur):
            continue
        named = [r for r in runs if st.root(r["body"].get("plan") or "") == p["id"]]
        # its own runs; an exploratory run under it is a rehearsal (§5.7.2), which neither runs nor decides it
        under = [r for r in named if r["body"].get("label") != "exploratory"]
        plans.append({"id": p["id"], "label": st.label(cur["id"]), "revision": len(st.chain(p["id"])),
                      "kind": cur["body"].get("kind"),
                      # by their first ID, as the hypotheses above are listed: a plan may name a correction
                      "hypotheses": list(dict.fromkeys(st.root(h) if isinstance(h, str) and st.get(h) else h
                                                       for h in cur["body"].get("hypotheses") or [])),
                      "design": cur["body"].get("design"),
                      "question": cur["body"].get("question"),
                      "estimands": sorted(cur["body"].get("estimands") or {}),
                      "approved": bool({p["id"], cur["id"]} & approvals),
                      "requires_approval": bool(cur["body"].get("requires_approval")),
                      "awaiting_approval": bool(cur["body"].get("requires_approval")) and not plan_approved(st, cur["id"]),
                      "runs": [r["id"] for r in under],
                      "rehearsals": [r["id"] for r in named if r["body"].get("label") == "exploratory"],
                      "done": any(r["body"].get("exit_status") == "success" for r in under),
                      # its deciding runs were made, whether they succeeded or failed (§5.7.2, L16): it is not run
                      # again; void, a later plan stands for it (§9, *Void plans*)
                      "decided": st.deciding_runs(p["id"]) is not None,
                      # its deciding runs that failed without writing a result: it is repeated and made void
                      # (§5.7.4, as amended on 2026-12-10)
                      "stopped": [r["id"] for r in st.stopped_runs(p["id"])],
                      "void": p["id"] in voids})
    results = [e for e in st.result_events() if not is_withheld(e)]

    return {
        "title": _text(init) if init else None,
        "study": st.study,
        "claimsets": [{"id": st.root(e["id"]), "name": e["body"].get("name"), "questions": e["body"].get("questions")}
                      for e in st.claimsets.values()],
        "events": len(st.events),
        "counts": counts,
        "actors": [{"id": a["id"], "kind": st.latest(a["id"])["body"].get("kind"), "name": _text(st.latest(a["id"]))}
                   for a in by_type("actor") if not is_withheld(st.latest(a["id"]))],
        # the stage of each question, in records begun under lab record v0.25 or later (§5.3)
        # and the kind of work that answers it, with whether a person confirmed it (§5.3, from v0.60)
        "questions": [dict(q, stage=question_stage(st, q["id"]) if st.v025 else None,
                           **_question_word(st, q["id"])) for q in items("question")],
        "hypotheses": hypotheses,
        "open_hypotheses": [h["id"] for h in hypotheses if h["status"] in OPEN_STATUSES],
        "assumptions": [{"id": a["id"], "statement": _text(st.latest(a["id"])),
                         "check": None if is_withheld(st.latest(a["id"])) else st.latest(a["id"])["body"].get("check")}
                        for a in by_type("assumption")],
        "recent_decisions": items("decision", last=5),
        "recent_notes": items("note", last=5),
        "checks": checks,
        "artefacts": items("artefact"),
        "plans": plans,
        "pending_plans": [p["id"] for p in plans if not p["done"]],
        "spent_holdouts": spent,
        "runs": {"total": len(runs),
                 "confirmatory": sum(r["body"].get("label") == "confirmatory" for r in runs),
                 "exploratory": sum(r["body"].get("label") == "exploratory" for r in runs),
                 "failed": sum(r["body"].get("exit_status") != "success" for r in runs)},
        "recent_results": [{"id": r["id"], "run": r["body"].get("run"),
                            "variable": r["body"].get("variable", r["body"].get("quantity")),
                            "value": r["body"].get("value"), "conditions": r["body"].get("conditions")}
                           for r in results[-5:]],
    }


def _question_word(st, qid):
    """How the stage of a question's latest version was chosen (lab record §5.3, L48): `chosen` when a person's
    word says so (theirs, or an agent's on their behalf), `unconfirmed` when the record says nobody answered."""
    e = st.latest(qid)
    body = {} if e is None or is_withheld(e) else e["body"]
    writer = st.latest(e["by"]) if e is not None and isinstance(e.get("by"), str) else None
    human = writer is not None and not is_withheld(writer) and writer["body"].get("kind") == "human"
    out = {"unconfirmed": True} if body.get("unconfirmed") else {}
    if human or (body.get("on_behalf_of") and body.get("words")):
        out["chosen"] = True
    return out


def render(s):
    """Plain-text rendering of a summary."""
    out = [f"Lab: {s['title']}  ({s['events']} events)" + (f"; study {s['study']}" if s.get("study") else "")]
    if s.get("claimsets"):
        out.append("Claimsets: " + "; ".join(f"{p['name']} ({', '.join(p['questions'] or [])})"
                                             for p in s["claimsets"]))
    v = s.get("view")
    if v:
        out.append(f"Agent log of {v['actor']}: {v['own_events']} own events on top of main seq {v['base']}"
                   + (f"; the main log has {v['newer_main_events']} newer events, not visible here until "
                      f"this log is merged" if v["newer_main_events"] else ""))
    logs = s.get("agent_logs") or {}
    if logs:
        out.append("Agent logs: " + "; ".join(
            f"{a} " + (f"merged by {x['merged_by']}" if x["merged_by"] else f"open, {x['events']} events")
            for a, x in logs.items()))
    if s["actors"]:
        out.append("Actors: " + "; ".join(f"{a['id']} {a['name']} ({a['kind']})" for a in s["actors"]))
    qs = {q["id"]: q for q in s["questions"]}
    out.append("")
    if not s["questions"]:
        out.append("No questions yet.")
    for q in s["questions"]:
        tags = [x for x in (q.get("stage"), "unconfirmed" if q.get("unconfirmed") else None) if x]
        out.append(f"{q['id']}" + (f" [{', '.join(tags)}]" if tags else "") + f": {q['text']}")
        for h in [h for h in s["hypotheses"] if h["question"] == q["id"]]:
            extra = f" -> {h['revised_to']}" if h["revised_to"] else ""
            corr = f" (now {h['label']})" if h["corrected_by"] else ""
            out.append(f"  {h['id']} [{h['status']}{extra}] {h['statement']}{corr}")
    orphans = [h for h in s["hypotheses"] if h["question"] not in qs]
    for h in orphans:
        out.append(f"  {h['id']} [{h['status']}] {h['statement']}")
    out.append("")
    out.append("Open hypotheses: " + (", ".join(s["open_hypotheses"]) or "none"))
    if s["assumptions"]:
        out.append("Assumptions: " + "; ".join(f"{a['id']} ({a['check']})" for a in s["assumptions"]))
    if s["plans"]:
        out.append("Plans:")
        for p in s["plans"]:
            flags = ("approved, " if p["approved"] else "") + (f"runs {' '.join(p['runs'])}" if p["runs"] else "no runs yet")
            what = (f"estimates {', '.join(p['estimands'])} for {p['question']}" if p["kind"] == "estimation"
                    else f"tests {', '.join(p['hypotheses']) or '-'}")
            out.append(f"  {p.get('label') or p['id']} [{p['kind']}] {what} ({flags})")
    for x in s.get("spent_holdouts") or []:
        out.append(f"Spent hold-out: {x['path']} of {x['question']}, the test set of {', '.join(x['plans'])}"
                   + (f"; explored by {', '.join(x['explored_by'])} (exploration on a spent hold-out)"
                      if x["explored_by"] else "; exploratory runs may read it, confirmatory runs too until one does"))
    r = s["runs"]
    if r["total"]:
        out.append(f"Runs: {r['total']} ({r['confirmatory']} confirmatory, {r['exploratory']} exploratory, "
                   f"{r['failed']} not successful)")
    if s["recent_results"]:
        out.append("Recent results:")
        out += [f"  {x['id']} ({x['run']}) {x['variable']} = {x['value']}" for x in s["recent_results"]]
    if s["checks"]:
        out.append("Checks: " + "; ".join(f"{c['id']} {c['target']} {c['outcome']}" for c in s["checks"]))
    if s["recent_decisions"]:
        out.append("Recent decisions:")
        out += [f"  {d['id']} {d['text']}" for d in s["recent_decisions"]]
    if s["recent_notes"]:
        out.append("Recent notes:")
        out += [f"  {n['id']} {n['text']}" for n in s["recent_notes"]]
    if s.get("drafts"):
        out.append("Drafts, not recorded (lab record §3.6): " + "; ".join(f"{k} ({n} events)" for k, n in
                                                                       s["drafts"].items()))
    return "\n".join(out)


def list_line(event, label=None):
    """One line per event for `claimset lab list`; a correction shows its revision label (§4.3)."""
    sup = f" ({label}, corrects {event['supersedes']})" if event.get("supersedes") and label else \
        (f" (corrects {event['supersedes']})" if event.get("supersedes") else "")
    text = _text(event)
    if len(text) > 100:
        text = text[:97] + "..."
    return f"{event['seq']:>5} {event['id']:<10} {event['type']:<11} {event['by'] or '-':<6} {event['at']}  {text}{sup}"
