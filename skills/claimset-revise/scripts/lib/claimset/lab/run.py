"""Running a command under the lab record (lab record spec §5.9.1)."""

import gzip
import json
import math
import shutil
import os
import platform
import subprocess
import sys
import threading
import uuid
from pathlib import Path

from .anchor import anchoring, ensure_covered
from ..validate import OBSERVATION_MEASURES, measure_problems
from . import results as _results
from .core import PLANNED_KINDS, LabError, file_hash, is_withheld

RESULTS_FILE = "results.json"
#: Text outputs larger than this are compressed when the run ends, before they are hashed (§5.9.1, step 4): they are
#: kept for the record, rarely read, and would otherwise fill the study branch.
COMPRESS_ABOVE = 1_000_000
#: The text outputs compressed: tables, logs and data as text. Images, binary formats and archives are left as they are.
TEXT_SUFFIXES = {".csv", ".tsv", ".txt", ".log", ".out", ".json", ".jsonl", ".ndjson", ".md", ".xml", ".yaml", ".yml",
                 ".dat", ".tex"}
#: An output larger than this, even compressed, is more than a package carries (claimset §2.5) and than a git host
#: takes without complaint.
LARGE_OUTPUT = 50 * 1024 * 1024


def _git(args, cwd):
    try:
        out = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def code_version(cwd, lab_root):
    """(commit, dirty) of the repository containing cwd; (None, None) outside a repository."""
    commit = _git(["rev-parse", "HEAD"], cwd)
    if commit is None:
        return None, None
    return commit, bool(uncommitted(cwd, lab_root))


def uncommitted(cwd, lab_root):
    """The files of the repository containing cwd that differ from its commit (changed, added or not tracked, and not
    ignored), outside the lab directory: what makes a run `dirty` (§5.9). [] outside a repository."""
    top = _git(["rev-parse", "--show-toplevel"], cwd)
    if top is None:
        return []
    args = ["status", "--porcelain", "--", "."]
    try:
        rel = Path(lab_root).resolve().relative_to(Path(top).resolve())
        args.append(f":(exclude){rel.as_posix()}")
    except (ValueError, TypeError):
        pass
    try:                                        # not through _git, which strips the first line's status column
        out = subprocess.run(["git"] + args, cwd=top, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return []
    if out.returncode != 0:
        return []
    return [line[3:].strip().strip('"') for line in out.stdout.splitlines() if len(line) > 3]


def environment():
    return {"software": {"python": platform.python_version(), "platform": platform.platform()},
            "hardware": {"machine": platform.machine(), "cpus": os.cpu_count()}}


def _tee(src, dest_file, echo_stream):
    """Copy a process stream to a file and, if given, to the terminal as it arrives."""
    raw = getattr(echo_stream, "buffer", None)
    with open(dest_file, "wb") as fh:
        while True:
            chunk = src.read1(65536)
            if not chunk:
                break
            fh.write(chunk)
            if echo_stream is None:
                continue
            if raw is not None:
                raw.write(chunk)
                raw.flush()
            else:
                echo_stream.write(chunk.decode("utf-8", "replace"))
                echo_stream.flush()


def compress_outputs(rdir, keep=()):
    """Compress each text output of a run larger than COMPRESS_ABOVE to `<name>.gz` in place (§5.9.1, step 4), the
    same bytes every time (no name or time in the header), so its hash depends on its content only. The tool's own
    files (`keep`: results.json, an extension's snapshot) stay as they are, since the tool reads them. Returns the
    paths compressed, relative to `rdir`."""
    done = []
    for p in sorted(rdir.rglob("*")):
        rel = str(p.relative_to(rdir)).replace(os.sep, "/")
        if not p.is_file() or p.is_symlink() or rel in keep or p.suffix.lower() not in TEXT_SUFFIXES \
                or p.stat().st_size <= COMPRESS_ABOVE:
            continue
        target = p.with_name(p.name + ".gz")
        if target.exists():
            continue
        with open(p, "rb") as src, open(target, "wb") as raw, \
                gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as out:
            shutil.copyfileobj(src, out, 1024 * 1024)
        p.unlink()
        done.append(rel)
    return done


def _outputs(rdir):
    files = sorted(p for p in rdir.rglob("*") if p.is_file())
    return [{"path": str(p.relative_to(rdir)).replace(os.sep, "/"), "hash": file_hash(p)} for p in files]


def _parse_results(path, key="variable"):
    """Valid result entries and a list of problems with the rest. Each entry names what it observes by `variable`
    (`quantity`, its older name, is read as `variable`); `key` is the name the record's result events use: `variable`,
    or `quantity` in records begun before lab record v0.20."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [], [f"{RESULTS_FILE} could not be read: {exc}"]
    if not isinstance(data, list):
        return [], [f"{RESULTS_FILE} must hold a JSON array of results"]
    good, problems = [], []
    for i, r in enumerate(data):
        v = r.get("value") if isinstance(r, dict) else None
        var = r.get("variable", r.get("quantity")) if isinstance(r, dict) else None
        if not isinstance(var, str) or not var.strip() \
                or not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
            problems.append(f"entry {i}: needs 'variable' (text) and 'value' (a finite number)")
            continue
        bad = measure_problems(r, v, parts=("uncertainty",))
        if bad:
            problems.append(f"entry {i}: {bad[0][0]}: {bad[0][1]}")
            continue
        entry = {key: var}
        entry.update({k: r[k] for k in OBSERVATION_MEASURES if r.get(k) is not None})
        good.append(entry)
    return good, problems


def run_command(lab, by, argv, plan=None, exploratory=False, parameters=None, seeds=None, data=None,
                echo=True, cwd=None):
    """Run argv under the lab record.

    Returns {"run": event, "results": [events], "rows": int, "exit_code": int|None, "problems": [str]}. `results`
    are the result events, or, in records begun under v0.23 or later, the rows of the run's results file as the
    record reads them (`RN4.1`, …; §5.10), `rows` their number.
    Raises LabError before starting if the run would break a rule.
    """
    if not argv:
        raise LabError("schema", "run: give the command after --")
    cwd = cwd or os.getcwd()
    try:
        Path(cwd).resolve().relative_to(Path(lab.root).resolve().parent)
        from .record import config as _record_config
        if _record_config(lab):
            raise LabError("L20", "run: run commands from the code checkout, not from the study's folder: the run "
                                  "records the commit of the code it ran")
    except ValueError:
        pass
    st = lab.view(by)
    label = "exploratory"
    if plan is not None:
        p = st.get(plan)
        if p is None or p["type"] != "plan":
            raise LabError("L12", f"run: '{plan}' is not a plan")
        latest = st.latest(plan)
        if not exploratory and not is_withheld(latest) and latest["body"].get("kind") in PLANNED_KINDS:
            label = "confirmatory"
    if label == "confirmatory" and anchoring(lab):
        try:
            ensure_covered(lab, st.latest(plan), st.log)
        except LabError as exc:
            raise LabError("L5", f"run: plan {plan} could not be anchored before the run ({exc.message}); "
                                 f"fix anchoring or run with --exploratory") from None
    data_entries = []
    for d in data or []:
        if not Path(d).is_file():
            raise LabError("schema", f"run: data file {d} does not exist")
        data_entries.append({"path": d, "hash": file_hash(d)})

    plan_version = st.latest(plan)["id"] if plan is not None else None
    probe = {"plan": plan, "plan_version": plan_version, "label": label, "command": list(argv),
             "exit_status": "success", "outputs": [], "data": data_entries}
    probe = {k: v for k, v in probe.items() if v is not None}
    st.check("run", st.next_id("run"), by, probe, None)
    if label == "confirmatory" and echo:          # how many deciding runs remain, and which count (§5.7.2)
        from .core import deciding_note
        note = deciding_note(st, plan)
        if note:
            print(f"claimset: {note}", file=sys.stderr)
    elif label == "exploratory" and echo:          # exploration on a spent hold-out (§5.3)
        from .core import spent_note
        note = spent_note(st, data_entries)
        if note:
            print(f"claimset: {note}", file=sys.stderr)

    runs_dir = lab.root / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    rdir = runs_dir / f".pending-{uuid.uuid4().hex}"
    rdir.mkdir()
    env = dict(os.environ, CLAIMSET_RUN_DIR=str(rdir.resolve()),
               CLAIMSET_RESULTS=str((rdir / RESULTS_FILE).resolve()))
    blocks = {}                                 # what the record's extensions give the run (§5.9.1, step 2)
    for name, impl, _mod in st.declared():
        if impl is not None and hasattr(impl, "prepare_run"):
            block = impl.prepare_run(lab, st, rdir, env)
            if block:
                blocks[name] = block

    commit, dirty = code_version(cwd, lab.root)
    started = lab.clock()
    exit_code, status = None, "crashed"
    try:
        proc = subprocess.Popen(list(argv), cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as exc:
        (rdir / "stdout.txt").write_bytes(b"")
        (rdir / "stderr.txt").write_text(f"claimset: could not start the command: {exc}\n", encoding="utf-8")
        proc = None
    if proc is not None:
        threads = [threading.Thread(target=_tee, args=(proc.stdout, rdir / "stdout.txt", sys.stdout if echo else None)),
                   threading.Thread(target=_tee, args=(proc.stderr, rdir / "stderr.txt", sys.stderr if echo else None))]
        for t in threads:
            t.start()
        try:
            exit_code = proc.wait()
            status = "success" if exit_code == 0 else ("crashed" if exit_code < 0 else "failed")
        except KeyboardInterrupt:
            proc.terminate()
            try:
                exit_code = proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                exit_code = proc.wait()
            status = "cancelled"
        for t in threads:
            t.join()
        proc.stdout.close()
        proc.stderr.close()
    ended = lab.clock()
    in_files = st.results_in_files
    results, problems, rows = [], [], 0
    if in_files and (rdir / RESULTS_FILE).is_file():      # §5.9.1, step 4: the results file (§5.10)
        entries, problems = _parse_results(rdir / RESULTS_FILE, "variable")
        if entries:
            rows = _results.write(rdir / _results.NAME, entries)
    keep = {str(b.get(k, {}).get("path")) for b in blocks.values() for k in b
            if isinstance(b.get(k), dict) and b[k].get("path")}
    if not in_files:
        keep.add(RESULTS_FILE)                              # records before v0.23 read it after the run
    compressed = compress_outputs(rdir, keep)

    body = {"plan": plan, "plan_version": plan_version, "label": label, "command": list(argv), "code_version": commit, "dirty": dirty,
            "parameters": parameters or None, "seeds": seeds or None, "data": data_entries or None,
            "environment": environment(), "started_at": started, "ended_at": ended,
            "exit_status": status, "exit_code": exit_code, "outputs": _outputs(rdir)}
    body = {k: v for k, v in body.items() if v is not None}
    if rows:
        name = _results.NAME + (".gz" if _results.NAME in compressed else "")
        body["results"] = {"path": name, "rows": rows}
    if st.legacy and "codings" in blocks.get("qualitative", {}):
        body["codings"] = blocks.pop("qualitative")["codings"]     # as records begun before v0.20 have it
    if blocks:
        body["ext"] = blocks
    try:
        run_event = lab.append("run", body, by=by)
    except LabError:
        raise LabError("L3", f"the command ran but its run event could not be written; outputs kept in {rdir}")
    final = runs_dir / run_event["id"]
    if final.exists():
        raise LabError("L13", f"{final} already exists; the outputs of {run_event['id']} are kept in {rdir}")
    rdir.rename(final)

    if not in_files and (final / RESULTS_FILE).is_file():
        entries, problems = _parse_results(final / RESULTS_FILE, "quantity" if st.legacy else "variable")
        for r in entries:
            r = dict(r, run=run_event["id"], source=RESULTS_FILE)
            results.append(lab.append("result", r, by=by))
    if rows:                                    # the run's results, as the record now reads them (§5.10)
        results = lab.view(by).results_of.get(run_event["id"], [])
    large = [o["path"] for o in run_event["body"]["outputs"] if (final / o["path"]).stat().st_size > LARGE_OUTPUT]
    return {"run": run_event, "results": results, "rows": rows, "exit_code": exit_code, "problems": problems,
            "compressed": compressed, "large": large}


def count_run(lab, by, plan=None, counts=None, echo=False):
    """A run of the qualitative extension's counter (qualitative §2.4): the counts of `plan` (its deciding run), or
    the exploratory `counts` {name: spec}. Returns what run_command returns."""
    import sys
    from pathlib import Path
    from .. import __version__
    from ..extensions import qualitative_count as _count
    from .qualitative import count_specs
    st = lab.view(by)
    if "qualitative" not in st.extensions:
        raise LabError("L30", "count: counts are the qualitative extension's, and the record has no codes: record "
                              "codes and codings first")
    if plan:
        pv = st.plan_rule_version(plan) if st.get(plan) else None
        if pv is None:
            raise LabError("L12", f"no plan '{plan}'")
        counts = count_specs(pv["body"])
        if not counts:
            raise LabError("schema", f"count: {pv['id']} has no count quantities; its deciding run is a script "
                                     f"(`claimset lab run --plan {plan} -- …`)")
    if not counts:
        raise LabError("schema", "count: nothing to count")
    counts = json.loads(json.dumps(counts))
    for spec in counts.values():                 # the codes as the codings file names them: their first versions
        spec["codes"] = [st.root(c) if st.get(c) else c for c in spec.get("codes") or []]
    probs = [x for name, spec in counts.items() for x in _count.spec_problems(name, spec)]
    if probs:
        raise LabError("schema", "count: " + "; ".join(probs))
    argv = [sys.executable, str(Path(_count.__file__).resolve()), "--counts",
            json.dumps(counts, sort_keys=True, ensure_ascii=False)]
    return run_command(lab, by, argv, plan=plan, exploratory=not plan,
                       parameters={"counter": f"claimset {__version__}"}, echo=echo)

