# Lab record

The lab record is an append-only, hash-chained log of questions, hypotheses, plans, runs, results and decisions, kept while the research happens. The claimset is drawn from it, negative results included. The `claimset-lab` skill (`claimset guide claimset-lab`) teaches an agent to keep one; the lab record specification (`claimset spec --lab`) is normative.

## A study

```
claimset setup --study forecasting --title "Working title" --repository https://github.com/…
claimset lab actor --kind agent --name "Claude Code" --label "research" --model "Anthropic|Claude Opus|5.5"   # -> AC1; the harness is recorded too
export CLAIMSET_ACTOR=AC1
# what will be tested is agreed with the supervisor in a draft, outside the record
claimset lab question "Does X improve Y?" --stage confirmation --draft plan   # the stage the agent proposes
claimset lab hypothesis "X improves Y on monthly series." --question Q1 --basis literature --basis-ref doi:10.… --draft plan
claimset lab plan --kind confirmatory --hypotheses H1 --design "…" --analysis "…" \
    --framework frequentist --parameter alpha=0.05 --parameter test="paired t-test" --parameter sides=greater \
    --parameter correction=none --parameter sample="400 series, fixed" \
    --quantity p="p-value" --quantity d="mean difference" --supported "p < alpha and d > 0" --not-supported "…" \
    --requires-approval --draft plan
claimset lab draft show plan      # for the supervisor; revise with --draft plan --supersedes ID until they agree
claimset lab draft record plan --on-behalf-of AC2 --words "Agreed, go ahead."
claimset lab run --plan PL1 --rehearse --data data/explore.csv -- python3 experiment.py data/explore.csv
                             # a rehearsal: whether a deciding run like it can decide PL1; never the verdict
claimset lab run --plan PL1 --seed 7 -- python3 experiment.py
claimset lab verdict PL1     # the verdict the plan's rule gives on the run's results
claimset lab status H1 supported --plan PL1 --why "Rule of PL1 met." --evidence RN2.1 RN2.2
claimset lab summary         # current state, for whoever picks up the work
claimset lab verify          # hash chain, rules and run files
```

Exploring needs less: `claimset lab run -- python3 explore.py` records an exploratory run, its code commit and its results (uncommitted changes are recorded, never refused, and named). A quantity or an estimand can be copied from a result of the exploration (`--quantity p=RN4.3`). With several studies in a repository, a command names its study with `--study NAME`. `claimset lab next` names the step still open, with its command; every writing command ends with it.

When the question is how large something is and nothing decides it by a threshold, plan the estimate instead of a hypothesis; it is exported as a claim with an `estimate`, a planned estimate:

```
claimset lab plan --kind estimation --question Q1 --design "…" --analysis "…" \
    --estimand mase='{"variable": "mean MASE", "conditions": {"method": "SES"}}' --diagnostic "convergence failures"
claimset lab run --plan PL2 -- python3 estimate.py
claimset lab verdict PL2     # the value each estimand binds; no verdict
```

**Exploration and confirmation.** Each question is in one of two stages, proposed by the agent in the draft (exploration first) and confirmed by the supervisor with the rest of it. In exploration the study looks, with exploratory runs and hypotheses `--basis exploration --prompted-by RN1`, and plans no test or estimate; data meant for the tests can be held out of it (`claimset lab question … --holdout FILE`). In confirmation every hypothesis says what it rests on (`--basis`: literature, theory, supervisor, brief, review, exploration or other), and confirmatory and estimation plans are written; proofs (`--framework formal`) may be planned in either stage. A question moves to confirmation once, with the supervisor's word: `claimset lab stage Q1 --summary "…" --on-behalf-of AC2 --words "Yes, test it."`. A study may end after either stage, and the claimset says when each question entered confirmation.

A hypothesis written after the first run says where it comes from: `--basis exploration --prompted-by RN1.3` when a result suggested it, or another `--basis` (what it rests on instead). Its basis is the one input: the tool writes the hypothesis's origin from it. In records begun before v0.25 the same is `--from-exploration --prompted-by RN1.3`, or `--independence "…"`.

**What EntryLib already publishes.** When a hypothesis or term is written or drafted, the tool searches EntryLib for claims close to it (for a term, definitions of it), shows what it finds and records the search on the event; when EntryLib cannot be reached it says so and the work goes on (`--searched-by-hand "<words>" --found <IDs>` records a person's own search). A claim or definition the study uses is captured by its versioned ID and cited, never tested or defined again:

```
claimset lab capture --cite entrylib:2026.000013@v6#C4        # -> SR3; without the network add --name "…" --statement "…"
claimset lab status H2 supported --why "…" --evidence RN4 SR3  # a premise; or --basis literature --basis-ref SR3
claimset lab capture --cite entrylib:2026.000013@v6#D5        # -> SR4
claimset lab term MASE --kind variable --source SR4            # the entry's definition, with none of its own
```

Export writes them as `cited_claims` and `cited_definitions`, and labels a claim `no_prior_found` only once EntryLib was searched for it. Before exploring a question, `claimset lab next` asks the person who supervises how the wider literature is searched (by the agent, by them, or both); the answer is recorded as a review protocol (`claimset lab protocol --source "Scopus (by AC2)" …`), and each search as it is run (`claimset lab search`).

**Drafts.** The questions, terms, hypotheses and plans are discussed with the person who supervises before anything is recorded. With `--draft NAME`, the commands that write them add the event to a draft beside the record (`claimset/<study>/drafts/NAME.json`, ignored by the study branch), checked by every rule as if it were recorded; `--supersedes` replaces a drafted event in place. `claimset lab draft show NAME` prints the draft for the supervisor, and `claimset lab draft record NAME` writes it to the record, with their approval of its plans, once they agree. The record then holds what was agreed, not each version of the discussion, and so does the claimset drawn from it.

Before planning, the agent agrees the design with the person who supervises, one topic at a time, and the plan records where each choice came from (`--choice "measure|RMSSE|good-practice|study-planning/prediction/evaluation#mean-forecasts"`: the brief, the supervisor, good practice for planning a study, the literature, or the agent alone; `claimset guide study-planning` prints the guides the package carries, from https://github.com/entrylib/study-planning); `plan` lists the choices nobody has agreed yet. A confirmatory plan fixes everything that decides the outcome before any run: the test, significance level, sidedness, correction for multiple tests, sample size and stopping rule, the results the decision is made on, and the rules for *supported* and *not supported* (anything else is *inconclusive*). The tool computes the verdict from those rules and refuses a status that disagrees or a second attempt at a decided test, and every planned test that ran is exported as a claim, whatever its result. A hypothesis tested by proof (`--framework formal`) gives one claim, in the wording its latest verdict decided; its earlier formal verdicts, and those of proofs merged into another or dropped, are listed in the claimset's exploration summary (`not_claimed`), each with the claim it went into. Exploration stays light: record the runs you learn from; nothing else is enforced. Weaknesses that do not break a rule are flagged rather than refused: code changed after the plan, held-out data used elsewhere, a test that reproduced the result that suggested its hypothesis, a run without a diagnostic its plan requires (`--diagnostic`); `plan`, `run` and `verdict` also warn about a hypothesis from exploration without `--new-data`, exclusions without counts and the same computation run under two plans.

**Void plans.** When a defect in the code made a decided plan's runs meaningless (a script that skipped every case), the plan cannot simply be run again: record the defect as a deviation, repeat the plan with `claimset lab plan --repeat-of PL2 --design "…"` (which copies its hypotheses or estimands, data, analysis and rule word for word), run it, and, with the supervisor's word, `claimset lab void PL2 --repeated-by PL3 --defect DV1 --why "…"`. The void plan's runs and verdicts stay in the record; the claimset lists it, with its defect and the claim its repeat gives, instead of making it a claim, and the repeat's claim says it was planned after the void runs. A void is for a computation that did not do what its plan said, never for an unwelcome result.

**Moved results.** When a result the record proved is published in another study's entry (re-derived there, on the supervisor's decision), the claimset cites that entry's claim instead of stating the result again. Capture the claim (`claimset lab capture --cite entrylib:…@v…#C…`), then record the move on the supervisor's word: `claimset lab moved H1=SR9 --why "…"`. Export lists the verdict in the exploration summary as `moved`, with the cited claim (lab record §5.7.4, *Moved results*). Only a result decided by a proof moves; a statistical test's verdict stays a claim of the study that ran it.

`run` records the command, code version, environment and every output file, and writes the numbers the script writes to `$CLAIMSET_RESULTS` to the run's results file, `runs/RN4/results.csv`, one row per result: the result in row k is `RN4.k`, and statuses and claims cite it by that name (records begun before lab record v0.23 have result events, `RS…`, instead). The tool refuses writes that break the rules, such as confirming a hypothesis with the result that suggested it.

`claimset lab view` prints the record as text to read: who wrote it and their credit, each hypothesis with its trail, and every event in order, each run with its results by count and file. `--hypothesis H3` gives one hypothesis's trail, `--claim C2` the trail of an exported claim.

## Several agents at once

Each agent keeps its own log, merged when they finish:

```
claimset lab start --by AC2     # AC2's events now go to lab/agents/AC2.jsonl, with IDs like AC2.H1
claimset lab start --by AC3
claimset lab merge              # appends both logs to the main log, interleaved by time
```

An agent sees the main log as it was when it started, plus its own events. The merge is refused as a whole if any event no longer fits the main log, and `verify` checks that every merged event matches its agent log.

## Another person adding to the record

A record has one owner. Another person adds to it in a log of their own, named by their ORCID iD (or `github-<account>`), which prefixes every ID in it, so IDs never collide:

```
claimset lab contribute --orcid 0000-0002-1825-0097 --name "Josiah Carberry"   # run by the person; they are 0000-0002-1825-0097.AC1
claimset lab actor --kind agent --name … --model … --contributor 0000-0002-1825-0097   # their agent, 0000-0002-1825-0097.AC2
claimset lab merge 0000-0002-1825-0097                                           # the owner merges their log
```

A contributor who goes on after a merge opens their next log with `contribute` again, and their numbering continues. Export credits each person and agent with the CRediT roles their events show, and asks each person to confirm. A study carried on as a new record names the earlier one with `claimset lab init --continues <log at a commit> --continues-head <hash of its last event>`.

## Protecting the record

The hash chain makes any edit to the log detectable. More layers stop edits from happening or make them impossible to hide (lab record specification §4.5):

- **Anchoring.** A study branch is anchored by itself: the tool commits after every command and pushes when a plan is recorded, when a question moves to confirmation, before a deciding run and at export, and a confirmatory run is refused while its plan is not pushed, so the plan provably existed before the results. Protect `claimset/*` on the git host against force-pushes and deletion to make the remote copy append-only. A lab kept outside a study branch is anchored with `claimset lab anchor --git`, which pushes the log to its own branch, and checked with `claimset lab verify --remote`.
- **The guard** refuses an agent's tool calls that would edit or delete files in the lab directory other than through `claimset lab`. `claimset init --guard` installs it for each agent that can run a command before a tool call ([Coding agents](agents.md)).
- **The append-only attribute**: `sudo claimset lab protect` makes the kernel refuse anything but appending to the log files (Linux), as long as the agent cannot use `sudo`.

## Drawing the claimset

```
claimset lab export [--claimset NAME]     # writes claimset/<study>/<name>.claimset.json
```

The draft carries everything the record states: a claim for every tested hypothesis (negative results included) with its outcome and whether the test was planned, evidence with the runs and results behind it, contributors with their models and harnesses, and the exploration counts. Export also searches EntryLib for each claim and definition and lists what it already publishes close to them: cite it, or say how the claimset's differs (`claimset preview` lists them again before submitting). It prints a completion list of what only people or the writing agent can decide: the licence, the guarantor, the principal claims, the highlights a reader sees first (up to five, chosen by the guarantor), wording and scope. The `claimset-submit` skill works through it.

The numbers of each evidence object are tables (rows the compared units, columns the variables, values to four significant digits), and claims cite their rows. Every result of the record is also written, at full precision, to `files/<name>.results.csv` beside the claimset, an artefact the evidence and its tables name; `claimset package` puts it in the submission package.
