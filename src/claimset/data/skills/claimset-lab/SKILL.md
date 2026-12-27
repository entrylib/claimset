---
name: claimset-lab
description: Keep a Claimset lab record (an append-only, hash-chained log of questions, hypotheses, plans, runs, results and decisions) while doing research, computational or with data the study collects itself, so that planned tests can be told apart from exploration and every reported number traces back to the code that produced it. Use when starting or continuing research such as experiments, simulations, benchmarks or data analyses; when a project has claimset/<study> branches or a claimset/<study>/lab/ (or lab/) directory with lab.jsonl; or when asked to keep a lab record, research log or pre-registration.
---

# Keeping a lab record

A lab record is the running log of a piece of research, kept while it happens. It makes three things checkable later:
- which tests were **planned before** their results were seen, and which results came from exploration;
- that every number comes from a recorded run of code, not from memory or retyping;
- what was tried and failed, so a positive result can be weighed against the number of attempts.

At the end the record is exported to a claimset with the `claimset-submit` skill. The specification is the lab record specification, printed by `claimset spec --lab`; read §5 (event types) and §6 (rules) when an event or a refusal is unclear.

## How to work: run `claimset lab next`

`claimset lab next` is the pipeline. It reads the record and prints the step that is open now: what to do, the command that does it, and the part of this skill that says more. Carry a study through like this:

1. Run `claimset lab next` (at the start of every session, after a pause, and whenever you are unsure; `claimset setup` and `claimset studies` print it too).
2. Do the step it names, with the command it gives. Read the part of the skill it points to before a step you have not done before.
3. Every writing command ends with the next step on its last line (`claimset: next: …`). Go on from there, until it says nothing is left but export.

What `next` offers is never refused by a rule of order: both read the same description of the record. So do not plan, approve, run a test or record a verdict before `next` offers it. If a command is refused, the message names the rule and ends with the step that is open (`claimset: open now: …`): do that step. If it is followed by `claimset: ask: …`, the way on is the person's decision (an approval, their name, a repository to push to, whether to test again): put that question to them as it is written, wait, and act on their answer; never answer it yourself.

Some things are always open and need no step from `next`: exploratory runs, notes, decisions, terms, sources and corrections (`exploring.md`).

```
claimset setup --study retail-m --title "Method M on retail sales" --repository https://github.com/…   # once
claimset lab actor --kind agent --name "Claude Code" --label research --model "…" --record-source self_reported   # -> AC1
claimset lab next                                          # the open step, with its command
claimset lab question "Does M beat seasonal naive on retail sales?" --work data --stage exploration \
    --holdout data/2024.csv --unconfirmed --by AC1        # Q1; with the supervisor's reply instead of --unconfirmed: --on-behalf-of AC2 --words "…"
claimset lab run --by AC1 -- python3 explore.py           # RN1, exploratory: its results are RN1.1, RN1.2, …
claimset lab note "Errors grow after horizon 6." --refers-to RN1 --by AC1
```

**The parts of this skill.** This page is what every study needs. `next` names the part a step needs; read it then:
- `exploring.md`: runs and their results, sweeps, notes, terms, hypotheses, drafts, the stages of a question, corrections, and fitting the brief.
- `confirmation.md`: a question in confirmation: agreeing a test or an estimate with the person who supervises, planning it, rehearsing it, its deciding run and its verdict; then finishing and exporting the record.
- `sources.md`: outside material (pages, papers, claims EntryLib publishes, data the study collects itself), literature reviews, design choices resting on the literature, and coding sources and counting codes.
- `collaboration.md`: several agents at once, another person adding to the record, independent checks, answering a review, and moving a record kept in an older place.

The parts are files beside this one. Where they are not, `claimset guide claimset-lab/confirmation` prints a part, and so does EntryLib's `guide` tool (name `claimset-lab/confirmation`).

**The tool.** The skills use the installed `claimset` package (`pip install claimset`; Python 3.10+) and bundle no copy of it. Check that this skill matches it with `claimset skill check`; if it does not, update the package (`pip install -U claimset`) and then the skills (`claimset skill install`), in that order, so that the skills never describe a newer tool than the one installed. Every writing command prints the new event's ID; add `--json` to see the whole event. 

**Where things live: the record and the code are kept apart.** Each study (a piece of research with its own record) lives on its own git branch, `claimset/<study>`, which holds only the record: `lab/` and the claimsets drawn from it (`<name>.claimset.json`). It is checked out at `claimset/<study>/` in the code checkout, and the code branches ignore `claimset/`. A study branch is never merged into code, and code is never merged into it; never check it out, merge, rebase, cherry-pick, force-push or delete it yourself: the tool commits it after every command that changes the record, and pushes it when a plan is recorded, when a question moves to confirmation, before a deciding run and at export (`claimset anchor` pushes at any other time). All code stays on the code branches; code only a study uses goes in `claimset-code/<study>/`. Run every command from the code checkout. Names are lower-case letters, digits and hyphens (`eigen-checker`). Commands find the lab of the only study, or of the one named by `--study NAME` (or `$CLAIMSET_STUDY`). Below, `lab/` means the study's lab folder. `claimset studies` shows every study and its state.

## Rules you never break

1. **Write to `lab/` only through `claimset lab`.** Never edit, delete, move, truncate or overwrite anything in `lab/`, including `runs/`, by any means: editor tools, shell redirection, scripts, git. Fix mistakes with a correction (`--supersedes`). If a guard hook blocks a command, do not look for another way; use the `claimset lab` command it names.
2. **Write only as yourself.** Pass your own actor ID with `--by` on every writing command. Never use a human's ID. You never approve anything on your own judgement: an approval is the human's decision, which you ask for, wait for, and record on their behalf (`confirmation.md`, *Approvals*).
3. **Numbers come from code.** Every result enters the record through `claimset lab run`, from the results file your script writes. A rationale or note may quote a number from a result it cites, but never introduce a measured value that no recorded run produced, including from a quick trace or one-off check in a scratchpad: if you cite its numbers, it is a run. If a run fails or gives an unwelcome result, it stays recorded; rerun with a reason, never instead of recording.
4. **Agree before you record; plan before you test, and fix every analysis choice in the plan.** Hypotheses and plans are discussed with the supervisor in a draft and recorded once they agree (`exploring.md`, *Drafts*). A test counts as confirmatory only if its plan was recorded before the run. The plan fixes the test, the significance level, sidedness, correction for multiple tests, sample size and stopping rule, the results the decision is made on, and the rule for each outcome. Nothing that decides the outcome is chosen after seeing data. Never write a plan after seeing a result and present it as prior.
5. **A result that suggested a hypothesis cannot confirm it.** Record such a hypothesis with `--basis exploration --prompted-by <the run or result>`, then test it on a new run that the plan defines (new data, a held-out split, new seeds). The tool refuses the shortcut (rule L6).
6. **Record what did not work.** A refuted hypothesis gets `not_supported`, a dropped one `abandoned`, both with a reason. Negative results are published like positive ones.
7. **Keep secrets and personal data out of event text.** Refer to data files by path; the tool records their hashes.

## Starting

Start the record before the work does: before the first design sketch, exploratory script or scratchpad check whose results will shape the study. A record assembled afterwards from scratchpad work cannot show what was tried, in what order, or which hypotheses came before their results; it reads as planned work that was not.

1. **Check for an existing record.** If `claimset/` has studies (`ls claimset/*/lab/lab.jsonl`), or there is an older `lab/lab.jsonl`, and this work continues one of them, this is a continuation: go to *Resuming*. New research with its own questions is a new study, even in a repository that has others.
2. **Create the record:** `claimset setup --study <name> --title "Working title" --repository https://…` creates the branch `claimset/<name>` with the lab and checks it out at `claimset/<name>/` (the repository URI is used when the record is published). Choose a short name with the human. Setup also adds `/claimset/` to `.gitignore` and the lines that leave `claimset/` and `claimset-code/` out of the package builds the repository has; commit those on the code branch. In a fresh clone of a repository that already has studies, `claimset setup` checks them all out. Outside a git repository, `claimset lab init --study <name> --title …` makes a plain folder.
3. **Register the actors.** Register yourself first; this is the only registration you write as yourself:
   ```
   claimset lab actor --kind agent --name "Claude Code" --label "research" \
       --model "Anthropic|Claude Opus|5.5|claude-opus-5-5" --record-source self_reported      # -> AC1
   ```
   Take provider, model name, version and identifier from your system prompt or environment, and never guess them. `--record-source harness` only if the values come from the system that runs you; otherwise `self_reported`. If you do not know your model, leave `--model` out: the tool takes it from `$CLAIMSET_MODEL` when the human has set it (recorded as `user_reported`); otherwise ask the human which model you are. The harness you run in (Claude Code, Codex CLI, Gemini CLI, opencode, …) is recorded as `system` when it identifies itself in the environment; give `--system "NAME|VERSION"` when it does not and you know it. `--name` is your system's name, the same for every agent of it; what you do goes in `--label`, in a few words (`research`, `drafting`, `proof checking`), never in the name: pages show `Claude Code · drafting`.

   Then ask the person who supervises, one question at a time, as `claimset lab next` puts them: first **what the research question is**; then **the kind of work that answers it** (analysis of data, a literature review, proofs, the design of a method, a replication, or something else); then, where the kind leaves a choice, **the stage it begins in**: *exploration*, the default (you look; what is found is a candidate, not a tested result), *confirmation* (a hypothesis or estimate is fixed in a plan they approve before the data that decide it), or both in turn (explore now, with the test's data set aside: `--holdout`). Record the question with their reply in their words (`--work`, `--stage`, `--on-behalf-of`, `--words`; `--unconfirmed` if nobody answers, and the question then begins in exploration; L48; `exploring.md`, *Stages*). Then ask for their name (and ORCID iD, if they have one), and register them with their reply, verbatim, as you register an approval:
   ```
   claimset lab actor --kind human --name "A. Researcher" --orcid 0000-0002-1825-0097 \
       --words "I'm A. Researcher, ORCID 0000-0002-1825-0097." --by AC1   # -> AC2
   ```
   The event is yours (`--by AC1`), and `--words` shows what they told you (L28). The human can instead run `claimset lab actor --kind human --name …` themselves. Never use a human's ID as `--by`. If no one answers, say so and carry on alone: the record notes it has no human actor, and the person is registered later the same way. Plans that need an approval wait until then.
4. **Use `--by AC1` (your ID) on every writing command.** Setting `CLAIMSET_ACTOR` also works, but environment variables often do not persist between separate shell calls.
5. **Protection.** Offer the human these steps; together they make the record tamper-proof rather than only tamper-evident (spec §4.5):
   - On a study branch the record is anchored by itself: the tool commits after every command and pushes the branch when a plan is recorded, when a question moves to confirmation, before a deciding run and at export, and a confirmatory run is refused while its plan is not pushed. It needs a git remote that you can push to. If the push fails because your harness runs commands in a sandbox without network, the tool says so and how that harness lets the git host through: tell the human, who decides; never switch to desk mode on your own. A short desk study with no remote (a one-day scan of forum threads or documents) can be kept in desk mode instead: `claimset setup --study NAME --title … --desk`. Every command is still committed and the hash chain and plan-before-test still hold, but nothing is anchored, so planned tests export with `planned_at_anchor: none` and the platform rates their verifiability lowest (`audit_only`, an unanchored plan); say so to the human before choosing it, and `claimset setup --study NAME --remote origin` anchors from then on. After every command that succeeds, the study checkout is clean (the receipt of each push is committed with the next one); if `git status` there shows a change, do not commit it yourself: run `claimset lab verify` and tell the human.
   - The guard hook stops tool calls that would modify `lab/`: `claimset init --guard --agent NAME` installs it for the harness you run in (Claude Code, Codex, Gemini CLI, Qwen Code, opencode, GitHub Copilot, Cursor, Cline; `claimset init --list` shows them). Because it restricts you, let the human decide whether to install it; some harnesses then ask the human to trust the hook.
   - `sudo claimset lab protect` makes the log files append-only at the operating-system level (Linux). It needs the human, because it needs an administrator.
   - On the git host, protect the `claimset/*` branches against force-pushes and deletion, and add the pull-request check that `claimset setup --ci` writes (it fails a pull request that brings a study record into the code). The guard's configuration also shows `claimset studies` at the start of every session.

## Reading a record

`claimset lab view` prints the record as text to read: who wrote it and their credit, each question with its hypotheses and the trail of each, and every event in order, with each run's results by count and file, never by value. `claimset lab view --hypothesis H3` gives one hypothesis's trail (what was asked, planned, approved, run, checked and decided, in order); `--claim C2` gives the trail of an exported claim. Give these to a person or an agent who asks what the study did; the log itself is for checking.

## Resuming after a break or a context reset

The record is your memory. Before doing anything else:

```
claimset lab summary --by AC1          # questions, hypotheses and their status, plans, runs, recent decisions
claimset lab list --last 20            # the latest events
claimset lab show H3                   # one event, with its corrections
```

Find your actor ID in the summary's actor list. If you are a new agent taking over, register yourself as a new actor rather than reusing another agent's ID.

## When the tool refuses

The message names the rule. The usual cases:

| Rule | Meaning | What to do |
|---|---|---|
| L5 | Confirmatory run without a confirmatory plan, or the plan could not be anchored | Write the plan first, or run with `--exploratory` |
| L6 | The evidence suggested the hypothesis | Test it on a new run under a plan |
| L7 | Missing rationale or reason | Add `--why` / `--reason` |
| L8 | Unknown actor | Register it, or fix `--by` |
| L9 | You are checking your own event | Ask another agent or the human |
| L10 | Agent-log restriction | Write that event to the main log after merging |
| L11 | Correction of a different type, or of an event already corrected | Correct the latest version, with the same type |
| L12 | Reference to an event that does not exist (yet), or that your agent log cannot see | Check the ID with `claimset lab list` |
| L15 | The plan's decision rule is incomplete or not a valid expression | Add what the message names: a parameter, a quantity, a rule |
| L16 | The plan already has its deciding runs, or is void; or, in an agent log, the plan is not that log's own | Record the verdict; to test again, write a new plan; under a void plan, run its repeat |
| L45 | A deciding run of the plan failed without writing a result | Record the defect, plan the repeat (`plan --repeat-of`), run it, and make the plan void on the supervisor's word |
| L17 | A verdict that does not match the plan's rule, does not name the plan, or does not cite its deciding runs | Run `claimset lab verdict PL…` and record that verdict with `--plan` |
| L24 | A captured source's files were changed, removed or added to | Restore them; capture a new version as a new source |
| L25 | The quoted words are not in the source's text | Quote the words exactly as the source has them |
| L26 | Content written by others marked public without its licence or terms | Give `--licence` or `--terms`, or keep it private |
| qualitative.L1 (L27 in records begun before v0.20) | A coding names something that is not a captured source, or a term without a code part | Capture the source; record the code with `--include` first |
| L30 | A block or event of an extension the record has not declared, or that the tool does not know | `claimset lab extension NAME` in the main log; update the claimset package if the tool does not know it |
| L28 | You registered a person without their words, or gave `--words` where no agent is quoting a person | Ask them, and pass their reply verbatim with `--words`; or let them run `claimset lab actor` themselves |

Never work around a refusal by editing files or by writing as another actor.
