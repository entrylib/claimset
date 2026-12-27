"""What the tool refused or warned of (lab record §4.8): `lab/tool.jsonl`, beside the record and outside it.

One short line for each command the tool refused by a rule, each warning it showed, and each attempt to anchor that
failed: `{at, kind, rule, by, command}`. No message text (the rule names it), no usage errors, no informational
messages; a line that only repeats the one before it is not written again. The file is committed on the study
branch with the record, is not an event and not part of the hash chain, and nothing exported or published holds it.
`claimset lab summary --tool` gives its counts.
"""

import json
import re

NAME = "tool.jsonl"
KINDS = ("refusal", "warning", "anchor_failed")
#: A rule of the lab record specification or of an extension's lab part (`L5`, `review.L2`): what a refusal is
#: logged by. Refusals for another reason (a usage error, a missing file, the harness) are not logged.
RULE = re.compile(r"^(?:[a-z][a-z0-9-]*\.)?L\d+$")


def path(lab):
    return lab.root / NAME


def read(lab):
    """The lines of the file, each parsed; a line that is not JSON is left out."""
    p = path(lab)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            out.append(entry)
    return out


def note(lab, kind, rule=None, by=None, command=None):
    """Add a line, unless it only repeats the last one; True when written. Never fails: the log is a convenience,
    and a command's outcome does not depend on it."""
    if kind not in KINDS or (kind == "refusal" and not (isinstance(rule, str) and RULE.match(rule))):
        return False
    try:
        if not lab.log_path.exists():
            return False
        entry = {"at": lab.clock(), "kind": kind}
        for key, value in (("rule", rule), ("by", by), ("command", command)):
            if value:
                entry[key] = value
        lines = read(lab)
        if lines and {k: v for k, v in lines[-1].items() if k != "at"} == {k: v for k, v in entry.items() if k != "at"}:
            return False
        with open(path(lab), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
        return True
    except OSError:
        return False


def counts(lab):
    """{kind: {rule or name: number of lines}} of the file, each kind's entries by number, largest first."""
    out = {}
    for entry in read(lab):
        kind = entry.get("kind")
        if kind in KINDS:
            name = entry.get("rule") or "-"
            out.setdefault(kind, {})[name] = out.setdefault(kind, {}).get(name, 0) + 1
    return {k: dict(sorted(v.items(), key=lambda x: (-x[1], x[0]))) for k, v in out.items()}


def render(found):
    """The counts in words, for `claimset lab summary --tool`."""
    if not found:
        return "tool: nothing refused, warned of or failed to anchor so far"
    words = {"refusal": "refused by", "warning": "warned of", "anchor_failed": "anchoring failed"}
    lines = []
    for kind in KINDS:
        if kind in found:
            total = sum(found[kind].values())
            detail = ", ".join(f"{name} ×{n}" for name, n in found[kind].items() if name != "-")
            lines.append(f"tool: {words[kind]}{(' ' + detail) if detail else ''} ({total} in all)")
    return "\n".join(lines)
