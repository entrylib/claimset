# Claimset Lab Record — Specification v0.27 (draft)

Status: working draft · Date: 2026-12-10 · Supersedes v0.26 · Companion to the claimset specification (`spec/claimset-v0.50.md`), its extensions (`spec/extensions/`) and the revision specification (`spec/claimset-revision-v0.8.md`)

## Errata

Bugs are corrected in the text of a version and in the tool, for every record; a correction never refuses what was accepted.

- 2026-11-11. `code_changed_after_plan` was raised whenever a deciding run's commit differed from the plan's. A record kept in the code checkout commits itself when the plan is written, so a run made afterwards had a newer commit with no change of code, and its test was flagged for a change that did not happen. The flag now compares the two commits' files other than the record's own: its folder, and the folders its relocations moved it from (the code moved with it is code). Commits that cannot be compared still raise it. The claimset specification always defined the flag as a change of the analysis code (issue #93).
- 2026-12-08. Export wrote the limitation a deviation gives (§9, the `deviation` row) with category `analytic_flexibility`. The claimset specification has, since v0.39, the category `deviation` for a departure from the plan a test was planned under, and asks a `confirmatory_with_deviations` claim for a limitation of that category (its warning 34): every exported claim with a deviation drew that warning. Export now writes category `deviation`, for every record; the text of §9 says so. A claimset already exported stays valid, and its author may change the category.
- 2026-12-09. §5.13 said that a supervisor could be an author of the claimset, whose checks export keeps out. In a claimset only an agent that wrote its content holds the position `author` (claimset §3.11): a supervisor or a guarantor is never one, and export has always exported their checks, keeping out only a check by an author agent. The text now says what export does.
- 2026-12-10. Export read a hypothesis's basis from the version a plan tested, not from the latest version of its chain (§4.3: every reference resolves to the latest event), so a basis corrected afterwards, as §4.3 asks of a result obtained before, never reached the claimset: the claim kept the old basis and got no `replicates` relation. Export now reads the basis as corrected; the statement stays the version the plan tested. A claimset exported before keeps what it says until it is exported again.
- 2026-12-10. `holdout_used_elsewhere` (§5.7.5) was raised by every run that read a held-out file of the plan and was not one of its deciding runs, whenever it was made, so a run made after the test, which could not have informed it, flagged the test. The flag now counts only runs made before the plan's last deciding run. A claimset exported before keeps its flags until it is exported again.
- 2026-12-10. Export wrote every claim of a hypothesis as `type: descriptive`, also one its plan decided by a rule of framework `formal` (a proof and its checks). Such a claim derived the planning `confirmatory`, which claimset v0.50 §3.3.3 gives no formal claim; and when its author typed it formal, as it is, `export --check` reported that its planning was missing. Export now writes `type: formal` for it, and `export --check` derives the planning the record gives with each claim's type as the author gave it: the type is the author's (claimset §3.3.1), and only the planning that follows from it is compared. A claimset exported before keeps what it says until it is exported again.

## Changes since v0.26

A confirmatory plan's first run stopped on a defect before it computed anything. Its deciding runs could still be made, the last of them decided the plan with that result missing, and its verdict could only be `inconclusive`: four model fits (9.5 GPU-hours) were spent on a plan that could no longer decide anything. Lab record v0.26, as amended on 2026-12-10, lets such a plan be repeated and made void before it is decided, and says before each run which runs count.

- New rule L45 (records begun under v0.27 or later): no confirmatory run is made under a plan that is not decided and one of whose deciding runs failed without writing a result (§5.7.2). The tool refuses the run, and says to record the defect, plan the repeat (`plan --repeat-of`) and make the plan void on a person's word (§5.7.4). A run that wrote a result before it failed counts as before. In records begun earlier, the tool says the same before the run, and makes it.

Amended on 2026-12-10 (§5.7.4, §5.11, §6 rule L46, §9, the commands): a result proved in the record may be **moved** to another study, whose entry states it, by a `decision` with a `moved` block (`claimset lab moved H1=SR9 …`): the claimset then lists the verdict in its exploration summary as moved, and cites the other entry's claim instead of stating the result again (claimset v0.50 §3.1.1, as amended the same day). A study's supervisor decided that four proved results belonged to a separate study, which re-derived and published them; the next version of the first study's entry could neither state them again, which would publish one result twice, nor leave them out, since every planned test that ran is reported, and `export --check` reported their claims as gone. Only a result decided by a proof moves (L46): its reader checks the proof in the entry that states it, as for the other formal verdicts a claimset lists (§5.7.4, *Formal tests*). A statistical test's verdict stays a claim of the study that ran it. Optional in every record; nothing a record holds changes meaning.

Amended on 2026-12-10 (§5.7.2, §5.7.3, §5.9, §10): a plan may be **rehearsed** before its deciding run: an exploratory run under the plan (`claimset lab run --plan PL2 --rehearse`), on data the exploration may read, which the tool checks as if it were a deciding run and which never decides the plan. A study's confirmatory plans failed twice where a rehearsal would have caught it: a fit that crashed in the deciding run, and a verdict that could not be computed because a quantity bound no result; both were found only after the hold-out had been read. An exploratory run under a plan was allowed before; what is new is the check, the tool's next step that asks for one, and that such a run no longer counts as the plan's run in the tool's summary. A plan's quantity or estimand may be written from a result of the exploration (`--quantity mase=RN4.3`), which the tool copies (§5.7.3): writing variables and conditions out by hand was where quantities went wrong. The search of the wider literature, asked for before a question is explored, may wait until the question moves to confirmation, when the tool asks for it again: for an engineering question nothing is worth searching for until something is worth testing. A run made with uncommitted changes names the files that made it dirty: a study stashed and restored an unrelated file around every run, not knowing that a dirty tree is recorded and never refused. Nothing a record holds changes meaning, and no rule is added.

Amended on 2026-12-19 (§9): export writes claimset v0.51, whose tables hold what result entries held. Results with an interval, an `n` or an uncertainty go into tables, with those parts in columns that give `field` (claimset §3.4, *Parts of an observation in a table*); a group of one observation joins a table of its evidence's other single observations, one row with a column per variable; and every table of more than ten rows is held in a file, including one a test's quantity binds. A simulation study's claimset held 4,508 result entries with their confidence intervals beside tables of up to 7,210 rows, and came to 5.8 MB. Nothing a record holds changes meaning, and no rule of the record changes.

Amended on 2026-12-19 (§5.11, §6 rule L47, §9, §10): a `decision` may state a **design choice**, which export writes as a claim. A study whose question was how a method should be designed recorded decisions that rest on published results, on claims of other entries or on its own proofs: which loss, which estimator, which test, each chosen over others. Nothing in the study tests them, so recording them as hypotheses with a literature basis misrepresented them: each asked for a plan, a status and an outcome it could not have. A decision now gives `statement` (the choice, as the claim states it), `alternatives` (the options not chosen, each with why), `basis` (the hypothesis's, §5.4: `literature` for a work or a claim of an entry, `theory` for a proof) and `premises` (the captured sources and hypotheses it rests on), and export writes it as a claim of type `prescriptive` (claimset v0.51 §3.3.1, as amended on 2026-12-19) with `alternatives`. With the review extension (§5.22, review 0.3), an extract supports a decision (`for`) or opposes it or a hypothesis (`against`, `claimset lab extract … --against DC4`), and export quotes an opposing passage in the claim's `contested_by`. Optional in every record; nothing a record holds changes meaning, and rule L47 checks only decisions that state a choice.

Amended on 2026-12-19 (§10, informative): `claimset lab next` leads an agent through every step of the lab skill's path, in short instructions, each naming the part of the skill that says more. Agents had relied on the skill alone, skipped the list of the brief's requirements, and drafted a question's stage without asking the person what kind of study they wanted. Its first step asks the person who supervises their research question, then the kind of study (exploratory, confirmatory, both, or something else, each in a few words), which gives each question its stage (§5.3, §5.23); a step asks for the note that lists the brief's requirements before any run; and `claimset setup` and `claimset studies`, which harnesses run at the start of a session, print each study's next step. No event or rule changes.

## Changes in v0.26 (since v0.25)

A hypothesis may restate a result already obtained, by another study or in a publication, and a study may test it again. On new data that is a replication; re-derived, it is a check of a proof; tested again on the data that obtained it, it confirms nothing, though the record called it confirmatory. `basis.kind` said where a hypothesis came from (a theory, the literature), not whether its result already existed: the text of a basis said so, and nothing read it.

- §5.4: a hypothesis's basis may give `obtained: true`, the result it states was obtained before the record, with `ref` naming where (a captured source, a claim of an entry, a DOI). `claimset lab hypothesis … --obtained`. A result of the study's own exploration is a basis of kind `exploration`, as before.
- New rule L44 (records begun under v0.26 or later): a confirmatory plan names a hypothesis whose basis is `obtained` only if its rule for that hypothesis is formal (a re-derivation) or the plan gives `new_data`. The tool refuses it otherwise, and says to test on new data, re-derive, or cite the result as a premise.
- §5.7.5: new flag `obtained_data_reused`: a test of such a hypothesis on data it does not say are new, in a record begun before v0.26.
- §4.3: a record already written corrects the hypothesis, adding `obtained`: a basis that left out that its result existed is an error of the record. `claimset lab next` asks, before a confirmatory plan runs, about a hypothesis whose basis names a published claim or a DOI, or whose text calls its result proved, shown, established or known.
- §9: export writes claimset v0.50. The claim of a hypothesis whose basis is `obtained` gets a relation to that result, `replicates` (`fails_to_replicate` when refuted), which gives its novelty; `obtained` itself is not written. A formal claim, and an interpretive one with no test or estimate, has no planning there (claimset v0.50 §3.3.3).

Amended on 2026-12-10 (§5.4, §9, the commands): a hypothesis may state a result obtained before under wider conditions, the earlier result being a special case of it: `obtained: "special_case"` (`--obtained special_case`), for which export writes `extends` (claimset §3.7), not `replicates`. A study re-derived for outcomes of either sign a result a publication had given for positive outcomes; export related its claim with `replicates` and the note "The result this claim tests again", which says neither what the claim adds nor that it was re-derived. The note now says what the claim does with the earlier result: re-derives it (a formal claim) or tests it again on new data, or contains it as a special case. And a result first obtained in the authors' own unpublished work, captured from it (`capture --own`, private: a proof file of another study's record), is related through a reference export writes for it, an unpublished work cited as printed (claimset §3.13, `id_type: reference`), its artefact keeping the copy's hash; the relation is `self`. Until now export found no reference for such a capture and left the relation to the author. Optional in every record; nothing a record holds changes meaning.

Amended on 2026-12-10 (§5.7.2, §5.7.4, §5.11, §6 rules L16 and L37, §9, the commands): a plan one of whose deciding runs **failed without writing a result** (§5.7.2) is repeated and made void before it is decided. A confirmatory plan had five deciding runs: the first stopped on a defect before computing anything; the plan was corrected, which kept that run among its deciding runs without saying so; four model fits later (9.5 GPU-hours) the analysis was refused (L16), the plan decided with a result missing and its verdict bound to be `inconclusive`. The tool now says, before each confirmatory run, which deciding run it is and which runs already count, and, when a plan that has confirmatory runs is corrected, that the correction gives it no new deciding runs. A plan whose deciding run failed without writing a result may be repeated and made void as soon as that run failed, without spending its remaining runs (L37); `claimset lab next` says so; and a void plan takes no further run (L16). A run that wrote a result before it failed counts as before, and a defect found only in runs that wrote results goes through the void as before, once the plan is decided, its results kept and named (§5.7.4). Optional in every record; nothing a record holds changes meaning.

Amended on 2026-12-10 (§5.3, §5.7.5, §6 rule L41, §9): data a question holds out of its exploration are **spent** once a confirmatory or estimation plan that reads them is decided and every other such plan is decided or void. Exploratory runs may then read them, as exploration on a spent hold-out, and from the first such run no confirmatory run reads them again, a repeat of a void plan included (L41). Once a study's confirmatory plan was decided, a follow-up (does a fifth setting continue the trend?) was refused on its test set, the only data on which it could be compared with the confirmed results, and ran on an older, smaller test set that separated the settings less. A hold-out keeps a test away from what the exploration saw; after the test it protects nothing, while a test on data the exploration has seen would confirm nothing. Whether a hold-out is spent is derived from the record, never recorded. And `holdout_used_elsewhere` no longer counts the runs of a plan made void and repeated by the plan it flags: the void's limitation already says that the repeat ran on the same data (§9). In every record begun under v0.25 or later; nothing a record holds changes meaning, since no exploratory run could read a held-out file before.

## Changes in v0.25 (since v0.24)

A study often begins by exploring: reading the literature, deriving what follows from a model, trying analyses, with no hypothesis it must test; only then does it fix hypotheses and test them. The record labelled each run exploratory or confirmatory, but its path began every study with a hypothesis and a confirmatory plan: agents wrote hypotheses they did not yet hold, and nothing marked the moment a question stopped being explored and started being tested. In records begun under v0.25 or later:

- §5.3, §5.23, rule L38: each question has a **stage**, `exploration` or `confirmation`, given when it is recorded. The agent proposes a stage for each question in the draft (exploration unless a basis for a hypothesis exists now, §3.6), and the supervisor confirms them in one reply. A `stage` event (prefix `SG`) moves a question from exploration to confirmation, once, with the supervisor's words, and is anchored like a plan (§7): a reader sees that the question left exploration before its hypotheses were fixed and its tests planned. A study may answer each question in either stage, and a study that only explores is complete.
- Rule L39: a confirmatory or estimation plan answers only questions in confirmation. A plan decided by proof (every rule of framework `formal`) is exempt: a proof is checked, not sampled, and a derivation is often how a study explores.
- §5.4, rule L40: a hypothesis of a question in confirmation, and every hypothesis a confirmatory plan tests, says what it rests on: its **basis**, `{kind, ref, text}`, of kind `literature`, `theory`, `supervisor`, `brief`, `review`, `exploration` (the study's own exploration suggested it, with `prompted_by`) or `other` (said in `text`). A basis other than `exploration` also meets rule L31. Where a hypothesis comes from is said once, by `basis.kind`: the tool writes `origin` from it (`from_exploration` for a basis of kind `exploration`, `a_priori` for any other), and `claimset lab hypothesis` refuses `--from-exploration` in these records (`--basis exploration` says it).
- §5.3, rule L41: a question may hold data out of its exploration (`holdout`, by hash): no exploratory run may read them, and a question cannot hold out data an exploratory run has already read.
- §5.7.5: new flag `exploration_data_reused`: a test of a hypothesis whose basis is `exploration` that read no data held out from the exploration and whose plan says no `new_data`.
- §9: export writes claimset v0.48: each hypothesis's `basis`, and `study.exploration.stages`, the stage of each question and since when. A claim gives no stage of its own: the stage is its question's, written once.

Claimset v0.48 writes each fact once (claimset *Changes since v0.47*). For records of every version, export follows it (§9):

- It no longer writes what the claimset's other fields determine: a claim's `role`, `planning`, `limitations` and `test.verdict`, `study.origin`, the exploration's totals, `exploration.tests` and `covers.questions`. The platform derives them, and `export --check` compares the derived values.
- `stages` lists every question the claimset covers; a question of a record begun before v0.25, or a withheld one, by its ID alone. `exploration.questions` is not written.
- An assumption of category `axiom` is exported without `check`: its category says it is untestable.
- The claims of a plan that repeats a void one carry a limitation of category `deviation`, so their planning is `confirmatory_with_deviations`, as for a recorded deviation (claimset v0.47 exported them as `confirmatory`).
- Each decided plan is written once, in the claimset's `plans` (claimset §3.3.3, *Plans*): its test, estimate or designed exploration, `planned_at` and `planned_at_anchor`, which claimset v0.47 copied onto each claim the plan decided. Each claim names its plan in `plan`; a plan that decides each hypothesis by its own rules (`decision.rules`) gives what they share, and each claim its own `rules`. An entry of `not_claimed` names its plan by `plan` in place of `lab_plan`.

A study often rests on what an entry of EntryLib already states, or tests again what one has shown; nothing in the record named such a claim, or asked whether one existed before a claim was called new. Claimset v0.48 cites a claim or definition of an entry by its versioned ID (claimset §3.15). In the record:

- §5.20, rule L42: `claimset lab capture --cite <ID>` captures a claim or definition of an entry as a source, its words as the cited version publishes them (fetched from EntryLib, or given by the researcher without the network). A status names it among its evidence as a premise (§5.5), a hypothesis as its basis (`--basis-ref SR3`), a term as its `source` (§5.19): such a term is the entry's definition, and has none of its own. In records begun under v0.25 or later, a claim or definition of an entry is always named with the version the study read: an ID without one is refused, wherever the record names it (L42).
- §5.4, §5.19, rule L43: a hypothesis or term records how EntryLib was searched for a claim that states it, or a definition of it: `search`, `{by, at, query, matches, unreachable}`. The tool searches when the event is written or drafted and shows what it finds, never stopping the work: when EntryLib cannot be reached, `unreachable` says so; a person's own search is recorded with `--searched-by-hand`.
- §9: export cites what the record captured (`cited_claims`, `cited_definitions`, `depends_on`, `basis.ref`, the definitions' marks), never as data. In records begun under v0.25 or later, a claim is exported as `no_prior_found` only when EntryLib was searched for it (L43); otherwise its novelty waits for that search. Export and `claimset preview` search EntryLib for every claim and definition of the claimset and list what is close: cite it, or say how the claimset's differs.
- §10: before exploring a question, the agent asks the person who supervises how the wider literature is searched (by the agent, by them, or both), and records the answer as the review extension's protocol, each source with who searches it; each search and each work read are then recorded as the review extension and §5.20 record them.

Amended on 2026-12-08 (§9): export writes claimset v0.49, and the blocks of the review and qualitative extensions in their version 0.2, which writes each fact once (`spec/extensions/review-v0.2.md`, `qualitative-v0.2.md`; claimset rule 129 retires their version 0.1 for claimsets of v0.49): an extract goes on the cited support entry of the work it quotes, which gives its reference and locator; the artefact holding the copy of a work that was read names the work, and the work's block names no artefact; the flow gives no `identified` when searches are recorded, since it is their results summed; a plan's counts of coded material go on the plan, and its test does not write the quantities they give. The claimset declares version 0.2 of each, whatever version the record declared: the two versions have the same lab part (events, blocks, rules and flags), so a record that declared 0.1 needs nothing new, and `claimset lab extension` declares 0.2 from now on. Nothing a record holds changes meaning; `claimset migrate` brings a claimset exported before to v0.49.

## Changes in v0.24 (since v0.23)

The claimset specification v0.47 names three things apart: a **study** (the research), a **claimset** (a file in the format) and an **entry** (a claimset published on a registry); a **paper** is only a source publication. The record used "paper" for the claimsets a study gives.

- §5.17, §10, rule L18: the event that names a claimset drawn from the record is `claimset` (prefix `CS`), with the same fields `{name, questions, title}`; the command is `claimset lab claimset NAME --questions Q1 Q2`, and export takes `--claimset NAME`. In records begun before v0.24 the event is `paper` (prefix `PA`): the tool reads those events as they were written, and the command writes a `paper` event there, so that a record keeps one kind.
- §9: export writes claimset v0.47: what the record says of the research goes into `study` (`study.title`, `study.lab_study`, `study.exploration`, `covers.other_claimsets`), and nothing into `entry`, which the platform fills at publication.
- The text uses the words of claimset v0.47 throughout; nothing else changes.

## Changes in v0.23 (since v0.22)

The record of a simulation study was 9.3 MB, and 97% of it was result events: 17,182 lines, one per number its runs wrote, each with the header every event carries. The questions, hypotheses, plans, approvals, runs and decisions a reader looks for took 280 KB. The host of its repository did not display the file, and assistants given its address could not read it. And a record had one author: a second person had no way to take it up, add to it under their own name, and be credited for what they did.

- §5.9, §5.9.1, §5.10, rule L4: **a run's results are a file.** The tool writes the valid entries of `results.json` to `results.csv` in the run's folder, compressed past 1 MB as any text output, and records `results: {path, rows}` on the run; it writes no `result` event. The result in row k is `RN4.k`; statuses, verdicts, quantities and export name and read results as before. New rule L36.
- §3.7 (new), §4.2, §5.16, §7, rules L34 and L35 (new): **contributors.** A person who adds to a record writes their own log, `lab/contributors/<key>.jsonl`. The key is their ORCID iD, or `github-<account>` for a person without one. Every ID in it carries the key as a prefix (`0000-0002-1825-0097.H3`), so IDs never collide, whoever writes them, before or after the owner merges the log. Their agents write there too. A contributor who goes on after a merge opens their next log, and its numbers continue.
- §9: **credit.** Export gives each contributor the CRediT roles the events they wrote show (for example: plans, methodology; runs, formal analysis; checks, validation; approvals, supervision), and a person their ORCID iD; the completion list asks each person to confirm theirs.
- §5.1: `init.continues` names the record a new record carries on, at a fixed address, with the header hash of its last event.
- §4.7 (new): an event line may carry a `signature` of its header hash, outside the header. This version defines no algorithm and the tool writes none.
- §11 (new): **the reading view** of a record, and the **trail** of a hypothesis: what was asked, planned, approved, run, checked and decided, in order, each run with the number of its results and the file that holds them, never the results themselves. `claimset lab view` prints them, for records of every version.
- §9: export writes claimset v0.44 as amended on 2026-11-20, whose lab IDs may carry a contributor's key.
- §9: **large tables in files.** Export holds a table of more than 20 rows, none of whose cells a test's quantity binds, in a CSV file of its own beside the claimset (claimset §3.4 as amended on 2026-11-20, *Tables held in a file*), for every record. A simulation study's claimset had tables of 864, 210 and 105 rows; its reading view ran to 1,899 lines.
- Records begun before v0.23 are read as they were written: they keep their result events, and have no contributor logs, results files or `continues`. Their reading view and credit are made the same way.

## Changes in v0.22 (since v0.21)

A pilot ran the same study with agents of three sizes (entrylib:2026.000005). What the tool enforced, every agent did; what only the instructions asked, the smaller agents skipped. Three gaps showed. Hypotheses written after the first runs were recorded `a_priori`, as if no run had informed them. Estimates the study had planned (an accuracy, an effect size) had no form but a hypothesis with an invented threshold, or an exploratory result. And plans that required the runs to check their method (convergence, residuals) had no way to show that a run left a check out.

- §5.4, §6 rule L31 (new): a hypothesis written after a run says where it comes from: `from_exploration`, with the runs or results that suggested it, or `independence`, a text saying what it rests on instead and why the runs did not shape it. Correcting a hypothesis first written before any run needs neither.
- §5.7, §5.7.8 (new), §6 rule L32 (new): an `estimation` plan fixes, for a question, what will be estimated (`estimands`), how and on what, with no hypothesis and no decision rule. Its runs are labelled `confirmatory` and decide it as a confirmatory plan's do (§5.7.2, L5, L16, L23); `claimset lab verdict` shows the values its estimands bind. Export makes each decided estimation plan a claim with `planning: planned_estimate` (claimset v0.42 §3.3.3).
- §5.7, §5.7.5: a confirmatory or estimation plan may name `diagnostics`, results every deciding run reports (a convergence check, a residual test, a coverage count). A deciding run without one flags the test `diagnostic_missing`, and `verdict` says which.
- §5.7.6: the first run of a record, when it is exploratory and no confirmatory or estimation plan exists, gets a notice saying what exploratory runs can and cannot do.
- §9: export to claimset v0.42.
- Records begun before v0.22 are read as they were written: rule L31 does not apply to them, and they have no estimation plans and no diagnostics.

Amended on 2026-12-02 (§9): export writes claimset v0.46, in which every principal claim states its planning, a claim whose planning changed keeps the planning it was created with (`planning_changed`) and an exploratory claim may name the plan that designed its exploration (`exploration`, claimset v0.46 §3.3.3). The record held both facts, which plan each run belongs to and which confirmatory plan was to test a hypothesis, but export wrote neither, so a paper had to add them by hand, and a designed exploration read as a pattern found among many tries. Nothing a record holds changes meaning; `claimset lab export --check` compares the new fields only in claimsets of v0.46 or later.

Amended on 2026-11-20 (§5.7.4, §5.11, §6 rule L37, §9, §10): a planned analysis that a defect in its code made void, and that a later plan repeated on the same data, gives no claim of its own; it is listed in the paper's exploration summary with what went wrong and the claim its repeat gives (claimset v0.44 §3.1.1, `not_claimed`, as amended on 2026-11-20). A study planned its counts as PL2 and committed the scripts before running them; the scripts read the coding pass as a number where the record stores text, so every count came out 0 and the agreement could not be computed. The record allows one attempt per plan, so the supervisor approved PL3, the same analysis on the same data with the scripts fixed, and the paper had to carry PL2's zeros as a claim of its own, a claim that says nothing about its subject. A plan is made void by a `decision` with a `void` block (§5.11), which names the defects (deviations recorded before the repeat was planned), the repeat, and a person's word; the repeat must test the same hypotheses or estimate the same estimands, on the same data, by the same analysis and rule (L37), so a void cannot swap an inconvenient result for a different test. The void plan's runs and results stay in the record, its verdicts stay counted, and its entry names its runs; the repeat's claim says it is a repeat, planned when it was. The same day, a repeat whose `analysis` said the same steps in other words was refused: its author had reworded the text when drafting it, and the only way through would have been to edit the plan after its runs. The words of an analysis are not what a test computes, and the code, which is, may differ anyway; so a repeat may reword its analysis when the person's word for the void says the steps are the same (`analysis_reworded`), and the paper's entry quotes both texts for the reader to compare. `claimset lab plan --repeat-of PL2` copies into a repeat everything L37 compares, so the text need not be retyped. Optional in every record; nothing a record holds changes meaning.

Amended on 2026-11-17 (§3.6, §5.7.4, §9, §10): what a study will test is agreed with its supervisor in a **draft** before it is recorded (§3.6). The commands that write questions, terms, hypotheses, assumptions and plans take `--draft NAME`: the event goes to a draft file outside the record, checked by every rule as if it were recorded, and is replaced in place while it is discussed; `claimset lab draft show` prints the draft for the supervisor, and `claimset lab draft record` writes it to the record, with the supervisor's approval of its plans, once they agree. And a hypothesis decided under formal plans (framework `formal`: a proof and its checks) gives one claim, from its latest formal verdict, in the wording that verdict decided; its earlier formal verdicts, and those of formal hypotheses revised into another or abandoned, are listed in the exploration summary's `not_claimed` (claimset v0.44 §3.1.1, as amended on 2026-11-17) instead of becoming claims. In a study of proofs, the agent recorded each hypothesis and plan as soon as it proposed them; the supervisor's corrections of the wording became new versions, a second plan had to decide the agreed wording, and export made a claim of every version tested, so the paper showed the discussion instead of its results. A proof is checked, not sampled: deciding a corrected statement again does not raise the chance of a false claim as repeating a statistical test does, and the reader can check the proof itself. Optional in every record; nothing a record holds changes meaning; tests under other frameworks are reported as before, one claim per test.

Amended on 2026-11-13 (§5.7, §5.7.6): a plan may record where each choice that can change the conclusion came from (`choices`: the brief, the supervisor, good practice for planning a study, the literature, or the agent alone), and the tool warns when a planned test records none, or records choices only the agent made. An agent evaluating forecasts chose its error measures from a well-known competition's precedent, without asking, and chose wrongly for the forecasts it compared. Optional in every record.

Amended on 2026-11-16 (§5.13, §6 rules L9 and L33, §9): a person's check may be recorded by an agent on their behalf, with their words (`on_behalf_of`, `words`, `given_at`, `channel`), as an approval is. A supervisor read a study's proofs in a conversation with the agent and confirmed them, but the tool refuses a command written as a person inside an agent harness (§4.6), and a check had no other form, so the confirmation could be kept only as a decision. Optional in every record; nothing a record holds changes meaning.

Amended on 2026-11-16 (§5.7.8, §9): an estimand may be a table estimand: the plan says so (`"table": true`), or it matches several results of the deciding runs, all of which it then reports; export writes claimset v0.44, which has table estimands, and marks them. A simulation study fixed a grid of values to estimate (one per distribution, measure and test-set size), naming each estimand by its variable alone; export reported every one as not obtained, though the runs had given them all, and the claimset validator refused that. `claimset lab plan` now says, for an estimand that names no conditions, that it will report a table if the runs give several results. Nothing a record holds changes meaning: an estimand that matched exactly one result binds it as before.

Amended on 2026-11-15 (§4.3): a corrected event is named by its revision, `PL1.R2` for the second event of the chain whose root is `PL1`, wherever people read or write IDs; the tool accepts the label in every command and prints it for a correction. A plan revised before approval had appeared as a new plan (`PL2`, `PL3`, `PL4`) while it was one plan being revised, and the supervisor was asked to approve an ID they had not been shown. The tool refuses an approval of a plan revision that is not the latest. Nothing a record holds changes: the log keeps event IDs.

Amended on 2026-11-14 (§9): export writes claimset v0.43, whose novelty `synthesis` labels a claim that states what earlier work establishes. A claim an extract supports is exported as a synthesis, and so is one whose status rests only on such premises, with a completion item asking whether it goes beyond them. Before, export labelled them `no_prior_found`, and a review labelled them `extension` by hand, as if they extended the work that is their evidence. Nothing a record holds changes meaning.

Amended on 2026-11-13 (§5.5, §9): a status may cite hypotheses as evidence, the premises the hypothesis relies on: the earlier work a finding builds on, stated as a hypothesis and supported by the passage of that work, or the findings a review's recommendation draws on. Export makes the claim depend on the premises' claims, and, when no run lies behind the status, gives it an argument from them. Before, such a status was exported with its hypotheses listed as evidence it could not export, and the links were written by hand. Nothing a record holds changes meaning.

Amended on 2026-11-13 (§5.9.1, step 4): when a run ends, the tool compresses its text outputs larger than 1 MB to `.gz` before hashing them. A run's tables of 40 MB of text were committed to a study branch and pushed, though they are rarely read. The compressed files are written the same way every time, so a hash depends on the content only. `results.json` stays as it is. Records of every version are written this way from now on; runs already recorded are not changed.

## Changes in v0.21 (since v0.20)

A record said which model an agent was, but not which harness ran it: the same model in Claude Code, Codex CLI, Gemini CLI or opencode, with different tools and instructions, is a different agent. And the protections assumed one harness.

- §5.2: an agent actor may record its `system`, the harness it runs in, as for agent contributors (claimset §3.11). `claimset lab actor` fills it in when the harness identifies itself in the environment (§4.6) and none is given, and takes the model from `$CLAIMSET_MODEL`, set by the human, when the agent gives none (`record_source: user_reported`). Export carries `system` into the contributor (§9).
- §4.5, §4.6 (new), §10: the guard works in every harness that can run a command before a tool call, from one configuration that `claimset init` writes for each harness; harnesses without such hooks rely on the other layers.
- Records begun before v0.21 are read as they were written; `system` is optional in every record.

Amended on 2026-11-10 (§9): export records the results of an evidence object as tables (claimset §3.4, *Tables are the standard form*), not one result entry per number; claims cite table rows; every result of the record is written, at full precision, to a CSV file beside the claimset, listed as a data artefact; results of the cited runs that a claim's status leaves out are not exported.

Amended on 2026-11-11: an agent actor may record its `label`, what it does in a few words, as for agent contributors (claimset §3.11, v0.41); `claimset lab actor --label` records it and export carries it. Optional in every record.

Amended on 2026-11-12, from a pilot in which smaller models stopped with work undone and recorded a run as the human (entrylib:2026.000005): inside an agent harness the tool refuses a command written as a person (§4.6); `claimset lab next` names the steps still open in a record, each with its command, and every writing command ends with the next one; `claimset lab export --check` reports a completed claimset whose fields taken from the record no longer match it (§9). Nothing in the record changes.

Amended on 2026-11-11: the companion claimset specification is v0.41, to which the tool exports; nothing in the record changes. A plan's quantities bind results as a claimset's bind observations (claimset §3.3.3), with the same functions.

## Changes in v0.20 (since v0.19)

The claimset specification is this record's vocabulary. Lists this specification used to repeat (the kinds of terms, the kinds of artefacts, actors, assumption categories, check outcomes, reasons for withholding, the frameworks of a decision rule and their parameters, the grammar of rule expressions, the test flags, the form of an observation) are now only in the claimset specification, which this one names; the tool takes them from the claimset package, so the two cannot drift apart.

- §2.1 (new): what this record takes from the claimset specification, and which version.
- §5.10, §5.10.1, §5.7.1: a result names what it observes by `variable`, as a claimset observation does, and a decision rule's quantities bind results by `variable` (both were `quantity`). Results files may still say `quantity`.
- §2.1, §5.22 (new), §6 rule L30: extensions. The record uses the extensions of the claimset format (claimset §2.7): an `extension` event declares one, and events then carry its blocks (`ext`) or are of its event types. Export carries the blocks into the claimset and declares the extensions there.
- The codebook, codings and counts of coded material (v0.17 to v0.18: a term's `code`, the `coding` event, a run's `codings`, count quantities and their flags, rule L27) move to the qualitative extension (`spec/extensions/qualitative-v0.1.md`), which the tool declares the first time it is needed. Captured and private sources stay here.
- Amended with claimset v0.39: a result may carry `uncertainty` (claimset §3.4), and a decision rule's quantity may read one of its components (`field: "uncertainty.se"`). The fields come from the claimset specification, so any record may use them.
- Records begun before v0.20 are read as they were written: `quantity`, a term's `code`, codings, a run's `codings` and count quantities, with the qualitative extension declared from their start.

## Changes in v0.19 (since v0.18)

A private source's files, and the salt of the study's pseudonyms, were committed on the study branch: anyone who could read the branch could read every page captured as private, and could check a guessed handle against the pseudonyms. Private meant only "left out of the package".

- §3, §5.20, *Private sources*: a private source's files are kept in `lab/private/sources/<id>/`, which the lab keeps out of git (`lab/private/.gitignore`); the record holds their hashes and everything else the event records. The pseudonym salt is kept in `lab/private/pseudonym-salt`, also out of git. A public source's files are committed in `lab/sources/<id>/`, as before.
- §5.20: a checkout without `lab/private/` (another clone of the branch) cannot read a private source's text, and refuses `capture --author` once the record has pseudonyms, since its pseudonyms would not match; copying `lab/private/` from the checkout that captured the sources restores both.
- §6: L24 and L25 are checked for a private source wherever its files are present; where they are absent, `verify` says which sources it could not check.
- Records begun before v0.19 keep the private files and the salt they committed (the branch's history is never rewritten); `verify` notes them. Sources they capture from now on are kept out of git.

The lab skill had the agent type the human's registration, which the record then showed as written by the human: the one place the log said a person wrote what they did not.

- §5.2, *Registration*: an agent registers itself first. A person registers themselves, or an agent registers them with their reply quoted verbatim (`words`, and optionally `given_at` and `channel`), as an agent records an approval (§5.8); the event is the agent's.
- §6: new rule L28. An agent's registration of a person without their words is refused; `words` are given only by an agent quoting a person.
- `verify` notes a record with no human actor (an agent working alone), and, in records begun before v0.19, people who registered themselves and then the agent, as the skill then had the agent type both.


Amended on 2026-11-05: new rule L29, a record begun under a later version than the tool is refused with its own message, so the reader knows the tool is behind, not the record.

## Changes in v0.18 (since v0.17)

A qualitative test's rules were text, judged by the writer: "supported if at least 5 independent threads from different years ask for automatic arranging" could be written but not computed, and nothing showed whether the threads had been coded before the test was fixed. A one-day desk scan also had to keep a git remote it did not need.

- §5.21.1, *Counts*: a plan's quantity can be a count over the recorded codings, `{"count": {codes, match, unit, distinct_by, where}}`: the sources (or codings) with the codes or narrower ones, counted once per source, author, year or venue. `claimset lab count --plan PL1` runs the built-in counter as the deciding run, and the tool computes the verdict; `claimset lab count --codes …` is an exploratory count.
- §5.20: a source records its `author`, as a pseudonym stable within the study (`a-…`, from `capture --author HANDLE`), so counts can tell authors apart without names in the record.
- §5.7.5: new flags `coded_before_plan` (the deciding run read codings, of the codes the test counts, written before the plan) and `codebook_changed_after_plan` (a counted code was redefined between the plan and the test).
- §5.21: a coding can say that a source was read and no code applies (`none_apply`, `claimset lab code SR6 --none`), so the sample keeps its denominator.
- §5.20: a source's description is corrected with the same files (`claimset lab capture --supersedes SR1 --archive-uri …`); private sources are committed on the study branch, so the branch's remote must be as private as they are.
- §6: L15 covers counts; L27 applies to the codes a plan counts.
- §7.1, *Desk mode*: `claimset setup --study NAME --desk` keeps a study on its branch without a remote: every command is committed, nothing is pushed or anchored; the hash chain, the order of plan and test, results from code and quotes from sources are kept, and the claims' `planned_at_anchor` is `none`. Giving a remote later (`claimset setup --study NAME --remote origin`) anchors from then on.
- §9: the pinned link to the exported lab record is made for GitHub, GitLab, Codeberg and other Gitea or Forgejo hosts and Bitbucket; the `lab_record` description says when a record was kept in desk mode.
- §9: runs that read codings are exported as qualitative evidence (`content_analysis` of documents) linked to the sources they read, with `empirical_qual` support; the counter's runs do not raise `code_changed_after_plan`, since their code is the tool's (§5.7.5).
- §10, §11 updated.

## Changes in v0.17 (since v0.16)

Coding was work done outside the record: a theme count ("forums mention X often") was an impression, not a number from recorded codes. With sources captured (v0.16), coding becomes recorded work, and counts come from code that reads it.

- §5.19: a term of kind `concept` can be a **code** of the codebook: `code: {include, exclude, examples}` says what a passage must show to get it and what does not count. Terms gain `broader` (the broader codes or themes a code belongs to). Corrections of a code are the codebook's versions.
- §5.21: a new event, `coding` (prefix `CD`), written by `claimset lab code SR1 --codes TM4 --excerpt "…"`: codes applied to a captured source, or to a passage of it (`quote`, checked against the source's text), by its writer, in a `pass`, with a `unit` and a `memo`, and the version of each code applied. Recoding and withdrawing are corrections.
- §5.9: a run receives the codings in force, as its writer sees them, in `codings.json` (`$CLAIMSET_CODINGS`), recorded in the run's `codings` with its hash: counts and agreement between coders come from scripts over recorded codes.
- §6: L25 is checked by `verify` for every coding's quote; new rule L27 (a coding names a captured source and codes of the codebook).
- §9: a code's definition carries its criteria and its broader terms; the completion list says how excerpts from codings are given.
- §10, §11 updated.

## Changes in v0.16 (since v0.15)

A plan could name several hypotheses but had one pair of rules, so every hypothesis it named got the verdict of that pair. Hypotheses that one computation decides by different rules ("the share is below 0.10" for one, "this theme's total exceeds every other's" for another) needed a plan each, with the same computation run once per plan: the duplicate-run note, the evidence warning about identical results (claimset W18) and a false `holdout_used_elsewhere` flag on each plan followed.

- §5.7.1, *Rules for each hypothesis*: a decision rule may give each hypothesis of the plan its own pair of rules, `rules: {"H1": {supported, not_supported}, "H2": {…}}`, over the quantities the plan shares, with an optional `framework` and `parameters` of its own. One deciding run gives a verdict per hypothesis. A rule with one pair, as before, decides every hypothesis the plan names.
- L15: with `rules`, there is one entry for each hypothesis the plan names and none for another, and no shared pair; each entry, with the shared parts, is a complete rule (§6).
- L17: the verdict on a hypothesis is the one its own rules give (§6).
- §9: a claim's `test` carries the rules of its hypothesis and only the quantities they use. The `lab_record` artefact's description names the specification version the record was begun under, the date it was begun and the version of the tool that exported it, from the record itself.
- §10: `--supported` and `--not-supported` take a hypothesis prefix (`--supported "H1: s < threshold"`) and can be repeated.

Outside sources (a forum thread, a web page, a transcript) were things a note mentioned, not data: a link in a note can change or disappear, and what it said cannot be quoted or counted from the record.

- §5.20: a new event, `source` (prefix `SR`), written by `claimset lab capture`: the file as the researcher saved it (the default) or as the tool fetched it, under `sources/<id>/` with its hash and its extracted text, with where it was found (`uri`), how it was obtained (`method`: `saved`, `browser` or `fetched`), when it was retrieved, its format, whose it is (`rights`) and whether it is published (`visibility`). Content written by others is private by default.
- §2, principle 3: quotes come from captured sources; `claimset lab quote` checks an excerpt against a source's text and gives its locator (a W3C Web Annotation text-quote selector).
- §5.7.5: a new flag, `sources_captured_after_plan`: a deciding run used a source captured after its plan.
- §6: new rules L24 (a source's files are as captured), L25 (an excerpt is in its source's text) and L26 (content written by others is published only under its own licence or terms).
- §8, §9: a private source is listed with its hash and left out of the package; content written by others is exported as a cited work (`reference`), never under the paper's licence.
- §3, §10, §11 updated.

## Changes in v0.15 (since v0.14)

On a study branch the tool committed and pushed the record after every command, then wrote the push's receipt into `anchors.jsonl`. A commit cannot hold the receipt of its own push, so the receipt stayed in the checkout, uncommitted: every command left the study checkout dirty, and tools that require a clean checkout (a hook that stops on uncommitted changes) failed after every command.

- §7.1, *Receipts on a study branch*: the receipt of a push is kept in the checkout's git directory, outside the working tree, and the next commit carries it into `anchors.jsonl`: the receipt of push n is in commit n+1. The receipt of the newest pushed commit, which no commit holds yet, is the one kept locally, or, in a checkout that did not push it, is derived from the remote-tracking branch. A command that succeeds leaves the study checkout clean.
- L14 applies to every receipt, committed, kept locally or derived (§6).
- A receipt names the heads of the logs as they are in the commit it names, read from that commit, not from the working tree, where another writer may have appended events the commit does not hold (§7.1). Receipts that earlier tools made in that race name an event their commit lacks; `verify --remote` reports such a receipt as a warning when a later commit of the branch holds the event with the same header hash, not as an L14 error (§6, §7.1).
- Records kept by earlier tools have the receipt of their last push uncommitted in `anchors.jsonl`; the next command commits it (*Records from before v0.15*, §7.1). `anchors.jsonl` keeps its format, and the receipts already in it keep their meaning.

## Changes in v0.14 (since v0.13)

The research is done by agents and decided by people (claimset principle 10). An approval was written only by the human, by running the tool themselves; that asked a supervisor to work the tool to give a decision they had already given in words. The decision stays the human's; the agent records it.

- An approval may be written by an agent on behalf of a human actor (`on_behalf_of`), quoting the human's words (`words`) and when they were given (`given_at`). The agent asks, waits for the answer and records it; it never approves on its own judgement, and silence or a general instruction is not approval (§5.8, L22).
- A plan may require approval (`requires_approval`): no confirmatory run is made under it until an approval of its current version is recorded (§5.7, L23). The agent waits for the supervisor's answer before running.
- New rules L22 and L23 (§6).

## Changes in v0.13 (since v0.12)

Claimset v0.32 records results as observations of variables in any field.

- The term kind `measure` is `variable` (§5.19, L21), as in claimset §3.2. Terms recorded with `measure` are read as `variable`.
- Export writes each result as an observation (claimset §3.4): the result's `quantity` becomes the observation's `variable`, the term it names when one matches, and its `conditions` keep their keys and values, with term IDs replaced by definition IDs (§9).

## Changes in v0.12 (since v0.11)

A pre-registration says what will be studied, on what, how and measured how, before the data are seen; the frames that specify studies across fields (PICO for trials, SPIDER for qualitative work) are that list. Claimset v0.30 records the same frame in a claimset: the parts of a study as definitions with a kind, named by role in each evidence object's `setup`, and each claim's atom in `about`. The lab record is where that frame is fixed in advance, so it now records it, and the claimset is exported from it instead of being written afterwards.

- New event `term` (prefix `TM`): a method, data set, population, design, measure, concept or theory the study names, with its kind and definition (§5.19). The claimset's definitions are exported from the terms (§9).
- Hypotheses gain `about`, the atom of the statement (claimset §3.3.5), with slots that name terms or give text; a statement marks the terms it names, `[[TM3:MASE]]` (§5.4).
- Plans gain `setup`: the terms of the test by role, `studied`, `cases`, `procedure`, `lens`, `context` (claimset §3.4) (§5.7).
- New warnings (§5.7.6): a confirmatory plan without a setup; a plan whose setup does not name a method, intervention, population, data set, design or measure that a hypothesis it tests is about, the mark of a test that would decide a hypothesis about something it does not study or measure (a switched outcome or comparator).
- New rule L21 (§6). Export writes definitions, each claim's `about` and each evidence object's `setup` (§9).

## Changes in v0.11 (since v0.10)

- The completion list asks for the definition of each method the planned tests compare: every defining equation as the code that ran implements it, checked against that code (claimset v0.29, §3.2), and it names definitions among the parts the supervisor's approval covers (§9).

## Changes in v0.10 (since v0.9)

- Export follows claimset v0.22: claims get `novelty: no_prior_found` by default (the authors found no earlier result stating the claim; the completion list asks for the closest one they found), and assumption claims get no novelty (§9).

## Changes in v0.9 (since v0.8)

A published claimset is reviewed, and every review comment says in advance what evidence would settle it (its resolution test, revision §3.4). The lab record is where the author runs that test, so the verdict is computed against a rule the author did not write, at a time the record anchors.

- Plans gain `addresses`: the global IDs of the review comments whose resolution test they run (§5.7.7).
- `plan --comment ID --review FILE` takes the decision rule from the comment's resolution test (§5.7.7, §10).
- Export carries `addresses` into the claim's `test` (§9).
- The record of a revised claimset continues the record of the previous version: new events are appended, nothing before them changes (§5.7.7).

## Changes in v0.8 (since v0.7)

A record can follow every rule and still hide a weak test: a confirmatory run that recomputes the exploration that suggested its hypothesis, units left out of the analysis without a count, one computation run twice under two plans. The tool now says so. Nothing new is required: these are flags and warnings.

- Plans gain `new_data` (what the test uses that the runs which suggested its hypotheses did not) and `exclusions` (rules that leave units out of the analysis, `{name, rule}`) (§5.7).
- New flag `reproduces_prompting_result`: a result the decision rule uses equals a result of a run that suggested the hypothesis (§5.7.5).
- New §5.7.6, warnings: at plan time, a hypothesis from exploration without `new_data`, and a parameter that looks like an exclusion without a declared exclusion; at the verdict, an exclusion that no deciding run counts; at a confirmatory run, the same command, code, seeds and parameters as another plan's run.
- One plan can test several hypotheses (§5.7).
- Export counts the hypotheses suggested by exploration, `hypotheses.from_exploration` (§9; claimset §3.1.1).

## Changes in v0.7 (since v0.6)

The record and the code are kept apart by the tools, not by care. A study's record copied along code branches diverged, was carried into pull requests, and stopped being kept when the work turned to implementation.

- Each study lives on its own branch, `claimset/<study>`, which holds only the study's folder and shares no history with the code. It is checked out as a git worktree at `claimset/<study>/`; the code branches ignore `claimset/`. Study branches are never merged into code branches, nor code into them (§3).
- After every command that changes the record, the tool commits the study branch and pushes it; the push is the anchor, so the separate anchor branches go (§7.1). The commit after a run takes the run's code commit as a further parent, so the code it ran stays reachable when its branch is squash-merged or deleted (§5.9).
- Code only a study uses lives on the code branches, in `claimset-code/<study>/`, left out of package builds like `claimset/` (§3, §3.3).
- `claimset setup` creates, attaches or adopts study branches; a study committed on a code branch is adopted onto its own branch with a relocation (§3.4, §5.18).
- New rule L20: a record is written only on its study branch. The guard refuses git commands that would mix study branches and code, a GitHub check refuses pull requests that carry study records, and every session starts with the state of the studies (§4.5).

## Changes in v0.6 (since v0.5)

A repository can hold several studies, each with its own lab, and a study can give several papers. Where they live and what they are called is fixed, so tools and readers find them.

- Layout: every study lives in `claimset/<study>/` at the top of the repository: its lab in `lab/`, code only it uses in `code/`, its papers as `<paper>.claimset.json` (§3). Study and paper names are lower-case letters, digits and hyphens. `init` records the study's name (§5.1). Tools find the lab of a command by `--lab`, `--study` or the only study in the repository (§3.2).
- Package builds leave `claimset/` out: the tool adds the lines that do it to the build files a repository has (`.Rbuildignore`, `MANIFEST.in`, `.npmignore`, `.gitattributes`) and `verify` reports a missing one (§3.3).
- New event `relocation` (prefix `MV`): the lab moved, with the files the record names; anchors and remote checks follow the move (§3.4, §5.18, §7.1).
- New event `paper` (prefix `PA`): a paper drawn from the record and the questions it reports. A question is reported in one paper; `verify` names hypotheses with a result that no paper reports (§5.17, rule L18).
- Export by paper: only the paper's questions, with the whole lab's counts beside the paper's (claimset §3.1.1) and the other papers named (§9).
- Anchor branches are per study: `claimset-lab/<study>` (§7.1).
- New rules L18 and L19 (§6).

## Changes in v0.5 (since v0.4)

Strict where it matters, light everywhere else. The path from a plan to a claim is strict: every analysis choice that could be tuned after seeing the data is fixed in the plan, each plan gets one attempt, and every planned test that ran is reported with the verdict its rule gives. Exploration is recorded where its results inform decisions, without further restrictions.

- A confirmatory plan carries a **decision rule** instead of a free-text criterion: the inferential framework, its parameters (significance level, test, sidedness, correction for multiple tests, sample size and stopping rule, equivalence bounds, prior, thresholds), and rules for both conclusive outcomes, `supported` and `not_supported`; anything else is `inconclusive`. Rules may be expressions over named results, in which case the tool computes the verdict, or text, in which case the writer states which rule was met (§5.7.1–5.7.3).
- A plan states how many runs decide it. Every confirmatory run under it counts, whatever its exit status, and further confirmatory runs are refused (§5.7.2). Each run records the plan version in force when it was made (`plan_version`, §5.9).
- A verdict names the plan and agrees with its rule. Every planned test that ran must have its verdict recorded before export, and each is exported as its own claim, with the hypothesis as it stood when the plan was written; a hypothesis may be tested again under a new plan (§5.5, §5.7.4, §9).
- Exploration need not be recorded step by step (§2); hypotheses left open are counted as open rather than closed by force (§9).
- Confirmatory runs in an agent log are made under plans written in that log (§3.5).
- Result values are finite numbers (§5.10).
- Plans record the commit they were written at and may declare held-out data; a test whose code changed after the plan, or whose held-out data was used elsewhere, is flagged rather than refused (§5.7.5).
- New rules L15–L17 (§6).
- Records begun under v0.4 or earlier keep their meaning: their plans have `criterion`, and L15–L17 do not apply to them (§5.1).

## Changes in v0.4 (since v0.3)

- Exact bodies for `plan`, `approval`, `run`, `result` and `deviation` (§5.7–5.10, §5.12).
- How the tool runs a command, captures its output and reads results (§5.9.1); the results file format (§5.10.1).
- Approvals are made by humans (§5.8).
- Rules L4 and L5 stated precisely; new rule L13 (run outputs) (§6).
- Protecting the log: what is prevented and what is detected at each level of protection (§4.5).
- Git anchoring specified: configuration, what is committed, receipts, automatic anchoring, checking against the remote (§7.1); new rule L14 (§6).
- Export specified precisely: preconditions, the draft and its completion list, defaults, how planning labels are derived (§9).
- Agent logs specified precisely: how one is started, what an agent sees and may write, the order and layout of a merge, and when a merge is refused (§3.5, §5.16); rule L10 stated precisely; anchors cover agent logs (§7).

## Changes in v0.3 (since v0.2)

Clarifications needed to implement the reference tool. No change to the meaning of v0.2 records.

- Canonical JSON, hash format and header hash defined exactly (§4.1).
- `by` of the `init` event is `null`; an `actor` event may name its own ID in `by` (self-registration) (§4.2).
- Event numbering within each prefix (§4.2).
- Corrections: what `supersedes` means and how references to a corrected event resolve (§4.3).
- Writers take a lock on the log (§4.4).
- New rules L11 (corrections) and L12 (event IDs). New informative commands `show` and `list` (§10).

## Changes in v0.2 (since v0.1)

- Several agents working at once each write their own log, merged into the main log when they finish (§3.5). Event IDs from agent logs carry the actor prefix (`AC2.RN4`); headers gain `origin`.

## 1. Purpose

A lab record is the running record of a piece of research as it happens: the questions asked, the hypotheses proposed and revised, the plans made, every run executed, every result produced, and every decision taken along the way. Agents (and humans) write it while doing the research. The claimset submitted for publication is distilled from it, and the lab record is published alongside the claimset.

Research is iterative: ideas are formed, tested, revised and abandoned. Conventional claimsets keep only the surviving story. The lab record keeps everything, so that:

- nothing produced during the research is lost or silently overwritten;
- readers can see how many ideas were tried before the published ones, and which results were planned and which were found by exploring;
- negative results are captured as a by-product of doing the work;
- an agent can resume the work after a context reset or hand it to another agent.

Version 0.1 targeted computational research (simulation, analysis of existing data, method development, proofs). Laboratory and qualitative research fit the same model, with humans recording data-collection events. Since v0.16, outside material a study reads (pages, posts, transcripts, documents) is captured as data (§5.20). What one kind of work records beyond that (codes and codings of qualitative research, and in future samples, instrument runs or interview sessions) is recorded through extensions (§2.1). Data-collection sessions are an open question (§11).

## 2. Principles

1. **Append only.** Events are never edited or deleted. A correction is a new event that names the event it supersedes.
2. **Recorded by the tool.** Events are written by the lab tool, which assigns sequence numbers, times and hashes. Agents do not write the log by hand.
3. **Results come from code; quotes come from sources.** Numbers enter the record only from files written by the code that produced them, never typed by an agent; counts of coded material come from runs that read the recorded codings (qualitative extension §2.3). Words quoted from outside material are checked against a captured source (§5.20), never retyped from memory or from a summary.
4. **Plan before run, or say it was exploratory.** A run is confirmatory only if a plan written earlier covers it; every other run is labelled exploratory. Exploration is legitimate; it is just labelled. It is recorded where its results inform decisions (a run whose output is looked at to choose a direction, a setting or a hypothesis), not step by step, so the record's account of exploration is a lower bound. The rules are strict only on the path from a plan to a claim.
5. **Every outcome is recorded.** Failed runs, crashed runs, null results, refuted and abandoned hypotheses are all events.
6. **Exploration cannot confirm itself.** Evidence that suggested a hypothesis cannot also be the evidence that supports it.
7. **Every change of mind has a reason.** Status changes, revisions and deviations from a plan carry a rationale and point at what prompted them.
8. **Resumable.** The current state of the research can always be rebuilt from the log, and the tool summarises it for whoever picks up the work.

### 2.1 The claimset specification is the vocabulary

A lab record is distilled into a claimset, so it speaks the claimset's language. Every list of values, every form and every meaning this record shares with a claimset is defined once, in the claimset specification of the version the tool exports to (the companion named above), and named here by its section, never copied:

| In the record | Defined in the claimset specification |
|---|---|
| a term's `kind` | the kinds of definitions (§3.2) |
| an actor's `kind`, `models`, `system`, `record_source` | contributors and models (§3.11, §3.12) |
| an assumption's `category` and `check` | assumptions (§3.8) |
| a check's `outcome` and `extent` | checks (§5) |
| an artefact's `kind` | artefacts (§3.6) |
| the reason a body is withheld | availability reasons (§3.10) |
| a result: `variable`, `value`, `unit`, `interval`, `uncertainty`, `conditions` | observations (§3.4) |
| a hypothesis's `about`, a plan's `setup` | atoms (§3.3.5), setup roles (§3.4) |
| a statement | statement rules (§8) |
| a decision rule's `framework`, required `parameters`, `quantities`, rule expressions and outcomes | the test of a claim (§3.3.3) |
| the flags of a decided plan | test flags (§3.3.3) and those of the extensions |
| an anchor's `service` | `planned_at_anchor` (§3.3.3) |

The tool reads these from the claimset package it ships with, so a value the claimset specification adds (a new kind of definition, say) is accepted in the record at once. This specification adds only what the record needs besides: events, their order and rules, runs, anchoring, and the lists that belong to the record alone (a hypothesis's `origin`, a status's `to`, a run's `label` and `exit_status`, a source's `method`, `visibility` and `rights.holder`).

**Extensions.** The extensions of the claimset format (claimset §2.7, `spec/extensions/`) may have a part for the lab record: blocks on lab events and event types of their own. A record declares each extension it uses with an `extension` event (§5.22); an event's body then holds the extension's fields in its `ext` block (`"ext": {"qualitative": {…}}`), on the event types the extension allows, or the event is of a type the extension defines (`coding`, qualitative extension). Export carries the blocks into the claimset objects they correspond to and declares the extensions there (§9). As for claimsets, an extension never changes what a field of this specification means.

## 3. Layout

A **study** is a piece of research with its own lab record: one or more related questions, and the hypotheses, plans and runs that answer them. A repository can hold several studies, and a study can give several claimsets.

**The record and the code are kept apart.** Each study lives on its own branch of the project's repository, `claimset/<study>`, which holds only the study's folder and shares no history with the code. The branch is checked out as a git worktree at `claimset/<study>/` in the code checkout, and the code branches ignore `claimset/` (`.gitignore`: `/claimset/`). So the code checkout shows every study in one place, while no code branch ever holds a record:

```
claimset/                      ignored by the code branches
  <study>/                     the checkout of branch claimset/<study>
    lab/                       the lab record
      lab.jsonl                the main event log, one event per line
      agents/<actor>.jsonl     per-agent logs while agents work concurrently (§3.5)
      anchors.jsonl            timestamp anchors of the log (§7); on a study branch, receipts of earlier pushes
      config.json              the study branch and its remote (§7.1)
      contributors/<key>.jsonl the logs of people adding to the record, by their key (§3.7)
      runs/<run id>/           per-run outputs: stdout, stderr, results.json, results.csv, other files
      sources/<source id>/     captured public sources: the original file and its text (§5.20)
      private/                 kept out of git: private sources' files, the pseudonym salt (§5.20)
    drafts/<name>.json         drafts being agreed with the supervisor, ignored by the branch (§3.6)
    <claimset>.claimset.json      a claimset drawn from the study (claimset §2.4)
    <claimset>.claimset.txt       its reading view
claimset-code/<study>/         on the code branches: code only this study uses (prototypes, benchmarks)
```

- **Never merged.** A study branch is never merged into a code branch, and nothing is merged into it; it is never rebased, force-pushed or deleted. The code goes through its own pull requests; the record is pushed to its study branch.
- **Names.** A study's and a claimset's name is lower-case letters, digits and hyphens, starting with a letter, at most 60 characters (`eigen-checker`). The study's name is the name of its branch and folder and is recorded in `init` (§5.1). A claimset's name is unique within its study; the first claimset of a study usually takes the study's name.
- **Code.** All code is on the code branches. Code that belongs to the project (a package's source) stays where it belongs; code only a study uses goes in `claimset-code/<study>/`. Runs record the commit they ran (§5.9), and the study branch keeps that commit reachable, so the record need not hold code and the code need not reach the main branch.
- **Setting up.** `claimset setup --study NAME --title …` creates the study branch with its first commit and lab, and checks it out at `claimset/NAME/`; in a fresh clone, `claimset setup` checks out every study branch of the remote. Outside a git repository a study is a plain folder `claimset/<study>/`.
- Records begun before v0.7 may live on a code branch (in `claimset/<study>/`, `lab/` at the top, or elsewhere); they are moved to their own branch by adoption (§3.4).

### 3.2 Finding the lab

A command works on the lab named by `--lab DIR` or `$CLAIMSET_LAB`; else on the study named by `--study NAME` or `$CLAIMSET_STUDY` (`claimset/NAME/lab`); else on the only study in the repository; else on `lab/` in the working directory (records before v0.6). With several studies and none named, the command is refused and names them.

### 3.3 Package builds

The studies are part of the repository, not of what it ships, and a build reads the working directory, worktrees included. When a study is set up, the tool adds `/claimset/` to `.gitignore` and, to each of these files the repository already has, the lines that leave `claimset/` and `claimset-code/` out; `verify` reports a file without them:

| File | Lines |
|---|---|
| `.Rbuildignore` (R packages) | `^claimset$`, `^claimset-code$` |
| `MANIFEST.in` (Python source distributions) | `prune claimset`, `prune claimset-code` |
| `.npmignore` (npm packages) | `claimset/`, `claimset-code/` |
| `.gitattributes` (repository statistics) | `claimset/** linguist-documentation`, `claimset-code/** linguist-documentation` |

### 3.4 Moving a lab

A lab is moved only by the tool, which moves the folder, moves any other files the record names (its code), and records a `relocation` event (§5.18) in the moved log. Paths in earlier events are not rewritten: a reader maps them through the relocations. Anchors made before the move hold the log at its old path; remote verification looks for it there (§7.1). A lab moved by other means fails verification once it is in `claimset/` under a name other than its study's (rule L19).

**Adoption** moves a study committed on a code branch onto its own branch (`claimset setup --study NAME --adopt`). The study's folder must be at `claimset/NAME/` and committed (`claimset lab move` brings a lab from elsewhere there first). The tool makes the study branch from that folder, without its `code/` subfolder, which moves on the code branch to `claimset-code/NAME/`; a second commit on the study branch takes the code branch's commit as a further parent, so the code the record names stays reachable. It removes the folder from the code branch (to be committed with the `.gitignore` change), checks the branch out in its place, and records a `relocation` with the branch. From then on the record is written only there. A study folder without a lab (a claimset written before any record) is adopted the same way and gets a new lab, begun at the adoption with the working title given; what was done before it is not recorded, and its claimsets say so.

`lab.jsonl` is UTF-8 JSON Lines. Every line is one event.

### 3.5 Several agents

When several agents work on one lab at the same time, each can write its own log instead of the main log, for example in its own working copy of the repository. The agent logs are merged into the main log when the agents finish.

1. **Starting.** Every agent is registered by an `actor` event in the main log. `start` then creates the empty file `lab/agents/<actor id>.jsonl`. From then on, every event written by that actor goes to its agent log, until the log is merged.
2. **Chain.** An agent log has its own `seq` (from 1) and its own hash chain. Its first event's `prev` is the header hash of the latest main-log event when that first event was written. That main-log event is the log's **base**: it records which state of the lab the agent worked from.
3. **IDs.** Event IDs in an agent log are prefixed by the actor ID: `AC2.H1`, `AC2.RN4`, numbered within the log. IDs therefore never collide between agents. Run output directories use the same IDs (`runs/AC2.RN4/`).
4. **What an agent sees.** An agent's events may refer to main-log events up to its base and to earlier events in its own log, and to nothing else: not to later main-log events, and not to events in other agent logs.
5. **What an agent may write.** Only its own actor writes an agent log. Its confirmatory runs are made under plans written in the same log, so that two logs never race to run the same planned test. `init`, `actor` and `merge` events are written only to the main log. A correction (`supersedes`) in an agent log corrects only an event of the same agent log; other events are corrected in the main log after merging. Approvals written by the human are therefore given in the main log, after the log they approve is merged; an agent records an approval of a plan of its own log in that log, on the human's behalf (§5.8).
6. **Once.** An agent log is merged once. After the merge, the actor's events go to the main log; for new concurrent work, an agent is registered as a new actor.
7. **Merging.** `merge` appends to the main log a `merge` event (§5.16) followed immediately by the events of the agent logs it names, interleaved in order of `at`, each agent's own order kept, ties broken by actor ID, then `seq`. Each merged event keeps its ID, type, `at`, `by`, `supersedes`, `content_hash` and body, gets a new main-log `seq` and `prev`, and records in `origin` its position and header hash in the agent log: `{log: "agents/AC2.jsonl", seq, header_hash}`. The agent log is kept unchanged, so both chains remain verifiable.
8. **Refusal.** Before writing anything, the tool verifies each agent log on its own and checks every event against the main log as it will be after the events before it. If any check fails (for example, a status change that is no longer valid because the main log has moved on), nothing is written and the problem is reported.

Events written directly to the main log have `origin: null`.

### 3.6 Drafts

What a study will test is agreed with its supervisor before it is recorded. The agent proposes the questions, the terms, what it expects and how each expectation will be tested; the supervisor comments; the wording and the design change until they agree. Only what they agree is recorded. Recorded as it went, each version of that discussion would read, in the record and in the claimset drawn from it, as a change of mind about the research, which it is not.

A **draft** holds those events while they are discussed (it is not the draft claimset that export writes, §9). It is the file `drafts/NAME.json` in the study folder, beside `lab/`; the study branch ignores it (the tool writes `/drafts/` to the folder's `.gitignore`), so it is not part of the record, is not committed and has no hash chain. It lists the drafted events in order, each with the ID it would have if recorded now (provisional: `H5`, `PL3`), its type, its writer and its body in the record's forms (§5). Draft names follow the rule for study names (§3).

- **Writing.** The commands that write `question`, `term`, `hypothesis`, `assumption` and `plan` events take `--draft NAME`. The event is checked against the record and the draft's earlier events by every rule that applies to it (§6), as if it were recorded, and is added to the draft. With `--supersedes` naming a drafted event, it replaces that event in place, without history; naming an event of the record, it drafts a correction of it. A drafted event may refer to events of the record and of its own draft. `claimset lab draft drop NAME ID` removes a drafted event.
- **Showing.** `claimset lab draft show NAME` prints the draft for the supervisor: each question, term, hypothesis and assumption, and each plan with its design, analysis, decision rule or estimands, the choices it records and those still marked `agent`. `claimset lab draft check NAME` checks the whole draft again against the record as it now is.
- **Recording.** When the supervisor agrees, `claimset lab draft record NAME` writes the drafted events to the record in their order. Each gets the ID the record gives it then, and references between them are rewritten to match; each plan gets the code version current at that moment (§5.7); then, for each plan that requires approval, an approval is recorded on the supervisor's behalf with their words (§5.8). A draft that does not check is not recorded, and nothing of it is written. The draft file is removed once it is recorded.
- **Stages** (from v0.25). The agent drafts each question with the stage it proposes (§5.3): `exploration`, unless the study holds a basis for a hypothesis on it now (a published result, the brief, a theory, the supervisor, a review comment, §5.4), and then `confirmation`. `draft show` lists the questions grouped by stage, each with the reason for its stage, so that the supervisor confirms every label, or changes some, in one reply. Moving a question to confirmation later is a `stage` event, never drafted: it is the supervisor's word, recorded when they give it (§5.23). A hypothesis that restates a result obtained before (a published result, another study's proof) says so (`--obtained`, from v0.26): it is then tested only on new data or re-derived (L44).
- **What is never drafted.** Runs, results, sources, notes, decisions and statuses are recorded as they happen. A run whose output informs a hypothesis or a choice is recorded (principle 4), and a hypothesis drafted after a run says where it comes from (L31), as it would if recorded directly.

The supervisor's approval of a recorded draft may have been given before its plans were written to the record: it approves the plans as the draft showed them, which the record then holds unchanged except for their code version.

### 3.7 Contributors

A record is begun by one person, its **owner**, with their agents. Another person, a **contributor**, may add to it: carry a study further, check its runs, take up a question. A contributor works in their own copy of the study branch and never writes the main log. They write a log of their own, which the owner merges into the main log, as an agent log is merged (§3.5). Records begun before v0.23 have no contributor logs.

1. **Key.** A contributor is identified by a persistent identifier: their ORCID iD (`0000-0002-1825-0097`), or, for a person without one, their GitHub account (`github:alice`). Their **key** is the ORCID iD itself, or `github-` followed by the account name in lower case (`github-alice`). The key names their log, `lab/contributors/<key>.jsonl`, and prefixes the ID of every event in it: `0000-0002-1825-0097.H3`, `github-alice.RN2`. IDs written by different people therefore never collide, in their logs or after the merge, and a reader sees whose each event is.
2. **Opening.** The contributor opens their log in their copy of the study branch with `claimset lab contribute --orcid ID --name …` (or `--github ACCOUNT`), run in a terminal of their own (§4.6). Its first event is their own registration: an `actor` of kind `human` with that identifier, written by itself (rule L34). Their agents then register themselves in the same log (§5.2), and write there as actors of the log (`0000-0002-1825-0097.AC2`).
3. **Chain and base.** As for an agent log (§3.5, 2 and 4): the log has its own `seq` and hash chain; its first event's `prev` is the header hash of the main-log event it starts from, its base; its events refer to main-log events up to the base and to its own earlier events.
4. **What it holds.** What an agent log may hold, and `actor` events: the registrations of the contributor and of their agents. It is written only by the actors registered in it, or in an earlier log of the same contributor (rule L35). Confirmatory runs are made under plans of the same log; a plan of the log that requires approval is approved by its contributor in the log, or by the owner in the main log after the merge (§5.8).
5. **Merging.** The owner merges a contributor log with `claimset lab merge <key>`, as an agent log (§3.5, 7 and 8): the `merge` event names the log in `contributors` (§5.16), and each merged event keeps its ID and records its `origin`. A log is merged once and then kept unchanged.
6. **Going on.** A contributor who goes on after a merge opens their next log, `lab/contributors/<key>.2.jsonl` (then `.3`, …), from the main log as it now is. Its numbers continue from the highest of the contributor's earlier events, so no ID is used twice; their actors are already registered and are not registered again.
7. **Sharing.** A contributor's commits on the study branch touch only their log and the folders of their runs, which no one else writes, so the branch takes them without conflict, and the main log stays the owner's.
8. **Credit.** Export credits each contributor, and each agent, for what the events they wrote show (§9).

A study taken up by someone else as a new record, rather than added to, begins a new record that names the earlier one in `continues` (§5.1).

## 4. Event structure

Each event has a **header**, written by the tool, and a **body**, specific to the event type:

```json
{"seq": 17, "id": "RN4", "type": "run", "at": "2026-10-15T14:03:22Z", "by": "AC1",
 "prev": "sha256:…", "content_hash": "sha256:…", "supersedes": null, "origin": null,
 "body": { … }}
```

| Field | Notes |
|---|---|
| `seq` | Integer, starting at 1, increasing by exactly 1 per event |
| `id` | Event ID, prefixed by type (§5), unique in the log; in an agent or contributor log, also by the writer's prefix (§4.2) |
| `type` | Event type (§5) |
| `at` | UTC time the tool wrote the event, ISO 8601 with seconds and `Z` (`2026-10-15T10:00:00Z`) |
| `by` | Actor ID (§5.2) of whoever caused the event |
| `prev` | `sha256` of the previous event's header (all header fields, canonical JSON); for `seq` 1, the hash of the empty string |
| `content_hash` | `sha256` of the body (canonical JSON: sorted keys, no insignificant whitespace) |
| `supersedes` | ID of the event this one corrects, or `null` |
| `origin` | For events merged from an agent log: `{log, seq, header_hash}`; otherwise `null` (§3.5) |
| `body` | Type-specific content; it may hold extension blocks in `ext` (§2.1) |

The headers form a hash chain. Because each header commits to its body only through `content_hash`, a body can be withheld at publication (§8) without breaking the chain: a reader can still verify the order, timing and integrity of every event.

### 4.1 Canonical JSON and hashes

- **Canonical JSON** of a value is its JSON serialisation with object keys sorted, no whitespace outside strings (separators `,` and `:`), non-ASCII characters written as UTF-8 rather than escaped, encoded as UTF-8 bytes. (In Python: `json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")`.)
- Every hash is written `sha256:` followed by 64 lowercase hexadecimal digits.
- `content_hash` is the SHA-256 of the canonical JSON of `body`.
- The **header hash** of an event is the SHA-256 of the canonical JSON of an object holding all header fields: `seq`, `id`, `type`, `at`, `by`, `prev`, `content_hash`, `supersedes`, `origin`. The `prev` of the next event is this value.
- For `seq` 1, `prev` is the SHA-256 of the empty byte string.

### 4.2 Actors and IDs

- `by` is an actor ID. Two exceptions: the `init` event has `by: null`, and an `actor` event may name its own ID (an actor registering itself).
- An event ID is its type prefix (§5) followed by a positive integer: `H1`, `H2`, `RN17`. Within each prefix, numbers are allocated in order: the next number is one more than the highest used so far in the log. Events from agent logs carry the actor prefix (`AC2.H1`) and are numbered within their agent log, independently of the main log (§3.5). Events from contributor logs carry the contributor's key (`0000-0002-1825-0097.H1`, `github-alice.H1`) and are numbered within that contributor's logs, the numbers of each new log continuing from their earlier ones (§3.7).
- In records begun under v0.23 or later, a result is not an event: it is a row of its run's results file, named by the run and the row, `RN4.12` (`AC2.RN4.12`, `0000-0002-1825-0097.RN4.12`), and is referred to by that name wherever a result event's ID was (§5.10).

### 4.3 Corrections

Events are never edited. To correct one, write a new event of the **same type** whose header names the old one in `supersedes`. The new event has its own ID and a complete new body. An event can be superseded at most once, so corrections form a chain.

The first event of a chain is the **root**. Other events keep referring to the root's ID (or any ID in the chain), and every reference resolves to the latest event of the chain. Status changes, checks and evidence that point at a hypothesis therefore still apply after its statement is corrected. A correction is for errors in what was recorded (a typo, a wrong reference); a change of mind about a hypothesis is a `status` event with `to: revised` and a new hypothesis.

**Revision labels.** People name the events of a chain by revision: `ROOT.Rk` is the k-th event of the chain whose root is `ROOT`, so `PL1.R1` is the root itself and `PL1.R3` its second correction (`AC2.H4.R2` in an agent log). The bare root ID (`PL1`) still means the latest revision. The tool accepts a label wherever it accepts an event ID and resolves it to that event's ID before writing; it prints the label when it writes a correction, and in summaries, lists and next steps. The log itself keeps event IDs. A plan is shown and approved by its revision label, and an approval counts for the revisions written before it (rule L23): the tool refuses an approval of a revision that is not the plan's latest, since it would approve a text that has since changed.

### 4.4 Writing

Only the tool writes the log. A writer takes an exclusive lock, the file `lab/.lock` created atomically, appends one complete line and releases the lock. A lock older than 60 seconds is treated as stale. Several agents working at the same time write separate logs (§3.5) rather than contending for one lock.

### 4.5 Protecting the log

An agent that can run commands as the researcher can, in principle, do anything the researcher can do to a file, including rewriting the whole log and recomputing every hash. Protection therefore comes in levels:

| Level | How | Effect |
|---|---|---|
| Tamper-evident | the hash chain (§4.1) and `verify` | edits, deletions and reordering are detected, unless the whole chain is rewritten |
| Guarded | the tool's guard, installed as a hook in the agent's harness (§4.6), refuses tool calls that would modify the lab directory other than through `claimset lab` | accidental or casual modification is prevented; a determined agent can work around it. Only in harnesses that run a command before a tool call |
| Append-only file | the operating system's append-only attribute on the log files (on Linux, `chattr +a`, set by an administrator) | the operating system refuses any change except appending, as long as the agent cannot act as an administrator |
| Anchored | the head of the chain is regularly recorded outside the agent's reach (§7) | any rewriting before an anchor is detected, including a full recomputation of the chain |
| Remote append-only | the authoritative copy is held by a service that accepts only appends (the Claimset platform; or a git branch protected against force-pushes and deletion, pushed to with credentials that cannot change the protection) | rewriting is prevented, not just detected |

Locally, the log is tamper-evident. With anchoring, tampering is always detected. With a remote append-only copy, it is prevented. A lab that matters should use at least anchoring; a lab on a study branch is anchored at every event.

**Keeping record and code apart** (§3) is protected in the same layers:
- the tool refuses to write a record off its study branch (L20), and refuses runs started from the study's folder;
- the guard refuses git commands that would merge, rebase or cherry-pick between study branches and code, check a study branch out in the code checkout, force-add `claimset/` to a code branch, or force-push, delete or rename a study branch;
- on the host, protect `claimset/*` against force-pushes and deletion, and add the check that `claimset setup --ci` writes: a pull request fails if it changes `claimset/`, comes from or goes to a study branch, or contains a study branch's own history;
- the guard's configuration also shows the state of every study (`claimset studies`) at the start of each agent session, so that work, implementation included, begins inside the record.

### 4.6 Agent harnesses

Agents run in harnesses (Claude Code, Codex CLI, Gemini CLI, Qwen Code, opencode, GitHub Copilot, Cursor, Cline and others), which differ in where they read skills and instructions, in how they let a command inspect a tool call before it runs, and in what their shells may reach. The record and its rules are the same in all of them; only the setup differs, and `claimset init --agent NAME` makes it (`claimset init --list` shows what it knows of each harness):

- **Skills and instructions.** The skills are installed once in each folder the chosen harnesses read: `.agents/skills/` reaches most of them; Claude Code, among others, reads only its own. The instructions are one block in `AGENTS.md`; a harness that reads another file and can import (Claude Code's `CLAUDE.md`, Gemini CLI's `GEMINI.md`) gets a line importing `AGENTS.md`, never a copy. The block names the skills by path, so an agent whose harness does not load skills reads them as files.
- **The guard** (§4.5) reads a proposed tool call in the shape any of these harnesses sends it, as files the call would write (a patch's files included) and commands it would run, and refuses it by exit code 2 with the reason on standard error (Cline: its JSON answer). `claimset init --guard` registers it in each harness's own hook configuration; a harness without such hooks has no guard, and its record relies on the other layers. Some harnesses run project hooks only once the human has trusted them: the guard is in place only from then.
- **The harness** that identifies itself in the environment is recorded as the agent's `system` (§5.2).
- **People write from their own terminal.** Inside a harness that identifies itself, the tool refuses a writing command whose actor (`--by`) is a person: there the agent writes, as itself, and records a person's approval or registration on their behalf with their words (§5.2, §5.8). A person who wants to write as themselves runs the command in a terminal of their own. (Amended on 2026-11-12.)
- **The network.** A harness may run commands in a sandbox without network. Anchoring (§7.1) and submission then fail; the tool says so, and how that harness lets the git host and the platform through. A study whose agent cannot reach the remote is anchored from a shell that can, or kept in desk mode (§3).

### 4.7 Signatures

An event line may carry, beside its header fields and `body`, a `signature`: `{key, alg, value}`, a signature of the event's header hash (§4.1) by whoever `key` names (a contributor key, §3.7, or the address of a public key), with algorithm `alg`. It is not a header field, so it is not in the header hash and does not change the chain: it may be added after the event is written, and removed, without breaking verification. This version defines no algorithm and the tool writes no signature; it keeps those it finds, and `verify` notes that it cannot check them. A later version will say how people sign their events, so that who wrote an event can be proved, not only when (§5.2).

## 5. Event types

### 5.1 `init` (one per lab, `seq` 1, ID `INIT`)

`lab_spec_version` records the version of this specification the record follows. Rules introduced in a later version do not apply to records begun under an earlier one.

`{lab_spec_version, working_title, repository, started_at, study, continues}`. Its `by` is `null`. `study` is the study's name (§3); records begun before v0.6 may lack it, and a relocation can give it.

`continues` (optional, from v0.23): `{record, head, study}`, the record this one carries on, when a study is taken up as a new record rather than added to (§3.7): `record` is the address of the earlier record's log at a fixed version (a commit), `head` the header hash of its last event, `study` its study's name. The earlier record is not changed and is not copied; this record refers to its events by that address, and a reader verifies each record on its own.

### 5.2 `actor` (prefix `AC`)

Registers a person or agent who will write events. Mirrors claimset contributors.

`{kind, name, orcid, models: [{provider, name, version, identifier}], system, label, record_source, words, given_at, channel}`: `kind` is a contributor type, and `models`, `system`, `label` and `record_source` are as for agent contributors (claimset §3.11, §3.12). `label` (agents only) says in a few words what the agent does in this lab (`drafting`, `proof checking`); `claimset lab actor --label` records it, and `name` stays the system's name. `system` (`{name, version, uri}`, agents only) is the harness the agent runs in; `claimset lab actor` records the harness that identifies itself in the environment (§4.6) unless `--system` names one. An agent that does not know its model from its system prompt or environment is given it by the human in `$CLAIMSET_MODEL` (`provider|name|version|identifier`), recorded with `record_source: user_reported`.

**Registration.** An actor is registered by itself (the event's `by` is its own ID) or by an actor already registered (L8). Every event's `by` is the actor who wrote it, so:

- **An agent registers itself first**, before anyone else: `claimset lab actor --kind agent --name … --model …`. That is the only registration it writes as itself.
- **A person** registers themselves (`claimset lab actor --kind human --name …`, run by them), or an agent registers them: `claimset lab actor --kind human --name … --orcid … --words "…" --by <agent>`. The event is the agent's, and `words` is the person's reply giving their name (and ORCID iD), verbatim; `given_at` (when they gave it, UTC) and `channel` (chat, email, in person) are optional. An agent correcting a person's registration quotes them too (L28).
- **No person present.** An agent works alone and registers only itself; `verify` notes that the record has no human actor. A person is registered later the same way, and their ID is used only from then on. Approvals (§5.8) and the guarantor export asks for need one.
- `words` is given only when an agent records what a person told it; an actor registering itself, or a person registering someone, writes as themselves and gives none.

The tool cannot prove who typed a command: once a person's ID exists, nothing in the record stops an agent from writing with it. The rule makes the honest path the normal one and puts the person's words in the record; the protections of §4.5 keep the log from being rewritten afterwards, but do not stop a false `by` when an event is written. A person who wants their events to be beyond doubt writes them themselves. Records begun before v0.19 had no rule L28: their registrations stay valid, and `verify` notes people who registered themselves and then the agent, as the lab skill then had the agent type both.

### 5.3 `question` (prefix `Q`)

`{text, stage, holdout}`: a research question or aim.

- `stage` (from v0.25; required in records begun under v0.25 or later, L38): `exploration` or `confirmation`, the stage the question begins in. In **exploration** the study looks: it reads the literature, derives what follows from its model, tries analyses and records what it finds, with no hypothesis it must test; the hypotheses it writes are candidates. In **confirmation** it tests hypotheses fixed in advance, or estimates values fixed in advance, by plans recorded before the data that decide them (L39). A question begins in exploration unless the study already holds a basis for a hypothesis on it (§5.4); it moves to confirmation by a `stage` event (§5.23), and never back. A correction of a question keeps the stage its chain is in.
- `holdout` (optional, from v0.25): data kept out of the question's exploration, a list of `{path, hash}`. No exploratory run may declare them as input data, and a question cannot hold out data that an exploratory run has already declared (L41). A confirmatory run that reads them tests on data the exploration did not see (§5.7.5, `exploration_data_reused`). Only inputs declared to the tool (`run --data`) can be checked. Held-out data are **spent** (as amended on 2026-12-10) once some confirmatory or estimation plan that reads them (declares them in `data` or `holdout`, or has a confirmatory run that declared them) is decided, and every such plan is decided or void; the tool derives this from the record. Exploratory runs may read spent data: the tool calls this exploration on a spent hold-out, and export says so on a claim drawn from them (§9). From the first exploratory run that reads them, no confirmatory run reads them again, a repeat of a void plan included (L41): a test on data the exploration has seen confirms nothing, so a defect found afterwards in a plan that used them can no longer be repaired by a repeat on them. The tool says so before that first run.

### 5.4 `hypothesis` (prefix `H`)

`{statement, question, origin, prompted_by}`

- `statement`: follows the claimset statement rules (one assertion, self-contained, scope stated, no rhetoric).
- `question`: the `Q` it addresses.
- `origin`: `a_priori` (proposed before looking at results) or `from_exploration` (suggested by results). In records begun under v0.25 or later, written by the tool from `basis` and never given separately: `from_exploration` when `basis.kind` is `exploration`, `a_priori` when it is any other kind; a hypothesis given as `from_exploration` with no basis gets the basis `{kind: exploration}`.
- `prompted_by`: required for `from_exploration`: the result, run or note IDs that suggested it.
- `independence`: optional text, for an `a_priori` hypothesis written after runs were made: what it rests on instead of them (the study's design, a cited prior result, the supervisor's question) and why the runs did not shape it. Required in that case, in records begun under v0.22 or later (L31): a hypothesis written once results exist was either suggested by them, and says so with `from_exploration`, or says why not. A reader weighs it accordingly; nothing in the record can prove it.
- `basis` (from v0.25): what the hypothesis rests on, `{kind, ref, text, obtained}`. `kind` is the claimset's (claimset §3.3.3): `literature` (a published result or theory), `theory` (a derivation or model, the study's own or another's), `supervisor` (the knowledge of the person who supervises), `brief` (the task the study was given), `review` (a review comment the test answers), `exploration` (the study's own exploration suggested it; `prompted_by` names what suggested it, and the tool writes `origin: from_exploration`) or `other` (said in `text`). `ref`, optional, names where: an event of the record (a source, a note, a run or result, a hypothesis), a reference or a published claim (`entrylib:2026.000014@v2#C3`), a DOI; an ID of the record's form names an event recorded earlier. `text`, optional (required for `other`), says it in words. Required in records begun under v0.25 or later for a hypothesis written while its question is in confirmation, and for every hypothesis a confirmatory plan tests (L40); optional for the candidate hypotheses of a question in exploration. A basis of a kind other than `exploration` says what the hypothesis rests on instead of the runs, and so meets L31 as `independence` does.
- `basis.obtained` (from v0.26): `true` when the result the hypothesis states was obtained before this record, by another study or in a publication: proved, estimated or tested there; `"special_case"` (from v0.26 as amended on 2026-12-10) when the hypothesis states more than that result, which is a special case of it: the same result under wider conditions (outcomes of either sign where the earlier result had positive ones, fewer assumptions, a wider class of models). A hypothesis that states only a part of an earlier result restates that part, and is `true`. `ref` is then required and names where: a captured source (§5.20: a claim of an entry, or a work), a claim of an entry by its versioned ID, or a DOI. A result the study's own exploration obtained is a basis of kind `exploration`, never `obtained`. Such a hypothesis, of either value, is tested again only on new data (a replication) or by re-deriving it (L44); a study that only uses the result cites it as a premise instead (§5.20). Export relates its claim to the result (§9). A basis that left `obtained` out, or gave the wrong value, is corrected by a new version of the hypothesis (§4.3); export reads the basis as corrected.
- `search` (from v0.25): how EntryLib was searched for a claim of an entry that states the hypothesis, `{by, at, query, matches, unreachable}` (L43). `by` is `tool` (the tool searched, when the hypothesis was written or drafted) or `person` (a person searched by hand and gave what they found); `at` the UTC time; `query` the words searched; `matches` the versioned IDs of the claims found close to it (claimset §3.15), possibly none; `unreachable`, for the tool only and without `matches`, why EntryLib could not be searched. A search that could not reach EntryLib is no search. A claim an entry publishes is cited (captured, §5.20, and named as a premise or as the basis), not tested or stated again; a close one is related to, saying how the hypothesis differs. Export labels a claim `no_prior_found` only when its hypothesis, at some version, holds a search (§9).
- `about`: optional, recommended: the atom of the statement, as in claimset §3.3.5: `{subject, relation, object, comparator, conditions}`. Each slot except `relation` names a term (`TM3`) or gives short text; `object` may be a list of terms of kind `variable`; `object` and `comparator` may be `null`; `conditions` is a list. Every term `about` names is marked in the statement (`[[TM3:MASE]]`), and every mark names a term (L21). Recording the atom when the hypothesis is written fixes what it is about before any test: the measure, the comparator, the cases.

A revised hypothesis is a new `H` event; the old one gets a `status` event with `to: revised` and `revised_to` naming the new one.

### 5.5 `status` (prefix `ST`)

`{target, to, rationale, evidence, revised_to}`

- `target`: a hypothesis ID.
- `to`: `testing` · `supported` · `not_supported` · `inconclusive` · `revised` · `abandoned`.
- `rationale`: required, self-contained.
- `evidence`: required for `supported`, `not_supported` and `inconclusive`: run and result IDs, and the other events the status rests on: notes, sources, an extension's events (a review's extracts), and hypotheses, the **premises** the hypothesis relies on (§9; amended on 2026-11-13). A source that captured a claim of an entry (§5.20, `capture --cite`) is a premise too: a claim the hypothesis rests on that the study does not test again (from v0.25).
- `revised_to`: required for `revised`.
- `plan`: the decided confirmatory plan whose test this status reports (a **verdict**, §5.7.4).
- `rule`: for plans whose rules are text: which rule the evidence met, `supported` · `not_supported` · `neither`.

`abandoned` means dropped without a conclusive test; `not_supported` means tested and refuted under a rule stated in advance; `inconclusive` means tested without either rule being met.

**Verdicts on planned tests (L17).** A status that names a plan is a verdict: the plan is decided and names the hypothesis, the status cites the plan's deciding runs or their results, and its `to` is the outcome the plan's rule gives: computed by the tool from the deciding runs' results for expression rules (§5.7.3), or `supported`, `not_supported` or `inconclusive` for a `rule` of `supported`, `not_supported` or `neither`. A status that cites a decided plan's deciding runs or their results as evidence for a hypothesis that plan names is a verdict, and names the plan.

### 5.6 `assumption` (prefix `AS`)

`{statement, category, check, check_evidence}`. Categories and check values as in the claimset specification (§3.8).

### 5.7 `plan` (prefix `PL`)

`{kind, hypotheses, question, estimands, design, analysis, setup, new_data, exclusions, diagnostics, choices, addresses, decision, runs, requires_approval, data, holdout, code_version, dirty}`

- `kind`: `confirmatory` (tests hypotheses by a decision rule), `estimation` (fixes values to estimate, §5.7.8; from v0.22) or `exploratory`. Required.
- `hypotheses`: hypothesis IDs the plan tests. Required (at least one) for `confirmatory`. One plan can test several hypotheses: when one computation decides several, they are named in one plan, with a quantity and rules that decide each (a verdict is recorded for each, §5.7.4), and the computation is run once.
- `design`: what will be run, on what, with which settings. Required.
- `setup`: optional, recommended for `confirmatory`: the parts of the test as terms by role, `{studied, cases, procedure, lens, context}`, each a non-empty list of term IDs (claimset §3.4): what is studied or compared, on what cases, by what procedure, measured or read through what. Exported as the setup of the evidence its runs give (§9).
- `analysis`: what will be computed from the outputs. Required.
- `new_data`: optional text: what the test uses that the runs which suggested its hypotheses did not (new data, a seed that changes the sample, new models or settings). Recommended when a hypothesis it names is `from_exploration` (§5.7.6): a test on what the exploration already saw can only repeat it.
- `question`, `estimands`: an estimation plan's (§5.7.8), and only its.
- `diagnostics`: optional, on a confirmatory or estimation plan (from v0.22): a list of distinct variable names, each a result every deciding run reports about the method itself: a convergence check (`convergence failures`), a residual test (`Ljung-Box p-value of residuals`), a count of models that hit a boundary. A deciding run with no result of that variable flags the test `diagnostic_missing` (§5.7.5). Name the diagnostics the analysis would be untrustworthy without; the runs then cannot leave them out unseen.
- `choices`: optional, recommended for confirmatory and estimation plans (from v0.22 as amended on 2026-11-13): where each choice that can change the conclusion came from, a list of `{what, choice, source, ref}`, one per part of the design (`what`, distinct: `measure`, `test`, `significance level`, `data`, `holdout`, `comparator`, `threshold`, …). `source` is `brief` (the task the agent was given), `supervisor` (agreed with the person who supervises), `good-practice` (a default from EntryLib's good practice for planning a study, https://github.com/entrylib/study-planning), `literature` (a methodological source the agent found) or `agent` (the agent's own, not yet agreed with anyone); `ref`, optional text, names the entry, paper or claim (`study-planning/prediction/evaluation#mean-forecasts`, a DOI, `entrylib:2026.000001@v2#C4`). A precedent is not a source: that earlier studies used a measure says what they did, not why it fits this one. A plan whose choices are marked `agent` was not agreed (§5.7.6).
- `exclusions`: optional list of `{name, rule}`: each rule that leaves units out of the analysis (models near a boundary, outliers, trimmed observations), with a name and the rule as text. The deciding runs report how many units each excluded, as a result whose `variable` contains `excluded` or the exclusion's name (§5.7.6), so readers see how much of the sample the verdict rests on.
- `addresses`: optional list of the global IDs of review comments (`doi:…@v1/RV1.c6`) whose resolution test the plan runs (§5.7.7).
- `decision`: the decision rule (§5.7.1). Required for `confirmatory`.
- `runs`: how many successful confirmatory runs decide the plan (§5.7.2). A positive integer; default 1.
- `data`: optional list of `{description, hash}` for data that exists when the plan is written.
- `holdout`: optional list of `{path, hash}`: data kept for this test only (§5.7.5).
- `requires_approval`: optional, `true` when the plan is to be run only after a supervisor approves it (L23). Set it for every confirmatory plan when the study has a supervisor.
- `code_version`, `dirty`: the commit of the repository when the plan was written, and whether it had uncommitted changes outside the lab directory; recorded by the tool, as for runs (§5.9).

Plans are immutable. A changed plan is a new plan that supersedes the old one; runs already made under the old plan keep pointing at it. The decision rule that decides a plan is the one in the version its first deciding run names in `plan_version` (§5.9); corrections written after that do not change the verdict.

Records begun under v0.4 or earlier have `criterion` (a free-text judgement rule) instead of `decision` and `runs`.

#### 5.7.1 Decision rule

Everything that decides the outcome is fixed in the plan, before any run: the framework, its parameters, the results the decision is made on, and the rules. Nothing is chosen after the results are seen.

```json
"decision": {
  "framework": "frequentist",
  "parameters": {"alpha": 0.05, "test": "one-sided paired t-test on per-series MAE differences, naive minus SES",
                 "sides": "greater", "correction": "none",
                 "sample": "500 simulated series per ratio, fixed in advance; no interim analysis"},
  "quantities": {
    "p": {"variable": "p-value, paired t-test of MAE difference naive minus SES", "conditions": {"ratio": 1}},
    "d": {"variable": "mean MAE difference, naive minus SES", "conditions": {"ratio": 1}},
    "d_upper": {"variable": "mean MAE difference, naive minus SES", "conditions": {"ratio": 1},
                "field": "interval.upper"}
  },
  "supported": "p < alpha and d > 0",
  "not_supported": "d_upper < 0.01"
}
```

The decision rule is the test a claim carries (claimset §3.3.3), written before any run:
- `framework` and `parameters`: one of the claimset's frameworks, with the parameters it requires (claimset §3.3.3), and any others the analysis fixes in advance.
- `quantities`: optional. When given, the rules are expressions over them (claimset §3.3.3) and the tool computes the verdict (§5.7.3); when absent, the rules are text and the writer states which rule the evidence met. Computed verdicts are stronger, and recommended whenever the outcome can be computed from recorded results. Each name binds exactly one result of the deciding runs, by its `variable`, `conditions`, `field` and, with several deciding runs, `run` (1 for the first deciding run, and so on), as claimset §3.3.3 says; it is bound among the results of the deciding runs (that run's only, when `run` is given). Records begun before v0.20 name the variable `quantity`. An extension may add quantities of its own kind: counts of coded material are the qualitative extension's (`spec/extensions/qualitative-v0.2.md` §2.4, the same in its version 0.1).
- `supported` and `not_supported`: the rules for the two conclusive outcomes (claimset §3.3.3); if neither holds, the outcome is `inconclusive`.

**Rules for each hypothesis.** One computation can decide several hypotheses by different rules: a share below a threshold for one, an ordering of totals for another. The plan then gives each hypothesis its own pair of rules, keyed by its ID:

```json
"decision": {
  "framework": "deterministic",
  "parameters": {"threshold": 0.10, "sample": "all 654 held-out issues; one run"},
  "quantities": {
    "s": {"variable": "share of issues in theme", "conditions": {"theme": "arranging"}},
    "n": {"variable": "total reactions on issues in theme", "conditions": {"theme": "notation"}},
    "ui": {"variable": "total reactions on issues in theme", "conditions": {"theme": "input_ui"}}
  },
  "rules": {
    "H1": {"supported": "s < threshold", "not_supported": "s >= threshold"},
    "H2": {"supported": "n > ui", "not_supported": "n <= ui"}
  }
}
```

- `rules` has one entry for each hypothesis the plan names (by the ID the plan names it by) and none for another. An entry has `supported` and `not_supported`, and optionally `framework` and `parameters`: its own framework, and parameters added to the shared ones (overriding a shared parameter of the same name). With `rules`, the decision has no shared `supported` or `not_supported`.
- The rule that decides a hypothesis is the shared part (`framework`, `parameters`, `quantities`) with its entry: it must be complete as a rule with one pair is (L15). The quantities are shared, so all rules are expressions, or, without quantities, all are text.
- The deciding runs are the plan's, once for all its hypotheses, and each hypothesis gets the verdict its own rules give (§5.7.3, §5.7.4).
- A decision without `rules` gives one pair that decides every hypothesis the plan names, as before.

**Why both rules.** Failing to reject a null hypothesis is not evidence against the hypothesis. A negative result is conclusive only if the plan said in advance what would refute the hypothesis: an equivalence bound, a significant effect in the opposite direction, a posterior threshold, a counterexample. Without that, the outcome is `inconclusive`.

#### 5.7.2 Deciding runs

The **deciding runs** of a confirmatory plan are its first `runs` confirmatory runs, whatever their exit status. Once a plan has its deciding runs it is **decided**, and further confirmatory runs under it are refused (L16): repeating a test until it comes out favourably is exactly the flexibility the plan removes. A run that fails still counts: a script could otherwise write its results and then fail on purpose. If a needed result is missing because a run failed, the verdict is `inconclusive`. Check that scripts work with exploratory runs on other data before the confirmatory run: rehearse the plan (below).

**Rehearsals** (as amended on 2026-12-10). An exploratory run that names a confirmatory or estimation plan is a **rehearsal** of it: `claimset lab run --plan PL2 --rehearse -- <the command>` (`--rehearse` is `--exploratory` with the check below). It is made before the deciding runs, with the plan's command and code, on data the exploration may read: never the plan's hold-out, which rule L41 keeps from every exploratory run. The tool checks it as if it were each of the plan's deciding runs and reports what a deciding run like it would meet: a command that did not end in `success`; no results; a quantity (or an estimand) that binds no result or several (§5.7.3, §5.7.8); a diagnostic not reported (§5.7.5); an exclusion not counted (§5.7.6); a rule that cannot be evaluated on the bound values (an unknown name, or both rules holding). When it finds none, it says the plan is ready, with the value each quantity binds on the rehearsal's data. It never says which rule holds: a rehearsal checks that the test can be decided, not how it comes out. A rehearsal is an exploratory run like any other: it is not a deciding run, it does not decide the plan, and a plan may be rehearsed as often as needed. The tool's next step asks for a rehearsal of each confirmatory or estimation plan that has neither one nor a deciding run.

A deciding run **failed without writing a result** (as amended on 2026-12-10) when its exit status is `failed` or `crashed` and it recorded no result: no row of its results file (§5.10), or, in records begun before v0.23, no `result` event. Nothing about the outcome was seen from it, so its plan need not spend its remaining runs only to be decided with that result missing: it is repeated and made void before it is decided (§5.7.4, *Void plans*). In records begun under v0.27 or later, no further confirmatory run is made under it (L45). Before each confirmatory run, the tool says which of the plan's deciding runs it is and which runs already count, naming those that failed without writing a result. When a plan that has confirmatory runs is corrected (§4.3), the tool says how many deciding runs it has, and that the correction neither gives it new ones nor changes the version that decides it: the one its first deciding run named.

#### 5.7.3 Rule expressions

Rule expressions are those of claimset §3.3.3. The tool evaluates both rules on the results of the deciding runs and gives the outcome claimset §3.3.3 defines: `supported` if only the `supported` rule holds, `not_supported` if only the `not_supported` rule holds, `inconclusive` if neither or both hold, or if a quantity cannot be bound (no result matches, or several do).

**A quantity from a result** (as amended on 2026-12-10). The tool writes a quantity or an estimand from a result the record already holds, so that it binds the same variable and conditions in the deciding runs: `--quantity mase=RN4.3` copies the variable and conditions of the third row of RN4's results (`RS12`, a result event, in records begun before v0.23), and `--quantity top=RN4.3:interval.upper` reads that field; `--estimand` copies the statistic too. What the plan holds is the quantity written out, as if given in full: nothing in it names the run.

#### 5.7.4 Reporting

Every planned test that ran is reported. Once a plan is decided, a verdict (§5.5) is recorded for each hypothesis it names; export refuses a record in which one is missing (§9). Statuses recorded before or after the verdict do not replace it: each verdict becomes a claim of its own.

A hypothesis may be tested again under a new plan (a replication, a larger sample); each test gives its own verdict and claim, so a favourable test cannot hide an unfavourable one. A claim from a planned test states the hypothesis as it stood when the plan was written, so correcting the hypothesis afterwards does not move the verdict to a different statement.

**Formal tests** (amended on 2026-11-17). A hypothesis decided under plans of framework `formal` (a proof and its checks) gives one claim, from its latest verdict under a formal plan, in the wording that verdict decided: the latest version of the hypothesis written before that verdict. Its earlier formal verdicts are not claims; nor are the formal verdicts of a hypothesis that a status marks `revised` (merged into another) or `abandoned`, whatever the order of that status and the verdicts. Every one of them is listed in the claimset's exploration summary, with its outcome, the reason it gives no claim (`reworded`, `revised` or `abandoned`), the claim it went into, if any, and the rationale (claimset §3.1.1, `not_claimed`), and counted in its `tests`. A formal verdict on a wording is therefore given after the wording is final: a statement corrected after its verdict (a checker disputed it) is decided again, with its own verdict, before the claim states it. A proof is checked, not sampled; the reader can check it, and deciding a corrected statement again does not raise the chance of a false claim as repeating a statistical test does. Tests under every other framework give one claim per test, as above.

**Void plans** (amended on 2026-11-20). A decided plan whose deciding runs a defect in its own code or data handling made meaningless (a script that skipped every case, read a column as the wrong type, or wrote no result) may be made **void** by a `decision` with a `void` block (§5.11), once a later plan has repeated it. The repeat is a new plan: the record keeps one attempt per plan, and the void plan's runs, results and verdicts stay where they are. Its verdicts are still recorded and counted (§5.7.4 above), and export lists it in the claimset's exploration summary instead of making it a claim (§9). A void is for a computation that did not do what the plan said, not for a result that came out unwelcome: the defects are deviations recorded before the repeat was planned, the repeat asks the same question of the same data in the same way (L37), and a person gives their word for it. The repeat's claims are planned when the repeat was, after the void runs: export says so on each.

**Before it is decided** (as amended on 2026-12-10). A plan one of whose deciding runs failed without writing a result (§5.7.2) may be repeated, and made void, as soon as that run failed, without making its remaining deciding runs; one of the defects names that run. Such a run showed nothing of the outcome, so excusing it is not a choice made after seeing a result. A defect found in runs that wrote results is not excused early, though finding it is an honest mistake: errors are looked for harder in a result that came out unwelcome than in one that came out as hoped (Nuzzo, 2015, https://doi.org/10.1038/526182a). A plan none of whose deciding runs failed without writing a result is made void only once it is decided; in either case the results its runs wrote stay in the record, and export names them with the repeat's claims (§9). A void plan takes no further confirmatory run (L16).

**Moved results** (as amended on 2026-12-10). A result the record proved (a hypothesis decided by a plan whose rule for it is formal) may be **moved** to another study whose entry states it, re-derived or as proved here: a `decision` with a `moved` block (§5.11) names the hypothesis and the source that captured the claim of that entry by its versioned ID (`capture --cite`, §5.20), on a person's word (L46). The hypothesis's formal verdicts stay recorded and counted, and the claimset lists them as moved, citing that claim (§9), instead of stating the result a second time. A proof is checked where it is published, so stating it in one entry and citing it from the other hides nothing; a statistical test's verdict is not moved, since its claim is the report of the test that ran here.

#### 5.7.5 Flags

Some things weaken a planned test without making it invalid. The tool does not refuse them; it reports them as flags of the decided plan (in `verify`, in `verdict`, and in the exported plan's `test.flags`). What each flag means is defined with the test flags of the claimset (claimset §3.3.3); here is when the tool raises it:
- `code_changed_after_plan`: the code changed between the plan and a deciding run. Files of the repository other than the record's own (its folder, and the folders its relocations moved it from; code moved with it is code) differ between the commit recorded with the plan and the run's, or the code had uncommitted changes when the plan was written or a deciding run was made. Commits that cannot be compared (a commit the repository does not have) count as a change. Commit the analysis code before writing the plan to avoid it. Runs whose code is the tool's (an extension's counter) are not counted.
- `holdout_used_elsewhere`: a run other than the plan's deciding runs, made before its last deciding run (errata 2026-12-10), declared a held-out file of the plan (by hash) as input data. The runs of a plan made void and repeated by this one, directly or through repeats void themselves, are not counted: the void's limitation says that the repeat used the same data (§9; as amended on 2026-12-10). Only inputs declared to the tool (`run --data`) can be detected.
- `reproduces_prompting_result`: a plan names a hypothesis recorded `from_exploration`, and a result of a deciding run has the same `variable`, the same `conditions` and the same `value` as a result of a run that suggested it (a run named in the hypothesis's `prompted_by`, or the run of a result named there). Under a rule with quantities, only the results the quantities bind are compared; under text rules every result is. Results with value 0 are not compared: a count of zero is what a correct method gives on any data.
- `diagnostic_missing`: the plan names `diagnostics`, and a deciding run reports no result whose `variable` is one of them (from v0.22).
- `exploration_data_reused` (from v0.25, in records begun under v0.25 or later): the plan tests a hypothesis whose basis is `exploration` (§5.4), it gives no `new_data`, and no deciding run declared as input data a file held out from the exploration (by the hypothesis's question or by the plan, `holdout`) that no exploratory run declared. The test may only repeat what the exploration saw. Hold the data out when the question is recorded, or say in `new_data` what the test uses that the exploration did not.
- `obtained_data_reused` (from v0.26, in records begun under v0.25 or later): the plan tests a hypothesis whose basis is `obtained` (§5.4), by a rule that is not formal, and gives no `new_data`: the test may only repeat on the same data what was obtained before. A record begun under v0.26 or later refuses such a plan (L44).
- `sources_captured_after_plan`: a deciding run declared as input data (`run --data`) a file of a source (§5.20) captured after the plan was written. A plan that samples sources still to be collected ("the next 20 threads that a search returns") says so in its `design` and `new_data`.

An extension may define flags of its own, which the tool reports the same way and export writes into the extension's block on the claim: the qualitative extension's `coded_before_plan` and `codebook_changed_after_plan` (qualitative §2.5).

#### 5.7.6 Warnings

The tool warns, and records nothing, when:
- the first run of a record is exploratory and no confirmatory or estimation plan exists (at `run`, a notice): what it shows can suggest hypotheses, recorded `from_exploration`, and never confirm one; a test or estimate to be reported as planned is planned before the run that decides it;
- a decided plan names a diagnostic that a deciding run does not report (at `verdict`);
- a plan names a hypothesis recorded `from_exploration` and has no `new_data` (at `plan`);
- a plan has no `exclusions` and a parameter of its decision rule has a name that suggests one: split at `_`, `-` and spaces, it contains `edge`, `band`, `exclude`, `exclusion`, `excluded`, `trim`, `trimmed`, `outlier`, `outliers` or `cutoff` (at `plan`);
- a decided plan declares an exclusion and no result of its deciding runs has a `variable` containing `excluded` or the exclusion's name (at `verdict`);
- a confirmatory run has the same `command`, `code_version`, `seeds` and `parameters` as a successful confirmatory run of another plan (at `run`, and as a note of `verify`): one computation recorded twice; one plan naming both hypotheses would have needed one run;
- a confirmatory or estimation plan records no `choices`, or records choices whose source is `agent`, not yet agreed with the supervisor (at `plan`; from v0.22 as amended on 2026-11-13);
- a confirmatory plan has no `setup` (at `plan`);
- a plan's `setup` does not name a term that the `about` of a hypothesis it tests names, when the term's kind is `method`, `intervention`, `population`, `data`, `design` or `variable` (at `plan`): the test would decide a hypothesis about something it does not study or measure. A hypothesis about MASE tested by a plan that measures MSIS is a switched outcome; one about a comparison with N tested by a plan that runs only M and P is a switched comparator. Revise the hypothesis, or add the part to the setup.

#### 5.7.7 Plans that answer a review

A review comment on a published claimset carries a resolution test: a procedure and two rules, `upheld` (the comment stands) and `withdrawn` (it falls), fixed before the author answers (revision §3.4). The author runs a computable test as a confirmatory plan:
- a hypothesis states what the comment questions, as the author holds it (`per_lag_max() reproduces the check of smooth 4.6.0 on the models of C1`);
- the plan's decision rule is the comment's current test: its framework, parameters and quantities, `supported` its `withdrawn` rule and `not_supported` its `upheld` rule, unchanged; `design` is its procedure;
- `addresses` names the comment.

The verdict then says which rule of the comment's test the evidence met: `supported` means the comment's `withdrawn` rule was met, `not_supported` its `upheld` rule, `inconclusive` neither. All rules of planned tests apply (L15–L17); a test that comes out against the author is reported like any other. A plan may address several comments when one run settles them all. Tests of the framework `documentary` (decided by what a cited source states) and text rules are not run in the record: the author answers them in the response.

The claimset's next version comes with the record of the previous version followed by the events written since (revision §5.4): the record is never restarted or rewritten for a revision, and the work that answers a review is appended to it.

#### 5.7.8 Estimation plans

Not every planned analysis decides a hypothesis. A study may fix in advance what it will estimate (an accuracy, an effect size, a share), how, and on what data, and then report the values. An estimation plan records that, before any run:

```json
{"kind": "estimation", "question": "Q1",
 "design": "SES on the 500 held-out series of M4-monthly, horizon 18, origin the last 18 observations",
 "analysis": "mean MASE over the series, with a 95% bootstrap interval (2,000 resamples, seed 7)",
 "estimands": {"mase": {"variable": "mean MASE", "conditions": {"method": "SES"}},
               "mase_upper": {"variable": "mean MASE", "conditions": {"method": "SES"}, "field": "interval.upper"}},
 "diagnostics": ["convergence failures"],
 "runs": 1, "requires_approval": true}
```

- `question`: the question whose values it estimates. Required. It places the estimate in a claimset (§5.17).
- `estimands`: the values it estimates, `{name: {variable, conditions, statistic, field, run, table}}`, each binding one result of the deciding runs as a decision rule's quantity does (§5.7.1). Required, at least one; names are letters, digits and `_`, starting with a letter. With several deciding runs, each names its `run`.
- A **table estimand** (as amended on 2026-11-16) estimates a grid of values: one per setting, method or size the plan varies. It is marked `"table": true`, or names its variable and the conditions it holds fixed and matches several results of the deciding runs; it reports every result it matches (claimset §3.3.3, table estimands). To estimate one value, give the conditions that pick it.
- `design`, `analysis`, `setup`, `data`, `holdout`, `exclusions`, `diagnostics`, `runs`, `requires_approval`: as for a confirmatory plan.
- No `hypotheses` and no `decision`: nothing is supported or refuted. A plan that fixes a rule for deciding (a threshold the value must pass) is a confirmatory plan of a hypothesis.

Its runs are labelled `confirmatory`, since they carry out a plan fixed in advance: the plan is decided by its first `runs` of them (§5.7.2), further ones are refused (L16), and approval and anchoring apply as for a confirmatory plan (L5, L23). `claimset lab verdict` shows the value each estimand binds (for a table estimand, how many results it reports), the flags and the warnings; no status is recorded. Export makes each decided estimation plan a claim (§9). An estimand that binds no result (a run failed) is reported as not obtained, never dropped.

### 5.8 `approval` (prefix `AP`)

`{target, comment, on_behalf_of, words, given_at, channel}`: a human approves a plan (or another event) before it is acted on. Optional unless the plan requires it (`requires_approval`, L23).

An approval is written in one of two ways:
- **By the human** (`by` an actor of kind `human`), running the tool themselves.
- **By an agent on the human's behalf** (`by` an agent actor, `on_behalf_of` the human actor). The agent asked the human, waited, and records the answer: `words` is the human's reply as they gave it, verbatim (`"Yes, go ahead with PL2."`); `given_at` is when they gave it (ISO 8601, UTC; the event's own time when absent); `channel` optionally says where (`conversation`, `email`, `meeting notes`). The human makes the decision; the agent only records it.

An agent never approves on its own judgement. It does not treat silence, a general instruction ("do everything you need"), or an answer to a different question as approval; a standing approval counts only if the human gave it for the plans it is used for ("approve every confirmatory plan for Q2 as written"), and then `words` quotes it and `given_at` is when it was given. The tool cannot tell whether the words are genuine: like every event, a relayed approval is tamper-evident once written, and it is shown as relayed, so a reader sees that the supervisor's words were recorded by the agent. An approval of a plan applies to the version it follows: a plan corrected after its approval needs a new approval (L23).

### 5.9 `run` (prefix `RN`), written by the tool

`{plan, plan_version, label, command, code_version, dirty, parameters, seeds, data, environment, started_at, ended_at, exit_status, exit_code, outputs}`

- `plan`: plan ID or `null`.
- `plan_version`: the ID of the version of that plan in force for the run's writer when the run was made (the latest correction it could see). The version named by the first deciding run decides the plan (§5.7.2); this holds also for runs merged from agent logs, whose writer may not have seen corrections made meanwhile in the main log.
- `label`: `confirmatory` (only if rule L5 holds) or `exploratory`.
- `command`: the command as a list of arguments.
- `code_version`: commit hash of the working directory's repository, or `null` if it is not a git repository; `dirty`: true if it had uncommitted changes outside the lab directory. A dirty tree is recorded, never refused; the tool names the files that made it dirty (as amended on 2026-12-10), and a file the scripts write is kept out of the code by `.gitignore`, which git does not count as a change. A run is made from the code checkout, never from the study's folder. The commit of the study branch that records the run takes `code_version` as a further parent, so the code stays reachable from the record (§7.1).
- `parameters`: optional object of named settings given to the tool; `seeds`: optional list of random seeds given to the tool.
- `data`: list of `{path, hash}` for input files declared to the tool.
- `environment`: `{software: {python, platform}, hardware: {machine, cpus}}`, as recorded by the tool.
- `started_at`, `ended_at`: UTC times as in `at`.
- `exit_status`: `success` (exit code 0) · `failed` (non-zero exit code) · `crashed` (killed by a signal, or the command could not be started) · `cancelled` (interrupted by the user).
- `exit_code`: the process's exit code, or `null`.
- `outputs`: list of `{path, hash}` for every file in the run's directory after the run, with paths relative to that directory.
- `results` (records begun under v0.23 or later, for a run whose `results.json` held valid entries): `{path, rows}`, the run's results file (`results.csv`, or `results.csv.gz` when compressed), which is among its `outputs`, and its number of rows (§5.10).

#### 5.9.1 How the tool runs a command

1. It checks rule L5 before starting. A run is confirmatory only when it names a confirmatory plan; otherwise, or when asked, it is exploratory.
2. It creates a pending run directory under `runs/` and starts the command with two environment variables: `CLAIMSET_RUN_DIR` (the directory, for any output files) and `CLAIMSET_RESULTS` (the path of `results.json` inside it). An extension the record declares may add files and variables of its own, recorded in its block on the run: when the record has codings, the qualitative extension writes them to `codings.json` and names it in `CLAIMSET_CODINGS` (qualitative §2.3).
3. It writes the command's standard output and standard error to `stdout.txt` and `stderr.txt` in that directory, and shows them as the command runs.
4. When the command ends, however it ends, if `results.json` exists, it reads its entries (§5.10.1). In records begun under v0.23 or later, it writes the valid ones, in their order, to `results.csv` in the run's directory (§5.10); `results.json` is then a text output like any other.
5. Then it compresses each text output larger than 1 MB (by its extension: `.csv`, `.tsv`, `.txt`, `.log`, `.out`, `.json`, `.jsonl`, `.ndjson`, `.md`, `.xml`, `.yaml`, `.yml`, `.dat`, `.tex`; `stdout.txt` and `stderr.txt` too) to `<name>.gz`, with no file name or time in its header, so that the same content always gives the same hash; in records begun before v0.23, `results.json` stays as it is, and so, in every record, do the files an extension writes for itself. Then it hashes every file in the directory, writes the `run` event, and renames the directory to `runs/<run id>/`. Run outputs are kept for the record and rarely read, and are committed on the study branch: a script's tables of tens of megabytes become a few. An output larger than 50 MB even compressed is more than a package carries (claimset §2.5); the tool warns, and the script should write less (fewer rows or columns, or Parquet). A script never compresses or changes its outputs after the run (L13).
6. In records begun before v0.23, it writes one `result` event per valid entry of `results.json` (§5.10.1).
7. It exits with the command's exit code.

### 5.10 `result` (prefix `RS`), written by the tool

**From v0.23, results are rows of a file.** In records begun under v0.23 or later the tool writes no `result` event. Each valid entry of a run's `results.json` is a row of the run's results file, `results.csv`, with the columns `variable`, `value`, `unit`, `interval`, `uncertainty` and `conditions`, in the order of the entries: text and numbers as they are, objects and lists as JSON, an empty cell where the entry has none. The result in row k (counting from 1) is named `RN4.k`. It stands where a result event stood: it has its run's position in the log, its body is the row with `run` its run and `source` the file, and statuses, checks, verdicts, quantities and export name and read it as before. The file is among the run's `outputs`, so its hash is in the chain (L13, L36). A withheld run (§8) withholds its results. A reader with the log alone sees how many results each run gave and where they are, not their values: references to the rows resolve, and the checks that need their values are not made, as for withheld content (§8).

In records begun before v0.23, a result is an event:

`{run, variable, value, unit, interval, uncertainty, conditions, source}`

An observation (claimset §3.4: `variable`, `value`, `unit`, `interval`, `uncertainty`, `conditions`), plus `run` and `source`: the output file the value was read from, whose path is in the run's `outputs`. Records begun before v0.20 have `quantity` for `variable`; it is read as `variable`.

#### 5.10.1 Results file

A script reports results by writing a JSON array to the file named by `CLAIMSET_RESULTS`:

```json
[{"variable": "largest KL divergence per observation, mixture vs exact", "value": 0.00115,
  "conditions": {"distribution": "Gamma", "form": "conventional"}},
 {"variable": "share of failed fits", "value": 0.18, "unit": "proportion",
  "interval": {"level": 0.95, "lower": 0.15, "upper": 0.21}}]
```

Each entry needs `variable` (text; `quantity`, its older name, is read as `variable`) and `value` (a finite number: not NaN or infinite); `unit`, `interval`, `uncertainty` and `conditions` are optional, in the forms of claimset §3.4; an entry whose `uncertainty` is not well formed (claimset rule 82) is not valid. Values are written exactly as computed. An entry that is not valid produces no event and is reported by the tool.

### 5.11 `decision` (prefix `DC`)

`{text, prompted_by, affects, void, moved, statement, alternatives, basis, premises, on_behalf_of, words, given_at, channel}`: a choice that changes the direction of the work (e.g. switching metric, dropping a model class, changing the data). This is where the "garden of forking paths" is recorded. `text` says what was decided and why.

- `statement` (optional; as amended on 2026-12-19): the choice itself, written by the claimset's statement rules, as the claim that reports it states it: "The loss of $M$ is the squared error." A decision with a statement is a **design choice**, which the claimset reports as a claim (§9): a choice the study makes on grounds outside its own tests (published results, claims of other entries, its own proofs), which nothing in the study tests. Record such a choice here, not as a hypothesis: a hypothesis is what a plan tests (§5.4, §5.7). When the study goes on to test whether the choice works, that test is a hypothesis of its own. Rule L47.
- `alternatives` (with `statement` only): the options considered and not chosen, each `{option, reason}`: the option as the statement would name it, and why it was not chosen. Written `--alternative "absolute error|its minimiser is the median, not the mean"`.
- `basis` (with `statement`, and required with it): what the choice rests on, `{kind, ref, text}`, as a hypothesis's (§5.4) and of the kinds listed there except `exploration`: `literature` for published work or a claim of an entry (`ref` a captured source, a DOI, or the claim's versioned ID), `theory` for a derivation or proof (`ref` the hypothesis the study proved, or a work), `supervisor`, `brief`, `review` or `other`. A choice suggested by the study's own runs is reported by the claims of those runs, with `prompted_by` naming them.
- `premises` (with `statement` only): the other events the choice rests on: captured sources (a work, or a claim of an entry captured with `--cite`, §5.20) and hypotheses of the record (proved, or otherwise decided), recorded earlier. The passages of works it rests on are extracts with the decision in their `for`, and those of works that oppose it extracts with it in `against` (review extension §2.4); they name the decision, which does not name them.

- `void` (optional; amended on 2026-11-20): `{plan, repeated_by, defects, analysis_reworded}` makes a decided plan void, or, as amended on 2026-12-10, one whose deciding run failed without writing a result (§5.7.4, *Void plans*): `plan` the void plan, `repeated_by` the plan that repeats it, `defects` the deviations (§5.12) that record what went wrong in its deciding runs, and `analysis_reworded` (optional, `true`) that the repeat's `analysis` says the same steps as the void plan's in other words, as the person giving their word for the void has read and confirms. `text` says what the defect was and why the runs mean nothing; `affects` names the two plans. Rule L37.
- `moved` (optional; as amended on 2026-12-10): a list of `{hypothesis, claim}` that moves results the record proved to another study, whose entry states them (§5.7.4, *Moved results*): `hypothesis` a hypothesis decided by a plan whose rule for it is formal, `claim` the source that captured the claim of that entry stating its result (`capture --cite entrylib:…@v…#C…`, §5.20). `text` says why the results are stated there; `affects` names the hypotheses. Rule L46.
- `on_behalf_of`, `words`, `given_at`, `channel` (with `void` or `moved` only): an agent records the decision on a person's behalf, with their words, as an approval (§5.8). A void decision, and a move, is a person's: written by a human actor, or by an agent on a human's behalf.

### 5.12 `deviation` (prefix `DV`)

`{plan, run, text, reason}`: a run that departed from its plan, and why. `plan` and `run` are required, `text` says what differed, and `reason` (required) says why.

### 5.13 `check` (prefix `CK`)

`{target, outcome, extent, notes, resolution, on_behalf_of, words, given_at, channel}`: an independent check of a hypothesis, result or derivation; same semantics as claimset checks (claimset §5). The checking actor must not have written the target.

A person's check is written in one of two ways, as an approval is (§5.8):

- **By the person** (`by` a human actor), from a terminal of their own (§4.6).
- **By an agent on the person's behalf** (`by` an agent actor, `on_behalf_of` the human actor). The agent showed the person what to check, waited, and records their answer: `words` is their reply, verbatim (`"Confirmed"`); `given_at` and `channel` are as for an approval. The checking actor is then the person: rule L9 applies to them, not to the agent that writes the event down, and export names them as the checker (§9).

A claimset check comes from someone who is not an author (claimset §5), and in a claimset only an agent that wrote its content is an author (claimset §3.11): a check by a person, the supervisor or the guarantor included, is exported; a check written by an actor that wrote the target is refused here (L9), and export keeps out of the claimset a check by an agent that is an author of it, with a completion item saying so.

### 5.14 `artefact` (prefix `AR`)

`{kind, path_or_uri, hash, licence, description}`: registers a file that is not a run output (data set, figure, manuscript, proof file); `kind` is an artefact kind (claimset §3.6).

### 5.15 `note` (prefix `NT`)

`{text, refers_to}`: an observation that is not yet a hypothesis, decision or result. Notes are kept but not exported as claims.

### 5.16 `merge` (prefix `MG`), written by the tool

`{agents, contributors, events_merged}`: records that the agent logs of the listed actors, and the contributor logs listed by path (`contributors`, from v0.23: `contributors/0000-0002-1825-0097.jsonl`), were merged into the main log (§3.5, §3.7). The merge event is followed immediately by exactly `events_merged` events, each with an `origin` in one of the listed logs: every listed log whole, from its `seq` 1, in the order of §3.5. A merge event is never withheld (§8).

### 5.17 `claimset` (prefix `CS`)

In records begun before v0.24, `paper` (prefix `PA`), with the same fields; the tool reads both, and writes a record's own kind (from v0.24).

`{name, questions, title}`: a claimset drawn from the record, with the questions it reports (each by its ID, at least one) and an optional working title. A question is reported in one claimset (rule L18); to move a question from one claimset to another, correct both (`--supersedes`). Written only to the main log. A record without paper events gives one claimset, from all its questions.

Claimsets split a study's results between them; the split must not decide what is reported. So a claimset covers whole questions, never chosen hypotheses; each claimset's exploration summary gives the whole lab's counts beside its own and names the other claimsets (§9); and `verify` names every hypothesis with a result (a verdict, or a final status `supported`, `not_supported` or `inconclusive`) whose question no paper reports.

### 5.18 `relocation` (prefix `MV`), written by the tool

`{from, to, study, moved, branch}`: the lab moved from `from` to `to` (paths of the lab folder relative to the top of the repository, or, for `to` with `branch`, to the top of the study branch); `study` names the study when the move gives it one; `moved` lists other files or folders the record names that moved with it, as `{from, to}`; `branch` is the study branch the lab now lives on, after an adoption. Written only to the main log, after the move (§3.4).

### 5.19 `term` (prefix `TM`)

`{term, kind, definition, source, broader}`: a term the study names: what it studies or compares, the cases, the procedure, what it measures, the concepts and theories it uses or finds. It becomes a definition of the claimset (claimset §3.2), whose fields it has.
- `term`: the term as the study writes it. Required.
- `kind`: a kind of definition (claimset §3.2). Required. (`measure` in records written under v0.12 is read as `variable`.)
- `definition`: what the term means in this study, with what the study specifies (settings, subset, horizon, aggregation). For the study's own method or model, every equation that defines it, as the code implements it (claimset §3.2). Required, except for a term whose `source` is a captured definition of an entry, which has none (L42).
- `source`: optional: where a borrowed term is defined (a DOI, an arXiv ID, a citation). From v0.25, a source that captured a definition of an entry (§5.20, `capture --cite …#D5`): the term is that definition, as the entry publishes it, and export cites it (§9).
- `search` (from v0.25): how EntryLib was searched for a definition of the term, as for a hypothesis (§5.4, L43): `matches` are the versioned IDs of the definitions found with the same term.
- `broader`: optional list of term IDs: the more general terms this one is a kind of (a code's theme, a variant's method), as in claimset §3.2.

A code of a qualitative codebook is a term of kind `concept` with the qualitative extension's block (qualitative §2.1). Records begun before v0.20 have it as the term's `code`.

A term is recorded once and corrected with `--supersedes` when what it means changes; the correction keeps its place, so hypotheses and plans that named it keep naming it, and the record shows when its meaning changed. A term changed after a plan that names it in its setup was written is a change to the plan's test, and is recorded as a deviation if the runs used the new meaning.

### 5.20 `source` (prefix `SR`), written by the tool

`{uri, title, method, retrieved_at, format, files, visibility, rights, archive_uri, venue, published_at, description}`: outside material kept as data: a web page, a forum thread, an issue, a transcript, a document. `claimset lab capture FILE` copies the file into `sources/<id>/` (a public source) or `private/sources/<id>/` (a private one), hashes it and writes the event; `claimset lab capture --fetch --uri URL` has the tool fetch a public page itself.

- `uri`: where the source was found. Required when `method` is `fetched`; a transcript or a document with no address has none.
- `method`: how the file was obtained. `saved`: the researcher saved it by hand (the default; it records what the researcher saw, including a page that needed a sign-in or was read after a cookie banner); `browser`: captured from a browser by a tool (an extension, print to file); `fetched`: fetched by the lab tool. Fetching is for public pages and repeatable re-captures; it records a different method because the tool, not the researcher, saw the page.
- `retrieved_at`: when the source was retrieved, a UTC time or a date: the researcher's account for `saved` and `browser`, the tool's time for `fetched`. The event's `at` is when it was recorded; both are kept.
- `format`: the original file's media type (`text/html`, `application/pdf`, `text/plain`).
- `files`: `{path, hash, role}` for the files of the source's folder: exactly one `original` (the file as saved or fetched) and, when the tool can read the format or the researcher gives one (`--text`), its `text`: the visible text of an HTML page (script, style and head left out; a line per block), or a text the researcher made of a PDF or image. Excerpts are checked against the text (L25).
- `visibility`: `private` (its files are kept out of git and out of the published package; the record holds their hashes, and its metadata and hashes are published, with short excerpts and their locators) or `public` (published with the package). Content written by others is `private` unless the researcher says otherwise.
- `rights`: `{holder, licence, terms}`: `holder` is `study` (the study's own material) or `third_party` (written by others: posts, issues, pages, documents); `licence` is the source's SPDX licence, if it has one; `terms`, if it has none, the terms under which it is shared (a site's terms of service, a permission). The claimset's licence never applies to content written by others. A `public` third-party source has a `licence` or `terms` that permit publishing it (L26).
- `archive_uri`: an archived copy of exactly this page (a web archive snapshot): a witness, independent of the study, that the page said this at that time. The record's hash shows only that the file has not changed since it was captured.
- `author`: who wrote it. `capture --author HANDLE` records a pseudonym, `a-` and 12 hexadecimal digits of the SHA-256 of the study's salt (the file `private/pseudonym-salt` in the lab, made on first use and kept out of git) and the handle (whitespace collapsed, case folded), so the same author has the same pseudonym across the study's sources and no handle appears in the record. Because the salt is not in the record, someone who has the record cannot check a guessed handle against a pseudonym. `--author-as-given` records an organisation or a public author as written.
- `venue`, `published_at`, `description`: where and when the source was written or published, and anything else a reader needs.

**Correcting a source.** What was recorded about a source (an archived copy found later, the date it was published, its author, whether it may be published) is corrected with `claimset lab capture --supersedes SR1 --archive-uri …` and no file: the correction has the same files, copied into its own folder, and the fields given. A file captured by mistake is not corrected; capture the right one as a new source and leave the wrong one uncoded.

**Private sources.** A private source's files are kept in `lab/private/sources/<id>/`; the folder `lab/private/` holds a `.gitignore` that keeps everything in it out of git, so the files are never committed, pushed or published. The record holds their hashes, so a copy given to a reviewer or an auditor can be checked against it, and everything else its event says. The pseudonym salt is kept in `lab/private/` too.

- **Another checkout** of the study branch (a clone, a collaborator's machine) has the record without `lab/private/`. There, `verify` checks everything else and says which private sources it could not check; `claimset lab quote` and `capture --supersedes` refuse for those sources; and `capture --author` refuses once the record has pseudonyms, since a new salt would give the same author another pseudonym. Copying `lab/private/` from the checkout that captured the sources, by a channel as private as they are, restores all of it, and `verify` then checks their hashes and quotes (L24, L25).
- **Keep a copy.** `lab/private/` exists only where it was made: back it up with the study's other private data. If it is lost, the record still shows what was captured and its hashes, but the quotes can no longer be checked and new pseudonyms will not match.
- **What is still in the record.** Codings quote passages (qualitative §2.2), and a run's `codings.json` repeats them, so short excerpts of a private source are in the record; a source's `uri`, `title` and other metadata are too. Withhold events that must not be published (§8).
- **Records begun before v0.19** committed private sources' files in `lab/sources/<id>/` and the salt in `lab/pseudonym-salt`. They stay there (the branch's history is never rewritten), the tool keeps reading them, and `verify` notes them: such a branch's remote must be as private as its sources. Sources captured from now on are kept out of git; the committed salt stays in use, so pseudonyms stay stable.

**A claim or definition of an entry** (from v0.25). `claimset lab capture --cite entrylib:2026.000013@v6#C4` captures what the study uses of an entry of EntryLib: a claim it rests on, or a definition it uses (claimset §3.15). The tool fetches it from the version the ID names (`method: fetched`), or, without the network, the researcher gives its words as that version publishes them (`--name --statement`, or `--term --definition [--symbol --short]`; `method: saved`). The original, `entry.json`, is the `cited_claims` or `cited_definitions` entry, `{target, name, statement}` or `{target, term, definition, symbol, short}`; its text is the statement or definition. `uri` is the versioned ID, `format` `application/json`, `visibility` `public`, and `rights` `{holder: third_party, terms}`, the registry's terms: it is quoted as published, with its ID. A status names it as a premise (§5.5), a hypothesis as its basis (`basis.ref`), a term as its source (§5.19). An ID without its version is refused (L42).

A source is captured once, when it is first read for the study; a later capture of the same page is a new source, so a page that changed shows as two sources with different hashes. Runs read sources by their files (`run --data lab/private/sources/SR1/text.txt`, or `lab/sources/SR1/text.txt` for a public source), so the hashes tie each run to the material it read.

**Quoting.** `claimset lab quote SR1 "the words"` checks that the words are in the source's text (ignoring differences in whitespace) and prints their locator as a W3C Web Annotation text-quote selector, `{exact, prefix, suffix}` with the words' character positions in the text (`start`, `end`). An excerpt a claim gives (claimset §3.4, excerpts) carries that locator, so a reader with access to the source can find it, and a reader without access knows it was checked.

### 5.21 `coding` (prefix `CD`)

Defined by the qualitative extension (qualitative §2.2), with the counts of coded material (qualitative §2.4). In records begun before v0.20, as they were written then.

### 5.22 `extension` (prefix `EX`)

`{name, version}`: the record uses an extension of the claimset format (§2.1; claimset §2.7) from this event on: `name` is a registered extension and `version` the version of it the record follows, as the claimset declares them (`"qualitative"`, `"0.1"`). Written by `claimset lab extension NAME`, or by the tool itself the first time a command needs the extension (recording a code writes the qualitative extension's). An extension is declared once per record; events written after it may carry its blocks or be of its types (L30). Written only to the main log, before agent logs that use it start. Records begun before v0.20 have the qualitative extension, version 0.1, declared from their start.

### 5.23 `stage` (prefix `SG`)

`{question, to, summary, on_behalf_of, words, given_at, channel}` (from v0.25): a question moves from exploration to confirmation.

- `question`: the question, in exploration when the event is written. `to`: `confirmation`, the only stage a question moves to.
- `summary`: optional, recommended: what the exploration found and the hypotheses it suggests, in a few sentences, citing the events it rests on (`NT4`, `RN7`, `H5`).
- `on_behalf_of`, `words`, `given_at`, `channel`: as an approval's (§5.8): the move is the supervisor's decision. A human writes it as themselves; an agent writes it on their behalf, with their reply verbatim (L38).

A question moves once and never back: later exploratory runs on it are allowed (to check scripts on other data, to look at side findings), and what they suggest is a new hypothesis with `basis` `exploration`, tested on what they did not see. When anchoring is in use, the tool anchors after every `stage` event (§7), so the time the question left exploration is as well attested as its plans.

## 6. Rules

L1. No line of `lab.jsonl` is modified or removed after it is written.
L2. `seq` increases by exactly 1; every `prev` matches the previous header; every `content_hash` matches its body (or its withheld body, §8).
L3. Every executed command started through the tool produces a `run` event, whatever its exit status.
L4. `result` events are written only by the tool. A result names an earlier `run`, and its `source` is a path listed in that run's `outputs`. In records begun under v0.23 or later, no `result` event is written: a run's results are the rows of its results file (§5.10).
L5. A run is labelled `confirmatory` only if it names a `confirmatory` or `estimation` plan, that plan was written earlier (lower `seq`) and, when anchoring is in use, anchored before the run started (§7). Otherwise it is `exploratory`. A run labelled `exploratory` may name any plan or none.
L6. A `status` event moving a hypothesis to `supported` must not list as evidence any event in that hypothesis's `prompted_by`, nor results of runs listed there.
L7. Every `status`, `decision` and `deviation` has a rationale or reason; every `revised` status names `revised_to`.
L8. Every `by` names an `actor` event with a lower `seq`.
L9. A `check` is not made by the actor who wrote its target. For a check recorded on a person's behalf (`on_behalf_of`), the checking actor is that person.
L10. Agent logs follow L1–L9 and L11–L12 on their own, starting from their base, and the restrictions of §3.5 (who writes them, what they may refer to and correct, which event types they hold). A merged event equals the event its `origin` names, whose header hash it records; an agent log is merged once, and nothing is added to it afterwards. Only merged events carry an actor prefix in the main log.
L11. A `supersedes` reference names an earlier event of the same type that has not already been superseded.
L12. Every `id` has the prefix of its `type` and is unique in the log; every reference in a body names an event with a lower `seq`.
L13. The files of a run directory match the hashes in the run's `outputs`. Run directories are never changed after the run.
L14. Every anchor receipt (committed in `anchors.jsonl`, kept in the checkout's git directory, or derived from the remote-tracking branch, §7.1) names a `seq` present in the log, and its `head_hash` equals the header hash of the event at that `seq`; the same holds for each agent log the entry names. A mismatch means the log was rewritten after it was anchored. Exception, for receipts made by tools before v0.15 while several writers appended to one lab (§7.1, *Heads of a receipt*): when a receipt names a `seq` that the log in its commit does not hold, and a later commit of the same branch holds that `seq` with the same header hash, `verify --remote` reports a warning that names the race instead of an L14 error. A named event that no later commit holds, or holds with another header hash, is an L14 error.
L15. A confirmatory plan has a complete decision rule (§5.7.1): a framework, the parameters it requires, and both rules; when quantities are given, every quantity is well formed (with `run` when there are several deciding runs) and every rule is a valid expression whose names are defined (§5.7.3); `runs` is a positive integer. A rule with `rules` has one entry for each hypothesis the plan names and none for another, no shared `supported` or `not_supported`, entries with only `framework`, `parameters`, `supported` and `not_supported`, and each entry with the shared parts is complete in this sense. In records begun before v0.20, a count quantity has only `count` and `run`, and its `count` is valid as qualitative §2.4 says; from v0.20, counts are the qualitative extension's (rule qualitative.L3).
L16. A confirmatory run is not made under a plan (confirmatory or estimation) that already has its deciding runs (§5.7.2), or that is void (§5.7.4; as amended on 2026-12-10), or, in an agent log, under a plan written outside that log (§3.5).
L17. A status that names a plan, or that cites a decided plan's deciding runs or their results for a hypothesis the plan names, is a verdict: the plan is decided and names the hypothesis, the deciding runs or their results are cited, and the outcome is the one the plan's rule gives (§5.5); under `rules`, the rule of that hypothesis (§5.7.1).
L18. A claimset has a valid name, unique among the record's claimsets, and names at least one question; no question is named by two claimsets (each correction chain counted once, its latest version in force).
L19. A lab inside `claimset/<name>/lab` belongs to the study `<name>`: its study (from `init` or the latest relocation that names one) is `<name>`, and records begun under v0.6 or later name a study.
L20. A record with a study branch is written only in the checkout of that branch; a lab in `claimset/<study>/lab` inside a git repository is written only on its study branch (adopted, §3.4).
L21. A hypothesis's `about` and a plan's `setup` name only `term` events; every term mark in a hypothesis's statement (`[[TM3:…]]`) names a term; every term `about` names is marked in the statement; a list in `about.object` names only terms of kind `variable`.
L22. An approval's `by` is a human actor, or an agent actor with `on_behalf_of` naming a human actor and non-empty `words`; an approval by a human has no `on_behalf_of`.
L23. A confirmatory run is not made under a plan with `requires_approval` unless an approval of that plan was written after its current version (the version the run names in `plan_version`).
L24. Each source's folder (`sources/<id>/`, or `private/sources/<id>/` for a private source) holds exactly the files its event records, with the recorded hashes (§5.20). A private source's folder is kept out of git, so it is checked where it is present; where it is absent, `verify` says so.
L25. An excerpt quoted from a source is in that source's text (§5.20); in records begun before v0.20, a coding's `quote` is in its source's text at its recorded position (from v0.20, rule qualitative.L2).
L26. A source whose `rights.holder` is `third_party` is `public` only with a `licence` or `terms` (§5.20).
L27. In records begun before v0.20: a coding names a captured source and, unless it is withdrawn, at least one code: a term with a `code` part; its `code_versions` name versions of those codes. The codes a plan's counts name are codes of the codebook. (From v0.20, rules qualitative.L1 and qualitative.L3.)
L28. In records begun under v0.19 or later: an `actor` event of kind `human` written by an agent actor (its `by` is an agent, not the actor registered) has non-empty `words`, the person's own reply; `words` appear only in such events (§5.2).
L29. A record begun under a version of this specification later than the tool's own (`init.lab_spec_version`) is refused: the tool does not know that version's rules. The record may be valid; read it with a current tool (update the claimset package). Records of every earlier version are checked by the rules of the version they were begun under (§5.1).
L31. In records begun under v0.22 or later: a hypothesis written after a run (a run event earlier in the log, or in the main log under an agent log) has `origin: from_exploration` or a non-empty `independence`, or, in records begun under v0.25 or later, a `basis` of a kind other than `exploration`. A correction of a hypothesis first written before any run is exempt.
L32. In records begun under v0.22 or later: an estimation plan names a question, at least one well-formed estimand (§5.7.8; with several deciding runs, each with its `run`), and no hypotheses, decision rule or criterion; `runs` is a positive integer. `question` and `estimands` appear only on estimation plans, and `diagnostics`, a list of distinct non-empty names, only on confirmatory and estimation plans. Records begun earlier have none of them.
L33. A check's `on_behalf_of`, when present, names a human actor, the check's `by` is an agent actor, and its `words` are non-empty; a check written by a human has no `on_behalf_of` (as L22 for approvals).
L34. In records begun under v0.23 or later: a contributor log is named by its contributor's key (§3.7), followed by `.<n>` for their n-th log (n from 2); the key is an ORCID iD or `github-` and an account name. The first event of a contributor's first log is an `actor` of kind `human`, written by itself, whose `orcid` (or `github`) is the identifier the key comes from. Every ID in the log carries the key as its prefix.
L35. In records begun under v0.23 or later: a contributor log is written only by actors registered in it or in an earlier log of the same contributor; it holds no `init`, `merge`, `claimset` (`paper`) or `relocation` event; it refers only to main-log events up to its base and to its own earlier events; and its numbers continue those of the contributor's earlier logs.
L36. In records begun under v0.23 or later: a run's `results` names a file among its `outputs`, which holds exactly `rows` rows with the columns of §5.10, each a valid observation (§5.10.1).
L37. A `decision` with `void` (amended on 2026-11-20; in every record): `plan` and `repeated_by` are distinct plans of the same `kind`, confirmatory or estimation, both decided before the decision, except that `plan` may instead have a deciding run that failed without writing a result (§5.7.2; as amended on 2026-12-10), a deviation of `defects` then naming that run; `repeated_by` was written after the first deciding run of `plan`; `plan` is not already void, and is not the `repeated_by` of a void plan that names it; `defects` names at least one `deviation` whose `plan` is `plan` and whose `run` is one of its deciding runs (made so far), each written before `repeated_by`; the repeat names the same hypotheses or the same question and estimands, and has the same `analysis`, `decision`, `runs`, `data`, `holdout`, `exclusions` and `diagnostics` as the version of `plan` its first deciding run names (only `design`, `setup`, `choices` and the code may differ, and `analysis` when `analysis_reworded` is `true`; `analysis_reworded` is given only when the two `analysis` texts differ); and the decision is written by a human actor, or by an agent with `on_behalf_of` naming a human actor and non-empty `words` (as L22).
L30. In records begun under v0.20 or later: an event carries a block (`ext`) only of an extension declared by an earlier `extension` event, on an event type that extension allows, and is of a type an extension defines only when that extension is declared; an extension is declared once, at a version the tool knows (an extension or version it does not know is refused with a message saying so, as claimset rule 80). The extension's own rules apply to its blocks and events.
L38. In records begun under v0.25 or later: every question has a `stage`, `exploration` or `confirmation`; a correction of a question gives the stage its chain is in. A `stage` event names a question in exploration and moves it `to: confirmation`; a question is moved once. A stage event is written by a human actor, or by an agent with `on_behalf_of` naming a human actor and non-empty `words` (as L22).
L39. In records begun under v0.25 or later: a confirmatory plan names only hypotheses whose question is in confirmation when the plan is written, and an estimation plan names a question in confirmation. A confirmatory plan whose decision rule has framework `formal` for every hypothesis it names is exempt.
L40. In records begun under v0.25 or later: a hypothesis written while its question is in confirmation has a `basis`, and so does the latest version of every hypothesis a confirmatory plan names when the plan is written (plans exempt from L39 aside). A basis is `{kind, ref, text}`, with `kind` one of the claimset's (claimset §3.3.3); `text` is non-empty and required for `other`; `ref` is non-empty, and when it has the form of a record ID it names an event recorded earlier. (`origin` is not checked against `kind`: the tool writes it from `kind`, §5.4.)
L41. In records begun under v0.25 or later: no exploratory run declares as input data a file that a question holds out (`holdout`, by hash), unless the file is spent (§5.3; as amended on 2026-12-10); no confirmatory run declares such a file after an exploratory run has declared it; and a question does not hold out a file that an exploratory run written before it declared, unless the version of the question it corrects held that file out.

L42. In records begun under v0.25 or later: a claim or definition of an entry (claimset §3.15) is named with its version, `entrylib:2026.000013@v6#C4`, wherever the record names one: a hypothesis's `basis.ref`, a term's `source`, a source's `uri`. A term whose `source` is a source that captured a definition of an entry (§5.20) has no `definition` of its own.
L43. In records begun under v0.25 or later: a hypothesis's or term's `search`, when given, is `{by, at, query, matches, unreachable}`: `by` `tool` or `person`, `at` a UTC time, `query` non-empty, `matches` a list of versioned IDs of claims or definitions of entries, and `unreachable` only with `by: tool` and without `matches`. Export labels a claim `no_prior_found` only when EntryLib was searched for it: its hypothesis, at some version, has a `search` without `unreachable`, or the search export runs itself reached EntryLib and found nothing close (§9). A search a person did by hand counts; a search that could not reach EntryLib does not.
L44. In records begun under v0.26 or later: a confirmatory plan names a hypothesis whose latest version's basis has `obtained` (§5.4: `true` or `"special_case"`) only if its decision rule for that hypothesis has framework `formal` (a re-derivation), or the plan gives `new_data` (a replication on data the earlier result did not use). A basis with `obtained` gives a `ref` that names a captured source, a claim of an entry or a DOI, never another event of the record, and is not of kind `exploration`.
L45. In records begun under v0.27 or later: no confirmatory run is made under a plan that is not decided and one of whose deciding runs failed without writing a result (§5.7.2); the plan is repeated and made void instead (§5.7.4, L37). A run that wrote a result before it failed is a deciding run as any other.
L46. A `decision` with `moved` (as amended on 2026-12-10; in every record): `moved` is a non-empty list of `{hypothesis, claim}`; each `hypothesis` names a hypothesis that a decided plan whose rule for it has framework `formal` decides, and no hypothesis is named twice or moved by an earlier decision (each correction chain counted once, its latest version in force); each `claim` names a source that captured a claim of an entry (§5.20: its `uri` the claim's versioned global ID); and the decision is written by a human actor, or by an agent with `on_behalf_of` naming a human actor and non-empty `words` (as L22).
L47. A `decision` with `statement` (as amended on 2026-12-19; in every record): `statement` is non-empty text; `basis` is `{kind, ref, text}` as in §5.4 (L40), its kind any of §5.4's but `exploration`; `alternatives`, when given, is a non-empty list of `{option, reason}`, both non-empty texts, no option given twice; `premises`, when given, names sources and hypotheses recorded earlier. `alternatives`, `basis` and `premises` are given only with `statement`, and a decision with `statement` gives neither `void` nor `moved`.

The tool enforces L1–L5, L8–L23, L31, L32 and L34–L46 mechanically, and refuses L6 and L7 violations. L15–L17 apply to records begun under v0.5 or later, and to records whose `init` is withheld. Where a check depends on withheld content (a withheld run, result or plan), `verify` does not report it as a violation; withholding lowers verifiability instead (§8).

## 7. Timestamp anchoring

A timestamp written by the tool proves order, not time. To make "this plan existed before this run" verifiable to others, the tool periodically anchors the head of the chain (the latest `seq` and its header hash) with an external service and records the receipt in `anchors.jsonl`:

`{seq, head_hash, service, receipt, at, agents}`

`agents` (omitted when there are none) records the head of each non-empty agent log in the same way: `{"AC2": {seq, head_hash}}`; a contributor log is recorded there too, by its name (`"0000-0002-1825-0097"`, `"0000-0002-1825-0097.2"`). An event is covered by an anchor if the anchor's `seq` is at least the event's main-log `seq`, or, for an event written to an agent log, if the anchor's entry for that log has a `seq` at least the event's `seq` there.

The services are the values of a claim's `planned_at_anchor` (claimset §3.3.3), in decreasing order of strength: `platform` (the platform records the hash and returns a signed receipt), `rfc3161` (a trusted timestamp authority), `git_remote` (a commit containing the log pushed to a remote host; weaker, as the host's clock and history are trusted) and `none`.

The anchor level of a plan becomes `planned_at_anchor` in the exported claimset.

**Automatic anchoring.** When anchoring is configured, the tool anchors after every `plan` event and every `stage` event (from v0.25), and before a confirmatory run it makes sure the run's plan is covered by an anchor. If that anchor cannot be made, the run is refused as confirmatory (rule L5); it can still be run as exploratory. The tool can also be configured to anchor after every event.

### 7.1 Git anchoring

**On a study branch** (§3) anchoring is part of keeping the record: after every command that changes it, the tool commits the study's folder (the logs, run outputs, claimsets) to the study branch and pushes it. Each push is an anchor (`service: git_remote`, with the pushed commit as the receipt), so every event is anchored when it is written. The commit after a run takes the run's `code_version` as a further parent: pushing the study branch pushes the code the run used, and keeps it reachable whatever happens to its own branch. The record's own history is the first-parent history of the branch. Offline, the commits stay local and are pushed with the next command; until then `verify` and `claimset studies` report them as not pushed, and a confirmatory run is refused until its plan is pushed (L5). Configuration in `lab/config.json`: `{"record": {"remote": "origin", "branch": "claimset/<study>"}}`.

**Desk mode.** A short study (a one-day scan of forum threads, a document review) may have no remote to push to. `claimset setup --study NAME --title … --desk` keeps it on its study branch all the same: after every command the tool commits the study's folder, as above, and pushes nothing. Kept: the hash chain, the append-only logs, the rule that a plan precedes its test (L5 by order in the log), results from code and quotes from sources, and the clean checkout. Lost: anchoring. No receipt is made, so the times of events are the recording tool's clock, a confirmatory run is not refused for want of a push, the claims' `planned_at_anchor` is `none`, and the exported `lab_record` says the record was kept in desk mode. Configuration: `{"record": {"remote": null, "branch": "claimset/<study>", "mode": "desk"}}`. Running `claimset setup --study NAME --remote origin` later pushes the branch and anchors every command from then on; what was recorded before is anchored by that first push, not before.

**Receipts on a study branch.** The receipt of a push names the commit pushed, so that commit cannot hold it, and writing it into the checkout after the push would leave the checkout with an uncommitted change after every command. So:

- After a push, the tool keeps its receipt (`{seq, head_hash, service: "git_remote", receipt: {remote, branch, commit}, at, agents}`) in the checkout's git directory (`claimset-anchors-pending.jsonl` in the directory `git rev-parse --absolute-git-dir` names), which no commit and no `git status` sees.
- The next commit appends the kept receipts to `anchors.jsonl` and commits them with whatever else changed: the receipt of push n is in commit n+1. Receipts alone are not a change: a command that records nothing makes no commit, and pushing a commit already received adds no receipt.
- The receipt of the newest pushed commit is in no commit yet. In the checkout that pushed it, it is the receipt kept locally. In another checkout (a fresh clone, an agent's copy) it is derived: the remote-tracking branch `refs/remotes/<remote>/<branch>` names a commit the remote has; when that commit is in the checkout's history and no receipt names it, its receipt is made from the logs in that commit (the last event's `seq` and header hash, and each agent log's), with the commit's date as `at` and `"derived": true`. The next commit made in that checkout commits the derived receipt like a kept one.
- Every reader of the anchors (coverage of events and plans, L5, L14, `verify --remote`, export's `planned_at_anchor` and the pinned version of the exported lab record) reads the committed receipts, then the kept ones, then the derived one. A receipt is never trusted for more than it is: `verify --remote` checks every commit a receipt names against the remote branch.
- A command that succeeds leaves the study checkout clean: nothing it wrote is uncommitted.

**Heads of a receipt.** A receipt says what the commit it names holds, so its `seq` and `head_hash`, and each agent log's in `agents`, are read from that commit (the last event of each log in it, as `git show <commit>:lab/agents/<actor>.jsonl` gives it), never from the working tree. When several writers share one lab (a human and agents with their own agent logs, §3.5), another writer may append between the commit and the push; its event is in the working tree but not in the commit, and is received with the commit that holds it.

Tools before v0.15 read the heads from the working tree after the commit, so a receipt made in that race can name an event its commit lacks. Records are append-only and such a receipt is not rewritten. `verify --remote` recognises it: when the event a receipt names is absent from the receipt's commit but a later commit of the same branch holds it at that `seq` with the same header hash, the event existed when the receipt was written and was committed afterwards, and nothing was removed. It is reported as a warning naming the race, the receipt's commit and the later commit; the record verifies. Any other mismatch remains an L14 error.

**Records from before v0.15.** Earlier tools wrote the receipt of each push into `anchors.jsonl` after the push, so a study checkout holds that line uncommitted. Before any command that writes, the tool commits it on its own (`claimset lab: commit anchor receipts (lab record v0.15)`), and the command's push sends it to the remote; `claimset lab anchor` does the same when there is nothing else to record. Receipts already committed are read as before.

**Without a study branch** (records outside the study layout, or before v0.7), the head is recorded by pushing the lab's logs to a dedicated anchor branch of a git remote, as follows. The branch is `claimset-lab/<study>` unless the configuration names another (`claimset-lab` for a record without a study). A relocation keeps the branch the record was anchored on: the tool writes it into the configuration. Anchor commits hold the logs at their paths when they were made; remote verification looks for the main log at its current path and, in commits made before a relocation, at the paths it had before. When such a record is adopted onto a study branch, its earlier receipts keep naming the anchor branch they were pushed to, and are checked there.

- **Configuration** is kept in `lab/config.json`: `{"anchor": {"service": "git_remote", "remote": "origin", "branch": "claimset-lab", "every": "plan"}}`. `every` is `plan` (default) or `event`.
- **What is committed:** `lab.jsonl`, `anchors.jsonl` and the files in `agents/`, at their paths in the repository. The commit is made on the anchor branch without touching the researcher's working tree or current branch. Run outputs are not committed; they are covered by the hashes in the log.
- **Order:** before committing, the tool checks that each log already on the remote branch (main and agent logs) is a prefix of the local one. If it is not, the local log has been rewritten since the last anchor; the tool refuses to anchor and reports it.
- **Pushing** never forces. A rejected push means the remote branch has changed in a way the tool did not make, and is reported.
- **Receipt:** `{remote, branch, commit}` recorded in the `anchors.jsonl` entry, which itself is committed with the next anchor. (This mode writes the receipt into `anchors.jsonl` in the working tree, which is the researcher's own checkout, not a study checkout.)
- **Protection of the branch:** to make the remote copy append-only, protect the branch on the host so that force-pushes and deletion are refused, and give the agent credentials that can push but cannot change branch protection. This turns detection into prevention.
- **Several working copies:** when agents work in their own clones (§3.5), each copy anchors to the same branch. The commit starts from the branch as it is on the remote: a local log that extends its anchored copy replaces it; a log that is behind (another copy has added to it) is kept as anchored; a log that differs is refused. `anchors.jsonl` on the branch holds the receipts of all copies. In the repository, `lab/.gitattributes` (written by `init`) marks `anchors.jsonl` with `merge=union`, so merging the copies' branches combines their receipts without conflicts; agent logs never conflict because each has its own file.
- **Checking:** `verify --remote` fetches the branch and checks that each local log agrees with its copy there (a local log that is behind is reported as a note, not an error), that each anchor's commit is on the branch its receipt names, and that it holds every anchored log as it was at that anchor.

## 8. Publication and redaction

By default the whole lab record is published with the claimset, as an artefact of kind `lab_record`, together with run outputs. Private sources (§5.20) are not: their events (metadata and hashes) are published, their files are not, and are never committed.

Individual events can be withheld. A withheld event keeps its header and replaces its body with:

`{"withheld": true, "reason": …, "comment": "…"}`, where `reason` is an availability reason (claimset §3.10).

Withholding hides the body only: the header, including the event's type, actor and corrections, is still checked against the rules. `merge` events are never withheld.

The header still carries the original `content_hash`, so the chain verifies and the platform's audit agents can check the original if it is provided to them. Run output files can be withheld the same way, keeping their hashes; a withheld run withholds its results file. Withheld events lower the verifiability of the claims that depend on them (claimset §5).

## 9. Export to a claimset

`export` produces a **draft** claimset submission from the record, and a **completion list**: the decisions and wording the draft still needs. The claimset-submit workflow then completes it (principal claims, wording, scope, guarantor and licence). The draft holds only what the record states. Where a field needs a judgement the record cannot supply, the draft uses the neutral default given below, or leaves the field out, and the completion list says so. The completion list is kept separate from the draft, because a claimset never contains instructions (claimset §1).

**Preconditions.** `export` refuses, and says why, unless:
- the record verifies (§6);
- no agent log is unmerged (§3.5);
- every decided plan has a verdict recorded for each hypothesis it names (§5.7.4).

Hypotheses without a final status are counted as open; they are not forced closed.

**Mapping.** The latest correction of each event is used throughout. A hypothesis's **final status** is its last `status` event, a correction standing in its original's place: correcting an earlier status does not make it the latest. An actor's events are those written under its ID or any correction of it. Withheld content (§8) is never guessed: a withheld event is left out of the draft, or the fields it would supply are, and the completion list names it.

| Lab record | Claimset |
|---|---|
| `init` | `study.title` (the working title). The claimset is native: `study.origin` is the platform's (claimset §2.2) |
| `actor`, agent | contributor of type `agent` with its models (each model defined once in `models`, `accessed` the date of the earliest event by an agent using it), `name`, `system`, `label`, `record_source`, `run_period` (dates of its first and last events) and `tools: [code_execution]` if it ran commands. Position `author` if it wrote any event other than `actor` and `check`; otherwise `contributor`, with AI task `review` |
| `actor`, human or organisation | contributor with `name` and `orcid`, position `contributor`. Who is supervisor and guarantor is decided by people (completion list) |
| the events each actor wrote, or that were written on a person's behalf (`on_behalf_of`) | the contributor's `credit_roles` (**Credit**, below) |
| a verdict on a planned test (§5.7.4) | except under formal plans (below): a claim per decided plan and hypothesis it names, in the order of the hypotheses and then the plans: `statement` and `about` from the hypothesis as it stood when the plan was written, `hypothesis: {lab_event, outcome}` (`lab_event` is that version's ID, `outcome` the verdict), `type: formal` when the plan's rule for the hypothesis has framework `formal` (errata 2026-12-10), otherwise the default `type: descriptive`, `novelty: no_prior_found` (in records begun under v0.25 or later, only once EntryLib was searched for it, L43; **EntryLib**, below), `provenance: author_stated`. The claim's `role` follows from `study.contributions` and the claims resting on it (claimset §2.2) |
| `term` | a definition (`D1`, `D2`, … in record order, each correction chain once, its latest version) with `term`, `kind`, `definition`, `source` (as text: the completion list asks for it to become an entry of `references`) and `broader`. Term marks and term IDs in statements, `about` and `setup` are replaced by the definition IDs |
| `term` whose `source` captured a definition of an entry (§5.20, from v0.25) | no definition: an entry of `cited_definitions`, as captured (claimset §3.15). Its marks become the cited definition's label (`[[2026.000013@v6#D5:MASE]]`), and an `about` slot naming it its versioned ID |
| `source` that captured a claim of an entry (§5.20, from v0.25), named as a premise by a final status or as a hypothesis's `basis.ref` | an entry of `cited_claims`, as captured; the claim's `depends_on` names it (a premise), or its `basis.ref` gives its versioned ID. With no run behind the status, the claim's support is an `argument` as for premises (below), whose warrant has no premises of its own when every premise is cited. Such a source is not data: no artefact and no `references` entry. A `basis.ref` that names a claim of an entry by its versioned ID alone is listed in `cited_claims` by its target, and the completion list asks for its words (`claimset search --cite`) |
| `hypothesis` named by no decided plan, with final status `supported`, `not_supported` or `inconclusive` | an exploratory claim, the same way, from the latest version of the hypothesis and its final status |
| `hypothesis` otherwise | not a claim; counted in `study.exploration` |
| a `decision` with `statement` (§5.11, as amended on 2026-12-19), its latest version | a claim of type `prescriptive` (claimset v0.51 §3.3.1, as amended on 2026-12-19), after the claims of hypotheses: `statement`, `alternatives` as recorded, and support for what the choice rests on, from its `basis.ref` and `premises`: a captured claim of an entry, or a versioned claim ID, an entry of `cited_claims` that the claim's `depends_on` names; a hypothesis, `depends_on` naming its claim; a captured work, a DOI, or a work an extract `for` it quotes, a `cited` support entry (with the extract, review extension). Its support also has an `argument` whose warrant's text is the decision's `text` (the reason for the choice, `reasoning: deductive`, to be checked) and whose premises are the claim's own claims it depends on. An extract `against` it gives an entry of the claim's `contested_by` (review 0.3). Its novelty is left to the authors, and the completion list asks for it: `synthesis` when the works it cites state the choice for this case, otherwise after a search of EntryLib |
| a hypothesis whose claim an extract supports (review extension, §5.22) | the claim's novelty is `synthesis` (claimset v0.43): it states what the quoted work establishes (amended on 2026-11-14) |
| a hypothesis whose final status rests only on premises (below) whose claims are syntheses | a claim labelled `synthesis` too, with a completion item asking whether its rule goes beyond what those works state, which would make it an `extension` of the work it carries further (amended on 2026-11-14) |
| hypotheses that a final status names as evidence (premises, §5.5) | `depends_on` of the claim, naming the premises' claims. When no run lies behind the status, the claim's support is an `argument`: a warrant (`reasoning: deductive`, to be checked) whose text is the status's rationale and whose premises are those claims. A claim resting on runs and on no premise gets a completion item asking what earlier work it relies on (amended on 2026-11-13) |
| the runs behind a verdict or final status | one evidence object per claim, from the runs the status names as evidence, directly or through their results: `lab_runs`, `tables`, `results`, `artefacts`, `execution` (`code_version` when the runs share one), `setup` (the setups of the plans the runs name, merged by role), default `profile: quant`, `design: other`, `availability: public`. **Which results:** when the status names results, those and the ones the test's quantities bind; when it names only runs, every result of those runs. **Tables** (claimset §3.4, *Tables are the standard form*): the results are grouped by the condition keys that identify the compared units (every key but those shared by all the group's results and those that set a variable apart: a nominal level, a subset, a statistic, a bound, a quantile); each group is a table whose rows are the distinct values of those keys, whose columns are the variables (the term's definition ID when a term of kind `variable` has that name) with the remaining keys as column conditions, and whose conditions are the shared keys. Results from several runs that would fill the same cell gain the row label `run`. Values are rounded to four significant digits, except those a test quantity binds. **Large tables** (as amended on 2026-11-20 and 2026-12-19): a table of more than ten rows is held in a file (claimset §3.4, *Tables held in a file*): its rows are written to `files/<claimset>.<evidence>.<table>.csv` beside the claimset (`files/half-moments.E23.T2.csv`), listed as an artefact of kind `data` with its columns and checksum, and the table gives `rows_file` and `n_rows` in place of `rows`; a planned estimate's table estimands bind it as before. **Parts and single results** (as amended on 2026-12-19): an observation's interval, `n` and symmetric uncertainty are cells of columns with `field` beside its value's column (claimset §3.4); groups of one observation are gathered into one table of a single row whose columns are their variables and conditions, when the evidence would otherwise have more than five result entries. **Results** remain for observations a cell cannot hold (read off a figure, with extension blocks, an uncertainty a column cannot hold, or a value that is not a number, text or a boolean). **The CSV:** every result of the record that is not withheld, at full precision, is written to `files/<claimset>.results.csv` beside the claimset (`lab_result`, `run`, `quantity`, `conditions` as JSON, `value` as JSON), listed as an artefact of kind `data` with its columns and checksum, and named by each evidence object and table. The claim's support is `empirical_quant` pointing to the evidence and to the rows holding the results its status names and those its test's quantities bind, or to the evidence's tables and results when it names only runs. An extension may say otherwise for runs it concerns: runs that read codings give qualitative evidence (qualitative §2.7) |
| `plan` | an item of the claimset's `plans` (claimset §3.3.3, *Plans*), `G1`, `G2`, … in the order of the claims that name it and then of `not_claimed`, with `planned_at`, `planned_at_anchor` (below) and `test`; each claim of its verdicts names it in `plan`, and a claim whose plan has a `test` is confirmatory. `test` is the plan's decision rule as written before the run: `framework`, `parameters`, `quantities` (each with `variable`), `supported`, `not_supported`, `runs`, `lab_plan` (the plan's ID), `flags` (§5.7.5, the core's) and `addresses` (§5.7.7). A plan with `rules` (§5.7.2) writes in `test` what its hypotheses share, and each claim gives its hypothesis's own rules in `rules`: `supported`, `not_supported`, and the framework and parameters where they differ from the plan's; the claim's test is read with only the quantities its rules use. Records of every version are exported so; a claimset of v0.47 copied the plan onto each claim |
| `deviation` | a limitation affecting the claim: `category: deviation`, `impact: could_bias_magnitude`, `mitigation: none`, statement naming the run, the plan, what differed and why. It makes the claim's planning `confirmatory_with_deviations` (claimset §3.3.3) |
| `assumption` | assumption claim (without novelty) with `assumption_category` and `check` (none for an axiom, untestable by its category); `check_evidence` when it names a run or result used in an evidence object |
| `check` | a `checks` entry on the claim whose hypothesis, final status, or evidence run or result it targets. A check by an actor exported as an author is not exported (claimset rule 39) and is named in the completion list |
| `artefact` | artefact with `kind`, `uri` (the path or URI), `version` (the hash), `licence`, `description` |
| `source` | artefact of kind `data` after the `artefact` events, with `version` (the original's hash) and a `description` naming the source, its method, when it was retrieved and recorded, and, for content written by others, its terms. Private: `uri` is the source's address, `availability: {level: author_only, reason: legal, content_hash}` (the completion list asks to confirm the level and reason), and the file is not packaged. Public: `uri` is the file's path, `availability: public`. `licence` is the source's own licence, never the claimset's. Content written by others with an address is also a cited work: a `references` entry `{target: uri, id_type: url, archive_uri}` that the artefact names in `reference` (the completion list asks for `archive_uri` when the source has none) |
| `extension` and blocks | `extensions` of the claimset declares each extension the draft uses, at the version the record declared, or, when the claimset's version retires it (claimset rule 129), at the version that replaces it, its blocks written as that version writes them (amended on 2026-12-08); each event's block goes into the claimset object the event becomes (a term's to its definition, a result's to its observation, a source's or artefact's to its artefact, a hypothesis's to its claim). An extension's own events and flags are exported as its specification says |
| the whole record | artefact of kind `lab_record`: `uri` (for a repository on GitHub, GitLab, Codeberg or another Gitea or Forgejo host, or Bitbucket, whose last event is anchored by a git commit, the log in that commit; otherwise the repository URI from `init` followed by the log's path, and the completion list asks for a fixed URI, or the path alone), `version` (the hash of `lab.jsonl`), `availability: public`, `withheld_events`, and a `description` that names, from the record and the tool, the version of this specification the record was begun under (`init.lab_spec_version`), the date it was begun and the version of the tool that exported it; referenced from `study.exploration.lab_record`; kept in desk mode, the description says so |

**Formal tests** (amended on 2026-11-17). For each hypothesis of the claimset with verdicts under plans whose rule for it has framework `formal` (§5.7.4): unless a status of the hypothesis (not superseded) is `revised` or `abandoned`, its latest formal verdict, by position in the log, becomes its claim, as above, but with `statement` and `about` from the latest version of the hypothesis written before that verdict, and naming that verdict's plan. Every other formal verdict of the hypothesis is not a claim; it is listed in `study.exploration.not_claimed` as `{lab_event, plan, outcome, because, into, why}`: `lab_event` the hypothesis version its plan decided, `plan` the item of `plans` of its plan (a plan that decides no claim is listed there with its `lab_plan` alone), `outcome` the verdict, `because` `reworded` (a later formal verdict of the same hypothesis is its claim), `revised` or `abandoned`, `into` the claim it went into (for `reworded`, the hypothesis's claim; for `revised`, the claim of the hypothesis the status names in `revised_to`, following further revisions, if it has one; else absent), and `why` the rationale of the status (`revised`, `abandoned`), or, for `reworded`, a sentence naming the plan whose verdict is the claim's, followed by the verdict's own rationale. Every formal verdict is counted among the study's tests (claimset §3.1.1: they are counted from the claims and `not_claimed`).

**Void plans** (amended on 2026-11-20). A plan made void by a decision (§5.7.4, L37) gives no claim: neither its verdicts nor, for an estimation plan, its estimate. Each of its verdicts is listed in `study.exploration.not_claimed` (claimset §3.1.1) as `{lab_event, plan, outcome, because, into, runs, why}`, `plan` naming the void plan's item of `plans`, which gives `test: {lab_plan}` or, for an estimation plan, `estimate: {lab_plan}`, with `lab_event` the hypothesis version, `outcome` the verdict and `into` the claim of the same hypothesis's verdict under the repeat; a void estimation plan is listed once, with `lab_event` its question, no `outcome`, and `into` the repeat's estimate claim. `because` is `defective`, `runs` the void plan's deciding runs, and `why` the decision's text followed by the deviations' text and, when the repeat reworded the analysis (`analysis_reworded`), both analysis texts, each with its plan, so a reader can compare them. When the repeat is itself void, `into` follows it to the plan that is not. The repeat's claims carry a limitation (`category: deviation`, `impact: could_bias_magnitude`, `mitigation: partial`, which makes them `confirmatory_with_deviations`) naming the void plan, its defect and the repeat, and saying that the repeat was planned after the void runs and before its own; the completion list asks the authors to say what the void runs could have shown them. Void verdicts are counted among the tests, and void runs in `runs`. A plan made void before it was decided (§5.7.4; as amended on 2026-12-10) gives the deciding runs it made in `runs`; when none of them wrote a result, the repeat's claims carry instead a limitation with `mitigation: addressed` (its `mitigation_evidence` the evidence of the claim) saying that the void plan's run failed without writing a result and that no run of it had written one when the repeat was planned, and the completion list does not ask what the void runs could have shown.

**Moved results** (as amended on 2026-12-10). A hypothesis that a decision moves to another study (§5.7.4, L46) gives no claim from its formal verdicts. Each is listed in `study.exploration.not_claimed` (claimset §3.1.1) as `{lab_event, plan, outcome, because, into, why}`, with `because` `moved`, `into` the versioned global ID of the claim the decision's source captured, and `why` the decision's text; that claim is listed in `cited_claims` with its words as published. A claim whose status cites the moved hypothesis as a premise (§5.5) depends on that cited claim (`depends_on`). The verdicts are counted among the tests. A verdict of the hypothesis under a plan whose rule for it is not formal is exported as before.

**Spent hold-outs** (as amended on 2026-12-10). A claim whose status cites exploratory runs that read a spent hold-out (§5.3) carries a limitation (`category: other`, `impact: reduces_transferability`, `mitigation: none`) naming the runs, the file, the question that held it out, and the plans and hypotheses it was the test set of, and saying that the claim was found on data already used to test them: comparable with their results, but confirming nothing, and to be tested on new data.

**Claimsets.** With `claimset` events (`paper` events in records begun before v0.24), export makes one claimset at a time: `--claimset NAME`, or the only one. It exports the hypotheses of the study's questions only. `study.lab_study` is the study's name; the exploration summary lists the study's questions (`stages`) and counts its hypotheses, and `covers` gives the whole lab's counts (`lab`) and the other claimsets with their questions (`other_claimsets`), so readers see what the claimset does not report (claimset §3.1.1). Runs are not tied to questions and are counted for the whole lab. Assumptions are exported from the whole record, and the completion list asks for those no claim of the claimset rests on to be removed. The draft is written to `claimset/<study>/<claimset>.claimset.json` unless another file is named.

**Planned estimates.** Each decided estimation plan of the study's questions becomes a claim, after the claims of verdicts and hypotheses: a planned estimate (claimset §3.3.3), naming its plan, an item of `plans` with `planned_at` and `planned_at_anchor` as for a verdict, and `estimate` with the plan's `estimands`, `runs`, `lab_plan`, the core's `flags` (§5.7.5) and `not_obtained` (the estimands that bind no result with a number). Its evidence is that of the deciding runs, its support cites the rows its estimands bind, and the values they bind keep their precision. The statement is drafted from the values ("Under plan PL3, mean MASE (method SES) was 0.912; …"), and the completion list asks for it to be rewritten as a sentence a reader understands alone, with each value, its uncertainty and its scope. A deviation recorded for the plan and a deciding run becomes a limitation, as for a verdict. Records begun before v0.22 have no estimation plans.

**Credit.** Each contributor, person or agent, is credited for the events written by them or on their behalf (an approval or a check with `on_behalf_of` is the person's), in every record, by the CRediT roles (claimset §3.11) these events show:

| Events written | CRediT role |
|---|---|
| `question`, `hypothesis` | `conceptualization` |
| `plan`, `term`, `assumption` | `methodology` |
| `run` | `formal_analysis` |
| `source`, an `artefact` of kind `data` | `data_curation` |
| `coding` (qualitative extension) | `investigation` |
| `check` | `validation` |
| `approval` | `supervision` |

The roles are listed in that order, each once. People write the claimset, so `writing_original_draft` and the other roles no event shows are left to them; the completion list asks each person to confirm their roles and add those. Contributors are listed in the order their actors were registered: the owner's first, then each contributor's as their logs were merged. A person registered with an ORCID iD is exported with it; a person registered with a GitHub account alone is exported by name, and the completion list asks for their ORCID iD, which a claimset records for people (claimset §3.11).

**Planning label of an exported claim.** Export writes no `planning`: the platform derives it from what export writes (claimset §3.3.3). A claim from a verdict names a plan with a `test` and is `confirmatory`, or `confirmatory_with_deviations` if a deviation is recorded for the plan and one of its deciding runs (its limitation of category `deviation`). The plan's `planned_at` is the `at` of the plan version that decides the plan (the one its first deciding run names in `plan_version`), and `planned_at_anchor` is the service of the earliest anchor that covers that plan version and was made before the first deciding run started, or `none`. A claim from a hypothesis named by no decided plan is `exploratory`. Such a claim, in a record begun under v0.5 or later (from the amendment of 2026-12-02):

- names its exploration's plan when every run its status cites names one plan of kind `exploratory`, recorded before the first of them: an item of `plans` with `exploration: {lab_plan}`, the plan version the first run saw, `planned_at` its `at`, and `planned_at_anchor` the service of the earliest anchor that covers it and was made before that run started, or `none`. A cited run outside that plan, or under another, leaves `exploration` out: not every try was designed.
- records that its planning changed when a `confirmatory` plan named the hypothesis but decided nothing (§5.7.2): `planning_changed: {from: confirmatory, reason}`, the reason naming the earliest such plan and whether no run, or too few, were made under it.

**Exploration summary.** `stages` lists the questions, each correction chain once (below); `hypotheses` counts hypotheses by final status, each correction chain once, with `open` for those without one, and `from_exploration` those whose latest version exploration suggested (claimset §3.1.1): its `basis.kind` is `exploration`, or, with no basis, its `origin` is `from_exploration`; `runs` counts all run events by label, and `failed` those whose exit status is not `success`. No total is written, and no count of tests: claimset v0.48 derives them (§3.1.1), the tests one per decided plan and hypothesis it names, from the claims and `not_claimed`.

**Stages** (from v0.25; the stage and basis in records begun under v0.25 or later). The stage is the question's, written once in the exploration summary; a claim gives none of its own. A claim whose hypothesis has a `basis` gives it as `hypothesis.basis`, unchanged except that a `ref` naming an event of the record stays a record ID, and that a basis of kind `review` is written without its `ref`: the comment is the test's `addresses`, from the plan (claimset §3.3.3). The completion list names a `ref` of such a basis that the plan does not address. The exploration summary gives `stages`: for each question it covers, its ID; in records begun under v0.25 or later, also its stage, `since` (the time of its `stage` event, or of the question's first version for one that never moved) and, for a question in confirmation, `since_anchor`, the service of the earliest anchor that covers the stage event (or `none`), as `planned_at_anchor` is found for a plan. A withheld question is listed by its ID alone. A decided plan's `exploration_data_reused` flag goes into its `test.flags` like every flag (§5.7.5).

**Results obtained before** (from v0.26). A claim whose hypothesis's basis has `obtained`, in the latest version of the hypothesis (§4.3: a basis corrected after the plan counts), gets a relation to the result its `ref` names (claimset §3.7), with a `note` that says what the claim does with it:

| `obtained` | hypothesis | relation | note |
|---|---|---|---|
| `true` | `supported` or `inconclusive` | `replicates` | "The result this claim re-derives, obtained before the study." (a formal claim); "The result this claim tests again on new data, obtained before the study." (any other) |
| `true` | `not_supported` | `fails_to_replicate` | "The result this claim fails to re-derive, …"; "The result this claim tests again on new data and does not find, …" |
| `"special_case"` | `supported` | `extends` | "An earlier result that this claim contains as a special case and re-derives." (formal); "… and states under wider conditions." (any other) |
| `"special_case"` | other | none: the completion list asks the author to relate the claim to the result if it bears on it (`qualifies`, when it shows where the result stops holding) | |

A captured claim of an entry, or a claim named by its versioned ID, is the relation's `target` (`id_type: claimset`); a DOI is a `doi` target; a captured work is named by its reference. A captured work that has none, the authors' own unpublished work captured with `--own` (from v0.26 as amended on 2026-12-10), gets one: an unpublished work cited as printed (claimset §3.13, `id_type: reference`), written from the capture's author (when given as written, not a pseudonym), year and title, and "Unpublished"; the completion list asks the author to write it as they would print it. Its artefact, listed with the copy's hash and not packaged when the capture is private, names the reference, and the relation to the authors' own work is `self`. The relation gives the claim's novelty (claimset §3.7), so export writes none, and the claim needs no search of EntryLib (L43). `obtained` itself is not written in the claimset: the relation says it. The plan's `obtained_data_reused` flag goes into its `test.flags`.

**Defaults the completion list always names:** `study.licence` and the guarantor (asked of the responsible human), `study.contributions` and principal roles, `study.autonomy` (exported as `unknown`), claim types, statements of negative results (to say plainly what was not found), scopes, evidence profiles and descriptions, links from claims to assumptions, an `about` for each claim whose hypothesis has none and a `setup` for each evidence object whose plans have none, and the **definitions**, exported from the record's terms: missing ones are added, and the definition of each method or model of the study's own that a planned test compares gives every equation that defines it, as the code of the runs implements it, and is checked against that code (the runs' code versions are in each evidence's `execution`); a variant gives its own equations in full (claimset §3.2, warning 26). The supervisor's approval of the completed claimset covers its definitions as well as its claims.

**EntryLib** (from v0.25). In records begun under v0.25 or later, a claim whose hypothesis holds no search of EntryLib (L43), and every planned estimate, is exported without `novelty`, and the completion list asks for the search. `claimset lab export` then searches EntryLib itself, for every claim (assumptions aside) the claims close to its statement, and for every definition the definitions entries publish with the same term; what is already cited, and the claimset's own entry, are left out. What it finds joins the completion list: cite what the claimset rests on or states again (`cited_claims` with `depends_on`, `cited_definitions`), or relate to it and say how the claimset's claim or definition differs. A claim without a search and with nothing close is labelled `no_prior_found`: the search has now been made. When EntryLib cannot be reached the export goes on, and the completion list asks for a search by hand. `claimset preview` lists the same before a claimset is submitted, without changing it. `$CLAIMSET_SEARCH=off` turns these searches off.

**Negative results** are exported as claims in the same claimset: the statement says what was not found, under what scope, and `hypothesis.outcome` is `not_supported`.

## 10. Tool commands (informative)

The reference tool is part of the `claimset` package. Indicative commands:

| Command | Effect |
|---|---|
| `claimset setup --study NAME --title …` (or `claimset lab init --study NAME --title …`) | creates the study branch `claimset/NAME` with its lab, checks it out at `claimset/NAME/`, and adds the ignore lines (§3, §3.3) |
| `claimset setup` | in a fresh clone: checks out every study branch of the remote |
| `claimset setup --study NAME --adopt --by AC2` | moves a study committed on the code branch onto its own branch (§3.4) |
| `claimset setup --study NAME --title … --desk` | creates a study kept in desk mode, without a remote (§7.1); `--remote origin` later starts anchoring it |
| `claimset setup --ci` | writes the GitHub check that keeps study records out of pull requests (§4.5) |
| `claimset studies` | the studies of the repository: events, open hypotheses, pending plans, commits not pushed, and each study's next step |
| `claimset lab claimset NAME --questions Q1 Q2` | records a claimset and the questions it reports (§5.17) |
| `claimset lab move [--to DIR] [--study NAME] [--also OLD=NEW …]` | moves the lab (default `claimset/<study>/lab`) and other files, and records the relocation (§3.4) |
| `claimset lab actor --kind agent\|human\|organisation --name … [--orcid …] [--model …] [--label …] [--words "…" [--given-at T] [--channel …]]` | registers an actor: an agent itself, a person themselves, or an agent a person with their words (§5.2) |
| `claimset lab question` / `hypothesis` / `assume` / `note` | writes the corresponding event |
| `claimset lab question` / `term` / `hypothesis` / `assume` / `plan` … `--draft NAME` | adds the event to the draft NAME instead of the record, checked as if recorded; with `--supersedes` naming a drafted event, replaces it (§3.6) |
| `claimset lab draft list` / `show NAME` / `check NAME` / `drop NAME ID` / `discard NAME` | the drafts of the study; one draft, for the supervisor; its check against the record as it now is; removes a drafted event; removes the draft (§3.6) |
| `claimset lab draft record NAME --by AC1 [--on-behalf-of AC2 --words "…" --given-at T --channel conversation]` | writes the agreed draft to the record, then the supervisor's approval of each plan that requires one (§3.6) |
| `claimset lab term MASE --kind variable --definition "…" [--source …]` | records a term (§5.19); the tool searches EntryLib for definitions of it and records the search (`search`, L43) |
| `claimset lab term MASE --kind variable --source SR5` | records a term as a definition of an entry the study captured (§5.19, §5.20): no definition of its own |
| `claimset lab extension NAME [--version V]` | declares an extension of the claimset format (§5.22); commands that need one declare it themselves |
| `claimset lab term "arrange for ensemble" --kind concept --definition "…" --include "…" [--exclude "…"] [--example "…"] [--broader TM3]` | records a code of the codebook (qualitative extension §2.1) |
| `claimset lab code SR1 --codes TM4 [TM7 …] [--excerpt "the words"] [--unit post] [--pass 1] [--memo "…"]` | records a coding (qualitative extension §2.2); `--supersedes CD3` recodes, `--supersedes CD3 --withdraw` withdraws; `claimset lab code SR6 --none` records a source read with no code applying |
| `claimset lab count --plan PL1` | the deciding run of a plan decided by counts (qualitative extension §2.4); `claimset lab count --codes TM4 [--distinct-by year] [--where pass=1]` counts for exploration |
| `claimset lab question "…" --stage exploration\|confirmation [--holdout FILE …]` | a question, in the stage it begins in (§5.3; from v0.25, default `exploration`), with the data it holds out of its exploration |
| `claimset lab stage Q2 [--summary "…"] --on-behalf-of AC2 --words "…" [--given-at T] [--channel conversation]` | moves a question to confirmation, with the supervisor's word (§5.23) |
| `claimset lab hypothesis "…" --question Q2 --basis literature --basis-ref SR4 [--basis-text "…"] [--obtained [special_case]]` | a hypothesis with what it rests on (§5.4; required for a question in confirmation, L40); the tool searches EntryLib for claims close to it, shows them and records the search (`search`, L43) |
| `claimset lab hypothesis "…" --searched-by-hand "<words>" [--found ID …]` (also on `term`) | records a person's own search of EntryLib instead of the tool's (§5.4, L43) |
| `claimset lab hypothesis "…" --question Q1 --basis exploration --prompted-by RS4` (records begun before v0.25: `--from-exploration --prompted-by RS4`), or `… --independence "…"` | a hypothesis written after runs (L31) |
| `claimset lab hypothesis "[[TM1:M]] has lower [[TM3:MASE]] than [[TM2:N]]." --question Q1 --subject TM1 --relation "has lower error than" --object TM3 --comparator TM2 --condition TM4` | a hypothesis with its atom (§5.4) |
| `claimset lab status H3 supported --evidence RS12 RS13 --why "…" [--plan PL2] [--rule supported]` | status change, with L6, L7 and L17 checked |
| `claimset lab moved H1=SR9 H2=SR10 --why "…" [--on-behalf-of AC2 --words "…" --given-at …]` | lists results proved in the record as moved to another study, whose entry states them: each hypothesis with the source that captured that entry's claim (`capture --cite`); the claimset cites those claims instead of stating the results (§5.7.4, *Moved results*), with L46 checked |
| `claimset lab void PL2 --repeated-by PL3 --defect DV1 DV2 --why "…" [--analysis-reworded] [--on-behalf-of AC2 --words "…" --given-at …]` | makes a decided plan void, or one whose deciding run failed without writing a result, repeated by a later plan (§5.7.4, *Void plans*), with L37 checked; inside an agent harness, as the person's word recorded on their behalf; `--analysis-reworded` when the repeat's analysis says the same steps in other words and the person has read both |
| `claimset lab plan --repeat-of PL2 --design "…"` | a repeat of a decided plan, or of one whose deciding run failed without writing a result: its hypotheses or question and estimands, analysis, decision rule, runs, data, holdout, exclusions and diagnostics are copied from the version its first deciding run names; the design (and setup and choices) are given anew |
| `claimset lab verdict PL2` | the verdict a decided plan's rule gives, with the value bound to each quantity (§5.7.3); for an estimation plan, the value each estimand binds (§5.7.8) |
| `claimset lab next` | the steps still open, each with its command; every writing command, and `claimset setup`, ends with the next one. The first asks the person who supervises the research question, then the kind of study |
| `claimset lab plan --kind confirmatory --hypotheses H1 --design … --analysis … --framework frequentist --parameter alpha=0.05 … --quantity p="…" (or p=RN4.3, §5.7.3) --supported "p < alpha" --not-supported "…" [--runs N] [--decision FILE] [--new-data "…"] [--exclusion name="rule"] [--studied TM1 TM2 --cases TM4 --procedure TM5 --lens TM3]` | writes a plan with its decision rule (§5.7.1) and anchors it; warns as in §5.7.6 |
| `claimset lab plan … --choice "measure|RMSSE|good-practice|study-planning/prediction/evaluation#mean-forecasts" --choice "significance level|0.05|supervisor"` | records where each choice of the design came from (§5.7, `choices`) |
| `claimset guide study-planning/prediction/evaluation#mean-forecasts` | prints the entry of EntryLib's good practice for planning a study that a `good-practice` choice cites, read from the guides' repository, https://github.com/entrylib/study-planning, and kept for an hour (`study-planning` lists the guides, `study-planning/GUIDE` prints one) |
| `claimset lab plan --kind estimation --question Q1 --design … --analysis … --estimand mase='{"variable": "mean MASE", "conditions": {"method": "SES"}}' [--diagnostic "convergence failures"] [--requires-approval]` | an estimation plan (§5.7.8); `--diagnostic` also on confirmatory plans |
| `claimset lab plan --kind confirmatory --hypotheses H1 H2 … --quantity s="…" --quantity n="…" --supported "H1: s < threshold" --not-supported "H1: s >= threshold" --supported "H2: n > ui" --not-supported "H2: n <= ui"` | a plan whose hypotheses have rules of their own (§5.7.1): a rule prefixed with a hypothesis ID is that hypothesis's; repeat for each |
| `claimset lab plan --kind confirmatory --hypotheses H9 --comment doi:…@v1/RV1.c6 --review RV1.json --analysis "…"` | writes a plan that runs a review comment's resolution test: the decision rule is the comment's current test and `addresses` names the comment (§5.7.7); `--design` defaults to the test's procedure |
| `claimset lab approve PL2 --by AC1` | approval by the human, who runs the command |
| `claimset lab approve PL2 --by AC2 --on-behalf-of AC1 --words "Yes, go ahead with PL2." [--given-at …] [--channel conversation]` | approval recorded by an agent on the human's behalf, with their words (§5.8) |
| `claimset lab run [--plan PL2] [--exploratory \| --rehearse] [--param k=v] [--seed N] [--data FILE] -- <command>` | runs the command and records the `run`, with its results file (§5.9.1); in records begun before v0.23, also `result` events. Before a confirmatory run it says which deciding run of the plan this is, and which runs already count (§5.7.2). With `--rehearse` (as amended on 2026-12-10), an exploratory run under the plan, checked as if it were a deciding run (§5.7.2, *Rehearsals*) |
| `claimset lab capture --cite entrylib:2026.000013@v6#C4 [--name "…" --statement "…"]` (a definition: `…#D5 [--term "…" --definition "…" --symbol … --short …]`) | captures a claim or definition of an entry, fetched from the version the ID names, or as given without the network (§5.20, L42) |
| `claimset lab protocol --question Q1 --source "EntryLib (by the tool)" --source "<engine> (by AC2)" --include "…"`, then `claimset lab search --in "<engine>" --query "…" --results N` | before exploring a question, or, if the person who supervises prefers, when it moves to confirmation (as amended on 2026-12-10; the tool asks again then): who searches the wider literature, and each search run (review extension §2; `claimset lab next` asks it) |
| `claimset lab capture FILE --uri URL [--retrieved-at T] [--method saved\|browser] [--title …] [--venue …] [--published-at D] [--author HANDLE [--author-as-given]] [--private\|--public] [--own] [--licence SPDX \| --terms "…"] [--archive-uri URL] [--text FILE]` | records a source the researcher saved (§5.20); `--fetch --uri URL` instead has the tool fetch a public page; `claimset lab capture --supersedes SR1 --archive-uri URL` (no file) corrects what was recorded about it |
| `claimset lab quote SR1 "the words"` | checks that the words are in the source's text and prints their locator (§5.20) |
| `claimset lab decide` / `deviate` / `check` / `artefact` | writes the corresponding event; `claimset lab decide "why" --statement "the choice" --basis literature --basis-ref SR3 [--alternative "option\|reason" …] [--premise SR5 H2 …]` records a design choice (§5.11, as amended on 2026-12-19) |
| `claimset lab summary` | current state: open questions, hypotheses by status, pending plans, recent decisions; for an actor with an open agent log, what that agent sees |
| `claimset lab show H3` | one event, with corrections resolved |
| `claimset lab list [--type hypothesis] [--last 20]` | events in order, one line each |
| any writing command `--supersedes ID` | writes a correction of `ID` (§4.3) |
| `claimset lab start --by AC2` | starts an agent log for AC2: its events go there until merged (§3.5) |
| `claimset lab merge [AC2 AC3]` | merges agent logs (default: all unmerged ones) into the main log (§3.5) |
| `claimset lab contribute --orcid ID --name … [--github ACCOUNT]` | run by a person in their copy of the study: opens their contributor log and registers them in it (§3.7); their agents then register in it with `claimset lab actor … --by <key>.AC1` |
| `claimset lab merge 0000-0002-1825-0097` | merges a contributor's open log into the main log (§3.7) |
| `claimset lab view [--hypothesis H3] [--claim C2 --claimset NAME]` | the reading view of the record, or the trail of a hypothesis or of an exported claim's hypothesis (§11) |
| `claimset lab verify` | checks the main and agent chains, the rules and the run files |
| `claimset lab anchor [--git] [--remote origin] [--branch claimset-lab] [--every plan\|event]` | anchors the head of the chain; the first use with `--git` records the configuration (§7.1) |
| `claimset lab verify --remote` | also checks the log against the anchor branch on the remote |
| `claimset lab guard` | the guard for agent harnesses: reads a proposed tool call as JSON on standard input and exits with code 2 if it would modify the lab directory (§4.5); `--print-config [--agent NAME]` prints the hook configuration for a harness (Claude Code by default); `claimset init --guard` writes it (§4.6) |
| `claimset lab protect` | sets the operating system's append-only attribute on the log files, or explains how an administrator can (§4.5) |
| `claimset lab publish --withhold RN7 --reason personal_data --comment "…"` | prepares the publishable record |
| `claimset lab export [--claimset NAME] [-o FILE]` | writes the draft claimset submission of one claimset (default `claimset/<study>/<claimset>.claimset.json`) and prints the completion list (§9), with what EntryLib publishes close to its claims and definitions (§9, **EntryLib**) |
| `claimset lab export [--claimset NAME] --check FILE` | reports what a completed claimset changed of the fields export takes from the record (§9); the planning the record gives is derived with each claim's type as the claimset gives it |
| `claimset tag claimset/<study>/<claimset>.claimset.json` | marks the committed version of a claimset with the git tag `claimset/<study>/<claimset>/v<n>` (claimset §2.4) |

## 11. Reading view

The log is written to be checked, not read: every event carries a header, and a study's runs may give tens of thousands of results. The **reading view** is the record as plain text for people and models, made from the log by the tool (`claimset lab view`), for records of every version. It is derived, never part of the record: it can be made again at any time, and anyone can check it against the log.

It gives, in this order:

1. **The record.** Study, working title, the version of this specification it was begun under, the repository, the number of events and runs, the head of the chain (`seq` and header hash), and `continues` when present.
2. **Who.** Each actor: ID, kind, name, ORCID iD or account, models and system for an agent, the log they wrote in (main, an agent log, a contributor's), and their credit (§9).
3. **Questions and hypotheses.** Each question with its hypotheses; each hypothesis with its latest statement and the trail below.
4. **Timeline.** Every event except results, in log order, one line each: `seq`, time, ID, type, writer, and what it records in a few words. A run gives its label, plan, command, commit and exit status, and its results by count and file (`runs/RN4/results.csv`, 11,503 rows), never their values. For a record begun before v0.23, the count is of its result events, with their first and last IDs, and the file is the run's `results.json`.

The **trail** of a hypothesis (`claimset lab view --hypothesis H3`) is what it rests on, in log order: the question; each version of the hypothesis; the terms and assumptions it names; the plans that name it, with their approvals, deviations and verdicts; the runs of those plans, and any other run a status of it cites, with their results by count and file; the checks of any of these events; the decisions and notes that refer to them; and its statuses, with their rationales. The trail of a claim exported from the record is the trail of its `hypothesis.lab_event` (§9). A planned estimate (`estimate.lab_plan`) has the trail of its plan: the plan's question; each version of the plan, with its approvals, deviations and the terms and assumptions it names; the plan's runs, with their results by count and file; and the checks, decisions and notes that refer to any of these. A trail is what a reader needs to judge one claim: what was decided before which data, and what happened after.

A withheld event (§8) appears as withheld, with its type, writer and reason.

## 12. Open questions

1. Anchoring service: platform receipts, RFC 3161 providers, or both.
2. Storage of large run outputs (content-addressed storage, external archives).
3. Event types for laboratory and field research. Terms (§5.19) record a study's setup and sources (§5.20) what it reads; the qualitative extension records codes, codings and counts. Still open, as extensions: data-collection sessions (interviews, observations, samples, instrument runs, survey waves), and blind second coding enforced by the tool (an agent log keeps codings apart, but does not hide others').
4. Very long explorations (thousands of runs): summarised export without losing the counts.
5. Whether abandoned hypotheses with substantial evidence should be exportable as claims.
