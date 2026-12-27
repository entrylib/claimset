# Next version

Proposed changes to the format and the lab, collected until the next release (`AGENTS.md`, *Changing the format or the lab*). Each says what prompted it and answers three questions: which kinds of study it applies to; whether something that exists can already express it; what it costs authors who do not have the problem. When a version is released, its items move to the changelog and this list is emptied.

## For v0.60

Prompted by a review of the format and the lab on 26–27 December 2026, with a count of what the 24 entries (79 versions) of the EntryLib registry use. The specification had reached 136 rules and 80 warnings, of which 38 warnings had never fired; the lab record had 47 rules and 23 kinds of event. The changes below apply to every kind of study. Each removes or merges something, so none adds a cost for authors, except where it says so.

### Versions

1. **One version number** for the claimset specification, the lab record specification, the revision specification and the package. The new baseline is 0.60.
2. **The specifications describe the current version only.** History moves to a changelog. Rules are grouped by the object they check.
3. **The claimset specification is split.** It holds the fields and the rules. The reading view and the split views, the repository layout, packaging, and what an author's agent does and asks (titles, what the guarantor approves) move to documents of their own or to the skills.
4. **A new baseline for claimsets.** Files of v0.39 to v0.51 stay readable for good, through one frozen reader that only reads and renders them. New submissions follow the current version only, and the per-version validators go. A new version of an older entry is migrated by its author (`claimset migrate`).
5. **A new baseline for lab records.** The tool writes, verifies and exports only records of the current version. What reads a record of v0.27 or earlier (the check of its hash chain, its reading view and its summary) is kept as it is, for published entries. A study in progress under an older version is finished with the release that began it.

### Claimset

6. **Derived values are the platform's.** `role`, `planning`, `limitations`, `verification`, `novelty` where a relation gives it, `origin` and a model's `weights` are written into the published file by the platform. A submission that gives one is refused. One table says what each is derived from.
7. **`assessments` becomes `strength`**: one optional rating by the authors, with its `rationale`. In 24 entries every assessment was the authors' own; a reviewer's assessment is the platform's.
8. **`verification` is described as the summary of `checks`** that it is, not as a judgement of its own.
9. **One place for the conditions of a claim.** `scope` becomes two lists, `conditions` and `excludes`, each item a definition or short text. `population`, `setting`, `geography`, `language`, `period` and `data_type` become conditions that name definitions. `about.conditions` goes.
10. **`about.relation` becomes optional.** Of 560 relations in the registry 459 were distinct, so it compares nothing across entries yet. `subject`, `object` and `comparator` stay as they are. A closed list of relations waits for search by atom.
11. **Results are recorded by the kind of value.** A table holds every observation whose value is a number, a category or a boolean; a single number is a table of one row. A result entry is for what a cell cannot hold: an excerpt, a limit, a range, a value read off a figure, an observation with an extension's block, an uncertainty that needs more than a column. A table of more than ten rows keeps its rows in a file. The rule on more than five entries and the warning on eight values go. Cost: a study with one number writes a table of one row.
12. **No `provenance` or `field_provenance`.** A converted claimset has the shape of a native one, so that an author who takes it over changes only what they edit. What a conversion adds to its source is listed with the corrections: `study.corrections` becomes `study.departures`, of kind `misprint`, `correction` or `inferred`.
13. **A support entry's `kind` is not written where what the entry points to gives it.**
14. **Warnings are what a file decides.** A warning says what to change and can be decided from the file. Checks that guess from wording (a statement that may hold more than one claim, a statement that repeats a table's values) become advice of `claimset lean`, not recorded with the entry. What a platform's rubric scores stays a warning. Each warning that never fired is kept only if it guards a kind of study the registry does not have yet.

### Lab

15. **`claimset lab next` is the pipeline.** Every writing command ends with the next step, and a command refused by a rule ends with the step that is open. Exploratory runs, notes, decisions, terms and corrections are always open; the path from a plan to a claim is open as the rules allow. `next` carries the instructions of its step; the skill is the rules never broken and "run `next`".
16. **A core and modules.** The core is what every study uses. Sources, reviews, qualitative coding and collaboration are modules, each with its page of the skill, named by `next` when the record needs one. `guard`, `protect`, `move` and `anchor` leave `claimset lab`. Commands keep their names.
17. **The first step asks the kind of work, then the stage.** For each question: analysis of data, a literature review, proofs, the design of a method, a replication, or something else, each in a sentence; then the stage where the kind leaves a choice, exploration being the default, each option in a sentence. For a question in exploration the agent proposes a plan of the exploration, which stays optional. The person's reply is recorded in their words; if no one answers, the record says the choice was not confirmed.
18. **One form for a person's word.** Whoever writes it, a person's decision is recorded with their words. `--given-at` and `--channel` go. Stages, drafts, and the events that repair or repeat a planned test stay as they are.
19. **What the tool refused is kept.** `lab/tool.jsonl`, on the study branch, holds one short line for each refusal by a rule, each warning shown and each failed attempt to anchor: the time, the kind, the rule, the actor, the command. It is outside the hash chain, and no claimset or entry holds it. Each event's header names the release of the tool that wrote it.
20. **The skills require the installed package** and no longer carry copies of it.

### Later

- One description of the record's state from which both the steps `next` offers and the refusals are derived, so that they cannot disagree. In v0.60 the rules refuse (lab record §6) and `next` reads the same record to say what is open; the two are written apart.
- A planned test names what it tests: a hypothesis that a confirmatory or estimation plan names has its atom, and the plan its setup, so that a changed outcome or comparator is always noticed. Agreed for v0.60 and not made a rule in it: the tool warns when a planned test has no setup, as before. As a refusal it needs the records the tests build (about 175 of them plan a test without a setup) written with setups first, and by the working rules a refusal comes last (guidance, then a warning, then a rule).
- Pushing at the moments whose time matters (a plan, a move to confirmation, before a deciding run, export) and committing only in between. Agreed for v0.60 and not made in it: the receipts of pushes and their checks (lab record §7.1, rules L13 to L15) are written for a push after every command, a new study has to reach the remote before anyone else can attach it, and the change needs its own tests. Until then the tool pushes after every command, as before.
- A trusted timestamp (RFC 3161) where a study has no remote or a push fails. The lab record names the service; the tool does not make such an anchor yet.
