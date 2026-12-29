# Changelog

What changed between versions of the Claimset format, the lab record, the revision specification and the package,
and why. The specifications describe their current version only (`spec/`); the last ones before v0.60 are in
`spec/archive/`, and earlier ones in the repository's history.

## 0.61.1

- **Fix: `claimset migrate` gave a new table the ID of a table that was there.** The tables it makes of result
  entries were numbered after the count of the evidence's own tables, so beside an own table called `T2` (or `T1`
  and `T3`) the new table took an ID in use. A citation of the new table's row or column then read the other table,
  which may not have that column, and two long tables were written to one CSV file, the second over the first. New
  tables are now numbered after the highest number among the evidence's own.

## 0.61.0

The lab record changes; the claimset format does not. A file of v0.60 is valid as it is, and a study begun under
v0.60 is carried on by this release under the rules it began with.

- **A proof is stated, recorded and checked, without a plan** (lab record §5.5, *Proofs*; rule L50; issue #203).
  The status that decides a hypothesis by deduction carries the proof: its foundation and its steps, or a
  machine-checkable proof with its checker (`claimset lab status H3 supported --proof proof.json`). No plan, stage
  or decision rule: nothing in a proof is chosen after seeing data. Export makes the claim formal, with the proof as
  its evidence and the checks of the hypothesis; until now a formal claim's steps were written by hand after export.
- **A derivation made outside the record** is brought in with the same command: its steps name the captured
  original they restate (`--source`), a person's derivation is recorded as theirs (`--on-behalf-of`), and the first
  check compares the two.
- **`claimset lab next` asks for a check of an unchecked proof.**
- **No formal plans in a record begun under v0.61.** A plan whose rule has framework `formal` is refused there,
  and L39 and L49 need no exemption. A record begun under v0.60 keeps its formal plans, and every record that holds
  them is read and exported as before.

## 0.60.1

- **Fix: every version from the baseline is accepted.** The validator refused any file whose `schema_version` was
  not its own, and the lab tool refused to write to a record begun under any version but its own. The first
  version after v0.60 would have made every file and record of v0.60 unusable, against rule 79, §2.6 and L29.
  A file of any version from the baseline to the validator's own is now checked, and a record begun under the
  baseline or later is continued. Nothing changes while v0.60 is the only version.

## 0.60.0

One version number from here on: the format, the lab record, the revision specification and the package are all
0.60. The release makes the format and the lab smaller, after 24 published entries showed which parts were used.

### What happens to files and records written before

- **Published entries are not changed.** A file of v0.39 to v0.51 is read as release 0.51.4 read it, by
  `claimset.legacy` (`claimset render`, the split views and claim bundles call it). The twelve per-version
  validators are gone.
- **A new submission follows v0.60.** A file of an earlier version is refused as a submission (rule 79), and
  `claimset migrate` brings it to v0.60: authors do this when they next correct or revise an entry.
- **A lab record begun before v0.60 is read, not written.** `claimset lab view`, `summary` and `verify` read it;
  writing commands and export refuse it and name the release that continues it (`pip install 'claimset==0.51.4'`).

### Format

- **Each fact once.** Values the platform derives are refused in a submission and written into the published
  file: a claim's `role`, `planning`, `limitations`, `verification`, a derived `novelty`, `study.origin`, a model's
  `weights`, and now a support entry's `kind` where what it points to gives it (rule 137).
- **One strength.** A claim's `assessments` list becomes `strength: {level, rationale}` (rule 139). Every one of
  the 235 assessments in published entries was the authors' own.
- **Scope is two lists.** `scope: {conditions, excludes}`, each item a definition's ID or short text (rule 138).
  The six named keys and `about.conditions` are items of `conditions`.
- **`about`** keeps `subject`, `object` and `comparator`; `relation` is optional text; it has no `conditions`.
- **`planning` has two values**, `confirmatory` and `exploratory`. A planned estimate is confirmatory, and its
  plan's `estimate` says it is an estimate; a departure from a plan is a limitation of category `deviation`. The
  reading view writes `confirmatory estimate` and `with deviations` in words, and a page is given the same words
  for a file of any version (`claimset.pages.FORMAT.planning_words`). A file published before v0.60 keeps the planning it was published with.
- **`claimset.legacy.warnings(doc)`** gives the warnings release 0.51.4 gave a file of an earlier version, for a
  platform that scores a published entry by them. Warning 34 is removed.
- **A diagram says what it shows.** A figure of function `diagram` may give `shows`: the definitions, claims and
  evidence it explains, so that a page draws it beside them. It is still never evidence (rule 67).
- **Numbers are cells of tables.** No result entry holds what a table can (rule 131); a single number is a table of
  one row. Result entries remain for excerpts, limits, ranges, values read off a figure and extension blocks.
- **No `provenance`.** `study.corrections` is `study.departures`, with a third kind, `inferred`, for a field a
  conversion inferred (rule 119).
- **Advice apart from warnings.** Warnings 12, 22 and 24 judge by wording; they are advice, shown by
  `claimset lean` and not recorded with an entry. Warnings 13, 40 and 42 and rules 4, 33, 36, 40, 46, 49, 52, 53,
  100 and 110 are removed: derived values and tables left them nothing to find. Rule and warning numbers are
  unchanged.
- **The specification is split.** The reading view and packaging are documents of their own
  (`claimset spec --reading-view`, `--packaging`), and the text describes the current version only.

### Lab

- **`claimset lab next` leads.** A command refused by a rule ends with the step that is open.
- **The first step asks the stage, and the person chooses it.** A question records the stage with the person's
  reply in their words, or `unconfirmed`, which begins in exploration (L48). A question answered by proof or by
  argument alone has no stage to choose. `next` proposes an optional plan of the exploration.
- **`next` and the rules of order read one description** of what stands in the way of a plan, a deciding run or
  a verdict, so a step `next` offers is never one a rule refuses. A plan of several runs is offered its remaining
  runs before its verdict, and a hypothesis without a basis or an atom is asked for it before its test is planned.
- **The lab skill is the rules and `next`.** Its first page (3,100 words, from 7,200) says how to work with
  `claimset lab next`, the rules, starting and refusals; exploring is a part of its own (`exploring.md`); `claimset
  lab --help` lists the commands by the core path and the modules.
- **A planned test names what it tests** (L49): a confirmatory or estimation plan has a setup, and each
  hypothesis it names an atom with a subject; a plan decided by proof alone is exempt. A repeat of a void
  plan keeps the setup as it keeps the analysis and the rule (L37).
- **One form for a person's word.** `--given-at` and `--channel` are gone (L22).
- **`lab/tool.jsonl`** keeps one short line per refusal by a rule, warning shown and failed anchor, outside the
  hash chain; `claimset lab summary --tool` counts them. Each event names the release that wrote it.
- **Pushes at anchor points.** The tool commits after every command and pushes the study branch when a study is
  set up, a plan is recorded, a question moves to confirmation, before a deciding run and at export; a push that
  fails is made with the next command, and `claimset anchor` pushes at any time.
- **`claimset guard`, `protect`, `move` and `anchor`** are top-level commands; their names under `claimset lab`
  still work.

### Skills and package

- **A skill is its texts.** The skills use the installed package and bundle no copy of it, of a specification or
  of an example (27 MB less). `claimset spec --extension NAME` and `claimset example` print what they used to carry.

### Agreed and not in this release

Listed in `spec/NEXT.md` under *Later*: requiring a planned test's atom and setup; one description of the record's state for both `next` and the refusals; RFC 3161 anchoring.
