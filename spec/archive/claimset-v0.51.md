# Claimset — Specification v0.51 (draft)

Status: working draft · Date: 2026-12-19 · Supersedes v0.50 (`spec/claimset-v0.50.md`); the baseline is v0.39 (`spec/claimset-v0.39.md`) · Companions: lab record specification (`spec/lab-record-v0.27.md`), revision specification (`spec/claimset-revision-v0.8.md`), extensions (`spec/extensions/`)

Claimset is an open format for reporting a study as claims, each with its evidence, written for LLM readers. A claimset published on a registry is an entry; EntryLib (entrylib.org) is one such registry, which complements journals: a journal publishes a paper, the registry makes a claimset an accountable entry.

## Errata

Bugs are corrected in the text of a version and in the validator; a correction never refuses a file that was accepted.

- 2026-12-20. §3.3.3 described the test framework `deterministic` as a measured quantity compared with fixed thresholds "without sampling uncertainty, e.g. a benchmark or a simulation with fixed seeds". Fixed seeds make a stochastic simulation reproducible, not exact: its estimates still carry Monte Carlo error, which falls only as repetitions are added. `deterministic` is now described as a comparison with fixed thresholds without a statistical test, and a simulation's result as reporting its Monte Carlo error as its uncertainty, with thresholds that allow for it. The text only: no rule or warning changes, and no file is refused that was accepted.
- 2026-12-19. Rule 51 took a reference that only an extension's block on a claim names (a work the review extension lists in a claim's `contested_by`, which its rule review.4 requires to be a reference of the file) for one listed but never cited, and refused the file: a claim could name a work that contests it only if the work was cited somewhere else too. A reference named in an extension's block on a claim is now cited, and the text of rule 51 says so. No file is refused that was accepted.
- 2026-12-11. Warning 21 recognised a full commit hash only as 40 hexadecimal digits, the length of Git's SHA-1 hashes, so a link to a repository that uses Git's SHA-256 object format, whose hashes have 64, was warned as naming a branch though it named a commit. A hash of 64 hexadecimal digits is now a full commit hash too, and the text says so. A warning only: no file is refused that was accepted.
- 2026-11-24. Warnings 17 and 24 read the numbers of a statement with its formulas taken out, but took out only formulas written `$…$`: a formula displayed with `$$…$$` was read as text, so a number inside it (an exponent, a coefficient) was warned as a number no result records. A displayed formula is now taken out as an inline one is, in this version and every version from the baseline.
- 2026-11-20. Rule 106 required the artefact holding a table's rows to give a relative path, and §3.13 has the platform replace every packaged file's relative `uri` with its permanent location at publication, so a claimset with a table held in a file could not be published: the platform found its own published file invalid. In a published file, the artefact gives the file's `https` location, ending in `.csv`; before publication, a relative path in the package, as before.

## Changes since v0.50

Published claimsets had grown hard to read and slow to load. One entry was 5.8 MB: a table of 7,210 rows held inline, 4,508 single result entries with their confidence intervals, which no table could hold, and 964 KB of `changes`, the patch the platform records at each correction, which repeated every changed value. And a claim could cite only a whole table or its rows, so three claims about a table's means, variances and quantiles each showed the whole table. v0.51 keeps the numbers in tables, the long tables in files, and lets a claim cite the columns it rests on.

- §3.4, *Tables held in a file*: a table of more than ten rows holds them in a CSV file of the package (`rows_file`), unless a cell or a label is an object (an excerpt, a limit or a range), which a CSV field cannot hold (new rule 132). A test's quantity, and any estimand, may now bind a cell of a table held in a file: where the package is at hand the binding and the verdict are checked as for an inline cell. The rule of v0.44 that kept such values inline is dropped, since a table that a test reads is often a long one.
- §3.4, *Tables are the standard form*: an evidence object has at most five result entries that a table can hold; more are a table (new rule 131). A table can hold an observation whose value is a number, a category or a boolean, and its interval, its `n` and its uncertainty, in columns of their own. Result entries remain for excerpts, limits and ranges, values read off a figure (`read_from`), observations with extension blocks, and uncertainties a column cannot hold (asymmetric, or with a `label` or `level`).
- §3.4, *Parts of an observation in a table*: a column may give `field`, the part of an observation it holds (`interval.lower`, `interval.upper`, `n`, or `uncertainty.<kind>`), beside the column of the same variable, conditions and statistic that holds the values; that column gives the interval's `level` and `kind` in `interval`. A row's cells in these columns are one observation, which a test's quantity binds as it binds a result entry, with the same `field` (new rule 133). The reserved condition key `uncertainty` of earlier versions is written this way from v0.51; `claimset migrate` converts it.
- §3.4, §4, §10 rule 38: a claim, a relation's `results` and a figure's `shows` may cite a table's columns, `E12.T1.c3` (the third column, counted from 1). A support that cites rows and columns of one table rests on the cells where they cross; one that cites only columns rests on every row of them. A reader of the claim is then shown the cells it rests on, not the whole table.
- §2.5, new warning 80: a claimset file of more than 1 MB (1,000,000 bytes as compact JSON in UTF-8), not counting `entry.changes`, which the platform writes. A reader loads the whole file; the numbers that make it large belong in tables held in files and in data artefacts.
- §2.2, §3.1, §9: from v0.51 the operations of `entry.changes` do not carry `value`: each gives `op`, `path` (and `from` for `move` and `copy`), `reason` and, for a revision, `addresses`. The values are those of the two versions, which are both published; `claimset.revision.raw_patch` gives the full patch from them. The platform writes `changes`, so this changes nothing an author writes.
- `claimset migrate` brings a file to v0.51: it moves result entries into tables, long tables into CSV files beside the claimset, and `uncertainty` column conditions into `field`. The lab record's export writes v0.51 files the same way.

Amended on 2026-12-19 (§3.3, §3.3.1, §3.3.3, §10 rules 134 and 135): a claim may state a choice, of the new type `prescriptive`, and list the options it was chosen over, in the new field `alternatives`. A study whose question was how a method should be designed recorded its design decisions, each resting on published results, a claim of another entry or its own proofs, as hypotheses with a literature basis, though nothing in the study tested them: their claims asked for a test, a plan and an outcome they could not have, and the options each was chosen over were in its statement or nowhere. A prescriptive claim has no `test`, `estimate`, `hypothesis`, `plan` or `rules`, and so no `planning` (rule 135): its support says what the choice rests on. `alternatives` is a list of `{option, reason}`, the reason saying why the option was not chosen (rule 134); the reading view writes it under the claim's scope, `chosen over: squared error (its minimiser is the mean, not the median)`. `methodological` stays the type of a claim that a method does what is specified. Lab record v0.27, as amended the same day, writes both from a decision of the record, and review 0.3 (`spec/extensions/review-v0.3.md`) quotes the passages of works that oppose a claim, as 0.2 quotes those it rests on. Every file valid before stays valid, with the same meaning, unless it gave a claim a field `alternatives` of its own, which no version defined before.

Amended on 2026-12-20 (§3.4, §10 rule 136): simulation evidence may say what its random numbers are for, in the new field `randomness`. The erratum of the same day says that a stochastic simulation's estimates carry Monte Carlo error whatever its seeds, which its results report. But some simulations draw random numbers only to choose test cases for a deterministic computation. One study found that two implementations of an admissibility check agreed on each of 800 random state-space models, and another reported the largest divergence found over randomly drawn densities. Their results describe the cases run and estimate no average, so they have no Monte Carlo error to report, and nothing in the file told them from a Monte Carlo study. `randomness: test_cases` says so, and `repetitions` says that the results estimate averages over the draws, each with its Monte Carlo error (§3.4, *Profile `simulation`*). The reading view writes it with the evidence's seeds. Every file valid before stays valid, with the same meaning, unless it gave simulation evidence a field `randomness` of its own, which no version defined before.

## Changes in v0.50 (since v0.49)

A claim's `planning` answered three questions at once, and its label was wrong in three places. A proof planned in a lab record was labelled confirmatory, as if it had been tested on data, and a theorem in a converted paper exploratory; an interpretation was labelled exploratory, as if it were an untested finding; and a test of a result already obtained was labelled confirmatory on the same data that obtained it. §3.3.3 now opens by separating the three questions every claim answers: what reason supports it, whether it was fixed before the evidence that decides it, and what came of its scrutiny. Each is answered by fields the file already has.

- §3.3.3, now *Epistemic status*: the three questions, and which fields answer each. A formal claim, and an interpretive claim with no test or estimate, has no `planning`: a proof is checked, not sampled, and an interpretation is argued, not tested. A formal claim keeps its plan, which records when its statement was fixed. Rules 42 and 110 apply to the claims that have a planning.
- §5: `verification` summarises the checks of an interpretive claim the claimset argues (support `argument`), as it does a formal claim's: a second coder's reading, a peer debriefing, a check by a participant who is not an author. It is platform-assigned, from the claim's `checks`; `machine_checked` is for proofs only.
- §3.3, new warning 79: a claim's `name` begins with a label of its rank or place (`Lemma 2`, `Main result`, `Theorem on …`), or its statement opens with one (`Theorem 2. Let …`). The rank of a result is its role and what rests on it (§3.3): a lemma is a formal claim a contribution's proof rests on, a corollary one that follows from a principal result.
- §3.7: a test of a result already obtained, by another study or in a publication, is a replication, and its claim says so by a relation (`replicates`, or `fails_to_replicate` when the test refutes it), which gives its novelty. Lab record v0.26 records it on the hypothesis before the claim exists (`basis.obtained`) and export writes the relation; a test of such a result on the data that obtained it is refused there (L44). New test flag `obtained_data_reused` marks such a test in a record begun under v0.25, where it is not refused.
- Files of earlier versions keep the `planning` and `verification` their version derives (§2.6). `claimset migrate` brings a file to v0.50; it has nothing to convert, since both are derived.

Amended on 2026-12-10 (§3.7, §3.13, §10 warning 14): which relation a claim gives a result obtained before, and how it cites one that is unpublished. A claim that states an earlier result under wider conditions, the earlier result a special case of it, `extends` it, and does not also `replicate` it: a `replicates` relation would make it a replication (§3.7, *The relations give the novelty*), and what it adds is the extension. A result first obtained in unpublished work (a manuscript, a proof file, the record of a study not yet published) is related through a reference to that work, cited as printed and marked unpublished (§3.13, `id_type: reference`). A study re-derived for outcomes of either sign a result a publication had given for positive ones, and its lab record's export wrote `replicates`; another re-derived a result of its authors' own unpublished proofs, and export could name no target. Lab record v0.26, as amended the same day, writes both. Warning 14, which asks a native claimset for the identifier of a work cited as printed, is not given for an unpublished work, whose text says "Unpublished": it has none to give. The format is unchanged: every file valid before stays valid, with the same meaning.

Amended on 2026-12-10 (§3.1.1, §10 rule 99): a formal verdict whose result another entry states is listed in `not_claimed` as `moved`, `into` the versioned global ID of that entry's claim, which the claimset lists in `cited_claims`. A study's supervisor moved four proved results to a separate study, which published them; the next version of the first study's entry could neither state them again, publishing one result twice, nor leave them out of the list of planned tests, and no reason in `not_claimed` fitted: they were neither reworded, merged nor dropped. Lab record v0.27, as amended the same day, writes it (`claimset lab moved`). The format is unchanged otherwise: every file valid before stays valid, with the same meaning.

Amended on 2026-12-10 (§3.4, §2.3, §10 rule 130): an evidence object may give a `name`, as a claim does (§3.3): a few words that say what the evidence is, so a reader can tell one evidence object from another where a claim rests on several. A claim of one published paper rested on two simulations, and a page showing the claim headed both by their IDs alone; their descriptions open with what was done, not what it is called. The reading view writes the name after the ID, as it does a claim's. New rule 130 checks it, as rule 101 checks a claim's name. The format is unchanged otherwise: every file valid before stays valid, with the same meaning.

## Changes in v0.49 (since v0.48)

Two extensions wrote facts the core already holds. A review of version 0.1 gave each extract the `reference` and `locator` of the citation it quoted, named on a reference the artefact that names that reference (§3.13), and wrote `flow.identified`, the sum of its searches' results. A qualitative study of version 0.1 wrote each count on every claim its plan decided, and a quantity naming each count again in the plan's test. Each fact is written once (v0.48, §2.2): review 0.2 and qualitative 0.2 drop the repeats (`spec/extensions/review-v0.2.md`, `spec/extensions/qualitative-v0.2.md`), and from this version a new file uses them.

- §2.7, rule 80: a plan (an item of `plans`, §3.3.3) and a support entry of a claim (§4) may carry `ext` blocks, as the other objects of a claimset do. Review 0.2 puts the passages a claim rests on in its `cited` support entries, beside the work and locator they quote; qualitative 0.2 puts the counts a test binds on the test's plan, which derives a quantity for each.
- §2.7, new rule 129: a version of an extension may be retired for new files. A file of this version or later that uses the review or the qualitative extension declares version 0.2 or later; version 0.1 of both is retired from v0.49, and refused with a message pointing to `claimset migrate`. A file of v0.48 or earlier keeps 0.1, valid for good (§2.6); the two published entries that use 0.1 move to 0.2 only when their authors make a new version.
- §3.3.3: a test's quantities include those an extension derives from its block on the plan (qualitative 0.2's counts). The package's accessors read them (`claim_test`, `test_quantities`), and `with_derived_values` gives each claim its test with them, and a file of an extension's new version the values its earlier version wrote, where that version wrote them (an extract's reference and locator, a reference's `artefact`, `flow.identified`, a claim's `counts`); the readers' accessors `review_extracts`, `review_contested_by`, `review_artefact`, `review_flow` and `qualitative_counts` read files of both versions.
- §3.7: the relations other than `replicates`, `fails_to_replicate`, `supersedes` and `addresses`, which are for other works only, relate a claim to another work or to another claim of the claimset; this was so from v0.32, and is now said in words. `qualifies` to another work says that the claim states an exception or a boundary of that work; a work that states an exception or a boundary of the claim is said in the claim's scope or a limitation (a review may also list it in `contested_by`, review 0.2 §1.2). Rule 71 is unchanged: it concerns relations within the claimset.
- `claimset migrate` brings a file to v0.49 and converts its blocks of review 0.1 and qualitative 0.1 to 0.2; a claim's `contested_by` is kept as written.
- Lab record v0.25 (as amended on 2026-12-08), §9: export writes files of this version, with blocks of review 0.2 and qualitative 0.2.
- §3.6 and §4, *One figure per claim* (recommended; amended on 2026-12-09): each figure plots what one claim states, is drawn from that claim's own evidence (in a lab run, where the study has a lab record), and is named in that claim's support `artefacts`; its text names no lab or claim ID, and its caption only its own claim. A claim is shown with the figures its support cites, the figures named first. New warnings: 75, a figure named in a support entry plots nothing the entry cites; 76, a figure named by the support of two or more claims; 77, a figure that shows data and that no claim's support names; 78, a lab-record or claim ID in a figure's description.

## Changes in v0.48 (since v0.47)

A study often begins by exploring: reading the literature, deriving what follows from a model, trying analyses, with no hypothesis yet to test. Only then are hypotheses fixed and tested. A lab record (v0.24) labelled each run and each claim exploratory or confirmatory, but had no notion of where a study stood: its path started every study with a hypothesis and a confirmatory plan, so agents wrote hypotheses they did not yet hold, and a hypothesis that exploration suggested could be tested on the data the exploration had seen, with only a warning when it was planned. Lab record v0.25 gives each of a study's questions a **stage**, `exploration` or `confirmation`; a question moves to confirmation once, by the supervisor's word, and only then may a confirmatory test or a planned estimate answer it. Every hypothesis tested in confirmation says what it rests on (its **basis**). This version carries both into the claimset; both are optional.

- §3.3, §3.3.3: a claim's `hypothesis` may give `basis`, what the hypothesis rests on: `{kind, ref, text}`, where `kind` is `literature`, `theory`, `supervisor`, `brief`, `review`, `exploration` or `other` (new rule 115). A basis of kind `review` names no comment: the test's `addresses` names it.
- §3.1.1: `exploration.stages` lists the stage each question of the study is in and since when, with the anchor of that time (new rule 116): a reader sees that a question left exploration before its hypotheses were fixed and its tests planned.
- §3.3.3: new test flag `exploration_data_reused`: a test of a hypothesis that exploration suggested, on data the exploration may have seen. Lab export writes all three.
- Neither the stage nor the basis changes what a claim's `planning` says.

**Each fact is written once.** A file of v0.47 wrote several facts twice, or wrote values that other fields of the file determine: a claim's `role` beside `study.contributions` and the claims resting on it, its `planning` beside its `test`, its `limitations` beside each limitation's `affects`, a test's `verdict` beside its `quantities`, the exploration's totals beside their parts. Two places to update for one change made files harder to write and to check, and the two disagreed in published files: a confirmatory claim with deviations whose deviation had another category, a supporting claim nothing rested on. From this version a value that other fields determine is derived (§2.2, *Derived values*): what readers outside the file need is written by the platform into the published file, and the rest is not written. A file of v0.47 is not valid under v0.48 as it is: `claimset migrate` converts it, removing each value that agrees with what is derived and listing each one that does not, for the writer to decide. Files of v0.47 and earlier are read and checked as they were written (§2.6).
- §2.2, §3.3, §5: platform-assigned (rules 24, 27, 13): a claim's `role` (principal when `study.contributions` lists it; supporting when a principal claim rests on it, directly or through other claims; otherwise secondary), `planning` (§3.3.3, below), `limitations` (the limitations whose `affects` names it), `verification` (from its checks and formal evidence) and, when a relation to another work gives it, `novelty` (§3.7); `study.origin` (`converted` exactly when `converted_from` is given); `models[].weights` (`open` when `weights_uri` is given, otherwise `api_only`).
- §3.3.3: the planning follows from the record: `planned_estimate` with `estimate`, `confirmatory` with `test`, `confirmatory_with_deviations` when a limitation of category `deviation` also affects the claim, otherwise `exploratory`. A test names the plan it was fixed in; a claim gives a test or an estimate, not both; `planned_at` and its anchor go only with a test, an estimate or an exploration (new rule 117). A hypothesis tested with no plan fixed in advance gives no `test`: its claim is exploratory, and its outcome is in `hypothesis`.
- §3.7: `contradicts` or `fails_to_replicate` make a claim a refutation, `replicates` a replication, `extends` an extension. A `no_prior_found` claim relates to the closest earlier result it knows with `addresses`.
- Not written (new rule 118): `exploration.hypotheses.total`, `runs.total` and the totals of `covers.lab` (sums); `exploration.tests` (counted from the claims whose test names a lab-record plan and from `not_claimed`); `exploration.covers.questions` and, with `stages`, `exploration.questions` (the study's questions are those of `stages`, §3.1.1); `test.verdict` (`computed` with `quantities`, otherwise `judged`); an evidence object's `preregistered` (a claim citing it names its registration) and a `quant` evidence object's `estimand`, `estimate`, `interval` and `uncertainty` (a result like any other); `converted_from.converter` (the contributor with position `converter`); `converted_from.corrections` and `published_as.corrections` (below); a figure's `underlying_data` (its `shows`).
- §3.1, §9, rule 107, warning 62: the version a new version is made from is written once: a correction gives `entry.based_on`; a revision's response gives `revises.version` (revision §4.1), and the revision's file gives no `based_on`; a published file gives `previous_version`, and does not keep `based_on`. `claimset revision start` writes no `based_on`, and `claimset migrate` removes it from a revision (whose response names the version) and from a published file (whose `previous_version` names it).
- §3.6, rule 67: a figure's `shows` names only what is not read off it: a result whose `read_from` names the figure is linked to it there, with its precision, and `shows` does not repeat it. `claimset migrate` removes the repeats.
- §3.1: the corrections of a claimset's source are one list, `study.corrections`, `{kind, field, where, printed, recorded, reason, found_by}`, against the converted source or the published paper; a conversion corrects only misprints, and its correction alone says that the corrected field is inferred (new rule 119).
- §3.2, §3.4: a unit is written once, on the variable's definition; an observation, a table column or an artefact column whose variable is that definition does not repeat it (new rule 120), and gives its own only when it differs (new warning 72).
- §3.6: a `manuscript` artefact is an unpublished version of the work; one whose `uri` names a published paper is refused, and the paper is named in `study.published_as` (new rule 121, in place of warning 49).
- §3.8: an axiom gives no `check`: its category makes it untestable (rule 3). §3.3: a claim's `warrant` that repeats the warrant of its argument support is refused (rule 6).
- §3.1.1: a question of a lab record begun before lab record v0.25 is listed in `stages` by its ID alone (rule 116), and a study whose record has no question IDs gives `questions`, their number, instead.
- Warning 13 is dropped: the reading view gives a claim's planning first (§2.3). Warning 1 no longer asks for a model's `weights`.
- The rules a derived value now satisfies by construction (5, 7, 11, 33, 35, 36, 42, 45, 46, 47, 58, 81, 95, 110 and 112, in part or whole) keep their numbers and still check files of earlier versions; rules 49, 52 and 100 check the corrections of earlier versions. The reading view (§2.3, Appendix D) is unchanged: it shows the derived values as before.
- Lab record v0.25 §9: export writes files of this version.

**A plan is written once.** One lab-record plan often tests several hypotheses, and a designed exploration gives several claims. A file of v0.47 wrote the plan on each claim it gave: `planned_at`, `planned_at_anchor` and the whole `test` (its framework, parameters, quantities, runs, flags and the plan's ID), the same on every claim, and nothing checked that the copies agreed. From this version a claimset lists its plans once, in the top-level `plans`, and each claim names its plan.

- §2.2, §3.3.3: new top-level `plans`. A plan is `{id, planned_at, planned_at_anchor, test | estimate | exploration}`: its ID (`G1`, `G2`, …), when it was recorded and how that time is anchored, and exactly one body, the decision rule of a test, the estimands of a planned estimate or the plan of a designed exploration, each in the form v0.47 gave it on the claim (new rule 126).
- §3.3, §3.3.3: a claim names its plan by `plan`, and keeps its `hypothesis` with its outcome and basis. When the plan decides each hypothesis by its own rules, the claim gives them in `rules` (`{framework, parameters, supported, not_supported}`, over the plan's), and the plan's `test` gives the framework, parameters and quantities its hypotheses share. Every plan is named by a claim or by an entry of `exploration.not_claimed`, which names it by `plan` in place of `lab_plan` (new rule 127).
- §3.3: a claim gives no `test`, `estimate`, `exploration`, `planned_at` or `planned_at_anchor` of its own: its plan holds them (new rule 128). Readers read a claim's test, estimate, exploration and plan's time through the package's accessors (`claim_test`, `claim_estimate`, `claim_exploration`, `claim_plan`) or the view in which each claim has them (`with_derived_values`); the published file keeps them in `plans` only. The rules on a claim's test (43, 47, 81, 91, 92, 95, 96, 112, 117) check the claim as read with its plan.
- `claimset migrate` makes one plan of the claims whose tests name one lab-record plan or one registration (or, naming neither, are the same), and lists, unchanged, the claims of a plan whose copies disagree, for the writer to decide. Lab export writes `plans`; a claim bundle carries its claim's plan; the reading view names the plan on each claim's plan line (`plan G1: lab plan PL3; …`).

**Citing what an entry states.** A study often rests on a claim that an entry of a registry publishes, or uses a term an entry defines. A file of v0.47 cited such a claim as `cited` support, by an ID a reader could not read without fetching the entry, and writers restated the claim as one of their own, or defined the term again. From this version a claimset lists the claims and definitions of entries it uses, each by its versioned global ID with its words as published, and names them where it uses them.

- §3.15, §2.2: new top-level `cited_claims` (`{target, name, statement}`) and `cited_definitions` (`{target, term, definition, symbol, short}`). `target` is the versioned global ID of a claim or definition of an entry (`entrylib:2026.000013@v6#C4`); an ID without its version is refused, since a later version may state something else. The words are those of that version as published: a tool that writes the file copies them, and the platform fills those left out and checks those given (new rules 122, 123).
- §3.3, §3.15: a claim rests on a cited claim by `depends_on`, which names its target; a text names a cited definition by a term marker with its ID, `[[2026.000013@v6#D5:weight]]`, and `about` may name its target (new rule 124). A cited claim or definition is not the study's own: it is not counted, scored or reviewed with the claimset, and is never principal.
- §3.3.4, §4: a claim of an entry is no longer `cited` support: the claim resting on it names it in `depends_on` (new rule 125). `claimset migrate` converts a file of v0.47. A relation to a claim of an entry is unchanged: it positions the claim against that claim, a fact other than resting on it.
- §2.3, Appendix D: the reading view lists the cited definitions after DEFINITIONS and the cited claims after ASSUMPTIONS, each on one line with the ID by which the claimset names it (`2026.000013@v6#C4`), its name and its statement, without scores.
- §3.7: a writer searches the registry's claims before labelling a claim `no_prior_found` (`claimset search`, or the registry's search); a claim it finds that states the same is cited or related, not restated. Lab record v0.25 records each search.
- §5: new verifiability flag `support_material_withheld`: an evidence object or artefact that the claim's support points to is `unavailable`, or held for `audit` or `author_only`. Computed for files of v0.48 and later.
- New warning 73: a cited claim or definition that the claimset names nowhere.

**Scope.** §3.3.2 asked that a claim's `scope` not restate the population, data set or setting its `about.conditions` names, but nothing checked it, and scopes repeated the term of the definition `about` names.

- §3.3.2: new warning 74: a scope field whose text is the term or short label of a definition named in the claim's `about.conditions`.

## Changes in v0.47 (since v0.46)

One word, "paper", meant three things: the research, the file that reports it, and what a registry published. It also named the source publications claimsets are converted from. A reader could not tell which was meant, and a field such as `paper.id` mixed what the authors write with what the platform assigns.

- Words (§3.1): a **study** is the research itself; a **claimset** is a file in this format; an **entry** is a claimset published on a registry (validated, versioned, identified and backed by a guarantor); a **paper** is only a source publication. The text of this specification uses them so.
- §3.1, §2.2: the object `paper` is split in two top-level objects. `study` holds what the claimset says of the research (`title`, `licence`, `classification`, `contributions`, `highlights`, `sections`, `summary`, `published_as`, `autonomy`, `contribution_record`, `origin`, `exploration`, `lab_study`, `declarations`, `collaborations`, `converted_from`, `ext`); `entry` holds what makes it an entry (`id`, `version`, `previous_version`, `changes`, `answers`, `correction_reason`, `based_on`, `status`, `status_notice`, `date`). A first submission has no `entry`. New rule 113.
- Renamed: `paper.study` is `study.lab_study`; `exploration.covers.other_papers` is `exploration.covers.other_claimsets`; a version's global ID is `<entry.id>@v<n>`. The meaning of every field is unchanged.
- §2.3: a claim bundle gives `study` (title, licence) and `entry` (ID, version, status, date) in place of `paper`, for files of every version.
- §2.7: an extension's block on the claimset as a whole is on `study`; an extension that names the object `paper` (review v0.1) means `study` in files of v0.47.
- Files of v0.46 and earlier keep `paper` and are read and checked as they were written (§2.6); `claimset migrate` moves a file to v0.47.
- Amended on 2026-12-04, §9: a new version of an entry is a correction unless it answers review comments; a revision answers the unresolved comments of the entry's published reviews (revision v0.8, §5, rule R20). Agents had submitted their own updates of an entry as revisions, with an empty response. No rule of this specification changes.
- Amended on 2026-12-08, §9 (*Order and IDs*): a claimset read in sections is numbered in the order its sections show the claims. The write-up and the reading view follow the sections, and `claimset renumber` numbered by role, so a claimset whose sections put its theory first showed its claims out of the order of their numbers (C5, C6, C1, C2). `claimset renumber` now numbers by `sections` by default when `study.sections` is given: the claims of each section in turn, then the claims in no section by role, and the definitions in the order the claims first use them. `--order role` numbers as before. No rule changes, and no file changes meaning.

## Changes in v0.46 (since v0.45)

A reader could not always tell what a paper tested and what it found. Every claim could say how it was planned (`planning`), but only a claim that tested a hypothesis had to, so many principal claims said nothing, and a reader, the platform and the rubric had to guess. Two things also had no place: a claim whose plan changed (a test planned as confirmatory and reported as exploratory once its plan was broken), and exploration that was designed: an exploratory plan recorded before its runs, which a public lab record shows run for run, is a different thing from a pattern noticed among many tries.

- §3.3, §3.3.3: every principal claim states its `planning` (new rule 110). Files of v0.45 and earlier are read as they were written.
- §3.3.3: new optional `planning_changed`, `{from, reason}`: the planning the claim had when it was created and why it changed, kept only when it changed (new rule 111). The claim's `planning` is the final one, the one readers see.
- §3.3.3: new optional `exploration` on an exploratory claim: the plan that designed the exploration, a lab-record plan of kind `exploratory` (`lab_plan`) or a registration (`registration`), with `planned_at` and `planned_at_anchor` as for a planned test (new rule 112). The claim stays exploratory: it suggests a hypothesis and tests none; what the plan adds is that every try can be seen.
- §2.3, Appendix D: the reading view gives a claim's planning first in its bracket (`C5 [exploratory; descriptive; principal; …]`), in words (`confirmatory with deviations`, `planned estimate`). A change of rendering: files of every version get it (§2.6).

## Changes in v0.45 (since v0.44)

A model reading a paper's results met them by identifier only. An evidence table of a forecasting paper read `| row | D7 | D14 (mean) | D15 (mean) | D16 (mean) |`, its rows `| r1 | D17 | 1.959 | 2.272 | 3.465 |`, and a result `E2.R1 D16 = 523.034 {D7: D17, series: M1 series 47}`: to read one number, a model had to find D7, D14 and D17 among the definitions, hundreds of lines away, and a fast chat model misread such tables. Another table's columns read `D11 {DGP: Normal} (1)`, the `(1)` being the unit of a dimensionless value. Writing each term's name in every cell is no answer: some names are long ("CES and the non-seasonal special cases of ETS").

- §2.3, Appendix D: the reading view gives a **key** under each table and under an evidence object's results that name definitions by identifier: one line, the identifiers the table (or the results) uses, in order of first use, each with a brief label (`key: D7 method; D14 RMSSE; D17 CES`). A column's header names its conditions in words (`D11, DGP Normal`, not `D11 {DGP: Normal}`), and a dimensionless value's unit, `1`, is not written. On five published claimsets, keys with each term's name as its label added 0.3 to 3% to the reading view.
- §3.2: new optional `short` on a definition: a short label for its term, plain text of at most 30 characters, which the key gives when the term has no `symbol` (`"short": "CES and ETS (non-seasonal)"` for "CES and the non-seasonal special cases of ETS"). `symbol` keeps its meaning, the notation the paper writes for the term: a plain-text label is a different thing, and a later version may not change what a field means (§2.6). New rule 109.
- New warning 69: a definition that a table, a result's variable or a condition names has a term longer than 30 characters and neither a `symbol` nor a `short` label.
- Amended on 2026-11-29: where a term of more than 30 characters has neither a symbol nor a short label, the key shortens it by fixed rules (§3.2, *Shortening a term*), so that an author need not write one: its own abbreviation, an abbreviation the paper uses, the term without an article or a trailing parenthesis, a capitalised name as its initials, then `&` and standard abbreviations of common words. A term the rules cannot bring to 30 characters keeps its whole term, and only such a term is warned (warning 69). Nothing is ever cut with an ellipsis, and no abbreviation is invented that the paper does not use. The rules are a change of rendering: they apply to files of every version.
- Amended on 2026-11-30: every table of the evidence, and every figure that shows data, is interpreted by a claim (§3.4, *Tables and claims*). Agents completing claimsets from lab records left a 96-row table with one claim that read "bias was obtained as a table of 96 values, from −0.155 to 0.014": the claimset held the values but said nothing about them. New warning 70: an evidence table, or a figure that shows data, that no claim cites. A warning, not a rule: it applies to files of v0.45 only, and leaves every file valid.
- Amended on 2026-11-30, §3.3.3: a table estimand's statement says what its values show, at the level of a conclusion, and gives a range only where the conclusion turns on it; a further pattern in the same table is an exploratory claim of its own. New warning 71: a planned estimate whose statement is still the draft `claimset lab export` writes (`Under plan PL3, …`).
- Amended on 2026-11-30, §3.1: a native paper's title is chosen by its guarantor, as its licence and highlights are: the agent proposes three titles for them to choose from, and a lab record's working title is a placeholder, never the title by default. A study's claimset was submitted under a title its agent had written from the record's working title, which nobody had discussed and its guarantor found unfit. No rule checks it; every file valid before stays valid.
- The reading view's change is a change of rendering, not of validity: every tool renders files of every version from the baseline (§2.6, *Reading*), so files of v0.44 and earlier get keys and readable headers too, their labels taken from `symbol` or the term. Only files of v0.45 and later can give `short`, and only they are warned.
- Files of v0.44 and earlier are read as they were written.

## Changes in v0.44 (since v0.43)

A planned estimate could only report single values: each estimand bound exactly one observation. A simulation study fixed in advance what it would estimate over a grid (for each distribution, measure and test-set size, the forecast each error measure ranks first), and its estimands, each naming a variable without the conditions that pick one value, matched a whole table. The format had no way to report that: the lab record exported them as not obtained, and the validator, rightly, refused that while they matched values.

- §3.3.3: an estimand may be a **table estimand**, `"table": true`: it binds every observation of the claim's evidence that has its variable and conditions, at least one, each with a number at its `field`. The statement summarises the values and names the tables that hold them. An estimand without `table` binds exactly one observation, as before. Rule 96 revised.
- §8 rule 10 (new): a number in a statement is written as it is recorded, with no thousands separators (`1000`, not `1,000`), so that it reads the same as the value it reports. A statement had given test-set sizes as `1,000` and `10,000` while the results held 1000 and 10000. New warning 50; the validator reads `1,000` as one number when it compares statements with results (warnings 17 and 24).
- §3.1: new optional `paper.published_as.corrections`: where a claimset its authors converted from their published paper departs from that paper, each departure is listed, as a `misprint` (an evident error in what was printed) or a `correction` (the authors now state a result differently: a missing condition, an overstated conclusion), with what was printed, what is recorded, why and, optionally, who found it. An agent checking the proofs of a published paper had found conditions its statements lacked, and the format had no place to say that the claimset corrected the paper. New rule 100. Appendix D: the reading view keeps corrections, those of a converted source as well, under the object they correct and in a section of their own.
- §3.11: a claimset its authors converted from their published paper (`published_as`) lists that paper's authors first, in the order of its published byline, then anyone else, agents last; the guarantor keeps their place in the byline. A converted claimset had put its guarantor, the paper's last author, first, and the platform showed the paper's authors in that order. New warning 51 (an agent listed before one of the paper's authors); the order of the authors themselves can be checked only against the byline, which a platform has and a validator does not.
- Files of v0.43 and earlier are read as they were written.

Amended on 2026-11-17 (§3.1.1, §3.3.3, §10 rule 99): a hypothesis tested by proof gives one claim, in its final wording. A study of proofs recorded its hypotheses before their wording was agreed; the agreed wording had to be decided by a second formal plan, and its paper carried a claim for every wording tested, two for most results, beside the merged and dropped ones. A proof is checked, not sampled, and its reader can check it: deciding a corrected statement again does not raise the chance of a false claim as repeating a statistical test does. So *One claim per planned test* now excepts formal tests: a hypothesis decided under formal plans gives one claim, from its latest formal verdict, and the exploration summary lists the formal verdicts that give no claim, with why and the claim each went into (`not_claimed`; new rule 99), and the reading view's exploration line names them (§2.3). Optional; every file valid before stays valid.

Amended on 2026-11-17 (§3.1, §3.2, §3.3, §3.6, §3.7, §8 rule 11, §10 rules 101 to 104): a claim has a name, and what a reader needs to find their way is in the file. A reader used to papers found a claimset "extremely hard to read". A claim could be referred to only by its ID; its statement, which carries every condition, was the only wording of it; the claims were numbered in the order they were written, not the order of the argument; a symbol was given only inside the text of a definition, and one paper wrote the same quantity as $Y$ and as $y$; and a claim computed over 34 cases supported six other claims of its paper, each through three or four of the cases, with nothing saying which. The same file was then set out by hand as a paper (each statement with its proof, in the order the proofs need, each result beside the figures that show it), and what had to be added by hand is now held by optional fields. Every file valid before is valid.

- §3.3: a claim may have a `name`, what the claim is called (new rule 101), and a `summary`, the claim in one or two sentences of plain language (new rule 102, new warning 52). Claims are numbered in reading order, a claim after the claims it depends on (recommended, not checked).
- §3.2: a definition may give the `symbol` the paper writes for its term (new rule 103); two definitions that give the same symbol are flagged (new warning 53).
- §3.7: a relation to another claim of the paper may name, in `results`, the observations of the claim's own evidence that bear on the target (new rule 104).
- §3.1: `paper.summary` may have up to 250 words, the length of an abstract; it was 150. A guarantor's summary of 247 words, written as one connected text, read better than its cut to 150 (warning 45 revised).
- §8 rule 11 (new): the parts of a statement are marked `(a)`, `(b)`, `(c)`.
- §3.6: a figure's `description` says what the figure shows, as a caption does; how it was made is not part of it.
- §2.3: the reading view gives a claim's name and summary, a definition's symbol and the results of a relation.

Amended on 2026-11-20 (§3.1.1, §3.3.3, §10 rule 99): a planned analysis that a defect in its code made void gives no claim; the exploration summary lists it, with its runs, what went wrong and the claim its repeat gives (`not_claimed`, `because: defective`). A study's counting scripts read a field as a number where the record stored text, so every planned count came out 0; the supervisor approved a second plan, the same analysis on the same data with the scripts fixed, and its numbers are the paper's claim. *One claim per planned test* still made the void plan a claim, which says nothing about its subject and reads as a finding to anyone who meets it alone. A plan is void only when the lab record says so by its own rules (lab record v0.23 §5.7.4, rule L37): the defects recorded before the repeat was planned, the repeat asking the same question of the same data in the same way, and a person's word; the repeat's claim says it is a repeat. Optional; every file valid before stays valid.

Amended on 2026-11-20 (§3.4, rules 1 and 78): a lab-record ID may carry a contributor's key. Lab record v0.23 lets a second person add to a record in a log of their own, whose IDs carry their ORCID iD (or `github-` and an account name) as a prefix (`0000-0002-1825-0097.RN4`), so that IDs written by different people never collide; `lab_runs` and an excerpt's `lab_event` accepted only an agent's prefix (`AC2.RN4`). Every file valid before stays valid.

Amended on 2026-11-20 (§3.4, §8 rule 6, §10 rules 38 and 106): a large table may keep its rows in a CSV file, and fractions are written with `\frac`. A simulation study's claimset held a table of 864 rows and others of 100 to 200: its reading view ran to 1,899 lines, most of them table rows a reader scrolls past, and a planned estimate's values could not leave the file, since its estimands bind only result entries and table cells. A table may now give `rows_file`, the data artefact that holds its rows, and `n_rows` instead of `rows` (*Tables held in a file*): its cells are observations as before, cited and bound the same way, and read from the file wherever the package is at hand. The same readers found `\phi/(\pi/4)` set on a line of its own with the variable's name outside it; §8 rule 6 now says how a formula is written. Optional; every file valid before stays valid.

Amended on 2026-11-20 (§3.1.1, §2.3, §10 rule 99, warning 59): each formal verdict that gives no claim says what it decided, in a few words. A paper's list of them read "H1 → C1, H2 → C2, H3 → C3, H23 → C3, …": lab IDs its reader cannot look up, the same hypothesis listed once per verdict. An entry of `not_claimed` may give `statement`, the wording its verdict decided, shortened to one line of at most 200 characters; export fills it from the record, and a list without it is warned. The reading view gives one line per entry. Optional; every file valid before stays valid.

Amended on 2026-11-20 (§3.1, §3.3, warnings 60 and 61): a paper without a summary, and claims without names, are warned. Both stay optional, so that every file valid before stays valid; but a reader outside the field starts from the summary, and readers find their way through the claims by their names, and a claimset completed without them gave neither. New warnings 60 (no `paper.summary`) and 61 (the claims that have no `name`, assumptions aside, in one warning).

Amended on 2026-11-21 (§3.1, §9, §10 rule 107, warning 62): a correction or revision says which version it was made from. A correction is a complete file, and the platform takes its difference from the latest version; nothing said which version the author had started from. A claimset at version 3, whose third version had added a summary to every claim and the article's sections, received a correction prepared from version 2 in a session that did not know of version 3: published as version 4, it removed them all under its own reason, and the guarantor confirmed it without being told. A submission may now give `paper.based_on`, the global ID of the version it was made from (`claimset correct` writes it when it starts a correction from a published file), and a platform refuses one that is not based on the current version. A correction or revision without it is warned. Optional; every file valid before stays valid.

Amended on 2026-11-23 (§8 rule 6, warning 63): a formula's dollar signs pair up. A published claimset's statements held `$$$…$$$`, three dollar signs where a displayed formula opens and closes, left by the script that set its long formulas on lines of their own; its page and its LaTeX draft printed the formula as text, and nothing had warned. Every `$` of a text opens or closes a formula, `$…$` or `$$…$$`; a dollar sign in prose is written `\$`. New warning 63. A warning only: every file valid before stays valid.

Amended on 2026-11-23 (§8 rule 6, warning 64): mathematics written outside a formula is warned. A guarantor reading a published claimset of a forecasting paper found the formulas of its corrections to the published paper shown as raw text (`σ_{i,j} = σ_1²(…)`): they had been written in Unicode, and its proof-check notes in ASCII (`a1>=1`, `lam^2`), with no `$…$`. A page or a reading program sets as mathematics only what stands between dollar signs, and nothing had warned. New warning 64; §3.4 says what a proof step's statement is: one formula without delimiters, or a sentence whose mathematics stands between dollar signs (it said only "LaTeX"). A warning only: every file valid before stays valid.

Amended on 2026-11-23 (§8 rule 12, warning 65): code is written as code. Pages showed a function named in prose (Arima(), auto.arima()) as words, and a fenced block was the only form the specification named (for pseudocode). Code in a sentence goes in backticks, several lines in a fenced block, its language optionally named. New §8 rule 12 and warning 65: code written as prose. A warning only: every file valid before stays valid.

Amended on 2026-11-23 (§8 rules 13 to 15, warning 66, Appendix D): references to the file's own items, citations and paragraphs have one form each. Across sixteen published claimsets, 835 texts named the file's items (C27, E3) and 303 cited works by author and year, and a page could link neither; four texts held paragraphs, which pages ran together. An item is referred to by its ID (rule 13), a work of the references by a citation marker, `[[B12:Hyndman et al. (2008)]]` (rule 14; new warning 66 for a marker that names no reference), and warning 67 flags a formula inside a marker's text, which rule 5 already kept plain, and a blank line separates paragraphs (rule 15). Pages may set a statement's parts (rule 11) out as a list. `claimset renumber` also rewrites the IDs that texts name. Every file valid before stays valid.

Amended on 2026-11-17 (§3.13, §10.4 warning 54): a paper that cites no work is warned. A simulation study published with relations to the claims of the review it tested, and no references, cited none of the works those claims rest on, though its findings concern them directly; nothing told its authors. New warning 54. A warning only: every file valid before stays valid.

Amended on 2026-11-18 (§2.3, §3.1, §3.2, §10 rule 105, warnings 57 and 58): a paper may be read in sections, and its definitions come in the order a reader needs them. Readers of a paper of seventeen claims asked for the claims to be grouped as a paper's sections group its results (those that hold for positive values, those for counts), and found that the paper opened with a term derived from its subject, not with the subject itself.

- §3.1: new optional `paper.sections`: the sections the claims are read in, each a title and its claims, chosen by the guarantor. New rule 105; new warning 57 (a claim in no section).
- §3.2: definitions are listed in the order a reader needs them: what the paper is about first, defined in full, and a term built on another after it. New warning 58 (a definition that names one listed after it).
- §2.3: the reading view lists the sections.

Amended on 2026-11-17 (§2.2, §3.1, §10 warnings 55 and 56): a submission proposes the paper's subfield, and the guarantor agrees to it. The subfield was assigned by the platform's classifier at publication, where nobody saw it first: a paper on a forecast error measure was listed under Cognitive Neuroscience. A proposal was already allowed and already kept; it is now expected.

- §3.1: `paper.classification.subfield` is proposed with the submission, from the list of OpenAlex subfields, and the guarantor agrees to it by name before the claimset is submitted. A platform's classifier assigns it only when a submission proposes none.
- New warning 55: a submission that proposes no subfield. New warning 56: a proposed subfield that is not the ID of an OpenAlex subfield.
- The package lists the subfields (`claimset subfields`), and the validator prints the name of the one a submission proposes.

Amended on 2026-11-23 (§2.3, §3.1, §3.2, §10 rule 108, Appendix D): the reading view follows the paper's sections and gives an artefact's version, and a definition may hold a table. A forecasting researcher, reading claimsets as a reader would, found three things in the way. A paper that opens with its model and its mathematical results showed them out of order, with simulation results between them: the reading view listed the claims by role and ignored `paper.sections`. A taxonomy of vector exponential smoothing models, which its paper specifies by a table (for each restriction, the blocks of the matrices $W$, $F$ and $G$), could be written only as prose, where it became a list nobody could read. And the reading view did not say which version of a package (the smooth R package 3.2.0) an analysis used. The same guarantor asked that a quantitative paper's sections put its theory before its simulations and applications. Optional; every file valid before stays valid.

- §2.3, §3.1, Appendix D: when `paper.sections` is given, the reading view lists the claims section by section, in the order of the sections and of the claims in each, each section headed by its number and title (`== 1. Properties of multiplicative error ETS models`). The claims in no section follow, headed `== Claims in no section`, grouped by role as before; only these are moved to CLAIMS WITHOUT EVIDENCE. Without sections, the order is as before.
- §3.1: in a quantitative paper, the sections put the theory first: the model or method and its mathematical results (definitions, derivations, propositions, proofs), then simulation studies, then empirical applications and case studies; within each, the paper's own order. A converted paper keeps its source's order. Guidance only: no rule checks it.
- §3.2: a definition may give `tables`: the tables by which the paper specifies the term, each `{description, columns, rows}`, every cell a string (mathematics in `$…$`). New rule 108. The reading view prints each table under its definition.
- §2.3, Appendix D: the reading view lists the paper's assumptions (claims whose support is `assumption`, §3.8) in a part of their own, ASSUMPTIONS, after the definitions and before the claims, one line each: the ID, name, category, check and statement. Each claim still names the assumptions it rests on (`assumes C12, C13`). The record is unchanged; assumptions were listed among the claims, at length, after the sections that cannot hold them (rule 105).
- §2.3, Appendix D: the reading view gives an artefact's `version`, unless the version is a content hash (`sha256:…`): `A5 [software, version 3.2.0] The smooth R package …`.

Amended on 2026-11-26 (§2.3): the reading view may also be read in parts, the **split views**. A reader that wanted one claim of a paper of 60 claims read the whole reading view, about 22,000 tokens, or a claim's reading view of 5,000, most of it a table of 90 rows of which the claim cites 3 and definitions it does not name; an assistant given the paper's address read the whole page. The split views are an overview of what the paper contains (about 8% of the whole), one file per claim, per evidence object and per definition, and the references; each names the files that hold what it cites. A claim's reading view is now its file among them. Nothing in the file changes, and the whole reading view is unchanged.

Amended on 2026-11-27 (§8 rule 6, warning 68): a text holds no control character but a line break. A converter's model wrote LaTeX into JSON with single backslashes; most of its replies failed to parse, but `\theta`, `\frac`, `\beta`, `\nu` or `\rho` begin like a JSON escape, so a parser read them without an error as a tab, form feed, backspace or newline followed by the rest of the name (`\frac` as a form feed and "rac"). Such a statement validated cleanly and showed its formula broken. A tab, form feed, backspace, carriage return or other control character in a text is now warned. A warning only: every file valid before stays valid.

## Changes in v0.43 (since v0.42)

A review states what earlier work establishes and draws rules from it; a study states the earlier results its findings rest on. Neither had a label for such a claim. The first review written as a claimset (a summary of the literature on evaluating predictions) had to label each of its findings and recommendations `extension`, with an `extends` relation to the very work it cites as its evidence: the page then said that the claims extend the papers they rely on, which is not what they do.

- §3.7, §3.3: new `novelty` value `synthesis`: the claim states what earlier work establishes, as this paper reads and combines it. Its support is that work, cited (or it rests on claims that cite it); it needs no `extends` relation. New rule 98.
- §3.3.4: a paper whose contribution is reading the literature (a review, guidance for practice) states what that literature establishes as its own claims, labelled `synthesis`; and a study may state an earlier result its argument rests on as a supporting claim labelled `synthesis`, with the passage it rests on, instead of only citing it.
- Rule 4: unchanged in what it forbids (`restatement`, `background`): a synthesis is the paper's own reading of what it cites, with that work as support.
- `claimset migrate` lists the claims labelled `extension` that extend the work they cite as support, for the authors to relabel.
- Files of v0.42 and earlier are read as they were written.

## Changes in v0.42 (since v0.41)

Not every planned analysis tests a hypothesis. A study can fix in advance what it will estimate (an effect size, an accuracy, a share), how and on what data, and then report the value, with no rule that would call it supported or not. In a pilot, agents that had planned such estimates could record them only as hypotheses with an invented threshold, or as exploratory results (entrylib:2026.000005). And a plan that required its runs to check the method (convergence, residuals, coverage) had no way to show that a run left a check out.

- §3.3, §3.3.3: new `planning` value `planned_estimate` and claim field `estimate`: the estimands a plan fixed before the data were seen, each binding one observation of the claim's evidence as a test's quantities do. A planned estimate is reported, never supported or refuted. New rules 95 and 96.
- §3.3.3: new test flag `diagnostic_missing`: a deciding run did not report a diagnostic its plan required.
- §5: the flag `unanchored_plan` applies to planned estimates.
- Lab record v0.22 records estimation plans and the diagnostics a plan requires, and exports them here.
- `claimset migrate` brings a v0.41 file to v0.42 by its version alone.

## Changes in v0.41 (since v0.40)

Amended on 2026-11-13: a co-author is recorded as one. A person who did the research with the guarantor and wrote the paper with them had no position of their own: `supervisor` oversees agents, and `contributor` did not produce the paper's content. Converted by its authors, a paper's co-authors were listed as supervisors.
- §3.11: new position `coauthor`, humans only: an author of the research and of the paper reporting it, other than the guarantor; for a claimset its authors converted, an author of the published paper. Rule 15 names it.

Amended on 2026-11-13: the reading view gives the exploration counts in words. It gave the `exploration` object as JSON, which a model reads less reliably than the rest of the view, written as text.
- §2.3: the reading view's `exploration` line says the counts in words, leaving out those that are zero: `exploration 5 questions; hypotheses 11: 6 supported, 3 not supported, 2 inconclusive, 8 from exploration; tests 12: 6 supported, 3 not supported, 3 inconclusive; lab record A7`. With `covers`, it adds the questions the paper covers, the whole lab's counts and the other papers drawn from the lab.

Amended on 2026-11-12: a claimset its authors convert from their published paper names that paper. Such a claimset is native (§3.6), and the paper was linked only as a `manuscript` artefact, which a draft can be too: a reader, and the platform checking that the guarantor is one of the paper's authors and that the paper is published once, could not tell a conversion from a draft.
- §3.1: new optional `paper.published_as` `{id_type, id, version}`: the published paper this claimset restates, by its persistent identifier. Native papers only. New rule 97.
- §3.6, §3.11: a claimset its authors convert from their own published paper gives `published_as`, keeps the `manuscript` artefact, and lists the paper's authors as people, each with an ORCID iD where they have one; the guarantor is one of them. New warning 49 (a native paper whose `manuscript` artefact is a published identifier, without `published_as`).

Amended on 2026-11-12: a principal claim says where it holds and what limits it. In a pilot, claimsets completed by smaller models gave none of their principal claims a scope and declared no limitations, and validated with no word about either (entrylib:2026.000005, C9). New warnings 47 (a principal claim without a scope) and 48 (a principal claim that no limitation affects, directly or through what it rests on). Files stay valid.

Amended on 2026-11-12: the specification and the `claimset` package define the reading view, for models; how a claimset looks to people is a platform's. The page view (`claimset render --html`, the package's HTML) has left the package for the platform that shows it (EntryLib: entrylib/portal), and this version no longer describes it. Nothing about a file's validity changes.

Erratum of 2026-11-13 (§10, warning 22; every version from the baseline). Warning 22 named a recommendation as a sign that a statement holds more than one claim whenever it saw `should` or `recommend`, though §8 rule 1 names "a recommendation added to a finding": a recommendation alone ("Quantile forecasts should be evaluated with the pinball loss") is one claim. A recommendation is now a sign only when the statement shows another sign, when a colon after the recommending word introduces its reason ("sMAPE should not be used: it rewards forecasts that are too high"), or when `, so` joins a finding to it ("M is faster to fit, so practitioners should use it"). The change gives fewer warnings and makes no valid file invalid.

Erratum of 2026-11-12 (§10, warnings 13 and 17; every version from the baseline). Warning 13 asked for an exploratory principal claim to be called exploratory in its assessment rationale, but was given without reading the rationale: it is now given only when no assessment's rationale says `exploratory`. Warning 17 read the digits of names as numbers ("claimset-haiku-2", "GPT-4o", "M4"): a word that mixes letters and digits, alone or joined by hyphens, is now a name and is ignored; a number in scientific notation (`1e-5`) is still a number. Neither change makes a valid file invalid.

Amended on 2026-11-12: a competing interest is declared once. A limitation that restated the paper's competing-interest declaration lowered the score of every claim it named, for something the declaration already tells readers, who see it with the paper. §3.9 says where each belongs; new warning 46.

- §3.9: a competing interest is declared in `paper.declarations.competing_interests`, not repeated as a limitation; a limitation records how the interest bears on the claims it names, and what guarded against it.
- §10: new warning 46.

A planned test's outcome rests on the values its quantities bind. In v0.40 a quantity that bound nothing, or bound several observations, was a warning at most: a claimset whose results were made into tables kept quantities naming result entries that no longer existed, and the outcomes of its planned tests rested on no value, as published.

- §3.3.3, §10: new rule 91. Each quantity of a computed test binds exactly one observation (a result entry or a table cell) of the evidence the claim's support names, with a number at its `field`; only an `inconclusive` outcome may rest on a quantity that binds nothing (warning 41). A quantity may give a `statistic` (from v0.40 as amended on 2026-11-11), which then must be one of §3.4.
- §3.3.3, §10: new rule 92. The rules, evaluated on the bound values, give the claim's `hypothesis.outcome`.
- §9: a correction or revision that restructures evidence (result entries made into a table) rebinds the test quantities in the same version.
- `claimset migrate` brings a v0.40 file to v0.41 and lists the quantities that bind nothing or several observations, to rebind.

Amended on 2026-11-11: a formula too long for a sentence is set on a line of its own. A formula written in a sentence (`$…$`) cannot break across lines: a long one runs past a phone's screen, and a reader sees a fragment. New warning 44 (an inline formula of more than 30 symbols); §8 rule 6 is unchanged.

Amended on 2026-11-11: an agent says what it did in a few words. Agents put their role in their name ("Claude Code (drafting agent)", "Claude Code (correction agent)") because no field held it, and a page listing three of them read "agent" six times; the first agent, named only by its system, had no role at all.

- §3.11: new optional agent field `label`: what the agent did, in a few words ("drafting", "correction", "proof checking", "JSON preparation"), shown beside its name. An agent's `name` is its system's name (Claude Code), never its role. New rule 93 (`label` is a short text, on agents only); new warning 43 (an agent's name that ends in a role in parentheses). Files that name roles in names stay valid.
- A platform's page may show an agent's label after its name; how people are drawn is the platform's choice.
- Lab record v0.21: `claimset lab actor --label` records it, and export carries it.

Amended on 2026-11-11: a claimset submitted alone, outside a package, names no packaged file (§2.5, rule 70). The platform's file route had accepted such a claimset with no error, and would have published it without the files its artefacts name.

Amended on 2026-11-11: a paper may open with a summary in plain language, and a claimset its authors prepare from their own published paper is native. A reader from outside the paper's field met its principal claims first: exact, but written for specialists. And nothing said how an author turns a paper they have already published into a claimset: `converted` and the `converter` are for papers by others.

- §3.1: new optional `paper.summary`: a few sentences in plain language, at most 150 words, saying what the paper asked, what it found and under which conditions, for a reader outside its field. Written for the claimset and approved by the guarantor; never a copied abstract. New rule 94 (a text); new warning 45 (more than 150 words).
- §2.3: the reading view gives the summary after the title.
- §3.6, §3.11: a claimset its authors prepare from their own paper, published or not, is native, written by its agent as `author`, with a `manuscript` artefact naming the paper (its DOI or other identifier in `uri`). Its guarantor is one of the paper's authors.

## Changes in v0.40 (since v0.39)

The guarantor can say which of the paper's findings and terms a reader should take first. The platform shows them at the top of the paper's page, and the reading view lists them.

- §3.1: new optional `paper.highlights`: up to five IDs, in order of priority, of principal claims (each in `contributions`) and of terms the paper introduces (definitions without `source`). The guarantor chooses them; the agent proposes and asks. New rule 90; new warning 39 (a native submission without highlights).
- §2.3, Appendix D: the reading view lists the highlights after the contributions.
- §3.11: an agent's `system` names the harness the agent ran in (Claude Code, Codex CLI, Gemini CLI, opencode and the like), as it names any agent scaffold. The lab record records it for each agent (lab record v0.21), and export carries it here. A clarification: the field is unchanged.
- `claimset migrate` brings a v0.39 file to v0.40 by its version alone; highlights are left for the guarantor to choose.
- §8 rule 6: `$$…$$` sets an equation on a line of its own (a model's defining equations, long expressions); `$…$` stays in the sentence. No rule changes.
- §9: what a reader finds at a retracted or removed claimset's address. A retracted claimset is served with `status: retracted` and its `status_notice`; a removed one, by a notice `{"id", "status": "removed", "notice"}`. No file changes, and no rule.

Amended on 2026-11-10: tables are the standard form of numerical results. A claimset exported from a lab record listed every result of its runs as a result entry, one per number, under the script's names and at full float precision: published, an evidence object read as a list of 15 to 46 lines in no order.

- §3.4, *Tables are the standard form* (new): more than a handful of numbers from one evidence object are a table, rows the compared units and columns the variables; a claim cites the rows it rests on; result entries remain for a single headline number and for what a cell cannot hold; full-precision values go in a data artefact the table names. New warning 40. Files that list results stay valid.
- Lab record export (lab record §9) writes tables, and every result of the record to a CSV artefact.

Amended on 2026-11-11: a test's quantities bind table cells. A claimset whose results were made into tables kept quantities naming the old result entries, which bind nothing, and its validation said nothing: the outcomes of its planned tests rested on no value.

- §3.3.3, *Quantities and table cells* (new): a quantity binds a table cell as it binds a result entry, with the table's, row's and column's conditions; a quantity may give a `statistic`, which the cell's must be (the mean and the median of one variable); quantities are rebound when the evidence is restructured. New warnings 41 (a quantity that binds nothing, several observations, or no number) and 42 (the rules, evaluated, give another outcome). Files of v0.40 stay valid; in v0.41 both are errors.
- §3.4, *Tables are the standard form*: the worked example is the table of entrylib:2026.000001 v2.

## Changes in v0.39 (since v0.38)

Tests planned outside a Claimset lab record can be reported as planned. A study preregistered on OSF or AsPredicted, a registered report and a trial in a trial registry report their hypotheses, outcomes and confirmatory tests in the same fields as a claimset exported from a lab record.

- §3.3, §3.3.3: a claim's `hypothesis` may come from a registration or from the paper itself, not only from a lab record. `hypothesis.lab_event` is given for claims exported from a lab record, and only for them.
- §3.3.3: a test's `registration` is the ID of the registration in `references` (§3.13), so it has an identifier type: the DOI of an OSF registration, a trial registry number as a CURIE, an archived URL. A confirmatory test names the plan it was planned under, `lab_plan` or `registration`. New rule 81.
- §3.3.3: new `planned_at_anchor` value `registry`: `planned_at` is the date a public registry records for the registration, and may be left out when it is not at hand, since the registry holds it (rule 43 revised, warning 36).
- §3.3.3, *Tests registered outside a lab record*: how a registered test is recorded, in native and converted papers. A rule the converter reconstructs is `inferred` in `field_provenance`.
- §3.9: new limitation category `deviation`, a departure from the plan a test was planned under. New warning 34: a claim `confirmatory_with_deviations` without a limitation of that category.
- Rules 42, 44 and 46 (revised): only claims exported from a lab record need `hypothesis.lab_event`, `paper.exploration` and its counts.
- `claimset migrate` turns the registration URI of a v0.38 test into a reference.

Uncertainty is typed, so numbers from different papers can be compared by machine: a mean ± SD and a mean ± SE, a 95% confidence and a 95% credible interval, a measurement's statistical and systematic uncertainty are no longer told apart only in text.

- §3.4, *Uncertainty* (new): a result, and the estimate of a single-estimate study, may carry `uncertainty`, a list of components `{kind, value}` (±) or `{kind, plus, minus}`: `sd`, `se`, `stat`, `sys`, `total` or `unspecified`, with a `label` naming a component's source and a `level` when it is not one standard deviation.
- §3.4: an interval may say its `kind`: `confidence`, `credible` or `prediction`.
- §3.4, *Tables*: the reserved condition key `uncertainty` marks a column that holds the uncertainty of another (`{"variable": "D8", "conditions": {"uncertainty": "sd"}}`).
- §3.3.3: a test quantity may read a component's value (`field: "uncertainty.se"`).
- §3.4: two new value forms. A **limit** `{bound, limit, level}`: the value is known only to lie below (`upper`) or above (`lower`) a number, as an upper limit on a cross-section at 95% confidence or a concentration below the detection limit. A **range** `{min, max, level}`: the value is a span, as yields of 36% to 77% across substrates or a mass region excluded at 95% confidence. Rule 66 revised; a test quantity may read `value.limit`, `value.min` or `value.max`.
- New rule 82 (intervals and uncertainty well formed); rule 47 revised (a quantity's `field` is from the list); warning 17 counts uncertainty values; new warning 35 (a native paper's interval without a kind, or an `unspecified` uncertainty).

Things the sciences study have kinds of their own. Field trials put cell lines under `population`, compounds, genes and particles under `other`, and primary sources under `data`; a search for claims about a compound or a gene then depends on text.

- §3.2, *Kinds*: five new kinds: `substance` (a chemical element, compound, mixture or formulation), `organism` (a taxon, strain or breed), `biological_material` (a cell line, antibody, plasmid, tissue or specimen collection), `entity` (any other physical thing named as such: a gene or protein, a particle, a device, a celestial body, an object) and `source` (one primary source read as evidence). *Things and their roles* says how they differ from `intervention`, `population` and `data`, and which registries their `identifiers` come from.
- Warning 28 (revised): the new kinds are parts of a study that a setup should name.

Smaller gaps from the field trials:

- §3.1: `paper.collaborations` names the collaborations a paper is published on behalf of (the ATLAS Collaboration). A collaboration is not a contributor: people answer for the research (v0.36). New rule 85.
- §3.1: a funding entry may say its `kind`, `grant` or `in_kind` (vouchers, materials, services), and the funder's `role` in the work. Rule 69 revised.
- §3.2: a `setting` may give its `location`, a list of points in decimal degrees; a `variable` may say which constructs it `measures` (a single item measuring trust). New rule 83.
- §3.3: claim type `mechanistic` (how an effect comes about: its steps, intermediates or processes); novelty `not_applicable` for secondary and supporting claims that are not findings (a control, a routine check). New rule 84.
- §3.7: relation `disputes_evidence`: the claim argues that the target's evidence does not establish it, without asserting the opposite. Within a paper and to other works.
- §3.4, qual profile: analytic approach `source_criticism`.
- §3.4, *Dimensions*: a control or baseline lies on a group's dimension without being a member, when it is of the group's kind (a mock transfection beside four knockdowns). Rule 66 revised.
- §3.6: material in a paper's supplementary information, and material behind a subscription, is `public`; the `comment` says which.
- Rule 6 revised: an interpretive claim's warrant may be the one on its argument support entry, not given twice.
- §2.6: the baseline is set when the platform launches; until then only the current version is accepted (rule 79 revised), and files of v0.37 and v0.38 are brought over with `claimset migrate`.
- New rule 86: every field has the type this specification gives it. The validator reports a value of the wrong type (a list where one ID belongs) instead of failing on it, in files of every version.

From the second round of field trials:

- §3.4: a result, or a table column, may say what kind of `statistic` its value is (`mean`, `difference`, `odds_ratio`, `standardised_mean_difference`, `nnt`, …), and that it is `approximate` when the source gives it only approximately ("about 1.5-fold"). New rule 87.
- §3.2: a `variable` or `setting` may give the `unit` of its values, so that a condition keyed by it has a unit (`{"D9": 126.5}` in GeV); an `intervention` may say what it `targets` (the gene a knockdown acts on). New kind `process` (a reaction, a decay, a pathway). New rule 88.
- §3.4: `se` covers the posterior standard deviation of a Bayesian estimate. §3.3.3: a trial registry entry's CURIE uses the prefix the Bioregistry gives the registry.

Evidence that is direct observation:

- §3.4, *Profile `observation`* (new), and §4: support kind `empirical_obs`, pointing to evidence of profile `observation`, for claims that rest on what an instrument or an observer recorded and the paper shows: an image (a micrograph, a blot, a telescope image), a spectrum, a determined structure, a described specimen, a recording. The evidence lists its `records`, each `{kind, artefact, description}`, and what was seen is its results. *Choosing the profile* separates it from `quant` and `qual`. New rule 89, warning 37; warnings 8, 17 and 25 apply to it as to `quant`.

Reading one claim:

- §2.3, *Claim bundles* (new): one claim with everything it rests on, as JSON and as a reading view (`claimset render --claim C4`), for the platform's claim pages.

Amended on 2026-11-09, for statistics the list did not name (geometric means, quantiles at a given probability, expectiles, the moments of a distribution) and for tables whose rows are statistics:

- §3.4: `statistic` is a name from the list or, for a family that takes parameters, an object `{name, …}`: a mean's `kind` (`arithmetic`, `geometric`, `harmonic`, `trimmed`, `winsorised`) and `trim`, the `probability` of a quantile or an expectile, the `order` of a moment and whether it is `central`, whether a kurtosis is `excess`, and a `label`. New names: `expectile`, `mode`, `min`, `max`, `sum`, `sd`, `variance`, `iqr`, `mad`, `coefficient_of_variation`, `skewness`, `kurtosis`, `moment`, and `other`, which needs a `label`. The list is grouped by what a statistic does. Rule 87 revised; new warning 38 (`other`).
- §3.4, *Tables*: a row may carry `statistic` and `approximate` for its values, as a column does (a table whose rows are the mean and the median of each method's errors); a cell's statistic is its row's or its column's, never both. Rules 48 and 87 revised.
- §3.4, *Tables*: an interval's bounds as columns are told apart by a condition `bound`; the example no longer used `statistic` as a condition key.
- A file valid before stays valid: a statistic given as a name means what it meant.

Amended on 2026-11-09, at the platform's launch:

- §2.6: v0.39 is the baseline. Every file valid under v0.39 stays valid under it for good, and every later version keeps v0.39's rules for files that follow it. Rule 79 refuses a file following an earlier version, pointing to `claimset migrate`. From here on, v0.39 changes only by errata (§2.6).

## Changes in v0.38 (since v0.37)

The format becomes a core with extensions. The core holds what every field shares and what claims are compared by across fields: claims and their atoms, support, definitions, observations, assumptions, limitations, provenance and contributors. An extension adds the detail one kind of work needs (the glosses of linguistic examples, the structures of compounds, the endpoints of a trial), in blocks of its own on the objects it concerns. Extensions have their own versions, so one can be added or revised without a new version of the core, and a paper uses as many as it needs.

- §2.7 (new): extensions. A file declares the extensions it uses in the top-level `extensions` (`{"linguistics": "0.1"}`); an object holds an extension's fields in its `ext` block (`"ext": {"linguistics": {...}}`). An extension adds fields; it never changes the meaning of a core field or adds values to a core list, and a file with every extension block removed is a valid core file. Extensions are specified in `spec/extensions/`.
- New rule 80: extensions are declared, known to the validator and used only on the objects they allow. Rules of an extension are numbered within it (`linguistics.1`). New warning 33: a declared extension that no object uses.
- §3.4, *Excerpts*: an excerpt's `gloss` (Leipzig glossing) moves to the linguistics extension, `ext.linguistics.gloss` on the result. `translation` stays in the core: any excerpt not in English may have one. `claimset migrate` moves glosses from v0.37 files.
- §3.3.3: the test's frameworks and their required parameters are defined here (they were defined in the lab record, which now refers to this specification: the claimset specification is the vocabulary of the lab record). A quantity names the result it binds by `variable` (was `quantity`), as observations do.
- The qualitative extension (`spec/extensions/qualitative-v0.1.md`) takes the codebook, the codings and the counts of coded material: a code's criteria are `ext.qualitative.code` on its definition; the test flags `coded_before_plan` and `codebook_changed_after_plan` and the counts a test is decided by are `ext.qualitative` on the claim. `claimset migrate` moves them.
- §2.6: files of v0.37 stay valid, checked by the v0.37 rules (a frozen validator).

## Changes in v0.37 (since v0.36)

The platform is named EntryLib (entrylib.org), so its provisional identifier is renamed before any claimset is published with it.

- §7, rule 76: the provisional identifier is `entrylib:<year>.<number>` (`entrylib:2026.000123@v2#C3`), formerly `liblm:`.
- Companion revision specification v0.5: registry folders `entrylib_<year>.<number>`.

Amended on 2026-11-05, for qualitative research kept in a lab record (lab record v0.16 to v0.18):

- §3.3.3, `test.flags`: the lab record's flags `sources_captured_after_plan`, `coded_before_plan` and `codebook_changed_after_plan` are valid flags; a claim exported with them failed rule 47.
- §3.4, *Excerpts*: an excerpt's `locator` can be structured, `{artefact, start, end, lab_event}`: the artefact holding the source (a captured source exported from a lab record) and the excerpt's character positions in its text, so a reader can find the passage and a validator can check it against the packaged file. New rule 78.
- §3.13, rule 51: a `url` reference may lack `archive_uri` when an artefact naming it holds a captured copy with its hash (a page behind a sign-in cannot be archived); new warning 32.
- §3.4, qual profile: `analytic_approach` gains `content_analysis`: coding material against a codebook and counting the codes, as a lab record's counts do.
- Appendices A and C give `schema_version` 0.37 (they still said 0.34 and 0.17).

Amended on 2026-11-05, before the platform goes live, for compatibility between versions:

- §2.6 (new): what `schema_version` means, and the compatibility promise. v0.37 is the baseline: a file valid under v0.37 or any later version stays valid under that version for good, checked by that version's rules, by every later validator. Rule 79 refuses a file following a version older than v0.37 (pointing to `claimset migrate`) and, with a message of its own, a file following a version newer than the validator, so the reader knows the validator is behind, not the file.

## Changes in v0.36 (since v0.35)

One person answers for a claimset's research: its main author, the person to contact about it, who submits it. Accountability then rests with someone the platform can identify, ask and hold to it: a person with an ORCID iD. Several guarantors split an answer that should be one person's. Co-authors and other people who took part are listed as supervisors and contributors, with their CRediT roles and ORCID iDs. The fidelity of a conversion is a separate matter, answered for by a separate party, which may be an organisation.

- §1 principle 9, §3.11: a claimset has at most one guarantor, a person (`type: human`) with an ORCID iD: the main author, named as the person to contact, who submits the claimset and confirms it on the platform. A native paper has exactly one. A converted paper has at most one, a source author who has claimed the conversion.
- §3.11: an organisation is a contributor only as the `conversion_guarantor` of a converted paper, which answers for the conversion and may be a person or an organisation. Organisations hold no other position: a funder is recorded in `paper.declarations`, an institution in a person's `affiliation`.
- Rules 14, 16, 17 and 32 revised. `claimset migrate` lists organisations in other positions and extra guarantors to resolve.
- Companion revision specification v0.4: the guarantor of the current version submits a revision, and may hand the claimset over to another person, who confirms as at first publication.

## Changes in v0.35 (since v0.34)

The platform publishes claimsets before it has a DOI prefix of its own, so it needs an identifier it can assign today and keep forever; and a package is accepted by the platform only within limits that the tools can check before submission.

- §7: the platform's provisional identifier, `liblm:<year>.<number>` (renamed `entrylib:` in v0.37), assigned at publication until the platform registers DOIs. It is permanent: a claimset first published with it keeps it in every version. Global IDs extend it as they extend a DOI (`entrylib:2026.000123@v2#C3`). §2, §2.2 and rule 27 name the claimset's identifier rather than only a DOI.
- New rule 76: the form of a claimset identifier, in `paper.id` and in every target with `id_type: claimset`.
- §2.5: limits on a package (number of files, size of each file and of the whole, file types, paths). New rule 77, checked by `claimset validate` on a package and by `claimset package` when it builds one.

## Changes in v0.34 (since v0.33)

Anyone in any field should be able to write a claimset, and search should rest on what every claimset states. So what search and verification depend on, and every field can state honestly, is required; and what wrongly excluded a field's normal practice is allowed.

- §3.2: `kind` is required on every definition, so that every term can be found and linked by what it names. Rule 63 revised.
- §3.4: a `setup` is required on every evidence object except formal ones: search by what was studied, on what cases, how and through what lens rests on it, and every empirical field can fill its roles. Rule 61 revised; warning 28 keeps only its second part.
- §3.10: `availability` is required on every evidence object and artefact, with the new level `not_stated` for material whose availability the paper does not state, so that a paper's silence is recorded rather than guessed. New rule 75; rule 12 revised; new verifiability flag `availability_not_stated` (§5).
- §8 rule 4: qualifiers that bound where a claim holds go in `scope`; epistemic qualifiers ("suggests", "may") and magnitude ("slightly") are part of what is claimed and stay in the statement. Qualitative and humanities work state claims with such qualifiers as a matter of method.
- Companion lab record v0.14: a supervisor's approval can be recorded by an agent on the supervisor's behalf, with the supervisor's words.
- §2.4: converted papers are kept in a collection folder, `claimset/<collection>/<name>.claimset.json`, named from the source's identifier (`doi-10-1016-j-ejor-2022-04-040`, `arxiv-2401-01234v2`). New warning 31.
- §7: the claimset's DOI: registered with DataCite, one DOI for all versions of a claimset, with the suffix `claimset.<year>.<number>` that carries no other information.

## Changes in v0.33 (since v0.32)

Assumptions listed on a term's definition were inherited through the evidence: every claim resting on an evidence object took the assumptions of every term its setup names. A comparison of five methods then gave each claim the assumptions of all five, so that "VETS F has the highest pinball values of the five models" was shown as resting on the error assumption of VETS D, and a claim about ETS on the error assumptions of CES, against which it was only compared.

- §3.2, *Assumptions of a term*: a claim inherits the assumptions of the data, design, variables and setting its evidence's setup names (roles `cases`, `procedure`, `lens`, `context`), and, of the things studied (role `studied`), only those of its own subject: the term its `about.subject` names, or each member when the subject is a group. The comparator's assumptions are not the claim's. A claim without `about` inherits from every term its setup names, as before.
- Warning 15 and the reading view (§2.3) count and show the assumptions inherited this way.
- §3.6, warning 9: an artefact that is another work the paper uses and cites (it names its `reference`), and that is not a file of the submission package, needs no `licence`: the licence is the cited work's, recorded where that work is described. The paper's own artefacts and every packaged file still state theirs.
- §8 rule 5: a term marker's text is plain; it holds no other marker. A nested marker is an error (rule 1).
- Warning 25 does not ask about a secondary result that stands in a relation to another claim of the paper (one that qualifies a principal claim states its limit), and §8 rule 7 does not count "statistically significant" as rhetoric.

## Changes in v0.32 (since v0.31)

Every field reports its findings as values of something observed on something under some conditions: a reaction time per participant and condition, the expression of a gene per cell line and treatment, the yield of a reaction per catalyst and temperature, whether a construction is attested per language and period, the outcome of an appeal per court and year, the accuracy of a model per benchmark, whether a theme appears per participant. Until v0.31 results were numbers labelled with free text, tables held numbers only, figures were opaque, the materials, registries and declarations of most fields had no place, and files could not travel with a submission. This version records results as observations over the terms of the study, the model of the W3C RDF Data Cube, SDMX and the observation models of the sciences, so that results can be found and compared across papers in any field.

- §3.4, *Observations*: a result is an observation: a `variable` (was `quantity`), a typed `value` (a number, a category, a boolean, or an excerpt), its `conditions` as coordinates over dimensions, and optionally a unit (UCUM), an interval and `n`. Variables, dimensions and category values name definitions; a dimension that is a group (§3.2, *Groups*) takes its members as values. A table is a compact form of many observations, with typed cells and columns that may carry their own conditions. Results and tables may appear in any evidence except formal. Rules 38 and 48 revised; new rule 66.
- §3.4: values read off a figure or a recording record it in `read_from`, with their precision. Excerpts replace the `exemplars` of the qualitative profile; they carry their locator and, for linguistic examples, a gloss and translation.
- §3.6, *Figures*: a figure has a `function`: `data_plot` (shows observations), `specimen` (an image or recording that is itself evidence, read into observations) or `diagram` (illustrates; never evidence). Data plots name the observations they show (`shows`) and may give their `encoding`. New artefact kinds `instrument`, `stimulus`, `codebook` and `recording`. Bulk data files name what each column holds (`columns`, after W3C CSVW), and their rows are citable (`A4#row=12`, RFC 7111). New rule 67; the flag `figure_without_data` revised.
- §3.2: the kind `measure` is renamed `variable`: what is recorded or observed about each case, in any field. Definitions gain `identifiers`: registry identifiers of the thing the term names (`chebi:15377`, `ncbitaxon:9606`, `rrid:AB_2138153`, `ecli:…`, a data set's DOI). Definitions gain `part_of` (a parameter or component of a method, a subset of a data set, a subscale of an instrument, an article of a statute) and `broader` (a variant or subtype of another term), beside the `members` of a group. Algorithms are written as pseudocode. New rule 68.
- §3.1: papers gain `declarations`: funding (funder by ROR, award), competing interests, ethics approval and consent. New rule 69; new warning 29.
- §4: identifier type `curie`, a compact identifier `prefix:local` from a shared registry of prefixes, for works and things that DOIs do not cover (legal sources, database records, biological resources).
- §2.5, new: a submission is a package, the claimset with the files it names (BagIt); the platform stores the files and assigns their URIs at publication. New rule 70.
- §2.3: the reading view shows observations, figure functions and what they show, identifiers and declarations.
- Links the format could not express until v0.31:
  - §3.7: a relation may target a claim of the same paper (`id_type: local`), with the new types `explains` (the claim explains the target's result) and `qualifies` (it states an exception, boundary or condition of the target). `depends_on` stays for premises. Rule 34 revised; new rule 71.
  - §3.4: evidence names the evidence it is `derived_from` (a re-analysis, a subset, a pooling), so readers see when results share data. New rule 72.
  - §3.2: a definition lists the `assumptions` the thing it names rests on (the error distribution of a model, the randomisation of a design); evidence whose setup names it inherits them. New rule 73; warning 15 counts them.
  - §3.4: a contrast between two positions on a dimension (a difference, a ratio, an effect size, the p-value of a comparison) is an observation with the reserved condition `comparator`. New rule 74.
  - §3.2, §8: definitions mark the terms they use (`[[D4:…]]`), and a term the paper defines in its own words that is a standard or another paper's term says so by `identifiers` or `source`.
- Companion lab record v0.13 renames the term kind `measure` to `variable`. Files written under v0.31 are brought over with `claimset migrate`, which renames `measure` and `quantity` and lists what needs judgement (figure functions, excerpts that were `exemplars`, declarations); `claimset validate` accepts a submission package as well as a file.

## Changes in v0.31 (since v0.30)

A claim about a group of methods ("CES has the lowest error of ETS, ARIMA and the Theta method") and a claim about one of them ("CES has a lower MASE than ETS") were not connected: the group was one definition whose text listed its members, so a reader looking for what is known about ETS did not find the first claim.

- §3.2, *Groups*: a definition can name its `members`, the definitions of the things it groups. A claim about a group is not a claim about each member unless its statement says so. New rule 65.
- Warning 28 counts a group or its members as named in a setup that names the other, and asks nothing of claims resting on formal evidence, which has no setup.

## Changes in v0.30 (since v0.29)

A reader looking for papers asks what they studied, on what, how, and what they found about it: "which papers compare ETS with ARIMA on the M4 data by MASE", "what is known about role ambiguity among rural nurses". Until v0.29 the answer was spread over three partial records of the same thing (free-text `scope`, the forecasting-shaped `setup` of evidence, the closed lists of the qualitative profile), and the atom that §8 asks a writer to form first was never written down. This version records one frame of a study, in terms that fit any empirical design, and records each claim's atom over that frame, so that papers and claims can be found by the things they are about, whatever their field or method.

- §3.4, *Setup*: the roles are renamed and generalised so that they fit quantitative, qualitative, simulation and mixed designs: `studied` (was `compared`), `cases` (was `data`), `procedure` (was `design`), `lens` (was `measures`), and a new role `context`. A table maps the roles onto PICO (trials) and SPIDER (qualitative evidence synthesis). Setup is recommended for every evidence object except formal ones. Rule 61 revised; new warning 28.
- §3.2: definitions gain `kind`, a closed list saying what sort of thing a term names (a method, a population, a measure, a concept, …). Required for definitions named in a setup or in a claim's `about`. New rule 63.
- §3.3.5, new: claims gain `about`, the claim's atom (§8 rule 1) recorded as fields: `subject`, `relation`, `object`, `comparator`, `conditions`. Slots hold definition IDs, or short text for things the paper does not define. Required for principal claims, recommended for the others except assumptions. New rule 64; new warning 27.
- §2.3: the reading view shows each definition's kind and leaves `about` out (the statement says it in words).
- §11, §12: the platform resolves defined terms to shared entities across papers; alignment with PICO, SPIDER and the statement model of nanopublications and Wikidata.
- §13: new open question 10: the frame is to be tested by a coding exercise across paper types; roles, kinds or slots that coders cannot assign consistently are revised in a later version.
- Appendix A and D updated; new Appendix E: a qualitative paper.
- Companion lab record v0.12 records terms, hypothesis atoms and plan setups before the data are seen, and exports them as definitions, `about` and `setup`. Files written under v0.23 to v0.29 are brought over with `claimset migrate`, which renames the setup roles and lists the kinds and atoms left to add.

## Changes in v0.29 (since v0.28)

A definition of a paper's own method written as a description of its formula ("an exponentially weighted sum, the weights being powers of …"), or of a variant as "the same equations at lag m", leaves a reader unable to compute or check the method, and the claims about it then rest on a model nobody can reconstruct.

- §3.2, *The paper's own method or model*: its definition gives the equations that define it, as the paper writes them, every one of them; a variant gives its own equations in full; a form derived from another (an underlying state-space model) is a claim, not part of the definition.
- New warning 26 flags a definition of the paper's own that a formal claim names but that contains no mathematics (§10.4).

## Changes in v0.28 (since v0.27)

A claimset exported from a lab record numbers its claims in the order the hypotheses were written, and a hand-made one in the order its claims were found; neither is the order of the paper's argument, and the reading view follows file order.

- §9: claims are listed in reading order, and before the first submission their IDs follow that order (`claimset renumber`). After publication IDs never change: a revision keeps every ID and places a new claim where it belongs in the file, with the next free number.

## Changes in v0.27 (since v0.26)

Splitting comparisons into atoms showed how many claims of a converted paper only read off its tables: each sentence of a results section became several claims that nothing rests on, burying the contributions, while the tables already record every value.

- §3.3, *Secondary claims*: a secondary claim resting on evidence (a result) is written only when a claim, a warrant or an open question rests on it, or when it states a loss, limit or null result of the paper's own method. Other results stay in the result tables of their evidence (§3.4).
- New warning 25 flags a secondary descriptive claim resting on evidence on which nothing rests (§10.4).

## Changes in v0.26 (since v0.25)

"One assertion per statement" was judged sentence by sentence, and comparisons kept growing: several methods, several comparators, several conditions in one statement. A claim is now defined by its parts, so that it can be checked.

- §8 rule 1: a claim is one atom: one subject, one relation, one comparator (if any), one set of conditions. Rule 2: atoms are grouped only when they share subject, comparator and conditions and differ in the measure or summary; the paper's conclusions over several atoms are claims of their own that depend on them.

## Changes in v0.25 (since v0.24)

Tables carry the numbers; claims carry what the paper concludes from them. Statements that retell a table's values add length and transcription errors, and tell a reader nothing the table does not.

- §3.4 *Tables and claims*: a claim is written for a conclusion the paper draws from a table, states the pattern and cites the table or its rows; it repeats a value only when the conclusion turns on it. A claim that only retells a table is not written.
- New warning 24 flags a statement that repeats three or more values of the tables it cites (§10.4).

## Changes in v0.24 (since v0.23)

Papers carry statements that are neither shown nor used: framing, promise, asides that distract from what the paper establishes. And they carry honest questions they leave open, which have had nowhere to go but a claim.

- New top-level `open_questions`: questions the paper raises and leaves open, conjectures and directions for further work, as questions rather than claims (§3.14). New rule 62.
- §8 rule 9: a claim the paper neither shows nor uses is not a claim. New warning 23: a claim that is not principal, has no warrant, is not formal, rests only on argument, consensus, expert judgement or nothing, and on which no claim rests; the message names rhetorical wording when there is some (§10.4).

## Changes in v0.23 (since v0.22)

An evaluation is made of parts that many claims share and that a reader, a reviewer or another paper needs to name one at a time: what is compared, on what data, by which design, measured how. And a sentence of a paper often carries more than one claim.

- Evidence gains `setup`: the parts of the evaluation, each a definition, by role: `compared`, `data`, `design`, `measures` (§3.4). New rule 61.
- §8: how to tell that a statement holds several claims; new warning 22 flags the usual signs (§10.4).

## Changes in v0.22 (since v0.21)

Novelty is a statement about a search, not a fact: a claim is new only as far as its authors looked. Models read labels literally, so the label says what is known.

- `novelty: new` is renamed `no_prior_found`: the authors found no earlier result stating the claim. A claim with this label cites the closest earlier result they found, as a relation with a note on how the claim differs, when there is one (§3.3).
- Assumption claims have no novelty: they are taken as given, not found. New rule 60 (§10).
- Novelty is judged in review apart from credibility (revision specification §7); §6 corrected: review scores are given by the reviewer, not computed.

## Changes in v0.21 (since v0.20)

A published claimset is reviewed, and its author may answer the review with a revised version. Reviews, responses and resolutions are documents beside the claimset, specified in the revision specification (`spec/claimset-revision-v0.1.md`); this specification changes only where the claimset file meets them.

- Versions arise by correction or by revision (§9). A revision submission names the claimset in `paper.id` without a `correction_reason`; rule 25 revised (§10).
- New platform-assigned field `paper.answers`, the response a revision carries; the operations of `paper.changes` gain `addresses`, the review comments they answer (§2.2).
- `test.addresses`: the review comments whose resolution test a planned test ran (§3.3.3).
- §6: reviews, responses, resolutions and scores are platform records; the reading view the platform serves may add their state (§2.3).
- New rule 59 (§10).

## Changes in v0.20 (since v0.19)

Checks for problems in how a study was run and reported, found when reviewing a real claimset: numbers that no recorded result produced, the same computation recorded twice, new claims resting on established knowledge, contributions an unmitigated limitation could reverse, and links to code that move. They are warnings: nothing new is required.

- New warnings 17 to 21 (§10.4).
- New test flag `reproduces_prompting_result`: the confirmatory test gave the same result as the exploratory run that suggested its hypothesis (§3.3.3; lab record §5.7.5).
- `exploration.hypotheses.from_exploration`: how many hypotheses exploration suggested (§3.1.1); new rule 58 (§10).
- Artefacts gain `archive_uri`, a persistent copy of the exact version; links to code on a git host name a commit, and the platform archives that commit at publication (§3.6, §11).

## Changes in v0.19 (since v0.18)

A repository can hold several studies and several papers, which may build on each other before they are published.

- New §2.4: papers live in `claimset/<study>/<paper>.claimset.json`, with their reading view beside them; a version submitted or published is marked by a git tag, not by renaming the file.
- `paper.study`: the name of the study a paper comes from (§3.1).
- `exploration.covers`: a paper that reports some of its lab's questions says which, gives the whole lab's counts and names the other papers (§3.1.1).
- New identifier type `claimset_local`: a claim or paper of the same repository that is not yet published, replaced by its global ID at publication (§4, §3.7, §3.13).
- New rules 55, 56 and 57 (§10).

## Changes in v0.18 (since v0.17)

Claims are not all equal: a reader needs the contributions and what they rest on in full, and the rest briefly. Prior work a paper uses as data, software or an implementation is linked like other prior work.

- New claim role `secondary`: a finding of the paper that no contribution rests on (a side result, a negative or null result reported in its own right). `supporting` now means only a claim that a contribution rests on, directly or through other claims (§3.3).
- §3.3.4: prior work enters in four ways, the fourth being data, software or an implementation the evidence uses (an artefact pointing to the reference); what the paper cites as an example or as background is left out. A claim the paper makes in several places (abstract, introduction, body, conclusions) is one claim; a conclusion broader than what the body establishes is its own claim. In converted papers, secondary claims are kept only when they report results.
- Artefacts gain `reference`: the cited work the artefact is taken from (§3.6, §3.13).
- Reading view: claims are grouped by role, principal first; non-principal claims whose only support is argument or none are grouped last, under CLAIMS WITHOUT EVIDENCE (§2.3, Appendix D).
- New rule 54; rules 4 and 51 revised; new warnings 15 and 16 (§10).

## Changes in v0.17 (since v0.16)

A claimset is stored as JSON for tools and read by models as plain text. The file of a converted paper carries only what its source says, not the converter's judgements.

- New §2.3: the reading view, a plain-text rendering of a valid claimset for reading models, made mechanically by `claimset render`. It keeps everything a reader needs to understand, use or challenge the claims, and leaves out what serves tools, audit and publication. Reference rendering in Appendix D.
- Strength assessments: `by: converter` is removed. In converted papers, assessments record only a strength the source itself states (`by: author`); judgements of a conversion and of its claims are platform assessments (§5, §6). New rule 53.

## Changes in v0.16 (since v0.15)

A claimset contains only the paper's own claims. Prior work is linked, not restated: as cited support of the claims that use it, as relations that position the paper's claims, and as borrowed definitions. Cited works are listed once.

- Claims are the paper's own: `role: background` and `novelty: restatement` are removed; rule 4 revised (§3.3, §3.3.4).
- New top-level `references`: each cited work once, with an ID (`B1`, …), cited by ID from support, relations and definitions (§3.13, §4).
- Relations gain type `addresses` (the claim answers a problem, gap or limitation stated in the target), an optional one-sentence `note`, and may point to a reference (§3.7).
- §3.3.4 rewritten around the three ways prior work enters a claimset.
- New rules 51 and 52; rules 4, 10, 34 and 41 revised (§10).

## Changes in v0.15 (since v0.14)

What belongs in a claimset is decided by two tests that need no knowledge beyond the paper: attribution (whose is it, as the paper's own citations say) and function (does the paper's argument use it). Converted papers can cite works whose reference list gives no identifier, and record the source's evident errors they correct.

- Principle 13 corrected: a claimset is shorter than the body of the paper (its text without the reference list); measured conversions do not support "much shorter" for dense papers (§1).
- New §3.3.4: what belongs in a claimset. Definitions explain in full only the terms the paper introduces or uses in its own sense; borrowed terms are named with their source and what this paper specifies. General statements the paper does not attribute are kept only if its argument uses them (§3.2, §3.3.4).
- New identifier type `reference` for cited support and definition sources: the reference as printed in the paper's reference list, for works the list gives no identifier for (§4).
- `converted_from.corrections`: evident errors in the source that the conversion corrected, each with what was printed and what was recorded (§3.1).
- New rules 49 and 50; new warning 14 (§10).

## Changes in v0.14 (since v0.13)

A claimset is a distillation of a paper's argument, not a re-encoding of its data and derivations. Converting a results-heavy, derivation-heavy paper under v0.13 produced a claimset about four times the paper's length; this version makes the compact form the normal one.

- New principle 13: a claimset is a distillation (§1).
- Evidence gains result tables (`tables`): a table of numbers with shared conditions, row labels and named columns, instead of one `results` entry per number; rows can be cited (§3.4, §4).
- Evidence gains `source_spans`. In converted papers, a derivation is referenced in the source rather than restated: formal evidence may give `source_spans` instead of `steps` (§3.4).
- Granularity rule extended: a comparison the paper makes across several measures or datasets is one claim stating where the method is better and where it is not (§8).
- New rule 48; rules 7 and 38 and warning 8 revised (§10).

## Changes in v0.13 (since v0.12)

Converted papers may come from sources under non-commercial licences, and keep their restrictions.

- Rule 31 revised: a source may be converted when its licence permits derivatives, including non-commercial (NC) licences; licences that forbid derivatives (ND) or reserve all rights still exclude conversion. The claimset's licence keeps every condition of the source licence: NonCommercial stays NonCommercial, ShareAlike stays ShareAlike (§3.1, §10.3).

## Changes in v0.12 (since v0.11)

Planned tests carry the decision rule they were planned with, so readers can check the verdict against a rule fixed before the data were seen.

- New claim field `test`: the inferential framework, its parameters (significance level, test, sidedness, correction for multiple tests, sample size and stopping rule, equivalence bounds, prior, thresholds), the rules for `supported` and `not_supported`, and whether the verdict was computed from recorded results or judged (§3.3.3).
- `not_supported` now means refuted under a rule stated in advance; a test that met neither rule is `inconclusive` (§3.3.3).
- A hypothesis tested more than once gives one claim per test, so no test goes unreported (§3.3.3).
- `exploration` gains `hypotheses.open` (hypotheses never closed) and `tests` (planned tests and their verdicts); its counts are lower bounds of the exploration (§3.1.1).
- New rule 47; rules 45 and 46 revised for the new counts (§10).

## Changes in v0.11 (since v0.10)

Links claimsets to the lab record, the running record of the research from which a claimset is distilled.

- Claims record the hypothesis they came from and its outcome (`supported`, `not_supported`, `inconclusive`), so negative results are ordinary claims in the same claimset (§3.3.3).
- Claims record whether they were planned: `planning`, `planned_at` and the strength of the timestamp, `planned_at_anchor` (§3.3.3).
- Paper-level `exploration` summary: how many hypotheses were tested, supported, refuted, revised and abandoned, and how many runs were made (§3.1).
- New artefact kind `lab_record`, with `withheld_events`; evidence can name the lab runs it came from (`lab_runs`) (§3.4, §3.6).
- New verifiability flags `lab_record_withheld`, `lab_events_withheld` and `unanchored_plan` (§5).
- New rules 42–46 and warning 13. Earlier rules are unchanged.

## Changes in v0.10 (since v0.9)

Prompted by the second test claimset.

- Checks are recorded, not just their result: new claim field `checks` lists each independent check with its outcome (`confirmed`, `disputed`, `inconclusive`) and extent, so a failed or partial check is visible instead of collapsing into `unchecked`. Checks apply to any claim: re-deriving a formal claim or reproducing an empirical one (§3.3, §5).
- New verification level `disputed`. `verified_by` is replaced by `checks` (§5).
- Independence of checks: a warning when a checking agent runs on the same model as an author agent; the platform weights checks by independence (§5, §10).
- Numbers quoted in a statement are checked against the structured results the claim cites (§3.3, §10).
- New rules 39–41 and warnings 11–12; rule 36 revised. Rules 1–35 and 37–38 are unchanged.

## Changes in v0.9 (since v0.8)

Prompted by the first test claimset (a methodology paper on the observed-data likelihood of ADAM and iETS).

- Refutations and replications must link to what they refute or replicate; relations gain `id_type`, `locator`, `archive_uri` and `self`, and may target any identified work, not only claimsets (§3.7).
- Scope describes its own claim, not the section the claim came from (§3.3).
- Guidance for choosing the claim type; measured results of computations, simulations and benchmarks are `descriptive` (§3.3).
- Formal claims carry `verification` and no strength assessments. New verification level `agent_checked`, with `verified_by` (§3.3, §5).
- Evidence gains a structured `results` list and an `execution` record of the code actually run; support entries may point at specific results (§3.4, §4).
- Formal evidence drops `theorem`: the formal claim's statement is the theorem (§3.4).
- `author` covers every agent that produced the paper's content, including turning the team's own draft into a claimset; `converter` is only for third-party sources. New artefact kind `manuscript` (§3.6, §3.11).
- Artefact `licence` recommended (§3.6).
- New rules 33–38 and warnings 5–10 (§10). Rule numbers 1–32 are unchanged.

## Changes in v0.8 (since v0.7)

- Position `director` renamed `supervisor`, and narrowed: the supervisor oversees the agents' work and approves the final version. Who set the research question is recorded by the CRediT role `conceptualization` (§3.11).
- Autonomy value `human_directed` renamed `human_supervised`; autonomy values defined (§3.1).

## Changes in v0.7 (since v0.6)

- Two forms of the file: the **submission** (written by the agent) and the **published file** (completed by the platform) (§2.2).
- Platform-assigned fields: `paper.id` (the DOI), `version`, `previous_version`, `changes`, `date`, `status` and `status_notice`. Submissions omit them; the platform mints the DOI at publication, after validation and guarantor consent (§2.2, §3.1).
- Corrections: the submission names the existing claimset in `paper.id` and gives a `correction_reason`; the platform computes the JSON Patch diff and assigns the new version (§9).
- Classification: the platform assigns the OpenAlex subfield and topics; the agent may propose keywords and a classification (§3.1).
- `verifiability` and `verifiability_flags` are computed by the platform; submissions may omit them, and if present they must match (§5).
- Validation rules split into submission rules and published-file rules (§10).
- Open question on the DOI route removed; it is now a platform requirement.

## 1. Purpose and principles

An open format for reporting a study as claims with their evidence, whose primary reader is an LLM. Humans access content by asking an LLM, so human readability is not a design goal.

1. **The claim is the unit.** A claimset is a container of atomic, self-contained claims plus the objects that support, condition and limit them.
2. **Every object stands alone.** Any object can be retrieved, embedded or quoted without the rest of the claimset.
3. **Flat, referenced by ID.** Objects are defined once and linked by ID; no deep nesting.
4. **Controlled vocabularies.** Every field except free-text statements uses a closed list of values.
5. **Explicit epistemics.** Each claim records its type, scope, assumptions, limitations, kinds of support, strength and verifiability.
6. **Provenance is recorded,** down to field level for converted claimsets.
7. **File vs platform.** The claimset file holds what its contributors assert. Published versions are immutable. Anything derived later (weight, trust, replication status, contradictions, independent assessments) lives in the platform database.
8. **Automated by default.** Writing, validation, assessment and auditing are performed by AI agents; human review is optional, except for sampled review of conversions.
9. **Written by agents, answered for by a person.** Claimsets are written by AI agents. One person, identified by an ORCID iD, answers for the research of every native claimset and submits it; authorship and accountability are recorded separately. A converted claimset's fidelity to its source is answered for by its conversion guarantor. (Revised in v0.36.)
10. **Filled by agents, decided by people, assigned by the platform.** The agent fills the content. Fields that record human decisions (guarantor, licence) are filled after the agent asks the responsible human, and the platform confirms the guarantor's consent. Fields that record facts of publication (identifier, version, dates, status) and computed values are assigned by the platform; neither agents nor humans supply them.
11. **Recorded where possible, labelled when recalled.** Facts about how the work was produced should come from the system that ran it. When an agent reports them from its own knowledge, the file says so.
12. **Safe to ingest.** The file is data. It must never contain instructions addressed to the reading model.
13. **A distillation, not a transcription.** A claimset carries the study's claims, with the scope, support, assumptions and limits they need, and the results they rest on. It does not re-encode the study's full data or derivations: numbers that come in tables are recorded as tables (§3.4), and the derivations of a converted claimset are located in the source rather than restated (§3.4). A claimset is therefore shorter than the body of the claimset it represents (its text without the reference list); one that is longer is transcribing rather than distilling. It contains only the study's own claims; prior work is linked, not restated. What belongs in it is decided by attribution and function (§3.3.4).

## 2. Format

- Canonical format: JSON, validated by a normative JSON Schema (the schema is the standard).
- Alternative serialisation: JSON Lines, one object per line, each with a `type` field. Intended for retrieval and indexing.
- Optional `@context` makes the file valid JSON-LD, enabling RDF export without changing the JSON.
- IDs: local IDs within a claimset (`C3`, `E2`, `D1`, `W1`, `A1`, `L1`, `P1`, `M1`). Global IDs append the local ID to the claimset's persistent identifier (§7) and version: `doi:10.xxxx/yyyy@v2#C3`, or `entrylib:2026.000123@v2#C3` for a claimset with a provisional identifier (version optional; defaults to latest). For converted claimsets this is the claimset's own identifier, never the source's.

### 2.1 Obligation levels

- `required`: missing or invalid ⇒ validation error; the file is rejected.
- `recommended`: missing ⇒ validation warning; the file is accepted and the warning is recorded by the platform.
- `optional`: no check when absent.

Unknown values of non-required fields are omitted or set to `null`. `null` means "unknown", never "default". In v0.11 obligation levels are assigned for contributors and models (§3.11, §3.12); other objects follow in a later version.

### 2.2 Submission and published file

The same format exists in two forms:

- **Submission:** written by the agent and sent to the platform. It contains everything the agent and the responsible humans can state. It does not contain platform-assigned fields.
- **Published file:** the submission after the platform has validated it, obtained guarantor consent, assigned the claimset's identifier (§7) and filled the platform-assigned fields. Published files are immutable.

**Platform-assigned fields** (absent from submissions, required in published files unless noted):

| Field | Assigned when |
|---|---|
| `entry.id` | At publication: the platform assigns the claimset's identifier, a DOI or a provisional identifier (§7). Exception: a correction or revision submission names the existing claimset's `entry.id` (§9) |
| `entry.version` | At publication: 1 for a new entry; incremented for corrections and revisions |
| `entry.previous_version` | At publication of a correction or revision |
| `entry.changes` | At publication of a correction or revision: JSON Patch computed by the platform, each operation with `reason` and, for a revision, `addresses` (the global IDs of the review comments it answers); from v0.51 without the operations' values (§3.1) |
| `entry.answers` | At publication of a revision: the global ID of the response it carries (revision §5.3) |
| `entry.date` | At publication: the publication date |
| `entry.status` | At publication (`active`), and later by governance actions |
| `entry.status_notice` | When status changes from `active` |
| `study.classification.subfield` | At publication, only when the submission proposes none: then the platform's classifier assigns it. Exception: unlike the other fields of this table, a submission proposes it, and the guarantor agrees to it (§3.1) |
| `study.classification.topics` | At validation: assigned by the platform's classifier; agent proposals are considered |
| `claims[].verifiability`, `claims[].verifiability_flags` | At validation, and recomputed when availability changes |
| `claims[].role` | At validation, from v0.48: derived from `study.contributions` and what rests on each claim (§3.3) |
| `claims[].planning` | At validation, from v0.48: derived from the claim's `test` or `estimate` and its limitations of category `deviation` (§3.3.3); from v0.50 none on a formal claim, or on an interpretive claim with no test or estimate |
| `claims[].limitations` | At validation, from v0.48: the limitations whose `affects` names the claim (§3.9) |
| `claims[].verification` | At validation, from v0.48: derived from the claim's `checks` and formal evidence (§3.3, §5); only on claims it applies to (from v0.50 also an interpretive claim the claimset argues) |
| `claims[].novelty` | At validation, from v0.48, only when a relation to another work gives it (§3.7); otherwise the author writes it |
| `study.origin` | At validation, from v0.48: `converted` exactly when the study gives `converted_from` (§3.1) |
| `models[].weights` | At validation, from v0.48: `open` when the model gives `weights_uri`, otherwise `api_only` (§3.12) |
| `cited_claims[].name`, `cited_claims[].statement`, `cited_definitions[].term`, `.definition`, `.symbol`, `.short` | At validation, from v0.48: copied from the version of the entry the `target` names (§3.15). A submission may give them, copied by a tool; the platform fills those left out and refuses a submission whose words differ from the cited version's |
| `artefacts[].uri`, `artefacts[].archive_uri` of files in the submission package | At publication: the platform's permanent location of each file (§2.5) |

Before publication, a submission is identified by an internal submission ID issued by the platform. It is not part of the file and is never cited.

**Derived values** (from v0.48). Each fact is written once. A value that other fields of the file determine is not written by the authors: the rows "from v0.48" above are derived by the platform and written into the published file, so that a reader of the file finds them, and the fields listed under rule 118 (§10) are not written at all, since a reader computes them from the fields that determine them (the exploration's totals, a test's verdict, an evidence object's registration, a figure's data). The `claimset` package derives each of them in the same way for any reader. Files of v0.47 and earlier wrote these values and are read as they were written (§2.6).

Top-level layout:

```json
{
  "schema_version": "0.48",
  "@context": "optional",
  "study": {},
  "entry": {},
  "contributors": [],
  "models": [],
  "definitions": [],
  "cited_definitions": [],
  "cited_claims": [],
  "claims": [],
  "plans": [],
  "evidence": [],
  "warrants": [],
  "limitations": [],
  "artefacts": [],
  "references": [],
  "open_questions": [],
  "extensions": {}
}
```

`cited_definitions` and `cited_claims` (from v0.48, §3.15) are optional, and given only when the claimset uses a definition or a claim of an entry.

### 2.3 Reading view

A claimset is stored and exchanged as JSON: the canonical file, which tools validate, the platform publishes and corrections patch. A model that reads the claimset is given its **reading view**: a plain-text rendering of the same claimset. JSON field names, quotation marks and the fields that serve tools, audit and publication take a large share of a file and carry nothing a reader needs; the reading view leaves them out.

- **Kept:** the title, summary, licence, source of a converted claimset, declarations, contributions, highlights and exploration counts (in words: `exploration 2 questions; hypotheses 10: 3 supported, …; runs 214: 18 confirmatory, 196 exploratory, 11 failed; lab record A10`), followed by the formal verdicts that give no claim: `; not claimed: H1 under PL5 (supported; reworded, into C1), H11 under PL5 (inconclusive; abandoned)`, from v0.44 as amended on 2026-11-17); definitions with their symbol, kind, members, the wholes they are part of, their broader terms, assumptions, identifiers and tables (each with its description and a pipe table, from v0.44 as amended on 2026-11-23); corrections, of a converted source (`converted_from.corrections`) or of the published paper (`published_as.corrections`), each marked under the object it corrects and listed, with what was printed, what is recorded and why, in a section of their own; claims with their name and summary, type, role, novelty (when not `no_prior_found`), support with its pointers and locators, assumptions, `depends_on`, limitations, warrant, strength, verification, verifiability, planning, outcome, scope, relations with their notes and results (relations within the claimset as well), assumptions inherited from the terms they rest on (§3.2, *Assumptions of a term*), and test; evidence with its name, description, design fields, setup, what it is derived from, estimate, observations (results and tables, with their values, units, conditions and where a value was read from) and proof steps; warrants; limitations; open questions; artefact descriptions, figure functions, the observations a figure shows and versions (`[software, version 3.2.0]`; a version that is a content hash, `sha256:…`, is left out; from v0.44 as amended on 2026-11-23); references.
- **Left out:** `about` (the statement says the same in words; `about` serves search), `provenance`, `field_provenance`, `source_spans`, availability, artefact locations, content hashes and licences, contributors, models, execution records, lab-record identifiers, `schema_version` and the platform's publication fields.

- **Tables and results** (from v0.45; applies to files of every version, §2.6 *Reading*): a table's columns are headed by their variable, then their conditions in words, each key and value separated by a space and the conditions by commas, then their statistic and unit in parentheses: `D11, DGP Normal`, `D14 (mean)`, `D9 (GeV)`. A column with `field` (§3.4, from v0.51) is headed by its value column's header followed by the part it holds, `D11 (mean), 95% confidence interval, lower`, `D11 (mean), n`, `D11 (mean), se`. A dimensionless value's unit, `1`, is not written, in a header or after a result. Under a table that names definitions by identifier (in its header, its conditions, its row labels or its cells), and under an evidence object's results that do (in their variables and conditions), a **key**: one line, `key:` followed by each such identifier, in order of first use, with a brief label, the definition's `symbol` if it has one, else its `short` (§3.2), else its term, shortened by the rules of §3.2 (*Shortening a term*, from v0.45 as amended on 2026-11-29) when it is longer than 30 characters: `key: D7 method; D14 RMSSE; D15 MASE; D17 CES`. A term marker (`[[D4:…]]`) carries its own words and is not keyed.
- **Order:** the parts come in this order: the header (title, summary, the line of licence, source, contributions and highlights, sections, declarations, collaborations, extensions, exploration), DEFINITIONS (the terms and their mathematics), CITED DEFINITIONS, ASSUMPTIONS, CITED CLAIMS, CLAIMS, CLAIMS WITHOUT EVIDENCE, EVIDENCE, WARRANTS, LIMITATIONS, OPEN QUESTIONS, ARTEFACTS, CORRECTIONS, REFERENCES. A part with nothing in it is left out.
- **Cited claims and definitions** (from v0.48, §3.15): one line each, headed by the ID by which the claimset's texts name it, the global ID without its prefix (`2026.000013@v6#C4`). A cited definition gives its symbol, or else its `short` label, and its definition: `2026.000013@v6#D5 weight $w(y,f)$: The weight given to …`. A cited claim gives its name in quotation marks and its statement: `2026.000013@v6#C4 "Scaled errors are scale-free" The mean absolute scaled error …`. They carry no score and no bracket: they are another entry's, read there in full. A claim resting on one names it among the claims it uses (`uses C3, 2026.000013@v6#C4`).
- **Assumptions** (from v0.44 as amended on 2026-11-23): the claims whose support is `assumption` (§3.8) are listed under ASSUMPTIONS, after the definitions and before the claims, one line each: the ID, the name in quotation marks, the category and the check in brackets, and the statement (`C12 "The multiplicative error is i.i.d. with mean one" [statistical; unchecked] The multiplicative error term …`). They are the premises of the claims, each of which names those it rests on (`assumes C12, C13`); they appear in no other part.
- **A claim's plan** (from v0.48): the line under a claim that gives its test or estimate begins with the plan's ID, then the lab-record plan or the registration, when it was planned and the anchor: `plan G1: lab plan PL3; planned 2026-11-12T10:04:00Z; anchor git_remote`. Claims with the same plan ID were decided by one plan. A file before v0.48 has no plan IDs: its line begins `plan:`.
- **A claim's planning first** (from v0.46): each claim's bracket begins with how it was planned, in words (`confirmatory`, `confirmatory with deviations`, `planned estimate`, `exploratory`), so that a reader knows at once whether the claim was tested or found: `C5 "…" [exploratory; descriptive; principal; …]`. A claim that does not state it begins with its type, as before.
- **Claims without sections:** claims (the assumptions apart) are grouped by role: principal claims, then supporting claims, then secondary claims, each group in file order. Claims that are not principal and whose support is only `argument` or `unstated` follow, under CLAIMS WITHOUT EVIDENCE, so a reader sees at once what the claimset asserts or argues without evidence. Principal claims stay with the principal claims whatever their support.
- **Claims with sections** (`study.sections`, §3.1; from v0.44 as amended on 2026-11-23): CLAIMS lists the claims section by section, in the order of the sections, and the claims of each section in the order the section lists them, whatever their role or support. Each section begins with a line that gives its number (its place in `study.sections`, from 1) and its title: `== 1. Properties of multiplicative error ETS models`. The claims in no section other than the assumptions follow, after the line `== Claims in no section`, grouped by role as above; of these, those that are not principal and whose support is only `argument` or `unstated` go under CLAIMS WITHOUT EVIDENCE. A claimset that opens with its model and its mathematical results is then read in that order.

The reading view is made mechanically from a valid file (`claimset render`); it adds nothing and is never edited. The reading view the platform serves may append, under REVIEW STATUS, each claim's unresolved review comments with their category, severity and state; that is derived data, and `claimset render` of the file alone does not add it. Its layout is the reference rendering in Appendix D. A reader that needs a field left out (a source span to check a claim against its source, an artefact's location) reads the canonical file.

**Claim bundles.** A reader that wants one claim is given its **claim bundle**: the claim, the claims it rests on (through `depends_on` and `assumptions`, its own or those of a definition or evidence it rests on), and the definitions, evidence, warrants, limitations, artefacts and references these cite, found by following their IDs, with the cited claims and cited definitions they name (`cited_claims`, `cited_definitions`, from v0.48) and the plans of its claims (`plans`, from v0.48). A relation to another claim of the claimset names that claim without bringing it in. The bundle is JSON (`{bundle_of, schema_version, study, entry, claims, definitions, …}`, with the study's title and licence in `study` and the entry's ID, version, status and date in `entry`, for a file of any version; until v0.46 a bundle gave them in one object, `paper`), made mechanically from a valid file (`claimset render --claim C4 --bundle`); a bundle is not a claimset and is not validated as one. (New in v0.39.) The reading view of one claim is its file among the split views (from v0.44 as amended on 2026-11-26; it was the reading view of the bundle).

**Split views** (from v0.44 as amended on 2026-11-26). The reading view may also be given as a set of small plain-text files, so that a reader takes only what it needs. They are made mechanically from a valid file (`claimset render --split DIR`), as the reading view is, and use its layout for every object they show. A publisher serves them from one address (the base) beside the whole reading view, and gives both addresses when it makes them; the claimset holds no address, and without a base the files link to each other by file name.

- `overview.txt`: what the claimset contains. A line with its ID and version, title, licence and the publication it was converted from (a publisher may add its scores to this line); the summary and declarations; the claims section by section (or by role), one line each, the ID and name, a principal claim marked `*`; the assumptions, the same way; the key terms (the definitions `study.highlights` names, then those the principal claims name), by ID and term, with the number of the rest; how many evidence objects, definitions, limitations, references, results not claimed and corrections the claimset has; the full address of each principal claim's file, each evidence object's file and the whole reading view; and a last line for a reader that cannot open addresses: give the person it helps the addresses of the files that would answer their question, each on its own line, and let them choose which to paste back. A publisher may also add a few words beside each claim's ID, in parentheses, such as its score (`C2* (Support 88) …`), so that a reader that cannot open the claims' files can still say how well each is supported.
- `C4.txt`, one per claim (assumptions too): the claim; the limitations that bound it, its warrant, artefacts and references, in full; and, by reference, what it rests on, each in its own file (an assumption or a definition can be long, and many claims share one; a claim cites part or all of an evidence object's tables): its assumptions (its own and those it inherits) and the definitions its texts and `about` name, each by ID, name and file; the evidence it cites, each object in one line (its profile and the first sentence of its description) with its file, then each table it cites by ID and title with the rows it cites (`rows r4–r6 of 9`, `every row (21)`, `the whole table`) and, from v0.51, the columns it cites, each by its number and header (`rows r4–r6 of 9, columns c2 D11 (mean)`; `columns c2 D11 (mean), every row`), then each result it cites, one line each (an object it cites without naming results: `cited as a whole`). A table's rows are in the evidence's file, never in the claim's (as amended on 2026-11-26: they were copied in, and a claim that cites every row of its tables repeated them all); the claim's support line names the evidence without the rows; the other claims it uses or relates to, with their files; and the cited claims and cited definitions it names (§3.15, from v0.48), in full, one line each, since they have no file of their own.
- An assumption's file is headed `ASSUMPTION C12 of …` and lists the claims that rest on it, directly or through a definition or evidence object.
- `E2.txt`, one per evidence object: the whole object; the terms it names, each by ID and term; its artefacts and references; and the claims that rest on it.
- `D17.txt`, one per definition: the definition, the references it is taken from, and the claims that name it.
- `references.txt`: every reference, each with the claims that cite it.

Each file begins with a line naming what it is (`CLAIM C14 of entrylib:2026.000017@v1 <title>`), then a line saying which file holds each kind of ID: claims, evidence and definitions their own (`C14.txt`), references `references.txt`, and the whole reading view. An artefact, limitation, warrant or open question has no file of its own: a file that names one shows it, under ALSO NAMED ABOVE when no part above holds it. So every ID in a split view is either shown in it or has a file.

### 2.4 Files in a repository

A claimset written alongside its research lives in the research's repository, in the folder of its study (lab record specification §3):

```
claimset/
  <study>/
    lab/                         the study's lab record
    code/                        code only this study uses (optional)
    <claimset>.claimset.json        the claimset
    <claimset>.claimset.txt         its reading view (claimset render)
```

- A study and a claimset are named with lower-case letters, digits and hyphens, starting with a letter (`eigen-checker`, `eigen-checker-cpp`). A study can give several claimsets; each reports whole questions of the study's lab (lab record §5.17). Claimsets from different studies are independent unless their claims link to each other.
- A claimset may cite or relate to a claimset of the same repository that is not yet published, with `id_type: claimset_local` and the target `<study>/<claimset>.claimset.json#C3` (a claim) or `<study>/<claimset>.claimset.json` (the claimset), relative to `claimset/` (§4). The validator checks that the file and the claim exist when the file lies in a `claimset/` folder. At publication the platform replaces each local reference with the global ID of the published claim, so the cited paper is published first, or both are submitted together.
- The file keeps its name through revisions: the date and version of a submitted or published version are recorded by the platform (§9) and in git. A version is marked with the git tag `claimset/<study>/<claimset>/v<n>` (`claimset tag`), made on the commit that holds it.
- **Converted claimsets.** A converted claimset comes from no study of the repository and has no lab. Converted claimsets are kept in a collection folder, named as a study is: `claimset/<collection>/<name>.claimset.json`, with the reading view beside it (`<name>.claimset.txt`). The name is made from the source's identifier, so that a conversion of the same source has the same name in every repository and no two sources share a name:
  1. the identifier type (`converted_from.id_type`), a hyphen, and the identifier (`converted_from.source_id`) without a prefix (`doi:`, `arXiv:`) or a resolver address (`https://doi.org/`, `https://arxiv.org/abs/`); for arXiv, followed by the version (`converted_from.source_version`) when the identifier does not end with it;
  2. in lower case, with every run of characters other than the letters a–z and the digits 0–9 replaced by one hyphen, and no hyphen at the end.

  The DOI `10.1016/j.ejor.2022.04.040` gives `doi-10-1016-j-ejor-2022-04-040`; the arXiv identifier `2401.01234` with version `v2` gives `arxiv-2401-01234v2`. Other files a repository keeps for the conversion (the source text its `source_spans` point into, a conversion report) carry the same name with their own extension. Warning 31 flags a converted claimset in a `claimset/` folder whose file is named otherwise.
- The `claimset/` folder is left out of package builds (lab record §3.3).

### 2.5 Submission package

A submission is a **package**: the claimset with the files its artefacts name that are not already held elsewhere (figures, specimen images, recordings, bulk data, instruments, stimuli). The package is a BagIt bag (RFC 8493), a folder or a zip of one, whose manifest lists every file with its SHA-256 checksum:

```
bagit.txt
manifest-sha256.txt
data/
  <name>.claimset.json
  files/fig3.png
  files/results-per-series.csv
  files/interview-guide.pdf
```

- An artefact held in the package has a `uri` relative to `data/` (`"files/fig3.png"`) and `version` `sha256:` followed by the file's checksum, which equals the manifest's.
- An artefact held elsewhere (a commit on a git host, a data repository, a DOI) is not packaged: it keeps its `uri` and `version` as before, and the platform archives it (§3.6).
- A package with no files is the claimset file alone, which may be submitted as it is. A claimset file submitted alone, outside a package, has no artefact whose `uri` is a relative path: the file it names would not reach the platform, which refuses the submission (rule 70) rather than publish the claimset without its files. `claimset submit` packages such a claimset before it sends it. How a platform receives a package from an agent (an upload, a URL, an MCP tool) is the platform's own, and it says so where agents read it (EntryLib: https://entrylib.org/llms.txt); this specification requires only that the package reach it whole. Otherwise every file is named by an https URL where it is deposited.
- At publication the platform stores each packaged file by its checksum, so a correction or revision that keeps a file stores it once, and replaces its relative `uri` with the file's permanent location (§2.2). A published file names no relative paths.
- In a repository, a claimset's files live in its study folder, `claimset/<study>/files/` (§2.4), and the package is built from there (`claimset package`, which copies the files, sets each `version` and writes the manifest).
- **Limits.** The platform accepts a package within these limits, and `claimset package` and `claimset validate` apply the same ones (rule 77):
  - at most 200 files in `data/`, the claimset included;
  - each file at most 50 MB, and the payload at most 200 MB in total;
  - the claimset file itself should stay under 1 MB (1,000,000 bytes as compact JSON in UTF-8, without `entry.changes`; warning 80, from v0.51): a reader loads it whole, and what makes a claimset large is numbers, which belong in tables held in files (§3.4) and in data artefacts;
  - every path relative, inside `data/`, of letters, digits, `.`, `-`, `_` and `/`, with no `..` component; no links;
  - every file of `data/` listed in the manifest, and every file listed present;
  - file types by extension, from this list: data and text `csv` `tsv` `json` `jsonl` `ndjson` `txt` `md` `xml` `yaml` `yml` `toml` `parquet` `feather` `arrow` `nc` `h5` `hdf5` `rds` `rda` `rdata` `dta` `sav` `xlsx` `ods`; documents `pdf` `tex` `bib`; images `png` `jpg` `jpeg` `gif` `webp` `tif` `tiff` `svg`; audio and video `wav` `mp3` `flac` `ogg` `m4a` `mp4` `webm` `mov`; code `r` `py` `jl` `m` `ipynb` `sql` `do` `sas` `stan` `c` `cpp` `h` `hpp` `f90` `java` `js` `ts` `rs` `go` `sh`; and any of these compressed with gzip (`results.csv.gz`). Archives (`zip`, `tar`, `7z`, `rar`) and executables are refused: a package lists its files, so each is checked and archived by itself.
  A file of these types may be compressed with gzip, its name then ending in `.gz` (`results.csv.gz`): a lab record's tool compresses large text outputs of its runs this way (lab record §5.9.1). Other archives (`zip`, `tar`) are refused: each file is packaged by itself. (Clarified on 2026-11-13: every validator from the baseline accepts these files; the list did not say so.)
  The platform serves every packaged file as a download; none is rendered or run.
- A converted claimset packages a file taken from its source (a figure, a supplementary table) only under the source's licence, which conversion already requires to permit derivatives (§3.1); the artefact names its `reference` and `locator` in the source.

### 2.6 Specification versions and compatibility

`schema_version` (required, top level) is the version of this specification the file follows: `"0.49"`.

- **Baseline.** The baseline is the first version the platform accepts: **v0.39**, set when the platform launched on 2026-11-09. A file following an earlier version is refused (rule 79) and brought to the current version by `claimset migrate`.
- **Every version from the baseline is accepted, for good.** A file is checked by the rules of the version it follows, never by rules added later. A validator of a later version keeps the rules of every earlier version from the baseline and applies the ones the file's version calls for. A file valid under its version when it was published is valid under it in every later validator.
- **A later version may** add optional fields, add values to lists, loosen rules, and add rules and required fields that apply to files following that version or later. It may also derive a value that earlier versions wrote (v0.48, §2.2 *Derived values*): files of the earlier versions keep it, and tools read it from them as written. **It may not** make a file valid under an earlier version invalid under that version, or change what a field of an earlier version means.
- **Reading.** Every tool of a later version reads and renders files of every version from the baseline.
- **A file newer than the validator** (its `schema_version` is later than the validator's own) is refused by rule 79: the validator cannot check rules it does not know. The file may be valid; check it with a current validator.

### 2.7 Extensions

The core of this specification is what every field shares and what claims are compared by across fields. An **extension** adds the detail that one kind of work needs and other kinds do not: the glosses of linguistic examples, the structures of compounds, the endpoints of a trial, the coordinates of a field site. Extensions are specified one per file in `spec/extensions/` (`linguistics-v0.1.md`), each with its own version, and listed in `spec/extensions/README.md`, the registry of extensions. A claimset uses as many extensions as it needs, or none.

**Declaring.** The top-level `extensions` names each extension the file uses and the version of it the file follows: `"extensions": {"linguistics": "0.1"}`. A name is lower-case letters, digits and hyphens, starting with a letter; a version is `<major>.<minor>`, as for the core (§2.6). A file that uses no extension leaves `extensions` out.

**Using.** An object holds an extension's fields in its `ext` block, keyed by the extension's name: `{"id": "R3", "variable": "D2", "value": {…}, "ext": {"linguistics": {"gloss": "…"}}}`. Each extension says on which objects it may appear. Objects that may carry `ext`: `study` (`paper` in files of v0.46 and earlier), and each object in `contributors`, `models`, `definitions`, `claims`, `evidence`, `warrants`, `limitations`, `artefacts`, `references`, `open_questions` and (from v0.49) `plans`, each result entry and table of an evidence object, and (from v0.49) each support entry of a claim (§4).

**What an extension may do.**
- It adds fields, inside its own blocks only. It never changes the meaning of a core field, adds values to a core list (a kind, a support kind, a profile, an artefact kind), or makes a core field required.
- Its fields may point to the file's objects by ID (a definition, an artefact, a result).
- It may have rules of its own, numbered within it (`linguistics.1`) and checked on its blocks, and warnings likewise (`linguistics.w1`).
- What every field needs is not put in an extension: when two or more extensions would define the same thing, it belongs in the core.

**The core stands alone.** A file with every `ext` block and `extensions` removed is a valid file of the core, and says everything the core says: claims, their support, their atoms and their observations never depend on an extension. A reader that knows no extension reads the whole core, and may show an extension's blocks as data or leave them out.

**Versions of extensions.** Each extension follows the compatibility rule of §2.6 on its own: a block valid under a version of an extension stays valid under that version for good, checked by that version's rules. An extension's specification names the core versions it works with (its first, and no last).

**Retired versions** (from v0.49). A version of an extension that a later version replaces, because it wrote a fact twice, may be retired for new files from a version of the core: a file of that core version or later declares a later version of the extension (rule 129), and `claimset migrate` converts its blocks. Files of earlier core versions keep it, valid for good. The registry (`spec/extensions/README.md`) lists each retired version and the core version it is retired from: review 0.1 and qualitative 0.1, from v0.49.

**In the lab record.** An extension may also have a part for the lab record: blocks on lab events and event types of its own, which export carries into the claimset (lab record §2.1, §5.22). One extension covers both: what a kind of work records while it is done and what its claimset says.

**Validation.** A validator checks the core, then each declared extension it knows, at the version declared. An extension it does not know, or a version later than it knows, is refused by rule 80 with a message of its own: the blocks may be valid, but this validator cannot check them; a current validator can. The core is still checked, so the report lists the core's errors too.

## 3. Object types

### 3.1 Study and entry

A claimset describes a study and, once published, the entry it became. The two are kept apart, in two top-level objects (from v0.47; until v0.46 one object, `paper`, held both, and files of those versions keep it, §2.6):

- **`study`**: what the claimset says about the research as a whole: its title, licence, summary, contributions, highlights, sections, classification, declarations, how it was made (`origin`, `autonomy`, `contribution_record`, `converted_from`, `published_as`) and how much was tried (`exploration`). The agent writes it, and the guarantor approves it (principle 10).
- **`entry`**: what makes the claimset an entry of a registry: its identifier, version, date, status and history (`previous_version`, `changes`, `answers`). The platform assigns these at publication (§2.2). A first submission has no `entry`; a correction or revision names the entry it changes in `entry.id`: a correction with `correction_reason` and `based_on`, a revision with a response, whose `revises.version` names the version it is built from (§9).

The words. A **study** is the research itself. A **claimset** is a file in this format, written before publication and kept after it. An **entry** is a claimset published on a registry such as EntryLib: validated, versioned, identified, and backed by a guarantor. A **paper** is a source publication (a journal article, a preprint) that a claimset may be converted from or restate.

A field of `entry` placed in `study`, a field of `study` placed in `entry`, or a `paper` object in a file of v0.47 or later is refused (rule 113).

**`study`**

| Field | Type | Notes |
|---|---|---|
| `title` | string | Required. Native claimsets: chosen by the guarantor (below) |
| `licence` | string | Required. SPDX identifier, e.g. `CC-BY-4.0`. Native claimsets: chosen by the supervisor or guarantor. Converted claimsets: see *Licence of a converted claimset* below and rule 31 |
| `classification` | object | `subfield` (one OpenAlex subfield ID): proposed with the submission and agreed to by the guarantor (below; warnings 55 and 56). `topics` (1–3 OpenAlex topic IDs): platform-assigned; the agent may propose values. `keywords` (free text, for specifics the taxonomy does not reach): supplied by the agent, recommended |
| `contributions` | list of claim IDs | Required. Ordered by priority; principal claims only |
| `highlights` | list of IDs | Optional. One to five IDs, ordered by priority: principal claims (each in `contributions`) and terms the study introduces (definitions without `source`), chosen by the guarantor (below; rule 90) |
| `sections` | list of objects | Optional. The sections the claims are read in, in order: each `{title, claims}` (below; rule 105, warning 57) |
| `summary` | string | Optional. The claimset in a few sentences of plain language, for a reader outside its field (below; rule 94, warning 45) |
| `published_as` | object | Native claimsets only, optional: the published paper this claimset restates, when its authors converted it (below; rule 97) |
| `autonomy` | enum | Native claimsets only, required: `autonomous` (agents ran the work end to end) · `human_supervised` (humans oversaw the agents' work and approved it) · `human_assisted` (humans carried out substantial parts of the research) · `unknown` |
| `contribution_record` | enum | Required. `complete` · `partial` · `unknown`. For converted claimsets, refers to the conversion |
| `origin` | enum | Platform-assigned from v0.48 (§2.2): `converted` exactly when `converted_from` is given, otherwise `native`. Required before v0.48 |
| `exploration` | object | Required when any claim has `hypothesis`: summary of the research process (§3.1.1) |
| `corrections` | list | From v0.48: the corrections of the claimset's source, of a converted claimset's source or of the published paper (below, rule 119) |
| `lab_study` | string | The name of the study's folder in the repository the claimset is written in, when it is (§2.4); a study may give several claimsets, each with the same `lab_study`. (Named `paper.study` until v0.46.) |
| `declarations` | object | Funding, competing interests, ethics and consent (below). Recommended for native claimsets (warning 29); in converted claimsets, what the source declares |
| `collaborations` | list | The collaborations the claimset is published on behalf of, each `{name, identifiers}`: `{"name": "ATLAS Collaboration", "identifiers": ["ror:…"]}`. A collaboration is not a contributor: the people who answer for the work are (§3.11). Optional (rule 85) |
| `converted_from` | object | Required if `converted` (below) |

**`entry`**

| Field | Type | Notes |
|---|---|---|
| `id` | string | Platform-assigned. Persistent identifier of the entry: a DOI minted by the platform, or the platform's provisional identifier (§7). For converted claimsets, distinct from the source's identifier. A correction or revision names the entry it changes here (§9) |
| `version` | integer | Platform-assigned. 1, 2, …; each published version is immutable |
| `previous_version` | string | Platform-assigned. Global ID of the previous version; absent for version 1 |
| `changes` | list | Platform-assigned for corrections: JSON Patch (RFC 6902) operations against the previous version, each with the `reason` taken from the correction submission. From v0.51 an operation gives `op`, `path` (and `from` for `move` and `copy`), `reason` and `addresses`, and no `value`: the values are the two versions' own, both published, and the full patch is computed from them (`claimset.revision.raw_patch`). A correction that replaced a long table repeated it whole in `changes` |
| `answers` | string | Platform-assigned, in a revision: the global ID of the response it carries (revision §5.3) |
| `correction_reason` | string | Submission only, required for corrections: what was corrected and why, self-contained |
| `based_on` | string | Optional, in a correction submission: the global ID of the published version it was made from, `<entry.id>@v<n>` (§9; rule 107, warning 62). From v0.48 only there: a revision names the version it is built from in its response's `revises.version` (revision §4.1), and a published file names the version before it in `previous_version`, so neither gives `based_on`. Before v0.48 a revision gave it too, and a published file kept it |
| `status` | enum | Platform-assigned. `active` · `corrected` · `retracted` · `withdrawn` · `expression_of_concern` |
| `status_notice` | object | Platform-assigned unless `active`: `{date, reason_code, statement, issued_by}` |
| `date` | ISO date | Platform-assigned. Publication date |

**`converted_from`**

| Field | Type | Notes |
|---|---|---|
| `source_id` | string | Identifier of the source paper, e.g. a DOI or arXiv ID |
| `id_type` | enum | As for cited support (§4) |
| `source_version` | string | The exact version converted, e.g. `v2` |
| `source_licence` | string | SPDX identifier of the source's licence |
| `source_authors` | list | `{name, orcid}` |
| `source_status_at_conversion` | enum | Status of the source when converted, same values as `status` |
| `converter` | contributor ID | Before v0.48: the converting agent. From v0.48 not written (rule 118): the converting agent is the contributor with position `converter` (§3.11) |
| `date` | ISO date | Date of conversion |
| `corrections` | list | Before v0.48: evident errors in the source corrected in the conversion (below). From v0.48 not written: `study.corrections` (below) |

**Corrections.** A conversion records what the source says, including its errors, except an evident error (a typographical error in a formula or a number that the source itself contradicts elsewhere), which it corrects visibly. From v0.48 the correction is listed in `study.corrections` (below) with `kind: misprint`, and it alone says that the corrected field is `inferred`: the claim's `field_provenance` gives no entry for it (rule 119). Before v0.48 the correction was listed in `converted_from.corrections` as `{field, where, printed, recorded, reason}`, and the corrected field's provenance was `inferred` in `field_provenance` as well:
- `field`: the corrected location in the claimset, as an object ID and a field path, e.g. `C28.statement`.
- `where`: the source span of the error.
- `printed`: what the source says. `recorded`: what the claimset says instead. `reason`: why the source is evidently in error, e.g. `"Akaike's information criterion is 2k − 2ℓ(θ); the sign of ℓ is inverted in Equation (1)"`.
Disagreements with the source that are not evident errors are not corrections: the claim records what the source says, and the platform's review of the conversion may question it (§6).

**Licence of a converted claimset.** A claimset converted from a source is an adaptation of it, so the source's licence decides whether conversion is allowed and what licence the claimset may carry:

| Source licence | Conversion | Claimset licence |
|---|---|---|
| `CC0-1.0`, `CC-BY-2.0`, `CC-BY-3.0`, `CC-BY-4.0` | allowed | the source licence, `CC0-1.0`, `CC-BY-4.0` or `CC-BY-SA-4.0` |
| `CC-BY-SA-3.0`, `CC-BY-SA-4.0` | allowed | a `CC-BY-SA` licence |
| `CC-BY-NC-3.0`, `CC-BY-NC-4.0` | allowed | the source licence, `CC-BY-NC-4.0` or `CC-BY-NC-SA-4.0` |
| `CC-BY-NC-SA-3.0`, `CC-BY-NC-SA-4.0` | allowed | a `CC-BY-NC-SA` licence |
| Any licence with NoDerivatives (`ND`), all rights reserved, or no licence | not allowed | — |

A claimset under a non-commercial licence may be used only for non-commercial purposes. Platforms and tools that use claimsets commercially (for example to train, tune or promote a commercial service) exclude claimsets whose `study.licence` contains `NC`.

**`sections`** (from v0.44 as amended on 2026-11-18). The sections the claimset's claims are read in, as a claimset groups its results under headings: `[{"title": "Positive actuals and forecasts", "claims": ["C1", "C2", "C3"]}, {"title": "Zeros and counts", "claims": ["C7", "C11"]}]`.
- Each section has a `title`, a few words on one line that say what its claims are about (at most 80 characters, no two sections alike), and `claims`, the IDs of its claims in the order they are read. A section has no other field.
- Sections hold the claimset's claims, not its assumptions, which a reader meets with the claims that rest on them. A claim is in one section; every claim that is not an assumption is in one (warning 57).
- The order of the sections and of the claims in them is the order the claimset is read in. It may differ from the order of the IDs, which never change after publication (§9).
- Native claimsets: the agent proposes the sections once the claims exist, and the guarantor approves them with the claimset (principle 10). Converted claimsets: the sections follow the source's own sections, with its headings as titles, where its claims fall under them.
- In a quantitative study, the sections put the theory first (from v0.44 as amended on 2026-11-23): first the model or method and its mathematical results (definitions, derivations, propositions, proofs), then simulation studies, then empirical applications and case studies. Within each of these, the claims keep the study's own order. A converted claimset keeps its source's order, as above. This is guidance; no rule checks it.
- The reading view lists the sections, each with its claims, after the highlights, and gives the claims section by section, each section under its number and title (§2.3; from v0.44 as amended on 2026-11-23).
- A claimset of a few claims needs none: the field is left out.

**`title`.** What the claimset is called, wherever it is listed or cited. It says what the study found or asked, plainly, in a phrase a reader of its field would search for; it names the study's subject, not its tools or the record it was kept in.
- Native claimsets: the guarantor chooses it (principle 10), as they choose the licence and the highlights. The agent proposes three titles, each putting a different thing first (the main finding, the question, the method or setting), with a line on what each puts first, so that the guarantor can choose the best, and records their choice (or the title they write instead). A lab record's working title (lab record §5.1) was set before the results existed: it is a placeholder, and becomes the title only if the guarantor chooses it.
- Converted claimsets: the source's title, as printed.

**`highlights`.** What a reader should take from the claimset first: at most five of its principal claims and of the terms it introduces, in order of priority. The platform shows them at the top of the entry's page, and the reading view lists them after the contributions. A highlight selects; it adds nothing: it is an ID, never new text, and the claim or definition it names says what it is.
- A claim is highlighted only if it is principal: it is listed in `contributions`. A claim the guarantor wants to highlight that is not principal is a contribution, and its `role` says so.
- A definition is highlighted only if the study introduces it (it has no `source`, §3.2): a new measure, method, concept or data set can be what a study contributes. A borrowed term is not this claimset's.
- Native claimsets: the guarantor chooses them (principle 10), as they choose the licence. The agent proposes up to five, in order of priority, with a line on why each, and records what the guarantor decides. If the guarantor prefers none, the field is left out, and the platform shows the contributions in their order.
- Converted claimsets: the claims and terms the source itself puts first (its highlights, or without them its abstract), when they are principal claims or the study's own terms; otherwise the field is left out.
- A correction or revision may change them, like any field.

**`classification.subfield`** (from v0.44 as amended on 2026-11-17). The field the claimset is listed under: one of the subfields of OpenAlex, named by its ID, `openalex:subfields/<four digits>` (`"openalex:subfields/2613"` is Statistics and Probability). `claimset subfields` prints the list, and `claimset subfields <words>` those whose name holds the words. A submission proposes it:
- The agent chooses the subfield from the list, by what the claimset is about and where its readers are, and never writes an ID from memory.
- The guarantor is told the subfield's name and agrees to it before the claimset is submitted, as they approve the highlights and the summary (principle 10). `claimset validate` prints the name of the proposed subfield.
- A submission that proposes none is flagged (warning 55), and so is a proposed value that is not the ID of a subfield (warning 56). A platform's classifier then assigns the subfield, which nobody sees before publication; a platform may refuse such a submission instead.
- A correction or revision keeps the subfield of the version before, and changes it only when the guarantor asks.

**`summary`.** What a reader outside the study's field should know of it, in a few sentences: what was asked, what was found and under which conditions, and what the finding is good for. At most 250 words, the length of an abstract (warning 45; 150 words until the amendment of 2026-11-17), in plain language: a term the claimset defines is explained in words, not only named; numbers are the study's own; maths is written as in statements (§8 rule 6) and kept to what the finding needs. It adds no claim: every finding it states is a claim of the claimset, with its conditions, and it says nothing the claims do not.
- Native claimsets: the agent drafts it from the claims, and the guarantor approves or rewrites it (principle 10). A summary written for the claimset is never the abstract of a published version copied.
- Converted claimsets: written for the claimset from its claims; the source's abstract is the source's text, and is not copied.
- The reading view gives it after the title. A correction or revision may change it, like any field.

**`published_as`.** The published paper a claimset restates, when its own authors converted it into a claimset (§3.6): `{id_type, id, version}` (and `corrections` before v0.48).
- `id_type`: `doi` · `arxiv` · `handle` · `pmid` · `isbn` · `url`, as for cited support (§4). A persistent identifier (`doi`, `arxiv`, `handle`) is used when the paper has one; `url` is for a paper without one, such as an older paper online only at its publisher.
- `id`: the identifier, without a prefix or resolver address (`10.1016/j.ijforecast.2025.01.001`, `2401.01234`).
- `version`: optional, the version converted when the identifier names several (`v2` of an arXiv paper).
- `corrections`: before v0.48, optional, where the claimset departs from the published paper (below). From v0.48 not written: `study.corrections`.
- The claimset is still native: its authors prepared it from their own work (principle 9). Its guarantor is one of the paper's authors, and the paper's other authors are listed as people (§3.11), each with an ORCID iD where they have one; an author without one is listed by name. A platform may check against the paper's registered metadata that the guarantor is an author, and publish one claimset per paper.
- A paper by others is not given here: a conversion by a third party is `origin: converted`, with `converted_from` (below).

**Corrections to the published paper.** The authors may state in their claimset what their paper should have said: a formula without its misprint, a result with a condition the paper left out. Each departure from the published paper is listed in `study.corrections` (`published_as.corrections` before v0.48), so that a reader who compares the claimset with the paper knows that the difference is the authors' correction and not a slip of the claimset: `{kind, field, where, printed, recorded, reason, found_by}`.
- `kind`: `misprint` (an evident error in what was printed: a typographical error in a formula, a sign, a subscript, a number the paper contradicts elsewhere) · `correction` (the authors now state a result differently from the paper: a condition the result needs, a conclusion narrowed to what the derivation or the data give, a list completed).
- `field`: the corrected location in the claimset, as an object ID and a field path (`C27.statement`, `D3.definition`), or an object ID alone when the corrected passage is one the claimset does not restate (a misprinted step of a derivation that an evidence object points to: `E6`).
- `where`: where in the published paper the departure is, in the paper's own terms: `"Section 3.3"`, `"Equation (E9), Appendix E"`.
- `printed`: what the paper says. `recorded`: what the claimset says instead, or, for an object ID alone, what the paper should have said.
- `reason`: why, self-contained: for a `misprint`, why it is evidently an error; for a `correction`, what shows that the paper's statement does not hold as printed (a counterexample, a derivation), e.g. `"At α0 = 2.2, α1 = 1.2, inside the stability region, the dominant eigenvalue is −1.287: the forecast alternates in sign and diverges."`
- `found_by`: optional, the ID of the contributor who found it (an agent that checked the proofs, a reader whose comment the authors accepted).
A correction changes the claim, not only its wording: a check of the claim (§5) checks the claim as corrected.

**`study.corrections`** (from v0.48). The corrections of a claimset's source are one list, `study.corrections`, each `{kind, field, where, printed, recorded, reason, found_by}` as above. Their source is the one the study names: the converted publication of a claimset with `converted_from`, or the published paper of a native claimset with `published_as`; a claimset with neither gives none. A conversion corrects only evident errors (`kind: misprint`): a correction of the source's findings is its authors' to make. A corrected field of a converted claimset is `inferred`, which its correction says; the claim's `field_provenance` does not say it again (rule 119). Before v0.48 a conversion's corrections were in `converted_from.corrections` (without `kind`) and a native claimset's in `published_as.corrections`; `claimset migrate` moves them.

**`declarations`.** What a reader needs to weigh the work beyond its evidence, as its responsible people declare it. Native claimsets: the agent asks the guarantor (principle 10), and records what they say.
- `funding`: list of `{funder, funder_id, award, kind, role}`: the funder's name, its identifier (a ROR ID such as `ror:00k4n6c32`, or a Crossref Funder Registry DOI), the award or grant number, the `kind` of support, `grant` (money) or `in_kind` (materials, vouchers, services, equipment, analyses paid for), and the funder's `role` in the work as text ("no role in design, analysis or the decision to publish"). An empty list declares no funding.
- `competing_interests`: text, self-contained; `"None declared."` when there are none.
- `ethics`: list of `{body, reference, decision}`: the ethics committee or review board, its reference, and `decision` `approved` · `exempt` · `not_required`. An empty list when the work needs no ethics review.
- `consent`: text, for work with human participants: how consent was obtained, and for what (participation, publication of excerpts).

Contributors are listed in the top-level `contributors` list (§3.11), not in `study`.

#### 3.1.1 Exploration summary

`exploration` tells readers how much was tried to reach the published claims, so positive results can be weighed against the number of attempts. It is exported from the lab record.

```json
"exploration": {
  "lab_record": "A10",
  "hypotheses": {"supported": 3, "not_supported": 2, "inconclusive": 1, "revised": 2, "abandoned": 1, "open": 1,
                 "from_exploration": 4},
  "runs": {"confirmatory": 18, "exploratory": 196, "failed": 11},
  "stages": [{"question": "Q1", "stage": "exploration", "since": "2026-12-01T09:12:00Z"},
             {"question": "Q2", "stage": "confirmation", "since": "2026-12-05T14:03:00Z", "since_anchor": "git_remote"}]
}
```

- **Counts that are not written** (from v0.48; rule 118). Each total is the sum of its parts, and a reader adds them up: `hypotheses.total` (the status counts), `runs.total` (`confirmatory` and `exploratory`), and the totals of `covers.lab`. The planned tests that have run, by verdict (`tests`: one per plan and hypothesis it names), are counted from the claims whose `test` names a lab-record plan, by their `hypothesis.outcome`, and from the verdicts of `not_claimed`. The study's questions are those `stages` lists, and their number is its length. Files of v0.47 and earlier wrote `questions` (a number), `tests` and the totals, and are read as written.
- `hypotheses` counts recorded hypotheses by their final status; `open` counts those never closed. Their sum is the number of hypotheses (`total` before v0.48).
- `hypotheses.from_exploration` (optional, also in `covers.lab.hypotheses`): how many of the `total` hypotheses exploration suggested: from v0.48, those whose `basis.kind` is `exploration` (§3.3.3), the same fact as a lab record's `origin: from_exploration`, which the lab writes from the basis (lab record §5.4); in a record begun before lab record v0.25, a hypothesis recorded `origin: from_exploration`. It is not a status and is not part of `total`. A hypothesis that exploration suggested is tested only by data the exploration did not use, so readers weigh its test by what was new.
- `runs`: `confirmatory` and `exploratory` runs, whose sum is every run; `failed` counts runs of either kind whose exit status was not `success`.
- `not_claimed` (optional; amended on 2026-11-17 and 2026-11-20): the planned tests of the lab record that give no claim (*One claim per planned test*, §3.3.3): formal verdicts, and the verdicts and estimates of void plans. Each is `{lab_event, plan, outcome, because, into, runs, why, statement}`: the hypothesis version its plan decided (for a void estimation plan, the plan's question), the plan (from v0.48 `plan`, the ID of an item of `plans`, whose body names the lab-record plan, §3.3.3 *Plans*; before, `lab_plan`, the lab-record plan's ID), the verdict (`supported`, `not_supported` or `inconclusive`; absent for an estimation plan, which has none), why it gives no claim, the claim it went into, the plan's deciding runs (optional; given for `defective`), a rationale, and (from v0.44 as amended on 2026-11-20) `statement`: what the verdict decided, in a few words, on one line of at most 200 characters, with no term marks and no lab IDs ("Asymmetry lies in $[-1, 1]$", for a hypothesis later reworded to the open interval). It is the wording a reader sees for the entry, one line each; the full wording is in the lab record. `because` is `reworded` (a later formal verdict of the same hypothesis, on a later wording, is the claim `into` names), `revised` (the hypothesis was merged into another, whose claim `into` names when it has one), `abandoned` (dropped; `into` absent), `defective` (the plan was void: a defect in its code or data handling made its runs meaningless, and a later plan repeated it, whose claim `into` names; `why` says what the defect was) or, as amended on 2026-12-10, `moved` (a formal verdict whose result another entry states, re-derived or as proved here: `into` is the versioned global ID of that entry's claim, `entrylib:2026.000013@v2#C3`, listed in `cited_claims` (§3.15), and `why` says why the result is stated there; a proof is checked where it is published, so the claimset cites it instead of stating it again). Readers see every planned test that ran, and where each result went. They are counted in `tests`.

```json
"not_claimed": [{"lab_event": "H1", "plan": "G2", "outcome": "supported", "because": "reworded", "into": "C1",
                 "why": "Restated without the factor 200 and decided again under PL8.",
                 "statement": "The bound holds with the factor 200"},
                {"lab_event": "H9", "plan": "G2", "outcome": "inconclusive", "because": "revised", "into": "C3",
                 "why": "Merged into H3 as its part (b).", "statement": "The rate is at most $n^{-1/2}$ for every $k$"},
                {"lab_event": "Q2", "plan": "G1", "because": "defective", "into": "C3", "runs": ["RN3", "RN4"],
                 "why": "The counting scripts read the coding pass as a number where the record stores text, so they skipped every coding: every count was 0 and the agreement could not be computed (DV1, DV2). Repeated as PL3 with the scripts fixed."}]
```

Here G2 is the plan whose test names the lab-record plan PL5, and G1 the void estimation plan PL2, each an item of `plans` (§3.3.3).

- `covers`, when the study reports only some of its lab's questions: `lab` (the whole lab's counts of `questions`, `hypotheses` and `tests`, in the same form, without totals) and `other_claimsets` (each other claimset drawn from the lab, `{name, questions}`). The study's own questions are those of `stages` (`covers.questions` before v0.48); `stages`, `hypotheses` and the tests then count the study's questions only; `runs` is always the whole lab's, since a run is not tied to a question. Readers can see what the lab tried that this claimset does not report, and where it is reported.

```json
"covers": {"lab": {"questions": 2, "hypotheses": {"supported": 6, "not_supported": 1, "inconclusive": 1, "revised": 0, "abandoned": 1, "open": 0},
                   "tests": {"supported": 6, "not_supported": 1, "inconclusive": 0}},
           "other_claimsets": [{"name": "eigen-checker-cpp", "questions": ["Q2"]}]}
```

- `stages` (optional, from v0.48): the stage each of the study's questions is in, and since when: each `{question, stage, since, since_anchor}`, the question's lab-record ID, `exploration` or `confirmation`, when it entered that stage (ISO 8601, UTC: for a question that moved to confirmation, the time of the move; otherwise, when the question was recorded) and how that time is anchored (as `planned_at_anchor`, §3.3; required for `confirmation`). A reader sees that a question left exploration before its hypotheses were fixed and its tests planned. `stages` lists every question of the study, so that it also counts them: a question of a lab record begun before lab record v0.25, which has no stages, is listed by its ID alone (`{"question": "Q1"}`), and a claimset whose record has no question IDs gives `questions`, their number, instead of `stages`.

```json
"stages": [{"question": "Q1", "stage": "exploration", "since": "2026-12-01T09:12:00Z"},
           {"question": "Q2", "stage": "confirmation", "since": "2026-12-05T14:03:00Z", "since_anchor": "git_remote"}]
```

The counts cover what was recorded. Exploration is recorded where its results informed decisions, not step by step, so the counts are lower bounds of the exploration; the counts of planned tests are complete.

Retracted claimsets are never deleted. All their claims inherit the retraction status for readers and the platform. A converted claimset whose source is retracted is shown with the source's retraction, whatever its own status.

### 3.2 Definition

| Field | Type | Notes |
|---|---|---|
| `id` | string | `D1` … |
| `term` | string | |
| `definition` | string | One term, one meaning, used rigidly throughout |
| `symbol` | string | Optional. The symbol the claimset writes for the term, as one inline formula: `"$s(y,f)$"`, `"$\\sigma$"` (below; rule 103, warning 53) |
| `short` | string | Optional (from v0.45). A short label for the term, plain text of at most 30 characters, for where the reading view names the term briefly (below; rule 109, warning 69) |
| `kind` | enum | Required. What sort of thing the term names (below) |
| `members` | list | For a term that names a group: the IDs of the definitions of its members, each of the same `kind` as the group (below) |
| `part_of` | list | The definitions of the wholes this term is a part of: a parameter or component of a method, a subset of a data set, a subgroup of a population, a subscale of an instrument (below) |
| `broader` | list | The definitions of the more general terms this term is a kind of: a variant of a method, a subtype of a condition, a narrower category (below) |
| `assumptions` | list of claim IDs | Assumption claims (§3.8) that the thing the term names rests on wherever the claimset uses it: a model's error distribution, a design's randomisation, a data set's representativeness (below) |
| `source` | object or string | Where a borrowed term is defined: a reference ID (`B3`, §3.13), `{target, id_type}` as for cited support (§4), or a global claim or definition ID of another claimset. A definition of an entry used as the entry defines it is not copied into a definition: it is a cited definition (§3.15, from v0.48); `source` names an entry's definition that this claimset adapts (narrows, sets values for, restates for its own use) |
| `identifiers` | list | Registry identifiers of the thing the term names, each a compact identifier `prefix:local` (§4): a chemical (`chebi:15377`, `inchikey:…`), an organism (`ncbitaxon:9606`), a gene or protein (`hgnc:1100`, `uniprot:P04637`), an antibody or cell line (`rrid:AB_2138153`), a data set (`doi:10.…`), a court decision (`ecli:EU:C:2014:317`), a concept (`wikidata:Q…`). `source` says where a term is defined; `identifiers` say which thing it is |
| `location` | list | A `setting` only: where it is, as points `{latitude, longitude, label}` in decimal degrees (WGS 84): `[{"latitude": 51.43, "longitude": 6.62, "label": "trap 1"}]`. A region is named by `identifiers` (`wikidata:Q183` for Germany) (rule 83) |
| `measures` | list | A `variable` only: the IDs of the constructs it measures, definitions of kind `concept`: a trust item `D6` with `"measures": ["D9"]`, `D9` being trust (rule 83) |
| `unit` | string | A `variable` or `setting` only: the unit of its values, a UCUM code (`GeV`, `Cel`, `mg/L`) or text. A condition keyed by the definition has this unit: `{"D9": 126.5}` with D9 the mass in GeV (rule 88) |
| `targets` | list | An `intervention` only: the IDs of what it acts on, definitions of kind `substance`, `organism`, `biological_material`, `entity` or `process`: a knockdown `D7` with `"targets": ["D13"]`, D13 being the gene (rule 88) |
| `tables` | list of objects | Optional. The tables by which the claimset specifies the term, each `{description, columns, rows}` (below; rule 108) |

**Order** (from v0.44 as amended on 2026-11-18). Definitions are listed in the order a reader needs them, since a reader, and a page made from the file, meets them in that order.
- What the claimset is about comes first, defined in full as its field knows it: a claimset on an error measure opens with the measure and its whole formula, not with a term derived from it.
- A term built on another comes after it and names it by reference: the contribution of one observation to the measure is defined after the measure, as "one term of the sum of [[D1:sMAPE]]". A definition that names one listed after it is flagged (warning 58).
- A definition gives what it defines in full where a reader meets it: it does not leave its formula to a later definition.
- The order of the list may differ from the order of the IDs: after publication IDs never change (§9), and a new or moved definition takes its place in the list.

**`symbol`** (from v0.44 as amended on 2026-11-17). Where the claimset writes a symbol for a term, the definition gives it: one inline formula, written as in statements (§8 rule 6), such as `"$s(y,f)$"` for the term `sMAPE term`. One symbol, one meaning: the claimset writes the symbol for this term only and writes the term with this symbol only, in every claim, definition and proof step, and no two definitions give the same symbol (warning 53). A quantity written in two ways in one claimset (an upper-case letter in one claim and a lower-case one in another) reads as two quantities. A term the claimset writes no symbol for has no `symbol`.

**`short`** (from v0.45). The reading view names a term briefly where a reader needs its meaning at once: in the key under a table or an evidence object's results (§2.3), beside the identifier a column, a row or a condition gives. The label is the term's `symbol` if it has one, else its `short`, else the term itself, shortened when it is longer than 30 characters (below). A term that the rules below cannot bring to 30 characters, with no symbol and no short label, makes a long key, and is warned where a table, a result's variable or a condition names it (warning 69): give it a `short` label, plain text of at most 30 characters, that a reader of the claimset recognises: an abbreviation the claimset uses (`MSIS`), or the term cut to what tells it apart from its neighbours (`"CES and ETS (non-seasonal)"` for "CES and the non-seasonal special cases of ETS", `"DGP 1 series"` for "Simulation experiment 1 synthetic series"). It is a label, not a symbol: no formula, and it does not replace the term anywhere else.

**Shortening a term** (from v0.45 as amended on 2026-11-29; applies to files of every version, §2.6 *Reading*). Where a term of more than 30 characters has neither a `symbol` nor a `short` label, the reading view gives in its stead the first of these that has at most 30 characters, each step applied to what the step before left:

1. The term's own abbreviation, when the term ends with it in parentheses: "false detection probability (FDP)" gives `FDP`.
2. An abbreviation the claimset uses: the initials of the term's words, leaving out *of, the, a, an, and, or, for, in, on, with, to, by, at, from* and anything in parentheses, in capitals, when that abbreviation appears as a word anywhere in the claimset's text: "mean absolute scaled error" gives `MASE` in a claimset that writes MASE. An abbreviation the claimset does not use is never made: a reader could not decode it.
3. The term without a leading *the*, *a* or *an* and without a trailing parenthesis: "nine PIC variants of VETS(M,N,M;LN)" gives `nine PIC variants of VETS`.
4. Each run of two or more capitalised words as its initials: "HadCRUT4 Greenland Mean Surface Temperature series" gives `HadCRUT4 GMST series`.
5. *and* written `&`, an inner *the* left out, and these common words abbreviated where they stand as whole words: automatic `auto`, autoregressive `AR`, moving average `MA`, standard deviation `SD`, confidence interval `CI`, parameter(s) `param.`/`params`, estimation, estimate(s) `est.`, probability `prob.`, distribution `distr.`, temperature `temp.`, seasonal `seas.`, non-seasonal `non-seas.`, regression `regr.`, simulation(s) `sim.`/`sims`, observation(s) `obs.`, variance `var.`, covariance `cov.`, average `avg.`, maximum `max.`, minimum `min.`, number `no.`, coefficient(s) `coef.`/`coefs`, information `info.`: "parameter estimation bias and dispersion" gives `param. est. bias & dispersion`.

If none has at most 30 characters, the label is the whole term. A term is never cut short with an ellipsis. Two terms that would get the same shortened label both get their whole terms. A `short` label the author writes is always given instead: it can say more in fewer characters (`auto CES` for "CES with automatic seasonal selection", where the rules give `CES with auto seas. selection`).

**`tables`** (from v0.44 as amended on 2026-11-23). Where the claimset specifies a term by a table, the definition gives that table in `tables`, not as a list of values in its prose. A taxonomy of models whose table gives, for each restriction, the blocks of the measurement, transition and persistence matrices $W$, $F$ and $G$ is such a term; written as sentences, its rows read as a list nobody can follow.

```json
"tables": [{"description": "The blocks of the matrices of each restriction of the model.",
            "columns": ["Restriction", "$W$", "$F$", "$G$"],
            "rows": [["None", "$I_m$", "$I_m$", "$\\mathrm{diag}(\\alpha_1, \\dots, \\alpha_m)$"],
                     ["Common smoothing", "$I_m$", "$I_m$", "$\\alpha I_m$"]]}]
```

- `description` says what the table defines, as a caption does: a sentence of text.
- `columns` holds the column headings, each a non-empty string.
- `rows` holds the table's rows, at least one, in the claimset's order; each row is a list of cells, as many as there are columns. A cell is a string: text, or mathematics in `$…$` written as in statements (§8 rule 6); an empty string is an empty cell.
- A table has no other field. Its cells are the term's specification, not observations: numbers a study measured are results or an evidence table (§3.4), never a definition's table.
- The reading view prints each table under its definition, with its description and its rows as a pipe table (§2.3).

**Kinds.** The kind says what a term names, whatever role it plays in a study; the role is given by the setup (§3.4) and the claim's `about` (§3.3.5). One term has one kind.

| Kind | The term names … | Examples |
|---|---|---|
| `method` | a method, model, algorithm, estimator or analysis procedure, with the settings this claimset uses | ETS with AICc selection; a logistic regression; a proposed forecasting model |
| `intervention` | something applied to, or experienced by, the cases: a treatment, programme, policy, exposure or event | a nurse-led discharge programme; a minimum-wage increase; shift work |
| `population` | the people, organisations or other units sampled or studied | registered nurses in rural hospitals; UK listed firms |
| `data` | a data set, corpus, document collection or data-generating process | the M3 monthly series; 34 interview transcripts; a simulated AR(1) process |
| `setting` | a place, institution, period or circumstance in which cases are observed | two district hospitals in Wales; 2010–2024 |
| `design` | how a study or evaluation is arranged: trial or survey design, evaluation scheme, sampling and data collection, analytic approach | rolling origin with 8 origins; a cluster-randomised trial; purposive sampling with semi-structured interviews; reflexive thematic analysis |
| `variable` | what is recorded or observed about each case, and how it is scored or aggregated: a measured quantity, score, outcome, category, judgement, or the presence of a theme | reaction time in ms; 30-day readmission; yield in %; MASE averaged over series; grammaticality judged by native speakers; appeal outcome; presence of the theme "loss of clinical identity" |
| `concept` | a construct, property, phenomenon or theme the claimset names, studies or finds | role ambiguity; forecastability; "loss of clinical identity" |
| `theory` | a theory or theoretical framework the claimset uses or proposes | role theory; the resource-based view |
| `substance` | a chemical substance: an element, compound, mixture or formulation, named by what it is made of | benzene; the catalyst NiCl2(Py)4; product 4 of a substrate scope; 50 mM Tris buffer at pH 7.5 |
| `organism` | a taxon, strain or breed: a kind of living thing | *Drosophila melanogaster*; *E. coli* K-12; flying insects (Insecta) |
| `biological_material` | a material of biological origin with an identity of its own: a cell line, an antibody, a plasmid, a tissue or specimen collection | MCF7 cells; the anti-vinculin antibody V9131; a plasmid expressing LifeAct |
| `entity` | any other physical thing the claimset names as such: a gene or protein, a particle, a device, a celestial body, an object | RAC2; the Higgs boson; the ATLAS detector; NGC 1300; the Antikythera mechanism |
| `process` | a process the claimset names as such: a reaction, a decay, a pathway, a transition | the decay of a Higgs boson to two photons; a 1,5-hydrogen atom transfer; the MAPK signalling pathway |
| `source` | a primary source read as evidence, one at a time: a document, letter, record, legal text, edition or recording | Bentley's *Monument of Matrones* (1582); the Poor Relief Act 1601; a letter of Erasmus |
| `other` | anything else; a term often given this kind is a sign that the list needs a value | |

A term the study introduces as a finding (a theme, a typology, a newly named phenomenon) is a `concept`. The study's own method or model is a `method`, defined in full as below. An instrument (a questionnaire, a scale, an interview guide, a coding frame) is defined as the `variable` it records, or as the `design` it is part of, and the document itself is an artefact (§3.6). (The kind `variable` was `measure` in v0.30 and v0.31.)

**Things and their roles.** One term has one kind; its role is the setup's. A drug is a `substance`; giving it is an `intervention` ("aspirin, 100 mg daily"). A species is an `organism`; the animals sampled are a `population` ("adult flying insects in 63 German nature reserves"). A cell line is `biological_material`, also when its cells are the study's cases. A gene is an `entity`; knocking it down is an `intervention`, which names the gene in `targets`. A reaction or a decay is a `process`; the substances or particles it involves are their own terms. A `source` is one primary source; a collection searched as a whole (a corpus, an archive's catalogue) is `data`, and a work the claimset cites is a reference (§3.13), not a definition. Terms of these kinds give `identifiers` where a registry has them: ChEBI or InChIKey for substances (`chebi:16716`), NCBI Taxonomy for organisms (`ncbitaxon:7227`), RRID or Cellosaurus for biological materials (`cellosaurus:CVCL_0031`), HGNC or UniProt for genes and proteins (`hgnc:9802`), Wikidata for other entities and for sources (`wikidata:Q…`). (New in v0.39.)

**Dimensions.** A term by which observations are distinguished (the method, the data set, the participant group, the temperature, the year, the language) is a **dimension** of the observations that name it (§3.4). A dimension whose values are terms of the claimset (the methods compared) is a group whose `members` are those terms; a dimension whose values are literals (a temperature, a year) is a `variable` or `setting` whose definition gives its unit. A control or baseline compared with a group's members (a mock transfection beside four knockdowns, a benchmark beside the proposed methods) lies on the group's dimension without being a member, when it is of the group's kind: a table's row may be labelled with it, and a condition may name it.

**Groups.** A term that names a group of things the claimset also names one by one (the benchmark methods, the variants of a model, the data sets of an evaluation) is defined once as the group, with `members` listing the definitions of its members, and has the same kind as its members: `{"id": "D26", "term": "the benchmark methods", "kind": "method", "definition": "ETS, ARIMA and the Theta method, as the claimset runs them", "members": ["D8", "D9", "D10"]}`. A claim's `about` names the group when the claim is about the group as a whole and a member when it is about that member; a claim may name a group as its subject and one of its members as its comparator. Membership lets a reader find the claims about a group when looking for one of its members; it does not make a claim about the group a claim about each member. "The PIC(*,S,N) variants are the most robust" says nothing of each variant alone, while "CES has the lowest error of the benchmark methods" says CES beats each: the statement says which. A group is not a member of itself, directly or through other groups.

**Parts and narrower terms.** Besides membership, two links say how one term stands to another; each is a list of definition IDs on the term that is the part or the narrower one:
- `part_of`: the term is a part of each listed whole. A parameter or component of a method (the complex smoothing parameter and the information potential of CES), a subset of a data set (M3 monthly of M3), a subgroup of a population, a subscale of a questionnaire, a functional group of a compound, an article of a statute, a morpheme of a construction. A part may have a kind of its own: a parameter whose estimated values the study reports is a `variable`, a component it names and makes claims about a `concept`, a data subset is `data`.
- `broader`: the term is a kind of each listed term. A variant of a method (seasonal CES of CES), a subtype of a disease, a narrower legal category. A narrower term has the kind of the broader one.
A group's members, a whole's parts and a term's narrower terms are three different links: ETS is one of the benchmark methods, not a part or a kind of them; the smoothing parameter is part of CES, not a kind of it; seasonal CES is a kind of CES, not a part of it. Like membership, the links let a reader looking for a term find what is said about its parts and narrower terms, and say nothing more: a claim about a parameter of CES is not a claim about CES as a whole, and a claim about seasonal CES is not a claim about every variant of CES.

**Assumptions of a term.** An assumption that holds wherever the claimset uses a method, design or data set ("the errors of ETS are Gaussian", "allocation was concealed", "the sample is representative of UK retailers") is listed once, on the term's definition, not again on every claim. A claim resting on evidence with a `setup` inherits the assumptions of the terms that setup names, as follows:
- the terms in the roles `cases`, `procedure`, `lens` and `context` (the data, the design, the variables, the setting): every claim resting on the evidence inherits their assumptions, since every result of the study rests on them;
- the terms in the role `studied` (the methods, models or interventions compared): a claim inherits the assumptions only of its own subject, the definition its `about.subject` names, when the setup names it (directly, as a member of a group the setup names, or as a group whose members it names all, §3.2 *Groups*); when the subject is a group, the claim inherits the assumptions of each of its members. The assumptions of the comparator and of the other methods studied are not the claim's: "VETS D has the lowest error of the five models" rests on the error assumptions of VETS D, not on those of ETS, with which it is compared;
- a claim without `about` inherits the assumptions of every term its evidence's setup names.
A narrower term inherits the assumptions of its broader terms. A claim still lists in its own `assumptions` those that hold for it alone, including the assumptions of a comparator when the claim does rest on them. The reading view shows inherited assumptions with the claim, marked as inherited. (Revised in v0.33.)

Parameters, components and variants get definitions of their own only when something in the claimset names them apart from the whole: a claim, an `about` slot, an observation's variable or condition, a setup. Otherwise they are the named symbols of the whole's definition (below).

A definition marks the other terms of the claimset it uses, as statements do (`"Seasonal [[D1:CES]] with a second [[D6:information potential]] for the seasonal component"`), so that a reader can follow what it rests on.

A definition explains in full only a term the study introduces or uses in its own sense. A term the claimset takes from elsewhere (it cites where the term comes from) is a **borrowed term**: its `definition` names the standard meaning in one line and states only what this claimset specifies (e.g. `"Mean scaled interval score; here of the 95% prediction interval"`), and `source` says where the term is defined. A term the claimset uses without defining or citing it, in its usual sense, needs no definition. A term the claimset defines in its own words that is in fact a standard term, or another claimset's term, says so: by `identifiers` when the thing has a registry identifier, or by `source` naming the other claimset's definition by its global ID; its definition then states what this claimset specifies, as for a borrowed term. Readers and the platform then treat the two as one term.

**The study's own method or model.** An algorithm is defined by its steps, as pseudocode in a fenced block (§8 rule 6), in the claimset's order, with each input, output and parameter named. Its definition gives the equations that define it, as the claimset writes them (LaTeX, §8 rule 6), with each symbol named: every equation of the method or model, not a description of them ("the weights being powers of …" is not a definition of a weighted sum; the sum is). A variant the study introduces (seasonal, multivariate, with exogenous variables) is defined with its own equations in full, never as "the same equations at lag $m$": where its parameters and lags enter is what the variant is. When the claimset states a method in more than one form (a recursion and a weighted sum), the definition gives each form. A form the study derives from another (an underlying state-space or ARIMA model) is not part of the definition: like every result of a derivation (a property, an equivalence, a condition), it is a claim (§3.3).

### 3.3 Claim

| Field | Type | Values / notes |
|---|---|---|
| `id` | string | `C1` … |
| `statement` | string | Self-contained sentence (rules in §8) |
| `name` | string | Optional. What the claim is called: a few words that say what the statement says, at most 100 characters, on one line, different from every other claim's name (below; rule 101) |
| `summary` | string | Optional. The claim in one or two sentences of plain language, at most 50 words, for a reader outside the study's field (below; rule 102, warning 52) |
| `about` | object | The claim's atom as fields: `subject`, `relation`, `object`, `comparator`, `conditions` (§3.3.5). Required for principal claims; recommended for supporting and secondary claims; absent on assumption claims |
| `type` | enum | `descriptive` · `associational` · `causal` · `mechanistic` · `predictive` · `interpretive` · `formal` · `methodological` · `prescriptive` (from v0.51, as amended on 2026-12-19) (choosing: §3.3.1) |
| `role` | enum | Platform-assigned from v0.48 (§2.2). `principal` (a contribution: listed in `study.contributions`) · `supporting` (one of the study's own claims that a contribution rests on, directly or through other claims: by `depends_on`, `assumptions`, the assumptions of the evidence it cites, or those it inherits from its terms, §3.2) · `secondary` (a finding of the claimset that no contribution rests on: a side result, a negative or null result reported in its own right). Before v0.48 the authors wrote it |
| `novelty` | enum | `no_prior_found` · `replication` · `extension` · `refutation` · `synthesis` (from v0.43; rule 98) · `not_applicable` (a secondary or supporting claim that is not a finding: a control, a routine check; rule 84). Not on assumption claims (§3.8). From v0.48 `replication`, `extension` and `refutation` are platform-assigned: a relation to another work gives them (§3.7); the authors write the other three |
| `scope` | object | `population`, `setting`, `geography`, `language`, `period`, `data_type`, `conditions` (list), `excludes` (list: where it explicitly does not apply). Describes this claim only (§3.3.2) |
| `support` | list | Kinds of support (§4); at least one entry |
| `assumptions` | list of claim IDs | Assumption claims (§3.8) this claim relies on |
| `limitations` | list of limitation IDs | Threats to this claim within its scope (§3.9). Platform-assigned from v0.48: the limitations whose `affects` names the claim |
| `assessments` | list | Strength assessments (§5); not for formal or assumption claims |
| `verifiability` | enum | Platform-assigned (§5); optional in submissions |
| `verifiability_flags` | list | Platform-assigned (§5); optional in submissions |
| `warrant` | warrant ID | Reasoning behind the claim; required for `interpretive` unless an argument support entry gives it. From v0.48 a warrant is given once: not here when the claim's argument support gives it (rule 6) |
| `depends_on` | list of claim IDs | Claims within this claimset that this one relies on, and, from v0.48, claims of entries it cites, each by the `target` of its cited claim (`entrylib:2026.000013@v6#C4`, §3.15) |
| `relations` | list | Typed links to claims or works outside this claimset, and to other claims of this claimset (§3.7); required for refutations and replications |
| `alternatives` | list | Optional (from v0.51, as amended on 2026-12-19). The options considered and not chosen, on a claim that states a choice (a `prescriptive` claim, or one that states which of several methods, settings or designs is used): each `{option, reason}`, `option` the alternative as the statement would name it and `reason` why it was not chosen, both written by the statement rules (§8) (rule 134) |
| `verification` | enum | Formal claims proved or argued in this claimset, and (from v0.50) interpretive claims it argues: `machine_checked` · `agent_checked` · `peer_checked` · `disputed` · `unchecked` (§5). Platform-assigned from v0.48, from the claim's `checks` and formal evidence (§5); required before |
| `checks` | list | Independent checks of this claim and their outcomes (§5): re-derivations of formal claims, reproductions of empirical ones |
| `hypothesis` | object | `{lab_event, outcome, basis}`: the hypothesis this claim tests, and its outcome `supported` · `not_supported` · `inconclusive`. `lab_event`, the hypothesis event of the lab record, only in claims exported from a lab record (§3.3.3). `basis` (optional, from v0.48): what the hypothesis rests on, `{kind, ref, text}` (§3.3.3, *Stages*; rule 115) |
| `planning` | enum | `confirmatory` · `confirmatory_with_deviations` · `planned_estimate` · `exploratory` (§3.3.3). Platform-assigned from v0.48, from the claim's `test`, `estimate` and limitations (§3.3.3); from v0.50 none on a formal claim, or on an interpretive claim with no test or estimate; from v0.51 (as amended on 2026-12-19) none on a prescriptive claim. Before v0.48 the authors wrote it: required for a principal claim (from v0.46, rule 110) and for a claim that carries a hypothesis |
| `planning_changed` | object | Optional (from v0.46). `{from, reason}`: the planning the claim was created with, when it differs from `planning`, and why it changed (§3.3.3, rule 111) |
| `plan` | plan ID | From v0.48: the plan the claim was planned under, an item of `plans` (§3.3.3, *Plans*; rule 127): its test, its estimate or its designed exploration. Absent on a claim planned under none |
| `rules` | object | From v0.48, optional: the claim's own rules, when its plan decides each hypothesis by its own: `{framework, parameters, supported, not_supported}`, over the plan's test (§3.3.3, *Plans*; rule 127) |
| `exploration` | object | Optional (from v0.46), on an exploratory claim. The plan that designed the exploration: `{lab_plan}` (a lab-record plan of kind `exploratory`) or `{registration}` (a reference's ID), with the claim's `planned_at` and `planned_at_anchor` (§3.3.3, rule 112). From v0.48 the plan's (rule 128) |
| `planned_at` | datetime | When the plan that tested this claim was recorded (ISO 8601, UTC): the lab-record plan's time, or the registration's date. May be left out for a registered test whose date is not at hand (rule 43). Only with `test`, `estimate` or `exploration` (from v0.48, rule 117). From v0.48 the plan's (rule 128) |
| `planned_at_anchor` | enum | Strength of `planned_at`: `platform` · `rfc3161` · `registry` · `git_remote` · `none`. From v0.48 the plan's (rule 128) |
| `test` | object | The decision rule fixed before the test (§3.3.3). From v0.48 a test makes the claim confirmatory, and names the plan it was fixed in (rule 117); it is the test of the claim's plan, with the claim's `rules` (rule 128) |
| `estimate` | object | The estimands fixed before the data were seen (§3.3.3). From v0.48 an estimate makes the claim a planned estimate; a claim gives a test or an estimate, not both (rule 117); it is the estimate of the claim's plan (rule 128) |
| `source_spans` | list | Locations in the source text; required for converted claimsets |
| `provenance` | enum | Default for the claim: `author_stated` · `extracted` · `inferred` |
| `field_provenance` | object | Overrides per field path, e.g. `{"scope.excludes": "inferred"}`; any field whose provenance differs from the default must be listed |

**`name` and `summary`** (from v0.44 as amended on 2026-11-17). A statement is exact, and often long: it carries its conditions, its symbols and its numbers. Two optional fields say what it says for a reader who is finding their way through the claimset.

```json
{"id": "C4",
 "name": "sMAPE targets a weighted median",
 "summary": "The forecast with the lowest expected sMAPE balances the actuals below it and above it, each weighted by how close it is to the forecast.",
 "statement": "Let the actual $y$ be positive and take no single value with positive probability. A forecast $f$ has the lowest expected sMAPE only if …"}
```

- `name` is what the claim is called, by readers and by the claimset's other texts: a few words that say what the statement says, as the heading of a result does (`"sMAPE targets a weighted median"`, `"Method M wins on short series"`). It is plain text on one line, at most 100 characters, without a full stop at its end, and no two claims of a claimset have the same name. It is not the claim's ID, and not a label of its kind or place ("Main result", "Lemma 2", "Theorem on …"; warning 79, from v0.50): whether a result is a theorem, a lemma or a corollary is its `role` and what rests on it (a lemma is a formal claim a contribution's proof rests on, `depends_on`; a corollary one that follows from a principal result). A result's own title is a name (`"Zorn's lemma"`).
- `summary` is the claim in one or two sentences of plain language, at most 50 words (warning 52): what it shows, for a reader outside the study's field. A term the claimset defines is explained in words, not only named; maths is kept to what the sentence needs.
- Neither adds to the claim, and neither is the claim. The statement is what the claimset claims: a reader who cites, checks or builds on the claim uses the statement, and where a name or a summary says something else, it is wrong and is corrected (§9).
- Native claimsets: the agent drafts them from the statements, and the guarantor approves them with the claimset (principle 10). Converted claimsets: written for the claimset from the statement, as `study.summary` is (§3.1); a `name` may be the source's own name for the result (a theorem's title, a heading), where it has one.

**Order.** Claims are numbered in the order a reader should meet them: a claim comes after the claims it depends on (`depends_on`), and the claims of one argument follow one another. A reader who takes the claims by their IDs then reads the argument in order. The IDs of a published claimset do not change (§9), so the order is chosen before publication. `study.contributions` and `study.highlights` order claims by importance, which is another order. (Recommended from the amendment of 2026-11-17; not checked.)

#### 3.3.1 Choosing the claim type

| If the claim states… | type |
|---|---|
| what something is, how often, how much, or what was measured in a computation, simulation or benchmark under stated conditions (including comparisons of methods measured there) | `descriptive` |
| a relationship observed in data the work did not control | `associational` |
| that X causes Y in a real-world system, from a randomised or otherwise credible causal design | `causal` |
| how an effect comes about: the steps, intermediates or processes between a cause and its effect (a reaction mechanism, a signalling pathway) | `mechanistic` |
| what will happen | `predictive` |
| what something means (qualitative interpretation) | `interpretive` |
| a mathematical or logical result | `formal` |
| that a method, procedure or implementation does what is specified | `methodological` |
| what should be done or chosen (a design, a method, a setting, a procedure), resting on cited work, cited claims, the claimset's own proofs or results, or an argument, and tested by nothing in the study (from v0.51, as amended on 2026-12-19) | `prescriptive` |

A **prescriptive** claim states a choice and what it rests on: "The loss of $M$ is the squared error, since the forecast it trains is a mean (Gneiting, 2011)." It has no `test`, `estimate` or `hypothesis`, and so no `planning` (rule 135): a choice is made, not tested. When the study tests whether the choice works, that test is a claim of its own, of the type its result has, which may depend on the prescriptive claim. Its support says what the choice rests on: `cited` support for published work (with the passages it rests on, review extension), `depends_on` for claims of entries it cites (§3.15) and for the claimset's own claims (a proof, a measured result), `argument` for reasoning. The options it was chosen over are its `alternatives`; works that argue for another choice are its limitations, or, in a review, its `contested_by` (review extension).

#### 3.3.2 Scope

Scope describes the conditions under which this claim holds, not the section or study it came from. Two claims from the same section often have different scopes: a result about series where every period is observed does not carry the scope "series with unobserved periods". Omit scope fields that do not apply rather than copying them from neighbouring claims.

When `about.conditions` names a defined population, data set or setting (§3.3.5), scope does not restate it; scope then records only what narrows the claim further (a horizon, a subgroup, an exclusion). A scope field whose text is that definition's term or short label is warned (warning 74, from v0.48).

#### 3.3.3 Epistemic status: hypotheses, planning and negative results

Every claim answers three questions, and the file answers each in its own fields (from v0.50):

1. **What reason supports it?** A test or an estimate on data, an observation, a proof, an argument, a cited work, or an assumption: the claim's `support` and `type` (§3.3.1, §4). This is how the claim is justified, not how it was found.
2. **Was it fixed before the evidence that decides it?** A claim fixed in a plan before the data that decide it is planned (`confirmatory`, `confirmatory_with_deviations`, `planned_estimate`); one found while looking is `exploratory`: it suggests a hypothesis, it tests none. The answer is the claim's `planning`, derived from its plan (below). A test is severe only when the evidence that decides it was not used to form what it tests. The question is asked of an empirical reason only: a proof is valid or not whenever it was found, and an interpretation is argued, not tested, so a formal claim, and an interpretive claim with no test or estimate, has no planning; nor, from v0.51, has a prescriptive claim, since a choice is made, not tested (§3.3.1).
3. **What came of its scrutiny?** A test's hypothesis was supported, refuted (`not_supported`: the rule stated in advance for refuting it was met) or inconclusive: `hypothesis.outcome` (*Outcomes*, below). A proof's or an argument's independent checks confirmed it, disputed it, or have not yet confirmed all of it: its `checks`, summarised as `verification` (§5). An estimate and an exploratory finding have no outcome.

A claim's tag on a registry's pages is drawn from these answers; how it is worded and shown is the registry's.


A claim that tests a hypothesis carries it as `hypothesis`, with the test's outcome. The hypothesis comes from one of three places: a lab record (the claim is exported from the record, and `hypothesis.lab_event` is the hypothesis event); a registration outside the lab record (a preregistration on OSF or AsPredicted, the Stage 1 protocol of a registered report, a trial registry entry), which the test names in `registration`; or the claimset itself, which states the hypothesis before its results without registering it. A claim with outcome `not_supported` is a **negative result**: its statement says plainly what was not found ("Under conditions …, method M did not reduce …"), with scope, support and evidence like any other claim. Negative results belong in the same claimset as the positive results they qualify.

`planning` says whether the test was planned before it was run:
- `confirmatory`: tested under a plan that named the hypothesis and was recorded before the data it was tested on were collected or seen, with no deviation. The plan is a lab-record plan (`test.lab_plan`) or a registration (`test.registration`).
- `confirmatory_with_deviations`: as above, but the test deviated from the plan; each deviation is recorded as a limitation of category `deviation` (§3.9).
- `planned_estimate`: a value whose estimation the plan fixed in advance (what, how, on what data), recorded before the data were seen, with no rule that would call it supported or not: an effect size, an accuracy, a share (*Planned estimates*, below). The plan is a lab-record plan (`estimate.lab_plan`) or a registration (`estimate.registration`).
- `exploratory`: every other case, including results found while exploring, and hypotheses the claimset states without a lab-record plan or a registration, however early they were formed: nothing outside the claimset records when.

**The planning is derived** (from v0.48). What the claim records decides its planning, which the platform writes (§2.2): a claim with `estimate` is `planned_estimate`; a claim with `test` is `confirmatory`, or `confirmatory_with_deviations` when a limitation of category `deviation` affects it (§3.9); any other claim is `exploratory`; an assumption has none. From v0.50 a formal claim has none either, whatever its plan, and nor has an interpretive claim with no test or estimate (question 2, above); a formal claim's plan still records which statement was fixed and when, so a reader can see that it was stated before it was proved. A `test` is therefore given only for a test fixed in a plan before the data were seen: it names that plan (`lab_plan` or `registration`), and `planned_at` and `planned_at_anchor` say when it was recorded (rule 117). A hypothesis the claimset states without such a plan gives no `test`: its claim is exploratory, and its outcome is in `hypothesis`. A claim gives a `test` or an `estimate`, not both; `planned_at` and its anchor go only with a test, an estimate or an `exploration` (rule 117). A deviation from the plan is recorded once, as a limitation of category `deviation` that affects the claim. Files of v0.47 and earlier wrote `planning`, and are read as written. From v0.48 a claim's `test`, `estimate`, `exploration`, `planned_at` and `planned_at_anchor` are those of its plan (*Plans*, below).

**Plans** (from v0.48). A plan is fixed before the data that decide it, and one plan often decides several claims: a lab-record plan that tests several hypotheses, a designed exploration that gives several findings. Each plan is written once, in the top-level list `plans`, and each claim it decides names it in `plan`:

```json
"plans": [{"id": "G1", "planned_at": "2026-11-12T10:04:00Z", "planned_at_anchor": "git_remote",
           "test": {"framework": "deterministic",
                    "quantities": {"m": {"variable": "D3", "conditions": {"method": "D1"}},
                                   "s": {"variable": "D3", "conditions": {"method": "D2"}},
                                   "n": {"variable": "D3", "conditions": {"method": "D4"}}},
                    "runs": 1, "lab_plan": "PL3"}}],
"claims": [{"id": "C2", "plan": "G1", "hypothesis": {"lab_event": "H1", "outcome": "supported"},
            "rules": {"supported": "m < s", "not_supported": "m >= s"}, …},
           {"id": "C3", "plan": "G1", "hypothesis": {"lab_event": "H2", "outcome": "inconclusive"},
            "rules": {"supported": "m < 0.9*n", "not_supported": "m >= n"}, …}]
```

- `id`: `G` followed by a number, unique among the plans (rule 126). A plan's ID is the claimset's; the lab-record plan it was recorded as is its body's `lab_plan`.
- `planned_at` and `planned_at_anchor`: when the plan was recorded, and how far that time can be trusted (below). Every claim of the plan reads them as its own.
- Exactly one body: `test`, the decision rule of a test (*Decision rule*, below); `estimate`, the estimands of a planned estimate (*Planned estimates*); or `exploration`, the plan of a designed exploration (`{"lab_plan": "PL3"}` or `{"registration": "B4"}`, *Designed exploration*). The body names the plan it was fixed in: `lab_plan`, `registration`, or (for a test or an estimate) both (rules 95, 112 and 117, of the claims that name the plan). No two plans name the same lab-record plan (rule 126).
- A claim names at most one plan. It is read with its plan's body as its own `test`, `estimate` or `exploration`, and the plan's time and anchor as its own; its planning follows from that (above), and every rule on a claim's test, estimate or exploration checks the claim as read so (rule 128).
- **Rules per hypothesis.** A plan may decide each hypothesis it names by rules of its own (lab record §5.7.2, `decision.rules`), as G1 above does. Its `test` then gives no `supported` and `not_supported`, only what its hypotheses share (the framework, the parameters, the quantities, the runs, the plan's ID, the flags), and each claim of the plan gives its own rules in `rules`: `supported` and `not_supported`, and, where they differ from the plan's, a `framework` and `parameters` (added to the plan's; a parameter named in both takes the claim's value). `rules` repeats no value the plan gives. The claim's test is the plan's with the claim's rules, and with only the quantities those rules use (rule 127).
- Every plan is named by a claim, or by an entry of `exploration.not_claimed` (§3.1.1), which names it by `plan` (rule 127): a void plan, or a formal verdict that gives no claim, is listed with its plan like any other.
- Readers read a claim's plan through the package (`claim_plan`, `claim_test`, `claim_estimate`, `claim_exploration`), which reads files of every version: before v0.48, the claim's own fields. `with_derived_values` gives every claim its test, estimate, exploration and plan's time, where files before v0.48 wrote them, with `plan` beside them.
- A plan may carry an extension's block (`ext`, §2.7, from v0.49). An extension may derive quantities of the plan's test from its block: qualitative 0.2 derives a quantity `{"variable": "count: <name>"}` for each count of coded material, which the test does not write (`spec/extensions/qualitative-v0.2.md`, §1.3). A claim's test, as `claim_test` reads it, has them among its quantities.

**Stages and the basis of a hypothesis** (from v0.48). A study's questions are answered in two stages. In **exploration**, the study looks: it reads the literature, derives what follows from its model, tries analyses and records what it finds, with no hypothesis it must test. In **confirmation**, it tests hypotheses fixed in advance, or estimates values fixed in advance, by plans recorded before the data that decide them. A question begins in one of them and moves from exploration to confirmation once (lab record v0.25 §5.3, §5.23). A study may answer each question in either stage, or in both in turn; a study that only explores is a complete study.
- The stage is the question's, not the claim's: `exploration.stages` (§3.1.1) says when each question entered confirmation. A claim gives no stage of its own: its `planning` already says whether its test was planned (a question in exploration has no confirmatory test or planned estimate, lab record v0.25 rule L39), and the time of its evidence against the time its question entered confirmation says the rest.
- `hypothesis.basis`: what a hypothesis rests on: `{"kind": "literature", "ref": "entrylib:2026.000014@v2#C3"}`. `kind` is one of `literature` (a published result or theory, cited), `theory` (a derivation or model, the study's own or another's), `supervisor` (the knowledge of the person who supervises), `brief` (the task the study was given), `review` (a review comment the test answers), `exploration` (the study's own exploration suggested it; it is tested only on what the exploration did not see) and `other` (anything else, said in `text`). `ref` (optional) names where: a reference (`B4`), a claim of an entry (the `target` of a cited claim, §3.15), a lab-record event or run. A basis of kind `review` gives no `ref`: the review comment the test answers is named once, in the test's `addresses` (below); `text` (optional; required for `other`) says it in words. Readers weigh a hypothesis by its basis: one the exploration suggested is worth as much as what its test used that the exploration did not.

**Every principal claim states its planning** (from v0.46; from v0.50 every principal claim that has one, question 2 above). A reader, the platform and a rubric read from it what the study tested and what it found; a claim that does not say leaves them to guess. The planning is set when the claim is created (in a claimset lab, when its hypothesis or plan is recorded) and is the final one: the one the study reports and readers see.

**A change of plan** (from v0.46). When a claim's planning changed after it was created, `planning_changed` keeps where it started and why: `{"from": "confirmatory", "reason": "the decision rule was changed after the data were seen (deviation DV2)"}`. The changes that can happen: a confirmatory test or a planned estimate whose plan was broken or abandoned becomes `exploratory`, or `confirmatory_with_deviations` (each deviation also a limitation, below). An exploratory finding never becomes confirmatory: testing it needs a new plan and new data, which give a new claim, related to the first.

**Designed exploration** (from v0.46). An exploration can be designed: a plan written before its runs says what will be explored, on which data, and that every result will be kept. An exploratory claim drawn from such runs names that plan in `exploration`, a lab-record plan of kind `exploratory` (`{"lab_plan": "PL3"}`) or a registration (`{"registration": "B4"}`), and gives the plan's time in `planned_at` and its strength in `planned_at_anchor`, as a planned test does. From v0.48 these are a plan's, whose body is `exploration`, and each claim drawn from its runs names it in `plan` (*Plans*). It stays exploratory: it suggests a hypothesis and tests none. What the plan adds is that a reader can see every try, where an exploration without one shows only what was picked.

**Outcomes.** `supported` and `not_supported` are conclusive: each means that the rule stated for it in advance was met. A test that met neither rule is `inconclusive`. In particular, failing to reject a null hypothesis is `inconclusive`, not `not_supported`, unless the plan stated a rule for refutation (for example equivalence bounds).

**One claim per planned test.** A hypothesis tested under several plans (a replication, a larger sample) gives one claim per test, each with its own outcome and `test`, so every planned test that ran is reported. The statement of each is the hypothesis as it stood when its plan was written.

**Formal tests** (amended on 2026-11-17). A hypothesis tested by proof (`framework: formal`) gives one claim instead (from v0.50 a claim with no planning: its proof and its checks say what came of it): from its latest formal verdict, stating the hypothesis as that verdict decided it, with that verdict's plan as `test`. Its earlier formal verdicts (on earlier wordings), and those of a hypothesis merged into another or dropped, give no claim; each is listed in `study.exploration.not_claimed` (§3.1.1) with the claim it went into, and counted in `tests`. A proof is checked, not sampled, and its reader can check it, so stating the final wording does not hide an unfavourable test as repeating a statistical test until it passes would.

**Void plans** (amended on 2026-11-20). A plan the lab record made void (lab record v0.23 §5.7.4: a defect in its code or data handling made its runs meaningless, recorded before a later plan repeated it on the same data, by the same analysis and rule, with a person's word) gives no claim either, neither verdict nor estimate: it is listed in `study.exploration.not_claimed` with `because: defective`, its runs, the defect and the claim its repeat gives, and counted in `tests`. The repeat's claim is planned when the repeat was, after the void runs, and has a limitation that says so. Every other failed run still decides its plan: a run that fails counts, and a result a plan did not want is reported as the plan's claim.

**Decision rule (`test`).** A confirmatory claim records the rule it was planned with, as fixed before the data were seen: from v0.48 its plan's `test` (*Plans*), before, the claim's own:

```json
"test": {
  "framework": "frequentist",
  "parameters": {"alpha": 0.05, "test": "one-sided paired t-test on per-series MAE differences", "sides": "greater",
                 "correction": "none", "sample": "500 series, fixed in advance; no interim analysis"},
  "quantities": {"p": {"variable": "p-value, paired t-test of MAE difference"},
                 "d_upper": {"variable": "mean MAE difference", "field": "interval.upper"}},
  "supported": "p < alpha",
  "not_supported": "d_upper < 0.01",
  "runs": 1,
  "lab_plan": "PL2",
  "registration": null
}
```

- `framework`: how the outcome is decided: `frequentist` (a null-hypothesis significance test) · `equivalence` (an equivalence test against stated bounds) · `bayesian` · `deterministic` (a measured quantity compared with fixed thresholds, without a statistical test, e.g. a benchmark score or an estimate from a simulation; fixed seeds make a stochastic simulation reproducible, not free of Monte Carlo error, so its result reports that error as its uncertainty and the thresholds allow for it; erratum of 2026-12-20) · `formal` (proof or counterexample) · `qualitative` (a stated pattern in qualitative data).
- `parameters`: the parameters the framework requires (below), and any others the analysis fixes in advance. Values are numbers or text; numeric parameters can be used in the rules by name.

| Framework | Required parameters |
|---|---|
| `frequentist` | `alpha` (significance level), `test`, `sides` (`two_sided` · `greater` · `less`), `correction` (for multiple tests within the plan: `none` · `bonferroni` · `holm` · `fdr_bh` or text), `sample` (planned sample size and stopping rule) |
| `equivalence` | `alpha`, `test`, `lower_bound` and `upper_bound` (the equivalence margins: the smallest effect of interest), `sample` |
| `bayesian` | `prior`, `threshold` (e.g. a Bayes factor or posterior probability that decides), `sample` |
| `deterministic`, `formal`, `qualitative` | none |

- `quantities`: when the rules are expressions, the observations they are evaluated on: `{name: {variable, conditions, statistic, field, run}}`. Each binds exactly one observation of the evidence the claim's support names, a result entry or a table cell (§3.4): the one whose `variable` is the given one and whose `conditions` include every given key with the given value, and, when the quantity gives a `statistic`, whose statistic is that one (a name or `{name, …}` as in §3.4, so that the mean and the median of one variable can be told apart), read from `field`: `value` (default), `value.limit` (the number of a limit), `value.min` or `value.max` (an end of a range), `interval.lower`, `interval.upper`, or `uncertainty.<kind>` (the `value` of the result's one symmetric uncertainty component of that kind, §3.4: `uncertainty.se`); with several deciding runs, `run` names the run (1 for the first). They correspond to results in the claim's evidence. (Files before v0.38 name the variable `quantity`.)
- `supported`, `not_supported`: the two rules, each an expression over the quantities and numeric parameters, or text saying what observation decides. If neither rule holds, the outcome is `inconclusive`; if both hold, the rules overlap and the outcome is `inconclusive`. An **expression** is at most 1,000 characters long and uses finite numbers, names (quantities and numeric parameters), `+ - * /`, unary minus, `abs()`, comparisons (`< <= > >= == !=`, which may be chained: `0 < d < 1`), `and`, `or`, `not` and parentheses; nothing else. Every name is a quantity or a numeric parameter. A quantity that cannot be bound (no observation matches, or several do) allows no conclusive outcome; the rules evaluated on the bound values give the claim's `hypothesis.outcome` (rules 91 and 92).

  **Quantities and table cells.** A table cell is bound like a result entry: its variable is its column's, and its conditions are the table's `conditions`, its row's labels (each row label is a key, the row's label its value) and its column's `conditions`; its statistic is its row's or its column's. `field` reads `value` and its parts; before v0.51 a cell has no interval or uncertainty (those are columns of their own, §3.4), and from v0.51 a cell's interval, `n` and uncertainty are the cells of its row in the columns whose `field` names them (§3.4, *Parts of an observation in a table*), which `field` reads as it reads a result entry's. With several deciding runs, `run` picks the observations whose condition `run` (a row label of the table, as a lab record's export writes it) names that run of the evidence's `lab_runs`. When the evidence of a claim is restructured, its result entries made into a table in a correction or revision, the quantities are rebound in the same version. Claim C5 of entrylib:2026.000001 binds the table E12.T1 (§3.4, *Tables are the standard form*):

```json
"quantities": {"ms": {"variable": "D13", "conditions": {"method": "D8"}},
               "ma": {"variable": "D13", "conditions": {"method": "D10"}},
               "ss": {"variable": "range of the 80% coverage over the level terciles", "conditions": {"method": "D8"}},
               "sa": {"variable": "range of the 80% coverage over the level terciles", "conditions": {"method": "D10"}}},
"supported": "ms <= 0.6*ma and ss <= 0.08", "not_supported": "ms >= ma or ss >= sa"
```

  The quantities bind 0.02236, 0.0352, 0.0773 and 0.2715: neither rule holds, and the outcome is `inconclusive`, as C5 records. The median scaled pinball column, `{"variable": "D14", "statistic": "median"}`, is bound by `{"variable": "D14", "statistic": "median", "conditions": {"method": "D8"}}`; without `statistic` the quantity would also match a column of the mean of D14, had the table one, and bind two cells.
- How the outcome was reached: `computed` when the test has `quantities` (the rules are expressions and the outcome was computed from the recorded results by the lab tool), `judged` otherwise (the rules are text and the outcome was stated by the writer, who said which rule the evidence met). Files before v0.48 wrote it as `verdict`; from v0.48 it is not written (rule 118): the quantities say it.
- `runs`: how many runs decided the test. `lab_plan`: the plan's lab-record ID, when there is one. `registration`: the ID of the registration in `references` (§3.13), when the test was registered outside the lab record: `"B7"` (in files before v0.39, the registration's URI). A confirmatory test names its plan: `lab_plan`, `registration`, or both when a lab-record plan was also registered (rule 81).
- `addresses`: optional list of the global IDs of review comments (`doi:…@v1/RV1.c6`) whose resolution test this test ran (revision §4.2). The test's rules are then the comment's: `supported` its `withdrawn` rule, `not_supported` its `upheld` rule.
- `flags`: optional list of weaknesses of the test, as the lab record finds them (lab record §5.7.5): `code_changed_after_plan` (the analysis code changed between the plan and the test) · `holdout_used_elsewhere` (data held out for the test was also used in other runs) · `reproduces_prompting_result` (a result the decision rule uses has the same quantity, conditions and value as a result of a run that suggested the hypothesis: the test may have repeated the exploration rather than tested the hypothesis on anything new) · `sources_captured_after_plan` (a deciding run read a captured source recorded after the plan: the plan did not fix the material tested) · `diagnostic_missing` (a deciding run did not report a diagnostic the plan required of it, such as a convergence check, a residual test or a coverage count: the result may rest on a fit that was never checked; from v0.42) · `exploration_data_reused` (the hypothesis came from the study's exploration, and the test used neither data held out from that exploration nor data the plan says are new: it may only repeat what the exploration saw; from v0.48) · `obtained_data_reused` (the hypothesis tests a result obtained before the study, such as a published finding, and the test used no data the plan says are new: it may only repeat the data that gave the result; from v0.50). Flags of tests over coded material are in the qualitative extension (`ext.qualitative.test_flags`).

**Planned estimates (`estimate`).** A plan may fix what will be estimated instead of a hypothesis to decide: the quantity, the design, the analysis and the data, before the data are seen. The claim reports the values, with `estimate` (its planning is `planned_estimate`), and has no `hypothesis` and no `test`: nothing is supported or refuted.

```json
"plans": [{"id": "G2", "planned_at": "2026-11-12T10:04:00Z", "planned_at_anchor": "git_remote",
           "estimate": {"estimands": {"mase": {"variable": "D3", "conditions": {"method": "D1"}},
                                      "mase_upper": {"variable": "D3", "conditions": {"method": "D1"},
                                                     "field": "interval.upper"}},
                        "runs": 1, "lab_plan": "PL4"}}],
"claims": [{"id": "C4", "plan": "G2",
            "statement": "On the 500 held-out series, the mean MASE of SES was 0.912 (95% confidence interval 0.874 to 0.950).", …}]
```

- `estimands`: the values the plan fixed, `{name: {variable, conditions, statistic, field, run, table}}`. Each binds exactly one observation of the evidence the claim's support names, with a number at its `field`, as a test's quantities do (*Quantities and table cells*; rule 96).
- A **table estimand** (`"table": true`, from v0.44) is a set of values fixed in advance: the plan named a variable and the conditions it holds fixed, and every observation with that variable and those conditions is one of its values (one per setting, method or size of a grid). It binds all of them, at least one, each with a number at its `field`. The statement says what the values show, at the level of a conclusion (which setting, method or group is higher or lower, how the values change across the grid, where a pattern holds and where it does not), and names the tables of the evidence that hold them (§3.4, *Tables and claims*); it gives a range or single values only where the conclusion turns on them, and does not recite the table (from v0.45 as amended on 2026-11-30; before, it gave their range first). A further pattern in the same table that a reader needs is a claim of its own, `descriptive`, resting on the rows that show it, with `planning: exploratory`: the plan fixed the values, not that pattern. Use one when the plan fixed a grid of values to estimate; give an estimand without `table` the conditions that pick one value.
- `not_obtained`: optional list of the names of estimands the planned runs did not give (a run failed, a value could not be computed). Each binds nothing, and the statement says which values were not obtained and why. A planned estimate that was not obtained is reported, as one that was.
- `runs`, `lab_plan`, `registration`, `flags`: as in `test`. A planned estimate names its plan: `lab_plan`, `registration`, or both (rule 95).
- The statement gives the values the estimands bind, with their uncertainty, under the scope the plan fixed. It calls them large, small, good or bad only by a standard the claimset states and cites; a standard fixed in the plan for deciding would have made the plan a test, and the claim confirmatory.
- One claim per plan: every planned estimate that ran is reported, as every planned test is.

`planned_at_anchor` says how far `planned_at` can be trusted (lab record §7): from strongest, `platform` (receipt from the Claimset platform), `rfc3161` (trusted timestamp authority), `registry` (the date a public registry records for the registration the test names: OSF, AsPredicted, a trial registry), `git_remote` (pushed commit), to `none`.

**Tests registered outside a lab record.** A registered study reports each registered hypothesis it tested as a claim with `hypothesis` (without `lab_event`) under a plan whose `test` names the registration (before v0.48, with `planned_at` and `test` on the claim), and lists the registration in `references`; its planning follows (here `confirmatory_with_deviations`, from a limitation of category `deviation`). Hypotheses the registration fixed together are one plan, each claim with its own `rules` when their rules differ:

```json
"plans": [{"id": "G1", "planned_at": "2018-03-12T00:00:00Z", "planned_at_anchor": "registry",
           "test": {"framework": "bayesian",
                    "parameters": {"prior": "Cauchy, scale 0.707", "threshold": "BF10 > 3 or BF10 < 1/3",
                                   "sample": "1,000 participants, fixed in advance"},
                    "supported": "BF10 above 3 for the effect of the manipulation on trust",
                    "not_supported": "BF10 below 1/3 for the effect of the manipulation on trust",
                    "runs": 1, "registration": "B4"}}],
"claims": [{"id": "C1", "plan": "G1", "hypothesis": {"outcome": "inconclusive"}, …}]
```

with `{"id": "B4", "target": "10.17605/OSF.IO/ABCDE", "id_type": "doi"}` in `references` and L3, of category `deviation`, affecting the claim and saying how the analysis departed from the registration. A trial registry entry is a CURIE whose prefix is the one the Bioregistry (bioregistry.io) gives that registry (`{"target": "clinicaltrials:NCT01234567", "id_type": "curie"}` for ClinicalTrials.gov); a registry the Bioregistry does not list is cited by the entry's `url`, with its `archive_uri`; a registration with no persistent identifier is a `url` with its `archive_uri` (§3.13).

- The plan's `planned_at` is the registration's date as the registry records it, with `planned_at_anchor: registry`. When the date is not at hand (the claimset does not give it and the registry cannot be read), `planned_at` is left out: the registry the test names holds it. Never estimate it (warning 36). A Stage 1 protocol accepted in principle is the registration of a registered report.
- The rules are the registration's: expressions when it fixes thresholds (`alpha` 0.05, a Bayes factor of 10), otherwise text, and the outcome is judged. A hypothesis the registration did not name is `exploratory`, and so is every analysis it did not plan.
- The platform cannot check that the registration says what the test records; the registration is public, and readers and reviewers can.
- Converted claimsets: the rules are taken from the registration or from the claimset's account of it. A rule the converter has to reconstruct (a threshold the claimset applies but never states) is marked `inferred` in `field_provenance` (`{"test.supported": "inferred"}`); the outcome is the claimset's.

#### 3.3.4 What belongs in a claimset

A claimset contains the study's own claims, with what they need: definitions of the study's own terms, evidence, warrants, assumptions, scope and limitations. It does not restate what others have found. Two tests, both answerable from the claimset itself, decide what is the study's own and what it needs. Neither asks whether something is new to the field, which would need knowledge of the literature that a converter or reader may not have; the study's authors have already recorded that knowledge in their citations.

1. **Attribution:** whose is it, as the study's own citations say? What the study introduces is its own. What it attributes to others (it cites them) is theirs, and enters the claimset only by reference, in one of the three ways below.
2. **Function:** does the study's argument use it? A general statement the claimset makes without attributing it is kept only if one of the claimset's claims rests on it (then it is an assumption, §3.8, or `consensus` support of that claim) or the claimset contrasts its contribution with it (then the claim's statement says so). Justifications of routine choices (which accuracy measure, which software) that no finding depends on are left out, or belong in the evidence's `description`.

Prior work enters a claimset in four ways, each linked to the study's own content, never as a claim of its own. Each is a function a citation has in the claimset; a work cited for several functions is linked for each.

| The claimset uses prior work … | Recorded as |
|---|---|
| as a premise of one of its claims (a theorem it applies, a result it builds on): the claim fails if the cited work is wrong | a claim of an entry (from v0.48): a cited claim (§3.15), named in the claim's `depends_on`. Other work: `cited` support of that claim, pointing to the reference, with a `locator` (§4); or, from v0.43, when what the premise states matters to a reader (the conditions under which the result holds, the passage it rests on), a supporting claim stating it, labelled `synthesis`, with that `cited` support, on which the claim depends (`depends_on`) |
| to position a claim: what the claim answers, extends, refines, supports or contradicts | a relation of that claim (§3.7), with a one-sentence `note` saying what the target states |
| as data, software or an implementation that its evidence uses | an artefact of that evidence (§3.6) with `reference` pointing to the cited work |
| as vocabulary | a definition of an entry used as the entry defines it (from v0.48): a cited definition (§3.15); any other term: a borrowed definition (§3.2) |

Prior work that the claimset cites as an example or an illustration ("used, e.g., in retail"), or as background (general motivation, surveys of the field), is left out: none of its claims uses it. When the tests do not decide, the item is kept: an unnecessary item costs length, a missing one loses content.

**Reviews** (from v0.43). A claimset whose contribution is reading the literature (a narrative or systematic review, guidance for practice) has what the literature establishes as its own content: its reading of it. It states each finding as a claim labelled `synthesis`, supported by the works it reads (`cited`, with locators; the review extension records how far each was read and the passages, `spec/extensions/review-v0.2.md`), and each rule it draws as a claim resting on those findings by an argument (§3.10). The two tests above still decide what else belongs.

**One claim, several places.** Claimsets state their findings more than once: in the abstract, the introduction, the body and the conclusions. Each assertion is one claim, with source spans for every place the claimset makes it, worded as precisely as its most specific statement (usually the body's, with its conditions). The introduction's and abstract's statements show which claims are contributions. A statement in the conclusions (or abstract) that is broader than what the body establishes (more general data, a stronger verb, a recommendation) is not merged into the claim it generalises: that would make the narrower claim stronger, or hide what the study concludes. It is a claim of its own, with the scope the claimset gives it, that depends on the claims it generalises.

**Secondary claims in converted claimsets.** The claimset's side results are kept as `secondary` claims only when something rests on them or they qualify what the study establishes. A secondary descriptive claim resting on evidence (a result; a conclusion the claimset draws from results is not one, *One claim, several places* above) is written when a claim depends on it, a warrant names it as a premise or an open question concerns it; or when it states a loss, a limit or a null result of the study's own method ("M has higher MSIS than N on short series", "M does not improve on N on the yearly data"). Any other result the study reports, including a pattern its results section reads off a table, is not a claim: it stays in the result table of its evidence, which records it whole (§3.4, *Tables and claims*). Side remarks, illustrations and explanations that the claimset neither tests nor uses for a contribution are left out.

#### 3.3.5 What a claim is about

`about` records the claim's atom (§8 rule 1) as fields, so that claims can be found and compared by what they are about rather than by their wording. It is the same atom a writer forms before writing the statement; the statement says it in words, and `about` names its parts.

```json
"about": {"subject": "D2", "relation": "has lower error than", "object": ["D8", "D9"], "comparator": "D3", "conditions": ["D5"]}
```

| Field | Value | Notes |
|---|---|---|
| `subject` | a slot value | What the claim is about: the method, intervention, population, phenomenon or object of which something is asserted. One subject; a named group ("the univariate methods") is one subject, defined as such |
| `relation` | text | What is asserted of the subject, as a short verb phrase in the study's own terms: `has lower error than`, `increases`, `is associated with higher`, `is experienced as`, `is stationary when`, `does not reduce`. A negation belongs here. Never an ID. No controlled list: the claim's `type` gives the class of the relation |
| `object` | a slot value, a list of `variable` definition IDs, or `null` | What the relation links the subject to: an outcome, a property, a variable, a theme. `null` when the relation needs none (`exists`, `is identifiable`). A list only for atoms grouped by variable (§8 rule 2): one subject against one comparator under one set of conditions, on several variables |
| `comparator` | a slot value or `null` | What the subject is compared with; at most one |
| `conditions` | list of slot values | The cases, setting and other conditions under which the claim holds: the data set, the population, the period, the horizon, the parameter region. Empty when the claim holds without conditions |

**Slot values.** A slot holds the ID of a definition (`D5`) or, for a thing the claimset does not define, a short noun phrase (`"the seasonal naive method"`). A term that a setup of the claim's evidence names, or that the claimset defines, is given by its ID, not as text. Every definition ID in `about` is marked in the statement (`[[D5:M3 monthly]]`), so the two cannot drift apart. Text slots are resolved by the platform like printed references (§11); they make a claim findable, IDs make it exact.

**By type of claim.**

| Claim | subject | relation | object | comparator | conditions |
|---|---|---|---|---|---|
| descriptive, a comparison of methods | the method (`method`) | `has lower error than` | the error measures (`variable`) | the other method | the data set, the horizon |
| causal, a trial | the intervention | `reduces` | the outcome (`variable`) | the control condition | the population, the setting |
| associational, a survey | the exposure or property | `is associated with higher` | the outcome | `null` | the population, the period |
| interpretive, a qualitative study | the phenomenon or the participants' experience (`concept` or `population`) | `is experienced as` | the theme (`concept`) | `null` | the sample, the setting |
| formal | the model or object of the theorem | `is identifiable when` | the property (`concept`) or `null` | `null` | the theorem's conditions, as text or assumption-claim terms |
| methodological | the method or implementation | `computes` | what it computes | `null` | the inputs for which it does |

**Conclusions over atoms.** A conclusion the claimset draws over several atoms (§8 rule 2) has an `about` of its own: its subject is what the conclusion is about ("the study's method", or a defined group), its conditions those shared by the atoms it rests on.

**Interpretation is not flattened.** An interpretive claim keeps its reasoning in its warrant; `about` only names what the claim is about. A finding that is not one relation between two things (a typology, a process with stages, a model of how a phenomenon unfolds) is defined as a `concept` holding that finding, the claim's `object` names it and its `relation` is `is characterised by`. `about` never forces a finding into a shape it does not have, and never changes what the statement says.

### 3.4 Evidence

Common fields: `id`, `profile`, `name` (optional, from v0.50 as amended on 2026-12-10: what the evidence is called, a few words that tell it from the claimset's other evidence, such as `"Simulation over 28 distributions"`; one line, at most 100 characters, no two evidence objects with the same name, rule 130; it says what the evidence is, and the description says the rest), `description`, `artefacts` (list of artefact IDs), `data_origin` (`primary` · `secondary`), `preregistered` (boolean; before v0.48: from v0.48 not written, since the evidence is preregistered when a claim citing it names its registration in `test` or `estimate`, rule 118), `availability` (§3.10), `models` (list, below), `results` (list, below), `execution` (object, below), `lab_runs` (list of lab-record run IDs, e.g. `RN4`, `AC2.RN4` or `0000-0002-1825-0097.RN4`, that produced this evidence; a lab-record ID is its type prefix and number, after the prefix of the log that wrote it, if any: an agent's actor ID, or a contributor's key, an ORCID iD or `github-` and an account name, lab record §4.2), `tables` (list, below), `derived_from` (list, below), `source_spans` (locations of the evidence in the source text, for converted claimsets).

**Derived evidence** (`derived_from`, optional): the evidence objects of this claimset whose data this evidence re-uses, each `{evidence, how}`, `how` one of `reanalysis` (the same cases analysed differently: a robustness check, a sensitivity analysis, another model), `subset` (part of the cases: a subgroup analysis, a restriction), `pooled` (several evidence objects combined: a pooled analysis, a meta-analysis within the claimset), `extension` (the same cases with more added). Two results whose evidence derives from the same evidence are not independent, whatever their number; the platform counts them once (§11).

**Observations.** What a study found is recorded as observations: each the value of a variable, observed on something, under conditions that tell it apart from the others. A reaction time per participant and condition, the expression of a gene per cell line and treatment, the yield of a reaction per catalyst and temperature, whether a construction is attested per language and period, the outcome of an appeal per court and year, the accuracy of a model per benchmark, whether a theme appears per participant: each is an observation, and every field's results take this one form, so that readers can query results instead of parsing prose, and compare them across claimsets. A single observation is a result entry (`results`); observations that the study reports as a table are a table (`tables`), a compact form of the same thing. Results and tables appear in evidence of any profile except `formal`.

**Results** (`results`): `{id, variable, value, unit, interval, uncertainty, n, conditions, read_from, artefact}`
- `id`: `R1`, `R2`, … unique within the evidence object; referenced from elsewhere as `<evidence id>.<result id>`, e.g. `E23.R2`.
- `variable`: what is observed: the ID of a definition of kind `variable` (§3.2), or of a `concept` whose presence is observed (a theme in an excerpt), or text for one the claimset does not define, e.g. `"D8"` or `"largest KL divergence per observation, mixture vs exact"`. (Was `quantity` until v0.31.)
- `value`: one of
  - a number;
  - a category: the ID of a definition (an outcome the claimset defines, such as `"upheld"`) or a short word or code (`"present"`, `"B"`);
  - a boolean (attested or not, significant or not);
  - an **excerpt**, `{text, locator, language, translation}`: words from the data that are themselves the observation (an interview passage, a passage of a judgment, a linguistic example). `text` is the words as the source gives them; `locator` where they are: text (a transcript and line, a document and paragraph, a corpus and sentence ID) or, for words from a file the claimset lists as an artefact, `{artefact, start, end, lab_event}`: the artefact (a captured source, lab record §5.20), the characters of its text the words occupy (`start` inclusive, `end` exclusive, counted in Unicode code points from 0), and optionally the lab record event that recorded the passage (a coding, `CD3`) (rule 78); `language` a BCP 47 tag when not English; `translation` an English translation of words in another language. The interlinear gloss of a linguistic example is given by the linguistics extension (`ext.linguistics.gloss` on the result, §2.7). Excerpts from people's data carry no personal data beyond what the participants consented to publish (`declarations.consent`);
  - a **limit**, `{bound, limit, level}`: the value is not known, only that it lies below (`bound: "upper"`) or above (`bound: "lower"`) the number `limit`, in the observation's unit. `level` is the confidence of a statistical limit (`0.95`: a 95% CL upper limit on a cross-section); without it, the limit is one of measurement (a concentration below the detection limit of 0.1 mg/L is `{"bound": "upper", "limit": 0.1}`);
  - a **range**, `{min, max, level}`: the value is a span from `min` to `max` (`min` ≤ `max`), in the observation's unit: the values observed across cases (yields of 36% to 77% across 39 products, with `n`), or a region of a parameter the variable names (a Higgs boson mass of 111.4 to 116.6 GeV excluded, with `level` 0.95). A range is not an interval: an interval is the uncertainty of one value, a range is the value.

  An interval or an uncertainty is given only with a number, not with a limit or a range.
- `unit`: optional; a UCUM code (`ms`, `%`, `mg/L`, `Cel`, `1` for a dimensionless ratio) or, where UCUM has none, text. From v0.48 a unit is written once: when the variable is a definition that gives its `unit` (§3.2), the observation takes that unit and does not repeat it (rule 120); it gives its own only when it differs (warning 72). The same holds for a table's `units` and an artefact column's `unit`. `interval`: optional `{level, lower, upper, kind}`: `level` the coverage as a fraction (0.95), `lower` ≤ `upper`, and `kind` what the interval is: `confidence` (a frequentist confidence interval), `credible` (a Bayesian posterior interval) or `prediction` (where a new observation is expected to fall). `uncertainty`: optional, below. `n`: optional, the number of cases the value rests on.
- `conditions`: the observation's coordinates: an object whose keys are dimensions and whose values are where the observation lies on each, e.g. `{"D26": "D9", "D5": "D14", "horizon": 12}`. A key is the ID of a definition or text. A value is the ID of a definition, a number, text or a boolean. When a key is a group (§3.2, *Groups*), its value is one of the group's members; when it is a `variable` or `setting` with a unit, its value is a literal in that unit.
- `read_from`: optional `{artefact, precision}`, when the value was read off a figure or a recording rather than taken from data or a table: `artefact` is the figure or recording, `precision` how exactly it could be read (a number in the observation's unit, or text). Values read off a figure are recorded only with it, so a reader knows they are approximate.
- `artefact`: optional; the artefact holding the full data this observation summarises.
- `statistic`: optional; what kind of statistic the value is, so that values from different claimsets can be compared by machine. A name from the list below, or an object `{name, …}` with the parameters its family takes (below); `"mean"` and `{"name": "mean"}` are the same. The variable and conditions say the rest ("Cohen's d", "from a mixed model"). The statistic says how values were summarised, not what was measured: an error measure (MASE, a relative error) is the variable, and the mean of its values over series is its statistic. A table column object or a table row may carry `statistic` for its values (*Tables*, below). The names:
  - summaries of the values of a variable over cases: `count` · `sum` · `proportion` · `mean` · `median` · `mode` · `quantile` · `expectile` · `min` · `max`;
  - their spread and shape: `sd` · `variance` · `iqr` (interquartile range) · `mad` (median absolute deviation from the median) · `coefficient_of_variation` · `skewness` · `kurtosis` · `moment`. A value that is itself a standard deviation (the spread of forecast errors over series, reported as a result) has statistic `sd`; the ± a study reports with another value is that value's `uncertainty` (below);
  - comparisons of two positions (*Contrasts*, below): `difference` · `ratio` · `odds_ratio` · `risk_ratio` · `hazard_ratio` · `standardised_mean_difference` (Cohen's d, Hedges' g) · `nnt` (number needed to treat);
  - association and models: `correlation` · `coefficient` (of a model) · `r_squared`;
  - tests and inference: `test_statistic` · `p_value` · `bayes_factor` · `posterior_probability`;
  - `other`: a statistic none of these names, named in `label` (warning 38). Use it only when no name fits with its parameters: a geometric mean is a `mean` of kind `geometric`, a 90th percentile a `quantile` with probability 0.9.

  The parameters, in the object form:
  - `mean`: `kind`, one of `arithmetic` (the default) · `geometric` · `harmonic` · `trimmed` · `winsorised`; a trimmed or winsorised mean may give `trim`, the fraction cut or winsorised in each tail (`0.1`). A geometric mean is `{"name": "mean", "kind": "geometric"}`.
  - `quantile` and `expectile`: `probability`, required, between 0 and 1: `{"name": "quantile", "probability": 0.9}`. The median is `median`, the smallest and largest values `min` and `max`.
  - `moment`: `order`, required, a whole number of at least 1, and `central`: `true` for a moment about the mean, `false` (the default) for a raw moment. Skewness and kurtosis, the standardised third and fourth central moments, have names of their own.
  - `kurtosis`: `excess`, `true` when the value is the kurtosis minus 3.
  - `label`: required with `other`, the statistic's name as the source gives it; any other name may take a `label` to say more in words.
- `approximate`: optional, `true` when the source gives the value only approximately ("about 1.5-fold", "roughly doubled", "~22 min"): the number recorded is the one the source states. A table column object may carry `approximate: true` for its values.

**Uncertainty** (`uncertainty`): the ± a study reports with a number, as a list of components, each `{kind, value}` (symmetric) or `{kind, plus, minus}` (asymmetric: `plus` above the value, `minus` below it), in the observation's unit, with optional `label` and `level`. Kinds:

- `sd`: the standard deviation of the observations the value summarises; their spread, not the precision of the value.
- `se`: the standard error of the value, the precision of an estimate; for a Bayesian estimate, its posterior standard deviation.
- `stat`: the statistical component of a measurement's uncertainty, reported beside a systematic one.
- `sys`: a systematic component; `label` names its source (`"luminosity"`, `"theory"`). A measurement may have several, each with its own label.
- `total`: the combined uncertainty.
- `unspecified`: a ± the claimset does not explain. Converted claimsets only, in practice: a native claimset says what its ± is (warning 35).

`stat`, `sys` and `total` are at one standard deviation unless `level` gives their coverage (`0.95`). An uncertainty belongs to a numeric value. The Higgs boson mass of 126.0 ± 0.4 (stat) ± 0.4 (sys) GeV is

```json
{"id": "R1", "variable": "D9", "value": 126.0, "unit": "GeV",
 "uncertainty": [{"kind": "stat", "value": 0.4}, {"kind": "sys", "value": 0.4}]}
```

and a mean of 4.2 ± 1.1 (SD) over 40 participants is `{"value": 4.2, "uncertainty": [{"kind": "sd", "value": 1.1}], "n": 40}`. An interval and an uncertainty may both be given; neither replaces the other.

Before v0.48 a single-estimate study could use `estimand`, `estimate`, `interval` and `uncertainty` on the evidence object instead: one observation whose variable is the estimand. From v0.48 that observation is a result like any other (`{id, variable, value, interval, uncertainty}`), and the four fields are not written (rule 118); `n` stays on the evidence object.

**Tables** (`tables`): observations that the study reports as a table, recorded as one. `{id, description, conditions, row_labels, columns, units, rows, rows_file, n_rows, artefact, source_spans}`
- `id`: `T1`, `T2`, … unique within the evidence object; referenced from elsewhere as `<evidence id>.<table id>`, e.g. `E2.T1`.
- `description`: what the table reports, self-contained, e.g. `"Mean and median forecast errors of six methods on the M3 monthly series, horizons 1 to 18"`.
- `conditions`: optional coordinates shared by every cell, as for results.
- `row_labels`: the dimensions that distinguish rows, each a definition ID or text, e.g. `["D26"]`; may be empty for a single row.
- `columns`: one per value column: the column's variable (a definition ID or text), or `{variable, conditions}` when columns also differ along a dimension, e.g. `{"variable": "D8", "conditions": {"horizon": 1}}`. Columns are distinct. A column object may also give `statistic` and `approximate` (as on a row), and, from v0.51, `field` and `interval` (*Parts of an observation in a table*, below). A column is cited as `<evidence id>.<table id>.c<k>`, the table's `k`-th column counted from 1, e.g. `E2.T1.c3` (from v0.51).
- `units`: optional list of units, one per column (`null` where none).
- `rows`: list of `{id, label, values, statistic, approximate}`. `id`: `r1`, `r2`, … unique within the table; a row is referenced as `<evidence id>.<table id>.<row id>`, e.g. `E2.T1.r3`. `label`: the row's value on each row label, in order: a definition ID (a member of the dimension when it is a group), a number or text. `values`: one value per column, in order, of any type a result value may have; `null` where the study reports no value. `statistic` and `approximate`: optional, as on a column, for every value of the row, when the rows are statistics (the mean and the median of each method's errors). A cell's statistic is its row's or its column's: a table gives it on rows or on columns, never on both for one cell.
- `rows_file` and `n_rows` (from v0.44 as amended on 2026-11-20): in place of `rows`, for a table held in a file (below): the ID of the data artefact whose CSV file holds the rows, and how many rows it holds. A table has `rows` or `rows_file`, never both.
- `artefact`: optional artefact ID of the source of the full table. `source_spans`: optional locations of the table in the source text (converted claimsets).

Each cell is one observation: its variable is the column's; its conditions are the table's, the row's labels and the column's. Ranks and test statistics are columns of their own: a column of test statistics has statistic `test_statistic`. The interval, `n` and uncertainty of the values of a column are columns of their own too, which from v0.51 give `field` (below). Before v0.51 the bounds of an interval were two columns told apart by a condition (`{"variable": "D8", "conditions": {"bound": "95% interval, lower"}}`), each cell an observation of its own, and a column holding the uncertainty of another column's values had the reserved condition key `uncertainty`, whose value is a kind of uncertainty (above): beside a column `"D8"` of means, `{"variable": "D8", "conditions": {"uncertainty": "sd"}}` held their standard deviations. Files of earlier versions are read so; from v0.51 the condition key `uncertainty` is not written (rule 133), and `claimset migrate` makes such a column a column with `field`.

**Parts of an observation in a table** (from v0.51). A result entry carries its value's `interval`, `n` and `uncertainty`; in a table they are columns beside the column of the values. Such a column gives `field`, the part of the observation it holds, named as a test's quantity names it (§3.3.3): `interval.lower` and `interval.upper` (the bounds of the interval), `n` (the number of cases the value rests on) or `uncertainty.<kind>` (a symmetric uncertainty of that kind, such as `uncertainty.se`). Its variable, conditions and statistic are those of the column that holds the values, its **value column**, which gives no `field`; a column with `field` and no value column is an error, and so is a value column with two columns of the same `field` (rule 133). The value column of interval bounds gives the interval's `level` and `kind` in `interval`, `{level, kind}`, as a result's `interval` gives them; a `unit` of a column with `field` is the value column's, except for `n`, which has none. A row's cells in a value column and its part columns are one observation: `{"variable": "D11", "interval": {"level": 0.95, "kind": "confidence"}}`, `{"variable": "D11", "field": "interval.lower"}` and `{"variable": "D11", "field": "interval.upper"}` hold, in each row, a value and its 95% confidence interval. A test's quantity binds it as it binds a result entry: its variable, conditions and statistic select the value column, and its `field` reads the value or one of the parts. A cell of a column with `field` is not an observation of its own. A claim citing the value column cites its parts. A table records what the study reports; it is not split into result entries, and result entries are not repeated in a table. A test's quantity binds a cell as it binds a result entry, with the cell's conditions (§3.3.3, *Quantities and table cells*).

**Tables are the standard form of numerical results.** More than a handful of numbers from one evidence object (as a rule, more than eight that share a variable or a condition) are a table, not a list of result entries (warning 40). Rows are the compared units: the values of the conditions that tell them apart (the methods, cases, groups or sample sizes). Columns are the variables, each a definition of kind `variable` where the claimset defines one, with the conditions that set a variable apart (a nominal level, a subset, a statistic) as the column's conditions or `statistic`. Conditions every value shares go on the table. A claim cites the rows it rests on (`E12.T1.r1`), the columns (`E12.T1.c2`, from v0.51), both, or the table. Before v0.51, result entries remained for a single headline number that has no table, and for an observation a cell could not hold: one with an `interval`, an `uncertainty` or `n`, or an excerpt. From v0.51 an evidence object has **at most five result entries that a table can hold**; more are a table, or several (rule 131). A table can hold an observation whose value is a number, a category or a boolean, with its interval, `n` and uncertainty in columns with `field` (above), unless it is read off a figure (`read_from`), carries an extension block (`ext`), has an interval without its `level` or `kind`, or has an uncertainty a column cannot hold: one asymmetric (`plus` and `minus`), with a `label` or a `level`, or two components of one kind. Result entries remain for those, and for excerpts, limits and ranges. Observations of different variables share a table as its columns, and observations under different conditions as its rows: five headline numbers of one comparison are one row of a table. Each table is built around the comparison a claim makes; where one table serves several claims, each cites the rows and columns it rests on. Values are given to the precision the study reports; values from a lab record are rounded to four significant digits, except a value a test's quantity binds (§3.3.3), which keeps the precision its verdict was computed at. The full-precision values are a data artefact (a CSV file), which each table names in `artefact`.

Evidence E12 of entrylib:2026.000001 compares two methods on 4,500 M4 series. Version 1 listed its fifteen numbers as result entries (`{"variable": "m4 cov80", "value": 0.7460771604938237, "conditions": {"method": "adam_select"}}` and fourteen more). Version 2 records them as one table, its full-precision values in the data artefact A10 that E12 names, and its claim C5 cites the two rows:

```json
"tables": [{"id": "T1", "description": "R auto.msarima and auto.adam error selection on the fresh M4 sample, backcasting", "conditions": {"data": "D9", "initial states": "backcasting"}, "row_labels": ["method"],
  "columns": [{"variable": "D4", "conditions": {"nominal level": 0.8}},
              "D13",
              {"variable": "D14", "statistic": "median"},
              {"variable": "D4", "conditions": {"nominal level": 0.8, "D7": "low"}},
              {"variable": "D4", "conditions": {"nominal level": 0.8, "D7": "mid"}},
              {"variable": "D4", "conditions": {"nominal level": 0.8, "D7": "high"}},
              "range of the 80% coverage over the level terciles",
              "share of series for which dlnorm is selected"],
  "rows": [{"id": "r1", "label": ["D8"], "values": [0.7461, 0.02236, 0.7514, 0.7865, 0.7425, 0.7092, 0.0773, 0.6702]},
           {"id": "r2", "label": ["D10"], "values": [0.6923, 0.0352, 0.6872, 0.8193, 0.7098, 0.5477, 0.2715, null]}]}]
```

D8 and D10 are the two methods, D9 the series, D4 coverage, D7 the level terciles, D13 the mean calibration error and D14 the scaled pinball loss. C5 cites `E12.T1.r1` and `E12.T1.r2` and states the pattern: auto.adam error selection lowers MCE from 0.0352 to 0.0224 and the range of the 80% coverage from 0.272 to 0.077, short of the planned reduction of MCE. Its test's quantities bind cells of this table (§3.3.3, *Quantities and table cells*).

**Contrasts.** A value that compares two positions on one dimension (a difference in means, a ratio, an odds ratio, a standardised effect size, the p-value of a comparison, a rank difference) is an observation of the pair. Its conditions name one position as usual and the other under the reserved key `comparator`; its variable says what the contrast is (a defined variable such as "difference in mean MASE", or text). `{"variable": "D11", "conditions": {"D26": "D1", "comparator": "D2", "D5": "D14"}, "value": -0.013, "interval": {"level": 0.95, "lower": -0.021, "upper": -0.005, "kind": "confidence"}}` is CES against ETS on the M3 monthly series. The comparator lies on the dimension whose value it replaces: a member of the same group, or a value of the same variable. A table of contrasts has `comparator` in its conditions, its row labels or its columns' conditions. The atom of a claim resting on a contrast has the same comparator (§3.3.5).

**Tables and claims.** The table is the record of its values; a claim is the record of what the study concludes from them. A claim resting on a table states the pattern the claimset draws (which method, treatment or group is higher or lower, on which variables, under which conditions, including where the study's own is worse) and cites the table or the rows that hold the values (`E2.T1`, `E2.T1.r3`); it repeats a value only when the conclusion turns on that value ("selected for 6 of the 11 groups", "coverage 0.947, the closest to 95%"). A claim that only retells a table's values, with no conclusion of the study's own, is not written: the claim that uses the table cites it directly. A comparison stated this way is still one claim (§8 rule 2). A pattern that no claim, warrant or open question uses and that states no loss, limit or null result of the study's method is not written either (§3.3, *Secondary claims in converted claimsets*). Every table of the evidence, and every figure that shows data (`data_plot`, `specimen`), is interpreted by at least one claim that cites it: the table, one of its rows, the figure, or an observation the figure shows (from v0.45 as amended on 2026-11-30, warning 70). The claim says what the table or figure shows, at the level of the study's conclusions: which is higher or lower, how a quantity changes, where a pattern holds and where it does not; it does not recite the values, which the table holds. A table that no claim reads either has a conclusion a claim should state, or is not evidence of this claimset: a file of values a reader may check is an artefact (§3.6), not an evidence table.

**Tables held in a file** (from v0.44 as amended on 2026-11-20). A table of more than ten rows keeps its rows (from v0.51, rule 132; before, a table of many rows, as a rule more than 20, may keep them) in a CSV file of the package instead of in `rows`, so that the claimset and its reading view stay short: it gives `rows_file`, the ID of an artefact of kind `data` whose `uri` is that file (a relative path ending in `.csv`; once published, the location the platform stored it at), and `n_rows`, the number of rows. The file holds the table exactly: a header line, then one line per row, row `r1` first; each line gives the row's labels, in the order of `row_labels`, then its values, in the order of `columns`; an empty field is `null`, `true` and `false` are booleans, a number is a number and anything else is text. The header names the fields, and the artefact's `columns` say what each holds (§3.6). Rows are cited as in any table (`E23.T2.r12`, with `r12` the file's twelfth row), and every cell is an observation with the table's, its row's and its column's conditions. Where the package is at hand (a submission, a published claimset, a claimset beside its `files/` folder), the cells are read from the file and checked, bound and compared with the statements as inline cells are; without it, only the table's columns are known. Before v0.51 a test's quantity, and an estimand that is not a table estimand, bound an inline cell or a result entry, never a cell of a table held in a file, so that a value a verdict turns on stayed in the claimset; a table estimand could bind a table held in a file. From v0.51 any quantity or estimand may bind a cell of a table held in a file: where the package is at hand, its binding and the verdict are checked as for an inline cell, and the claim's statement states the values the verdict turns on (§3.3.3). A table holds its rows itself only when it has ten or fewer, or when a cell or a label is an object (an excerpt, a limit or a range), which a CSV field cannot hold. In the file, a column with `field` is a field like any other.

```json
"tables": [{"id": "T1", "description": "Mean MASE and MSIS of three methods on the M3 monthly series, horizons 1 to 18",
  "conditions": {"D5": "D14"}, "row_labels": ["D26"],
  "columns": [{"variable": "D8", "statistic": "mean"}, {"variable": "D9", "statistic": "mean"}], "units": ["1", "1"],
  "rows": [{"id": "r1", "label": ["D1"], "values": [0.861, 6.95]},
           {"id": "r2", "label": ["D2"], "values": [0.874, 6.71]},
           {"id": "r3", "label": ["D3"], "values": [0.902, null]}]}]
```

Here D26 is the group of compared methods (members D1, D2, D3), D5 the group of data sets, D14 the M3 monthly series, and D8 and D9 the error measures, of kind `variable`, each a mean over the series. Had the claimset given the median MASE as well, it would be a third column, `{"variable": "D8", "statistic": "median"}`; had its table put the mean and the median in rows, each row would say its statistic and the columns none. The same form holds a table of a psychology experiment (rows: condition × group; columns: mean reaction time, its standard deviation), of a chemistry paper (rows: catalyst; columns: yield at each temperature, `{"variable": "D4", "conditions": {"D6": 350}}` with D6 the temperature in `Cel`), of a linguistic survey (rows: language; columns: whether each construction is attested, boolean values) or of a legal study (rows: court × year; columns: the number of appeals by outcome). A participant or sample flow (screened, excluded for each reason, analysed) is a table of counts whose rows are the stages, so a flow diagram is a figure that shows it (§3.6).

**Excerpts and qualitative evidence.** A qualitative finding rests on excerpts. Each excerpt the claimset gives for a theme is an observation whose variable is the theme's presence (or the theme itself), whose conditions name the participant or document, and whose value is the excerpt: `{"id": "R3", "variable": "D7", "conditions": {"participant": "P07", "D3": "D2"}, "value": {"text": "I used to be the stroke nurse. Here I'm just a nurse.", "locator": "transcript P07, lines 112-113"}}`. A linguistic example is an excerpt with its translation, and its gloss in the linguistics extension; a cited passage of a judgment is an excerpt with its paragraph. (The `exemplars` of the `qual` profile until v0.31 are recorded this way.)

**Setup** (`setup`; recommended for evidence of every profile except `formal`): the frame of the study, its parts each recorded once as a definition (§3.2) and named here by role, so that claims, evidence objects, reviews and other claimsets can refer to each part on its own. `{studied, cases, procedure, lens, context}`, each a list of definition IDs; roles that do not apply are left out:
- `studied`: what the study is about or compares: methods and models, interventions and exposures, the phenomenon of interest (in forecasting: the competing methods, each with the settings that define it; in a qualitative study: the experience or phenomenon explored).
- `cases`: what or whom it is studied on: data sets, populations, samples, participants, sites, documents (the series collections with their frequency and size; a simulation's data-generating process; the interviewees with how many there were).
- `procedure`: how the cases are obtained and analysed: the evaluation scheme (fixed or rolling origin, origins, horizons, refits), the trial or survey design, the sampling and data collection, the analytic approach (thematic analysis, grounded theory, a regression model used as the analysis).
- `lens`: what is recorded about each case and through what it is read: the variables observed (error measures, outcomes, scores, judgements) with their aggregation, instruments and scales, the coding frame, a theory used to read the data.
- `context`: where and when, when it bounds the study: the setting, institutions, period.

The roles are those of the frames used to specify studies across fields, under names that fit any design:

| Role | Forecasting benchmark | Trial (PICO) | Qualitative study (SPIDER) | Simulation |
|---|---|---|---|---|
| `studied` | the competing methods | intervention, comparator | phenomenon of interest | the methods or models run |
| `cases` | the series collections | population | sample | the data-generating process |
| `procedure` | the evaluation scheme | trial design | design, research type | the experimental design (replications, parameter grid) |
| `lens` | error measures | outcomes | evaluation (what was explored, and how it was read) | the variables computed |
| `context` | rarely needed | setting | setting | not applicable |

A part's role is the role it plays in this study; its `kind` (§3.2) is what it is. They usually agree (a `variable` in `lens`, a `population` in `cases`) but need not: a method can be `studied` in one claimset and part of the `procedure` in another (a regression used as the analysis), and a theory can be `studied` or be the `lens`. The boundary most often in doubt is between `procedure` and `lens`: `procedure` is what was done to obtain and analyse the cases; `lens` is what was recorded about them and the terms in which they were read.

Definitions of borrowed parts name their `source` (a data set, a published method, a standard measure or instrument, an analytic approach); the definition says what this claimset specifies (the subset, the settings, the horizon, how the approach was applied). Evidence objects that share a part point to the same definition, and a claim's statement marks the parts it names (`[[D7:rolling origin]]`). `setup` adds no content of its own: the description still says, in a sentence, what was done. The closed lists of the `qual` profile (`data_sources`, `analytic_approach`) are kept: they classify, and the setup's definitions say what exactly was done.

```json
"setup": {"studied": ["D1", "D2", "D3"], "cases": ["D5", "D6"], "procedure": ["D7"], "lens": ["D8", "D9"]}
```

The keys of v0.23 to v0.29 map to these: `compared` → `studied`, `data` → `cases`, `design` → `procedure`, `measures` → `lens`.

**Execution** (`execution`, optional): what was actually run, when it differs from or adds to the artefact versions. `{code_version, software, hardware, notes}`; `code_version` is the commit or version that produced the results.

**Models in the research design** (`models`, optional, any profile): `{model, role, settings, record_source, prompts}`
- `model`: model ID (§3.12).
- `role`: `subject` (the model is what is studied) · `instrument` (the model performs a measurement or analysis step) · `annotator` (the model labels or codes data) · `generator` (the model produces data or stimuli) · `baseline` (the model is a comparison method).
- `settings`: object, e.g. `{effort, temperature, top_p, seed, max_tokens}`; individual values may be `null`.
- `record_source`: recommended (§3.11).
- `prompts`: artefact ID of kind `prompt`.

**Profile `quant`**
`design` (`experiment` · `quasi_experiment` · `observational` · `survey` · `benchmark` · `other`), `n`, `model`; before v0.48 also `estimand`, `estimate`, `interval` (`{level, lower, upper, kind}`) and `uncertainty` (§3.4), a single estimate, which from v0.48 is a result.

**Profile `qual`**
`data_sources` (list: `interview` · `focus_group` · `ethnography` · `observation` · `document` · `other`), `n_participants_or_cases`, `sampling`, `analytic_approach` (`thematic` · `grounded_theory` · `ipa` · `discourse` · `framework` · `case_study` · `content_analysis` (coding material against a codebook and counting the codes) · `source_criticism` (establishing a primary source's origin, author, date, purpose and reliability, and reading it in its context) · `other`), `reflexivity` (text). Excerpts are results (above).

**Profile `observation`**
`records` (required): what was recorded, each `{kind, artefact, description}`. `kind`: `image` (a micrograph, a photograph, a gel or blot, a telescope image) · `spectrum` (any signal over a frequency, mass or energy axis: NMR, IR, mass spectrum, X-ray diffraction pattern) · `structure` (a crystal or molecular structure determined from data) · `specimen` (a physical specimen examined and described: a type specimen, a fossil, an object) · `recording` (a signal over time: a trace, a light curve, a seismogram, an EEG) · `other`. `artefact`: the artefact holding the record, the figure that shows it and, better, the original file (an uncropped blot, a spectrum's raw data); recommended (warning 37). `description`: what the record shows, as text. `n`: optional, how many records or specimens. A figure named as a record's artefact is of function `specimen` (an image or recording that is itself evidence) or `data_plot` (a spectrum or trace drawn from data) (§3.6); results read off it name it in `read_from`. What was seen is recorded as results: a band present (`true`), a peak position (`7.26` with unit `ppm`), a ring diameter (`42` with unit `uas` and its uncertainty), a character of a specimen (a category).

Field detail (instrument settings, acquisition parameters, the lanes of a blot, a specimen's catalogue number and repository) belongs to extensions (§2.7).

**Choosing the profile.** The profile follows how the evidence supports the claim:

- `observation`: the claim is what a record shows, and the claimset presents the record: the band is there, the spectrum has these peaks, the structure is this one, the specimen has these characters, the image shows a ring. A number measured off a record (a peak position, a diameter) is a result of observation evidence.
- `quant`: the claim rests on a statistical analysis across cases, including measurements taken from many records (band intensities quantified over replicate blots and compared by a test, a mass fitted from images with a model). Such evidence may be `derived_from` the observation evidence whose records it measures.
- `qual`: the claim rests on interpreting words, documents or practices. A document examined as an object (its claimset, hand, binding) is a `specimen` record; a document read for what it says is `qual`.

**Profile `simulation`**
`model`, `parameters` (artefact ID), `runs`, `seeds`, `outputs`, `randomness` (from v0.51 as amended on 2026-12-20).

`randomness`, optional, says what a stochastic simulation draws its random numbers for (rule 136):
- `repetitions`: the model is run on repeated random draws, and its results estimate what it gives on average over them, as a Monte Carlo study of methods or a stochastic model of a system does. Each estimate has a Monte Carlo error, which only more repetitions reduce and which fixed seeds do not remove: the result gives it as its `uncertainty` (kind `se`, the Monte Carlo standard error) or `interval`, in a result entry or in table columns with `field` (*Parts of an observation in a table*, above).
- `test_cases`: the random numbers only choose the cases (models, parameter values, inputs) on which a deterministic computation is run or checked, such as whether a check accepts a model, or whether two implementations agree. The results describe the cases run, as counts or the largest value found among them, and estimate no average: a claim from them says what holds on those cases ("on 800 random models"), not how often it holds in general.

A simulation that draws no random numbers has no `seeds` and gives no `randomness`. One whose claims report averages over its draws gives `repetitions`, even if the draws also choose its cases.

**Profile `formal`**
`foundation` (the standard system the proof works in, e.g. `ZFC`, `Kolmogorov probability axioms`, `Peano arithmetic`, or a proof assistant's logic such as `Lean 4 / dependent type theory`), `assumptions` (list of assumption claim IDs: paper-specific axioms and theorem conditions), `steps` (list), `proof_artefact` (artefact ID of a machine-checkable proof, if any), `checker` (if machine-checked).

The formal claim's statement is the theorem; formal evidence does not restate it. Standard foundations are named in `foundation` and are not restated as claims. Paper-specific axioms and theorem conditions are assumption claims (§3.8).

Each proof step: `{id, statement, by, rule}`
- `statement`: LaTeX. Either one formula written without delimiters (`\log GV = h \log s_1^2 + \log|\hat{A}|`), or a sentence whose mathematics stands between dollar signs as everywhere else (§8 rule 6): `$…$` in the sentence, `$$…$$` for an equation on its own line.
- `by`: list of IDs the step rests on (earlier steps, claims, definitions, assumptions, cited results).
- `rule`: the inference used, e.g. `assumption`, `definition`, `substitution`, `linearity of expectation`, `induction`.
Steps may be coarse, but every step names what it rests on.

**Derivations in converted claimsets.** A converted claimset does not restate the source's derivations. Its formal evidence states the foundation and the assumptions, and points at the derivation with `source_spans`; `steps` are given only for the steps the study's argument turns on, if any. A reader who needs the full derivation reads it in the source.

### 3.5 Warrant

| Field | Type | Values / notes |
|---|---|---|
| `id` | string | `W1` … |
| `reasoning` | enum | `deductive` · `inductive` · `abductive` · `analogical` · `interpretive` |
| `premises` | list of claim IDs | |
| `text` | string | The reasoning, written self-contained |

Warrants are for informal argument. Mathematical proofs use proof steps (§3.4).

### 3.6 Artefact

| Field | Type | Values / notes |
|---|---|---|
| `id` | string | `A1` … |
| `kind` | enum | `code` · `data` · `protocol` · `proof` · `model` · `software` · `figure` · `table` · `prompt` · `trace` · `manuscript` · `lab_record` · `instrument` (a questionnaire, scale, test or interview guide, as given to participants) · `stimulus` (the materials presented in an experiment: items, texts, images, sounds) · `codebook` (a coding frame with its codes and rules) · `recording` (audio or video) · `other` |
| `withheld_events` | list | For `lab_record`: `{event, reason, comment}` for each lab event whose body is withheld (lab record §8) |
| `uri` | string | |
| `version` | string | Version or content hash |
| `licence` | string | SPDX identifier. Recommended for the study's own artefacts and for every file of the submission package (§2.5); an artefact taken from a cited work (`reference`) and not packaged carries none, since its licence is the cited work's, recorded where that work is described (warning 9) |
| `availability` | object | §3.10 |
| `description` | string | Required for `figure` and `table`: what it shows, self-contained |
| `underlying_data` | artefact ID | For `figure`, before v0.48: the data plotted. From v0.48 not written (rule 118): a `data_plot` names its data in `shows` |
| `function` | enum | For `figure`, required: `data_plot` · `specimen` · `diagram` (below) |
| `shows` | list | For a `data_plot`: the observations it shows: result, table, row or (from v0.51) column references (`E2.R1`, `E2.T1`, `E2.T1.r3`, `E2.T1.c2`) or a bulk data artefact (`A4`). From v0.48 only the observations not read off the figure: a result whose `read_from` names the figure is shown by it already, and `shows` does not name it (rule 67). What a figure shows is both (`figure_shows` in the package) |
| `encoding` | object | For a `data_plot`, optional: which dimension or variable each visual channel carries, `{x, y, colour, shape, size, panel}`, each a definition ID or text |
| `columns` | list | For bulk data (`data`, `table`) in a tabular file: `{name, variable, dimension, unit}` for each column: its name in the file, and the definition (or text) of the variable it holds or the dimension it lies on; after W3C CSV on the Web (CSVW) |
| `locator` | string | For an artefact taken from a cited work: where in it, e.g. `"Figure 3"`, `"Supplementary Table S2"` |
| `reference` | reference ID | The cited work this artefact is taken from (a data set, software or an implementation published by others), as an entry of `references` (§3.13) |
| `archive_uri` | string | A persistent copy of exactly this version: a Software Heritage identifier (SWHID), a DOI or an archived URL. Optional; the platform adds it at publication for public artefacts pinned to a commit (§11) |

**Figures.** A figure is recorded by what it does:
- `data_plot`: a view of observations (a chart, a forest plot, a dose–response curve, a spectrum, a flow diagram of counts). It `shows` the observations, which are recorded as results, tables or bulk data; claims cite the observations, and may cite the figure besides. Values that exist only in the plot are read off it and recorded with `read_from` (§3.4); from v0.48 `shows` does not name them again, since `read_from` already links each to the figure. Its `description` says what the figure shows, as a caption does: the quantities, the cases and what to look at. How it was made (the run, the script, the file it was drawn from) is not part of the description: `shows` names the observations, and the evidence names the runs. (Amended on 2026-11-17.)
- `specimen`: an image or recording that is itself evidence (a micrograph, a gel or blot, a scan, a photograph of a document or object, an audio sample). What the claimset reads from it is recorded as observations whose `read_from` names it (a band present, a structure counted, a script identified); the evidence that presents it is of profile `observation`, which lists it in `records` (§3.4).
- `diagram`: shows an idea, not data (a model's structure, a mechanism, a pipeline, a conceptual framework). It is never evidence: what it shows belongs in definitions (a method, a procedure) or concepts, written out in text, and support does not cite it.
A reading model learns little from an image; it learns from the observations. Images are files of the submission package (§2.5), never embedded in the claimset.

**One figure per claim** (recommended; from v0.49 as amended on 2026-12-09). Each figure that shows data plots what one claim states, is drawn from that claim's own evidence (the observations its support entry cites; where the study keeps a lab record, in a recorded lab run, one of the evidence's `lab_runs`) and is named in that claim's support entry's `artefacts` (§4). A reader is shown each claim with its figure, and a figure that serves two claims serves neither plainly. If two claims want the same figure, either they say the same thing, and are one claim (merge them), or one of them lacks its own figure (draw it from its own evidence). A relation that names `results` (§3.7) says which observations of one claim bear on another; it is not a way to show one claim's figure under another. A figure's text, its `description` and the words drawn in the image (title, legend, axis labels, notes), names no lab-record ID (a hypothesis `H3`, a run `RN10`, a plan `PL2`) and no claim ID (`C4`): a reader of the figure knows neither, and IDs change when a claimset is renumbered. Its caption describes its own claim's figure only: what is plotted, the cases, what to look at. Warnings 75 to 78 check what the file shows of this.

**Bulk data.** Data larger than the study reports (results per series or per participant, raw measurements, simulation outputs) are artefacts in tabular files (CSV), with `columns` naming the variable or dimension of each column. Their rows are observations like the file's own, and are cited by RFC 7111 fragment, `A4#row=12` (a row) or `A4#row=12-40` (rows). What the claims rest on is recorded in the file as results and tables; bulk data supports and extends them.

Tables are stored as data (CSV or JSON), not images. Prompts are stored verbatim, including system prompts. A `trace` is the log of an agent's run (prompts, tool calls, outputs) as recorded by the system that ran it; it may contain confidential material and uses the availability levels in §3.10. A `manuscript` is a human-readable version of the same work (e.g. a LaTeX or PDF draft) from which the claimset was prepared. When that version is published (a journal article, a preprint), `study.published_as` names it (§3.1), and the claimset is still native. From v0.48 the published paper is named there only: a `manuscript` artefact is an unpublished version (a draft, the LaTeX source), and one whose `uri` names a published paper is refused (rule 121; before v0.48 the `manuscript` named it too, warning 49). The claimset is native: its authors prepared it from their own work, and one of them is its guarantor. `converted` is for claimsets by others (§3.11). An artefact taken from prior work (a public data set, a package the claimset's evidence uses) points to its `reference`; its `uri` and `version` are given when the claimset gives them.

A `uri` on a git host (GitHub, GitLab, Bitbucket, Codeberg and the like) names a full commit hash, e.g. `https://github.com/org/repo/tree/<commit>/path`, where `<commit>` is the full hash (40 hexadecimal digits, or 64 in a repository that uses Git's SHA-256 object format), not a branch: a branch moves, so the link would later show other content than the evidence used (warning 21). A repository can still be deleted; `archive_uri` keeps a copy that outlives it.

### 3.7 Relations

Typed links from a claim to a claim or work outside this claimset, or to another claim of this claimset: `{type, reference, target, id_type, locator, archive_uri, self, note, results}`.

- `type`: `supports` · `contradicts` · `extends` · `refines` · `replicates` · `fails_to_replicate` · `supersedes` · `addresses` (the claim answers a problem, gap or limitation that the target states) · `explains` (the claim explains why the target's result holds) · `qualifies` (the claim states an exception, a boundary or a condition of the target) · `disputes_evidence` (the claim argues that the target's evidence or reasoning does not establish it, without asserting the opposite: a re-reading of its sources, a flaw in its design).
- `reference`: the ID of the cited work in `references` (§3.13). Either `reference`, or `target` with `id_type`, is given.
- `target`: a global claim ID when the target is a claimset; otherwise the identifier of the work (paper, book, software release). A relation to a claim of an entry positions the claim against it; it does not say that the claim rests on it, which `depends_on` and a cited claim say (§3.15). A claim may do both.
- `id_type`: `claimset` · `doi` · `arxiv` · `handle` · `pmid` · `isbn` · `url` · `curie` · `physical` · `claimset_local` (a claim of a claimset in the same repository not yet published, §2.4) · `local` (a claim of this claimset: `target` is its ID, e.g. `"C4"`).
- `locator`: optional; where in the target the related result is, e.g. `"eq. 29 and B.6"`, `"Section 4.2"`, `"function adam(), lognormal scale"`.
- `archive_uri`: required for `url` targets: an archived snapshot.
- `self`: true when the target work shares a human supervisor, guarantor or contributor with this claimset.
- `note`: optional; one self-contained sentence saying what the target states that the relation is about, e.g. for `addresses`: `"Selection among ETS models often misidentifies the type of trend."` It describes the target; it is not a claim of this claimset.
- `results`: optional, only in a relation to another claim of this claimset (`id_type: local`): the observations of this claim's own evidence that bear on the target, named as a support entry names them (§4: a result `E13.R2`, a table `E13.T1`, a table row `E13.T1.r21`, a table column `E13.T1.c2` (from v0.51), rows of a data artefact `A8#row=3-5`), each in evidence that a support entry of this claim points to (rule 104). A claim computed over many cases can support several claims of its claimset, each through a few of its cases: `{"type": "supports", "target": "C6", "id_type": "local", "results": ["E13.T1.r21", "E13.T1.r22", "E13.T1.r23"], "note": "…"}` says that the three rows of the bimodal cases are what supports C6. A reader of the target is then shown those observations, and the figures that show them (`shows`, §3.6). Without `results`, the relation concerns the whole of the claim's evidence. (From v0.44 as amended on 2026-11-17.)

**Novelty** says what the claim is relative to earlier work, as far as the authors searched: `no_prior_found` (the authors found no earlier result stating the claim; this reports their search, not a proof that none exists), `replication` (it repeats an earlier result, on new data or by other means), `extension` (it carries an earlier result to new conditions), `refutation` (it shows an earlier result false), `synthesis` (from v0.43: it states what earlier work establishes, as this claimset reads and combines it: a review's findings and the rules it draws from them, or an earlier result a study's finding rests on, stated as a claim so that its passage, scope and conditions are recorded). A synthesis is supported by the work it states, `cited` with a locator, or rests (`depends_on`) on claims that cite it; it needs no `extends` relation, since the cited work is its evidence, not work it goes beyond. A rule a review draws that goes beyond what its sources state (a measure's scaling carried to a score its sources do not scale) is an `extension` of the work it builds on, with the `extends` relation. A `no_prior_found` claim cites the closest earlier result the authors found, when there is one, as a relation (`addresses` or `extends`) with a `note` saying how the claim differs; a reader then sees what was found and can judge the difference. The search that `no_prior_found` reports includes the registry's own claims (from v0.48): before labelling a claim so, its writer searches them for claims stating it (`claimset search "<words>"`, or the registry's search), and a claim found that states the same is cited (§3.15) or related, never restated as the study's own. A lab record records each search (lab record §5.4). For a converted claimset, `no_prior_found` records that the source presents the claim as its own finding.

**Relations within the claimset.** `depends_on` says that a claim's argument needs another claim as a premise. Claims of one claimset stand in other relations too, and these are relations with `id_type: local`: an explanation `explains` the result it accounts for ("M wins on short series because its initial states are estimated jointly" explains "M has the lowest error on series shorter than 36 observations"); an exception or boundary `qualifies` the claim it limits ("M does not improve on N for intermittent series" qualifies "M improves on N on the retail data"); the study's results may `support`, `contradict` or `refine` one another; and a claim may `disputes_evidence` another that the study reports and then questions. An explanation does not depend on the result it explains, and a result does not depend on its explanation: neither is the other's premise. The types `replicates`, `fails_to_replicate`, `supersedes` and `addresses` are for other works only.

**A result obtained before** (as amended on 2026-12-10). A claim that tests again a result obtained before, on new data or by re-deriving it, `replicates` it (`fails_to_replicate` when the test refutes it), and its `note` says which: "The result this claim re-derives" or "tests again on new data". A claim that states the earlier result under wider conditions (outcomes of either sign where the earlier work had positive ones, fewer assumptions, a wider class of models), so that the earlier result is a special case of it, `extends` it, with a note saying that it contains the result as a special case and whether it re-derives it; it does not also `replicate` it, though it re-derives that case, since the relation gives its novelty and the claim is an extension. A claim that restates only a part of an earlier result `replicates` it, with a `locator` for that part. A result first obtained in unpublished work, the authors' own or another's, is related through `reference` to that work, an unpublished work in `references` (§3.13), with `self: true` when it is the authors' own.

Required relations: `novelty: refutation` ⇒ at least one `contradicts` or `fails_to_replicate`; `novelty: replication` ⇒ at least one `replicates` or `fails_to_replicate`. Recommended: `novelty: extension` ⇒ an `extends` relation. A refutation with `self: true` is a self-correction; the platform records it separately from self-citation.

**The relations give the novelty** (from v0.48). A relation to another work says what the claim is relative to it, so it alone says so: a claim with a relation of type `contradicts` or `fails_to_replicate` is a `refutation`; otherwise one with `replicates` is a `replication`; otherwise one with `extends` is an `extension`. The platform writes that novelty (§2.2), and the authors do not. A claim with none of these relations has the novelty its authors write: `no_prior_found`, `synthesis` or `not_applicable`. The closest earlier result a `no_prior_found` claim knows of is related with `addresses` (or `supports`, `refines`, `qualifies`), with a `note` on how the claim differs; a claim that does carry that result further `extends` it, and is an extension.

**To another work or within the claimset.** Every type relates a claim to another work. The types `supports`, `contradicts`, `refines`, `explains`, `qualifies` and `disputes_evidence` also relate it to another claim of this claimset (`id_type: local`, rule 71). A relation goes from the claim to its target: `qualifies` says that the claim states an exception, a boundary or a condition of the target, never the reverse. A work that states an exception or a boundary of the claim is said in the claim's `scope`, or in a limitation that cites it (a review may also list it in `contested_by`, review 0.2 §1.2). (Stated in words in v0.49; so since v0.32.)

### 3.8 Assumptions

Assumptions are claims whose sole support kind is `assumption`, so they sit in the claim graph and can be queried across claimsets. They are taken as given, not found, so they have no `novelty`. They carry extra fields:

| Field | Type | Values / notes |
|---|---|---|
| `assumption_category` | enum | `theoretical` (premises of a theory or model) · `statistical` (distributional, independence, stationarity, etc.) · `methodological` (design and measurement choices, e.g. validity of an instrument) · `data` (properties of the data, e.g. representativeness, correct labelling) · `axiom` (an axiom of a system the claimset itself introduces) · `theorem_condition` (a hypothesis of a theorem, e.g. "let $f$ be continuous") · `paradigmatic` (epistemological stance, e.g. constructivist, in qualitative work) |
| `check` | enum | `tested` (checked in the claimset; evidence ID required) · `sensitivity_analysed` (robustness to violation examined; evidence ID required) · `unchecked` (testable but not tested) · `untestable` |
| `check_evidence` | evidence ID | Required for `tested` and `sensitivity_analysed` |

For `axiom`, `check` is `untestable`; from v0.48 an axiom gives no `check`, since its category says it (rule 3). Claims list the assumptions they rely on in `assumptions`. Converters must surface implicit assumptions and mark them `inferred`.

### 3.9 Limitations

Limitations are threats to a claim *within its stated scope*. What the work did not cover belongs in `scope`, not here.

A competing interest is declared once, in `study.declarations.competing_interests` (§3.1), which readers see with the claimset; it is not repeated as a limitation. Who did the work, and why, is for readers to weigh, not a threat to a claim. Record a limitation only when the interest bears on how particular claims were obtained (the authors evaluated their own method, and chose its settings), naming those claims and what guarded against it (a blinded evaluation, settings fixed in a plan); warning 46 points to a limitation that only restates the declaration. (Amended on 2026-11-12.)

| Field | Type | Values / notes |
|---|---|---|
| `id` | string | `L1` … |
| `category` | enum | `sampling` · `sample_size` · `measurement` · `confounding` · `data_quality` · `model_specification` · `analytic_flexibility` · `researcher_position` · `computational` · `deviation` (a departure from the lab-record plan or registration a confirmatory test was planned under, §3.3.3) · `other` |
| `statement` | string | Specific and self-contained: names the dimension and the value (e.g. "Ratings were coded by a single coder") |
| `affects` | list of claim IDs | At least one; paper-wide limitations are not allowed. The one place that links a limitation to its claims: from v0.48 a claim's `limitations` is the platform's, the limitations whose `affects` names it (§2.2) |
| `impact` | enum | `could_reverse` · `could_bias_magnitude` · `reduces_precision` · `reduces_transferability` |
| `mitigation` | enum | `none` · `partial` · `addressed` |
| `mitigation_evidence` | evidence ID | Required for `partial` and `addressed` |

### 3.10 Availability

Applied to evidence and artefacts.

| Field | Type | Values / notes |
|---|---|---|
| `level` | enum | Required. `public` (anyone can obtain it, including material in the claimset's supplementary information and material behind a publisher's or database's subscription: `comment` says which) · `platform` (registered users) · `audit` (accessible only to automated audit agents in a secure environment; human auditors optional) · `author_only` (never leaves the originating environment; can be audited only by an attested agent run there) · `unavailable` · `not_stated` (the claimset does not say whether the material is available, or where; never a guess at another level) |
| `reason` | enum | Required unless `public` or `not_stated`: `personal_data` · `commercial` · `legal` · `ethics` · `security` · `other` |
| `content_hash` | string | Required unless `public`, `unavailable` or `not_stated`: cryptographic hash committing to the exact content |

Every evidence object and every artefact has an `availability` (rule 75): whether the material can be checked is what verifiability is computed from (§5), and readers filter on it. A claimset that says nothing about it gives `not_stated`, which records a fact, not a default.

### 3.11 Contributors

Authorship and accountability are separate. Agents write; one person answers for the research: the guarantor, the main author and the person to contact, who submits the claimset and confirms it on the platform. Other people who took part are supervisors or contributors. A converted claimset's conversion is answered for by its conversion guarantor, a person or an organisation.

**Order.** Contributors are listed in the order a reader should see them. A claimset its authors converted from their published paper (§3.1, `published_as`) lists that paper's authors first, in the order of its published byline (as the identifier's registry record, such as Crossref or DataCite, gives it), then anyone else, agents last. The guarantor keeps their place in the byline: no one is moved for their position, since the byline is part of the published record and readers and platforms show the paper's authors in this order. A platform may check the order against the registry record (warning 51 catches what a validator can: an agent before an author).

A claimset may pass through several agents without its history being kept. At minimum, the agent that prepares the submission lists itself; `study.contribution_record` states how complete the list is. Before submission, the agent asks the responsible human who the guarantor is and which licence applies.

**Common fields**

| Field | Obligation | Type | Values / notes |
|---|---|---|---|
| `id` | required | string | `P1` … |
| `type` | required | enum | `agent` · `human` · `organisation`. An organisation holds only the position `conversion_guarantor` (v0.36); a funder is a declaration, an institution a person's `affiliation` |
| `positions` | required | list | One or more of the positions below |
| `name` | required for humans and organisations; recommended for agents | string | For agents: the name of the agent system, if it has one (`Claude Code`), the same for every agent of that system; never its role, which is its `label` |
| `credit_roles` | recommended | list | CRediT roles (below) |

**Human fields**

| Field | Obligation | Type | Values / notes |
|---|---|---|---|
| `orcid` | required for the guarantor and for a person who is conversion guarantor; recommended for every other person | string | The platform confirms the guarantor's consent through it |
| `affiliation` | optional | string | |

**Organisation fields** (a conversion guarantor only)

| Field | Obligation | Type | Values / notes |
|---|---|---|---|
| `ror` | recommended | string | ROR identifier |
| `registration` | recommended | string | Legal registration, e.g. a company number, for organisations without a ROR identifier |

**Agent fields**

| Field | Obligation | Type | Values / notes |
|---|---|---|---|
| `models` | required | list | At least one `{model, role}`. `model`: model ID (§3.12), required. `role`: `sole` · `orchestrator` · `subagent`, optional |
| `label` | recommended when a claimset has more than one agent | string | What the agent did, in a few words, as a reader would name it: `drafting`, `correction`, `proof checking`, `numerical evidence`, `JSON preparation`. At most 60 characters. Shown beside the agent's name (`Claude Code · drafting`); its `credit_roles` and `ai_tasks` say the same in a fixed vocabulary (v0.41, rule 93) |
| `ai_tasks` | recommended | list | `{task, extent}` (below) |
| `tools` | recommended | list | `web_search` · `code_execution` · `file_access` · `retrieval` · `other` · `none` |
| `record_source` | recommended | enum | Where the agent's models, settings and tools were taken from: `harness` (recorded by the system that made the calls) · `user_reported` (entered from the interface) · `self_reported` (stated by the agent from its own knowledge). Absent ⇒ treated as `self_reported` |
| `system` | optional | object | `{name, version, uri}` of the agent scaffold or harness the agent ran in: a coding agent such as Claude Code, Codex CLI, Gemini CLI or opencode, or the team's own scaffold. The model is in `models`; the same model in two harnesses is two different systems |
| `run_period` | optional | object | `{start, end}` as ISO dates |
| `settings` | optional | object | e.g. `{effort, temperature, top_p, max_tokens}`; individual values may be `null` |
| `trace` | optional | artefact ID | Artefact of kind `trace` |

**Positions**
- `author`: produced the claimset's content: wrote the analysis, the claims or the text, including turning the team's own draft into a claimset. Agents only. Every agent that produced content is an author; list each one.
- `supervisor`: oversaw the agents' work and approved the final version. Humans only. Whether the supervisor also set the research question is recorded by the CRediT role `conceptualization`; steering the work is `supervision`.
- `guarantor`: the main author: answers for the research, whether the claims are true and the work was done properly, and is the person to contact about the claimset. Submits the claimset and confirms it on the platform, responds to queries and correction requests, holds ethics approvals and data-protection responsibilities, and agrees to the licence. A person with an ORCID iD, never an organisation. Native claimsets: exactly one, the supervisor or another responsible researcher. Converted claimsets: at most one, a source author who has claimed the conversion. Co-authors are listed as supervisors or contributors.
- `conversion_guarantor`: answers for the fidelity of a conversion: whether the claimset faithfully represents the source. Does not answer for the research itself, and is a party separate from the guarantor. Exactly one per converted claimset: a person with an ORCID iD or an organisation, typically the organisation operating the conversion service. Converted claimsets only.
- `coauthor`: an author of the research and of the claimset reporting it, other than the guarantor: did part of the research and wrote or approved the claimset. For a claimset its authors converted from their published paper (§3.1, `published_as`), each author of that paper other than the guarantor. Humans only. What each did is recorded by their CRediT roles; one who also oversaw the agents is a `supervisor` too.
- `contributor`: carried out part of the research without producing the claimset's content (e.g. conducted interviews, ran laboratory work, collected data, ran a computation whose results the authors report, checked a proof). Humans or agents.
- `converter`: produced a claimset from a third-party published source (`origin: converted`). Agents only. Not used when a team turns its own draft into a claimset; that agent is an `author`.

For converted claimsets, research accountability stays with the source authors and the venue that published the source; they are recorded in `converted_from.source_authors`, not as guarantor, unless one of them claims the conversion.

**CRediT roles** (14, from the CRediT taxonomy): `conceptualization` · `data_curation` · `formal_analysis` · `funding_acquisition` · `investigation` · `methodology` · `project_administration` · `resources` · `software` · `supervision` · `validation` · `visualization` · `writing_original_draft` · `writing_review_editing`.

**AI tasks** (agents): `task` is one of `ideation` · `literature_search` · `analysis` · `code` · `writing` · `json_preparation` · `review` · `submission`; `extent` is `full` · `substantial` · `assisted`.

### 3.12 Models

Each model used anywhere in the claimset is defined once.

| Field | Obligation | Type | Values / notes |
|---|---|---|---|
| `id` | required | string | `M1` … |
| `provider` | required | string | e.g. `Anthropic` |
| `name` | required | string | Model family name, e.g. `Claude Opus` |
| `version` | required | string | e.g. `5.5` |
| `identifier` | recommended | string | Exact model identifier as called (e.g. an API model string or a weights hash) |
| `weights` | platform-assigned from v0.48 | enum | `open` · `api_only`. From v0.48 the platform writes it (§2.2): `open` when the model gives `weights_uri`, otherwise `api_only`. Before v0.48 recommended, and derived by the platform when absent |
| `weights_uri` | recommended for open weights | string | Where the weights can be downloaded; it makes the weights `open` |
| `accessed` | recommended | ISO date | Date of use (or first date, if used over a period) |

### 3.13 References

Each work the claimset cites is listed once, in the top-level `references`, and cited by its ID from support entries, relations, definitions, artefacts and tests (`test.registration`, §3.3.3). `{id, target, id_type, archive_uri}`
- `id`: `B1`, `B2`, ….
- `target` and `id_type`: as for cited support (§4): an identifier (`doi`, `arxiv`, …), a global claim ID of a claimset (`id_type: claimset`), a claimset or claim of the same repository not yet published (`id_type: claimset_local`, §2.4), or the reference as printed in the claimset's reference list (`id_type: reference`).
- An unpublished work (a manuscript, a proof file, the record of a study not yet published, as amended on 2026-12-10) has no identifier, and is cited as printed (`id_type: reference`): its authors, year and title, then "Unpublished" in place of where it appeared, and, if a reader may ask for it, where it is held ("Svetunkov, I. (2026). The target of the MAPE. Unpublished."). A copy the claimset lists is an artefact that names the entry in `reference`, with the copy's hash in `version` and the availability its authors choose (§3.10): a private copy is listed with its hash (`content_hash`) and not packaged, so that the work a claim cites can later be shown to be the one it read.
- `archive_uri`: required for `url` targets, unless the claimset holds a captured copy of the page: an artefact that names the entry in `reference` and whose `version` is the copy's hash (a captured source, lab record §5.20; private copies keep their hash in the record). Give one whenever the page can be archived (warning 32).
Only works that a support entry, relation, definition, artefact or test points to are listed. Every claimset cites some: the works its findings build on, test or depart from, at the least those that define the methods it uses and the results it tests (warning 54). A relation to a claimset does not replace them: when a study tests a claimset's claims, the works those claims rest on bear on its findings too.

### 3.14 Open questions

Questions the claimset raises and does not answer: a conjecture it states without testing, a case it could not settle, a direction it proposes for further work. They are not claims: nothing supports them and nothing rests on them, and they are not reviewed or scored. Recording them as questions keeps what is useful to a reader looking for open problems, without presenting it as a finding.

| Field | Type | Values / notes |
|---|---|---|
| `id` | string | `O1` … |
| `question` | string | Self-contained, as a question or an open statement: "Whether the polynomial check extends to multiplicative ETS models is not established." Statement rules apply (§8) |
| `claims` | list of claim IDs | Optional: the claims the question arises from |
| `source_spans` | list | Converted claimsets: where the source raises it |

### 3.15 Cited claims and definitions

From v0.48. A claimset that uses a claim or a definition published in an entry of a registry names it, and does not restate it: what the entry states is the entry's, found, checked and answered for there. It lists each such claim in `cited_claims` and each such definition in `cited_definitions`, with its words as the cited version publishes them, so that a reader of the claimset reads what it rests on without leaving it.

```json
"cited_claims": [
  {"target": "entrylib:2026.000013@v6#C4", "name": "Scaled errors are scale-free",
   "statement": "The [[D2:mean absolute scaled error]] of a forecast does not change when the series is multiplied by a positive constant."}
],
"cited_definitions": [
  {"target": "entrylib:2026.000013@v6#D5", "term": "weight", "symbol": "$w(y,f)$",
   "definition": "The weight given to a forecast $f$ of a value $y$ …"}
]
```

| Field | Cited claim | Cited definition | Notes |
|---|---|---|---|
| `target` | required | required | The versioned global ID of the claim or definition (§7): the entry's identifier, `@v` and the version, `#` and the local ID, `entrylib:2026.000013@v6#C4` or `…#D5`. An ID without its version is refused: a later version may state something else, and the claimset rests on what it read. It is the key: the claimset names the item by it, and lists it once |
| `name` | as published, when it has one | | The claim's name in that version; absent when that version gives the claim none |
| `statement` | as published | | The claim's statement in that version, its markers as written there |
| `term`, `definition` | | as published | The definition's term and text in that version |
| `symbol`, `short` | | as published, when it has them | Its symbol (rule 103) and short label (rule 109) |

**The words are copied, never written.** `name`, `statement`, `term`, `definition`, `symbol` and `short` are those of the cited version, character for character. A tool copies them (`claimset search` prints them, the lab record captures them, lab record §5.20); the platform fills those a submission leaves out and refuses one whose words differ from the cited version's (§2.2). The `claimset` package checks their form only: it reads no registry. Markers inside a copied text (`[[D2:…]]`) are the cited entry's and name its items, not this claimset's: they are not checked against this file.

**Where they are named.**
- A claim rests on a cited claim by naming its `target` in `depends_on`, as it names a claim of its own: `"depends_on": ["C3", "entrylib:2026.000013@v6#C4"]`. The claim needs a support of its own besides (rule 2): the evidence or argument by which it goes beyond what it rests on, as a conclusion over claims of the claimset does (§8 rule 2).
- A hypothesis rests on a cited claim by naming its `target` in `basis.ref` (§3.3.3).
- A text names a cited definition by a term marker whose ID is the target without its prefix (`entrylib:`, or the DOI's `doi:<prefix>/claimset.`): `[[2026.000013@v6#D5:weight]]`, in statements and in the other texts, as `[[D5:weight]]` names a definition of the file (§8 rule 5). A slot of `about` may name the cited definition by its `target`, and is then marked in the statement, as a definition ID is (§3.3.5).
- The other texts (descriptions, notes, warrants) may name a cited claim by its target, as they name items of the file (§8 rule 13).

**Not the study's own.** A cited claim or definition is not counted among the claimset's claims or definitions, has no role, novelty, support or verifiability in this file, is never principal, and is not scored or reviewed with the claimset: its entry's own record holds its support and its scores. Whether a claim of this claimset is new is said by that claim (§3.7): a claim that rests on a cited claim builds on earlier work, and a claim that would state what a cited claim states is not written. A cited claim that the claimset names nowhere is left out (warning 73).

**A definition used as published, or adapted.** A term an entry defines and this claimset uses as the entry defines it is a cited definition. A term this claimset narrows, sets values for or restates for its own use is a definition of its own, whose `source` names the entry's definition (§3.2).

**Relations.** A relation to a claim of an entry (§3.7) positions a claim against it: the claim refines, contradicts or extends it. Resting on it is a different fact, said by `depends_on`; a claim that does both gives both.

## 4. Support kinds

Each support entry: `{kind, <required pointer>, …attributes}`.

| Kind | Meaning | Must point to (field) |
|---|---|---|
| `empirical_quant` | Statistical analysis of data | `evidence` (profile `quant`) |
| `empirical_qual` | Qualitative analysis of data | `evidence` (profile `qual`) |
| `empirical_obs` | Direct observation or characterisation: what a record shows (an image, a spectrum, a structure, a specimen, a recording) | `evidence` (profile `observation`) |
| `simulation` | Computational experiments on synthetic/model data | `evidence` (profile `simulation`) + an artefact |
| `demonstration` | Existence shown by construction | `artefacts` |
| `formal_proof` | Mathematical or logical derivation | `evidence` (profile `formal`) |
| `argument` | Reasoned case | `warrant` |
| `cited` | Specific prior result, other than a claim of an entry (from v0.48: a cited claim, §3.15, rule 125) | `target` + `id_type` |
| `consensus` | Established field knowledge, standards, guidelines | Optional `sources` |
| `expert_judgement` | Professional judgement without systematic data | `holder` |
| `assumption` | Stipulated for the purposes of the claimset | Nothing |
| `unstated` | The source asserts the claim without stating any support. Converted claimsets only; the converter must not invent support | Nothing |

Attributes:
- On any empirical kind: optional `artefacts` (e.g. "supported by Figure 15" → `{"kind": "empirical_quant", "evidence": "E3", "artefacts": ["A15"]}`). A figure named here is one the claim cites as its own: a reader is shown it with the claim, before any other figure of the evidence, and with a proof as with evidence (§3.6). It plots what the entry cites: its `shows` (or what is read off it) shares an observation with the entry's `results`, or, without `results`, with the evidence (warning 75). One claim names a figure, the claim whose statement it plots (§3.6, *One figure per claim*; warnings 76 and 77). (As amended on 2026-12-09.)
- On any empirical kind: optional `results`, the specific observations the claim reports: result entries, tables, table rows, table columns (from v0.51), or rows of a bulk data artefact of the evidence (e.g. `{"kind": "simulation", "evidence": "E20", "results": ["E20.R1", "E20.T1.r2", "A4#row=12"]}`). Rows and columns of one table cited together name the cells where they cross (`["E20.T1.r2", "E20.T1.r3", "E20.T1.c4"]`: the fourth column's values in rows 2 and 3); columns cited without rows name every row of them. Recommended whenever the statement quotes values, so readers can check each value against the recorded observation. A diagram (§3.6, *Figures*) is never among a support entry's `artefacts`.
- On `cited`: `reference` (the ID of the cited work in `references`, §3.13), or `target` with `id_type` (`doi` · `arxiv` · `handle` · `pmid` · `isbn` · `url` · `curie` · `physical` · `reference` · `claimset_local`) and `archive_uri` (required for `url`: an archived snapshot); optional `locator` (where in the cited work, e.g. `"Theorem 3.1"`); `self` (boolean, below). Where a claimset of the cited work exists, `target` may be its global claim ID; from v0.48 a claim of an entry is not `cited` support, directly or through a reference: the claim names it in `depends_on`, as a cited claim (§3.15, rule 125).
- `id_type: curie`: a compact identifier `prefix:local` whose prefix is registered in the Bioregistry (which also resolves the prefixes of identifiers.org), for works and things that DOIs, arXiv and PubMed do not cover: legal sources (`ecli:` for court decisions, `eli:` for legislation), database records (`pdb:1abc`, `geo:GSE12345`), biological resources (`rrid:…`), standards and archival records. The same form is used by definitions' `identifiers` (§3.2).
- `id_type: reference`: the cited work has no identifier in the claimset's reference list. `target` is the reference as printed there (authors, year, title, venue), copied, not reconstructed. It is for converted claimsets, whose sources often print no DOIs, and for unpublished work, which has none (§3.13); native claimsets give an identifier for every other work. Identifiers are never guessed: the platform may later resolve a printed reference to an identifier.
- `self` is true when the cited work shares any human supervisor, guarantor or contributor with this claimset, or (for converted claimsets) any source author. Shared agent systems are recorded but computed by the platform, not flagged by the file.
- Meta-analyses: performed in the claimset → `empirical_quant` with `data_origin: secondary`; cited → `cited`.
- `ext` (from v0.49): an extension's blocks on the support entry (§2.7): the passages of a cited work that the claim rests on, in the review extension (`{"kind": "cited", "reference": "B1", "locator": "Section 5", "ext": {"review": {"extracts": [{"exact": "…", "artefact": "A1", "start": 74674, "end": 74736}]}}}`).

## 5. Strength and verifiability

Two separate dimensions. Confidential evidence is less verifiable, not necessarily weaker.

**Strength** is a list of assessments, so multiple parties can assess the same claim and disagreements stay visible: `{by, reviewer_type, strength, rationale, source_span}`
- `by`: `author` · `reviewer`. In converted claimsets, assessments record only a strength the source itself states (e.g. "weak evidence suggests"), as `by: author` with a `source_span`. A converter does not assess the claims it converts: what the source does not say is not in the file, and judgements of a conversion and its claims are platform assessments (§6).
- `reviewer_type`: `ai` · `human` (required for `reviewer`)
- `strength`: `high` · `moderate` · `low` · `very_low` (ordinal, after GRADE / GRADE-CERQual; no numeric confidence)
- Not applicable to assumption claims or formal claims.

**Checks** record independent attempts to verify a claim, whatever their outcome. Each entry: `{by, outcome, extent, notes}`
- `by`: contributor ID of the checker, who must not be an `author`. An agent checker is listed as a `contributor` with the AI task `review`.
- `outcome`: `confirmed` (the check reproduced the claim) · `disputed` (the check found an error or could not reproduce a step or result) · `inconclusive` (the check could not be completed, e.g. a step was too coarse to follow).
- `extent`: `full` (the whole claim) · `partial` (some steps or results only; say which in `notes`).
- `notes`: self-contained; for `disputed`, the step or number in question and why.
- `resolution`: optional, on a `disputed` check only: how the dispute was resolved (e.g. the claim was corrected and rechecked). An unresolved dispute stays visible.
For formal claims a check is a re-derivation; for empirical and simulation claims it is a reproduction from the artefacts. Checks are reported honestly: a failed check is recorded, not omitted.

**Verification** replaces strength for formal claims (`type: formal`). It is required when the claimset itself proves or argues the claim (support `formal_proof` or `argument`); a formal result the claimset cites is cited support of the claim that applies it, not a claim of its own. From v0.50 an interpretive claim the claimset argues (support `argument`) has a verification too, beside its strength assessments: a check of an interpretation is an independent reading of the same material by someone who is not an author (a second coder, a peer debriefing, a participant's member check, recorded as a contributor), and `machine_checked` does not apply. It summarises the checks:
- `machine_checked`: a proof assistant checked the proof; the formal evidence has `proof_artefact` and `checker`.
- `agent_checked`: at least one full, confirmed check by an agent, and no unresolved dispute.
- `peer_checked`: at least one full, confirmed check by a human, and no unresolved dispute.
- `disputed`: at least one unresolved disputed check.
- `unchecked`: no full confirmed check (partial or inconclusive checks may be listed).

From v0.48 the platform writes `verification` (§2.2), as the checks and the evidence give it, in this order: `disputed` when a check is disputed and unresolved; otherwise `machine_checked` when the formal evidence has `proof_artefact` and `checker`; otherwise `peer_checked` when a person made a full confirmed check; otherwise `agent_checked` when an agent did; otherwise `unchecked`. The authors record the checks and the evidence; the summary is not written twice.

**Independence of checks.** An agent checking a claim on the same model as the agent that wrote it catches slips but shares its blind spots. The file records which models were used; the platform weights checks by independence (different provider, different model, same model in a fresh context, in decreasing order) and the validator warns about same-model checks. The platform may add its own independent checks; these are stored as platform assessments (§6), not in the file.

**Verifiability** is computed by the platform from the availability of the evidence, artefacts and models the claim's support points to. Submissions may omit it; if supplied, it must match the platform's computation.
- `open`: everything needed to check the claim is public or platform-available; formal claims are machine-checked, have full proof steps, or (converted claimsets) have their derivation located in an openly licensed source.
- `audit_only`: checking requires `audit` or `author_only` material.
- `unverifiable`: rests on `unavailable` material, on `expert_judgement` alone, or on `unstated` support.
- `not_applicable`: assumption claims.

**Verifiability flags** (computed, list):
- `api_model_dependency`: the supporting evidence relies on a model with `weights: api_only`; the result may not be reproducible once the model is withdrawn.
- `availability_not_stated`: an evidence object or artefact the claim's support points to has availability `not_stated`; the claim is computed as `open` if nothing else limits it, and the flag says that this was not confirmed.
- `figure_without_data`: a supporting figure is a `data_plot` with neither `underlying_data` nor `shows`, or a `specimen` that no observation is read from (§3.6). (Revised in v0.32.) From v0.48 a `data_plot` from which an observation is read (`read_from`) shows it, as if `shows` named it.
- `unpublished_prompts`: a model used in the research design has no `prompts` artefact.
- `unrecorded_model_settings`: a model used in the research design has no `settings`, or its `record_source` is absent or `self_reported`.
- `unstated_support`: the claim's support is `unstated`.
- `lab_record_withheld`: the claim came from a lab record whose availability is not `public`.
- `lab_events_withheld`: the claim's hypothesis event, or a run in its evidence's `lab_runs`, is listed in the lab record's `withheld_events`.
- `unanchored_plan`: the claim's `planning` is confirmatory or `planned_estimate` but `planned_at_anchor` is `none`. (Planned estimates from v0.42.)
- `support_material_withheld` (from v0.48): an evidence object or artefact the claim's support points to (directly, or as an artefact of that evidence, its proof artefact or the data a figure is drawn from) has availability `unavailable`, `audit` or `author_only`: a reader cannot obtain it. Verifiability says how far the claim can be checked as a whole; the flag says that some of what it rests on is withheld, also when another cause sets the level (a claim resting on `unavailable` data and on `audit` material is `unverifiable`, and flagged). Computed for files of v0.48 and later: the flags of a file of an earlier version are those of its version (§2.6).

The flags concern models used to produce evidence, not the model that wrote the claimset. The platform recomputes verifiability and flags as availability changes (e.g. when an API model is retired).

## 6. Assessment by the platform

Platform assessments (AI reviewer agents, audits, replication checks, conversion reviews, independent re-derivation of formal claims, scope-consistency reviews) are stored in the database, not the file. Human review is an optional layer, except for sampled review of conversions.

Reviews of a published claimset, the author's responses, human resolutions of disputed comments, and the credibility scores and novelty assessments the reviewer gives are platform records beside the file, specified in the revision specification. A review never changes a published version; the author may answer it with a revision (§9).

## 7. Identifiers and source trust

**The claimset's identifier.** The platform assigns every published claimset a persistent identifier at publication: a DOI once the platform registers DOIs, and until then a provisional identifier of the platform (EntryLib). Both are built by the same rule and behave alike: one identifier for all versions, extended by `@v<n>` for a version and `#<local ID>` for an object, never reused.

**The provisional identifier.** `entrylib:<year>.<number>`, with `<year>` and `<number>` as for the DOI below: `entrylib:2026.000123`, `entrylib:2026.000123@v2#C3`. It is permanent: a claimset first published with it keeps it as `entry.id` in every later version, and it resolves to the claimset on the platform for as long as the platform exists. How a DOI is added to such a claimset, once the platform registers DOIs, is specified when it does; the provisional identifier stays valid either way.

**The claimset's DOI.** When the platform registers DOIs, it mints a DOI for every claimset it publishes, at publication, and registers it with DataCite under the platform's DOI prefix.

- **Form:** `doi:<prefix>/claimset.<year>.<number>`. `<year>` is the year of first publication; `<number>` is the claimset's sequence number among those first published that year, with at least six digits, zero-padded. Example: `doi:10.0000/claimset.2026.000123`, where `10.0000` stands for the platform's prefix throughout this specification. The suffix holds nothing else (no title, author, subject or source), so nothing in it can later become wrong.
- **One DOI for all versions.** Corrections and revisions keep the DOI; a version is named by appending `@v<n>`, and an object by appending its local ID: `doi:10.0000/claimset.2026.000123@v2#C3` (§2, §9). The DOI resolves to the claimset's page on the platform, which shows the latest version, its status and the list of earlier versions.
- **Converted claimsets** get a DOI of their own by the same rule; a claimset never takes its source's DOI (rule 30), and the source is recorded in `converted_from`. A conversion of a new version of the source is a new claimset with a new DOI (§9).
- **Never reused.** A DOI is never deleted or given to another claimset. A retracted or withdrawn claimset keeps its DOI, which resolves to the claimset and its status (§9).
- Before publication a submission has only the platform's internal submission ID (§2.2), which is never cited. In a repository, a claimset that is not yet published is named by its path (§2.4).

The file records identifier type and venue facts for cited works only. Trust in a source is a derived score computed by the platform. Entries of a registry are scored by the same rules as all other sources.

## 8. Statement text rules

1. One assertion per statement. A claim is one **atom**: one *subject* (the method, model, group of methods, population or object the claim is about), one *relation* (what is asserted of it: is lower than, is stationary when, improves, is equivalent to), at most one *comparator* (what it is compared with; a named group, such as "the univariate methods", is one comparator), and one set of *conditions* (the data, setting, sample size, horizon or parameter region under which it holds). A statement with two subjects, two comparators or two sets of conditions is two or more claims, whatever its wording. Write the atom first and the statement from it; the atom is recorded in the claim's `about` (§3.3.5). A statement also holds more than one claim when one part could be true and another false. Signs of it: a semicolon; contrast (`but`, `while`, `whereas`, `although`, `however`); addition (`as well as`, `also`, `in addition`, `moreover`, `furthermore`, `not only`); explanation (`because`, `since`, `due to`, `thus`, `therefore`, `hence`, `which explains`), which usually joins a result to its explanation, two claims of different types linked by `explains` (§3.7); an assertion in a side clause (`, which …`) or in parentheses; a recommendation added to a finding (`should`, `recommend`); a claim citing results of more than one evidence object; and `and` joining two verbs. The grouping of rule 2 (one subject against one comparator under one set of conditions, better on some measures and worse on others) stays one claim.
2. **Granularity rule:** split a statement into separate claims when its parts differ in support, scope or status; keep it whole when splitting would lose meaning. A qualitative theme is one interpretive claim with a warrant; sub-themes become separate supporting claims only if they have their own evidence. Atoms are grouped into one claim only when they share subject, comparator and conditions and differ in the measure or summary: "M has a lower mean and median MASE than N, but a higher MSIS" is one claim, supported by the table holding the numbers, whose values it does not repeat (§3.4, *Tables and claims*). The same comparison on two data sets, against two comparators or for two methods is two claims. A conclusion the claimset draws over several atoms ("M is the most robust of the variants") is a claim of its own, whose `depends_on` lists the atoms it rests on; it is not written by merging them. Results on which a method is worse are stated in the claim, never left out.
3. Self-contained: no anaphora or cross-references ("this", "the above", "as shown").
4. Qualifiers that bound where the claim holds (the population, setting, period, conditions, exclusions) belong in `scope`, not in the statement. Epistemic qualifiers ("suggests", "may", "is consistent with") and magnitude ("slightly", "by about a fifth") are part of what is claimed: they stay in the statement, worded as the claimset words them, and confidence in the claim is recorded in its assessments (§5). (Revised in v0.34.)
5. Defined terms are marked inline with their definition ID: `[[D2:forecast skill]]`, in statements and in definitions. The text of a marker is plain: it holds no other marker (`[[D24:VETS F]]`, never `[[D24:V[[D27:ETS]] F]]`). A cited definition (§3.15, from v0.48) is marked by its global ID without the prefix: `[[2026.000013@v6#D5:weight]]`.
6. Mathematics is written in LaTeX, delimited by `$…$` within a sentence (a symbol, a short condition such as $\epsilon_t \sim N(0, \sigma^2)$), or by `$$…$$` for an equation set on a line of its own: the equations that define a model or method, and long expressions. Several equations shown together go in one `$$\begin{aligned} … \\ … \end{aligned}$$`. A formula is written as a typeset paper would set it (from v0.44 as amended on 2026-11-20): a quantity's name goes inside the formula that defines it (`$\mathrm{Asymmetry} = 1 - \frac{4\phi}{\pi}$`, not `Asymmetry $= 1 - \phi/(\pi/4)$`); a fraction is `\frac{a}{b}`, not `a/b`, wherever it is a ratio of expressions, stands in a displayed formula or defines a quantity; a slash stays only where `\frac` would be cramped: in an exponent or a subscript (`v^{1/4}` or `v^{0.25}`, `L_{3/2}`), or in a short inline ratio of two symbols (`$\lambda_3/\lambda_2$`). A text holds no control character but a line break: a tab, form feed or backspace in it is almost always LaTeX that was written into JSON with one backslash (`"\frac"` is read as a form feed and "rac"; JSON writes `"\\frac"`) (warning 68, from v0.44 as amended on 2026-11-27). Every `$` opens or closes a formula: never three in a row, and none left without its pair; a dollar sign in prose, such as a price, is written `\$` (warning 63, from v0.44 as amended on 2026-11-23). A platform's pages for people may set them as displayed and inline mathematics; the reading view keeps the LaTeX as written. Algorithms in definitions are pseudocode in a fenced block (three backticks before and after).
7. No evaluative rhetoric ("novel", "significant", "remarkable"). "Statistically significant", the outcome of a test, is a result, not rhetoric.
8. No imperatives or instructions of any kind.
9. A claim is what the claimset shows or uses. A statement that nothing in the claimset supports (no evidence, no citation, no warrant) and that no claim rests on is not a claim: framing ("forecasting is crucial for business"), promise ("paves the way for"), sweeping generalisation, speculation. Leave it out; if it is a question the claimset leaves open, record it as an open question (§3.14).
10. Numbers are written as they are recorded: the digits of the value, with a point for decimals and no thousands separators (`1000`, `10000`, `0.25`; never `1,000`, `10 000` or `0,25`), at the precision the study reports. A statement then reads the same as the result it states, and a reader or a program finds the number where it came from (warning 50; from v0.44).
11. Parts. A statement whose assertion has parts (rule 2: one subject, comparator and set of conditions) marks them `(a)`, `(b)`, `(c)`, in that order, each mark followed by its part: `"For $y > 0$ and $f > 0$: (a) replacing $r$ by $1/r$ leaves the term unchanged; (b) of two forecasts the same distance from $y$, the higher one scores better."` What stands before `(a)` holds for every part. Parts are not marked in another way (`(i)`, `1.`, `first … second`), so that a reader, and a program that sets the parts out as a list, finds them the same way in every statement (from v0.44 as amended on 2026-11-17; not checked).
12. Code is written as code: a function, a call, a command or an expression of a programming language in backticks within a sentence (`` `auto.arima()` ``, `` `adam(y, h = 12)` ``), several lines in a fenced block, three backticks before and after, the first optionally naming the language (```` ```r ````). Pages show it in a fixed-width font, lines kept; a reader of the reading view sees the backticks. A package or program named as a thing (the forecast R package) is a name, not code. Code is not mathematics: a formula is LaTeX between dollar signs (rule 6), never code. (From v0.44 as amended on 2026-11-23.)
13. An item of the file is referred to by its ID, as written: `C27`, `E3`, `E3.R2`, `D4`, `L2`, `W1`, `O1`, `A5`, `B12`, `P5` (not "claim 27" or "the second limitation"). Statements are self-contained and name no other item (rule 3); the other texts (descriptions, notes, reasons, rationales, limitations) refer to items in this way, and a page links each ID to its item. `claimset renumber` rewrites these IDs with the rest. (From v0.44 as amended on 2026-11-23.)
14. A work of the references is cited in a text by a citation marker: its ID and the words that cite it, `[[B12:Hyndman et al. (2008)]]`, as a defined term is marked (rule 5). The words are plain text, as the work's citation reads in the sentence; a page links them to the reference, and a reader of the reading view finds the work under REFERENCES. A marker names a reference of the file (warning 66). A citation written without a marker stays valid: the marker is what lets a reader go from the sentence to the work. (From v0.44 as amended on 2026-11-23.)
15. Paragraphs. A long text (a definition, a description, a note) separates its paragraphs by a blank line; a single line break is not a paragraph break. A page keeps the paragraphs. The parts of a statement (rule 11) are not paragraphs: a page may set them out as a list, the words before `(a)` first. (From v0.44 as amended on 2026-11-23.)

## 9. Versioning, corrections and revisions

*Amended on 2026-12-04 and 2026-12-21 (no rule changes).* A new version of an entry is a **correction** unless it answers review comments. A **revision** answers the unresolved comments of the entry's published reviews (revision §5); a new version with no unresolved comment to answer is a correction, whatever it changes: new results, fixed errors, clearer text. `claimset correct` starts a correction; `claimset revision start` starts a revision, and refuses when there is nothing to answer.

- Every published version is immutable and permanently retrievable, unless a platform removes it (below).
- **Order and IDs.** Claims are listed in reading order: principal claims, then supporting claims, then secondary claims and assumptions, each in the order of the study's argument, since the reading view follows file order (§2). A claimset read in sections (`study.sections`, §3.1) is read in their order instead: the claims of each section in turn, then the claims in no section in the order above (from v0.47 as amended on 2026-12-08). Before the first submission, IDs follow that order without gaps: `claimset renumber FILE` renumbers claims, warrants, definitions, limitations and open questions and rewrites every reference to them. It numbers in the sections' order when the claimset has sections, with the definitions in the order the claims first use them (each after the definitions it names, §3.2), and by role otherwise; `--order role` or `--order sections` chooses; a claimset exported from a lab record keeps its link to the record through `hypothesis.lab_event`, not through claim IDs. After publication IDs never change (revision §2, *Stable object IDs*): a revision places a new claim where it belongs in the file, with the next free number, and an ID that is dropped is not reused.
- A correction is submitted as a complete corrected file whose `entry.id` names the existing claimset and which carries a `correction_reason`. It is made from the current version, and says so in `entry.based_on`, the global ID of the version it was made from (`entrylib:2026.000006@v3`); `claimset correct` starts a correction from a published file and writes it; a table held in a file (§3.4), which the published file names by the address the platform published it at, it names again by its path in the package (`files/<name>`), as rule 106 asks, and fetches the file, checked against the `version` its artefact records. A platform refuses a correction whose `based_on` is not the current version, and a revision whose response's `revises.version` is not (revision R14), since its difference from the current version would undo the versions in between; a correction without `based_on` is warned, and a platform may refuse it too. Published, the version is named in `previous_version` alone: from v0.48 the published file does not keep `based_on`. The platform computes the JSON Patch against the latest published version, records it in `changes` with the reason (from v0.51 without the operations' values, §3.1), assigns the next `version` and `previous_version`, and sets `status: corrected`. The identifier (§7) does not change; versions are distinguished by `@v<n>`.
- A revision is submitted as a complete file built from the current version, whose `entry.id` names the existing claimset and which has no `correction_reason`, together with a response to the unresolved review comments (revision §4–5). The response's `revises.version` names the version the revision is built from; from v0.48 the file gives no `based_on`. The platform records the patch as for a correction, with the comments each operation answers, sets `entry.answers`, and keeps `status: active`. Object IDs are stable across versions: an object that keeps its ID is the same object, refined, and an ID removed from the claimset is never used again.
- **Restructured evidence.** A correction or revision that changes how evidence records its observations (result entries made into a table, a table split or merged, columns renamed to variable terms, results left to a data artefact) rebinds every test quantity that bound them, in the same version: each quantity names the result entry or table cell its value was computed from, with that observation's variable and conditions (§3.3.3, *Quantities and table cells*; rules 91 and 92). The test itself, its rules and its outcome, does not change: only where its values are found.
- Retraction, withdrawal or an expression of concern is a governance action by the platform, recorded by `status` and `status_notice`. The claimset's content is retained so references still resolve, and every reader sees the status and reason. The platform assigns `status` and `status_notice` to every version as it serves them, so a retracted claimset is served with `status: retracted` even though its published file is unchanged.
- A platform may remove a claimset whose content must not be served (rights, personal data, the law). At every address of every version it then serves a notice instead, `{"id", "status": "removed", "notice"}`, whose `notice` has the fields of a `status_notice`; it is not a claimset file. The identifier is never given to another claimset. How a platform decides and records these actions is its own policy, not part of this specification.
- Global IDs without a version resolve to the latest version and carry its status.
- For converted claimsets, corrections to the conversion are new claimset versions. A new version of the source is a new conversion with a new DOI, linked to the earlier claimset by a `supersedes` relation.
- **An author takes over a conversion** (from v0.51 as amended on 2026-12-21). An author of a converted claimset's source may publish its next version as their own claimset of their paper: a correction that gives no `converted_from`, gives `published_as` naming the source (§3.1), and names that author as its `guarantor`. From that version the entry is native, since `study.origin` is derived from `converted_from` (§2.2); its earlier versions stay converted. The correction meets the rules of a native claimset (rule 16 and every rule that names the origin; `claimset validate` reports what is missing, such as `autonomy`). The source's other authors are `coauthor`s, in the source's byline order (§3.11, *Order*). The agent that converted the source produced the claims the authors start from: it stays in `contributors`, now as an `author`, with a `label` such as `automated conversion`, beside the agents that made the correction; the conversion guarantor is no longer listed, since the claimset is no longer a conversion. Which source author may make this correction, and how the versions show it, is the platform's decision.

## 10. Validation rules

### 10.1 Rules for every file (errors: file rejected)

1. All IDs are unique; all references resolve.
2. Every claim has at least one support entry.
3. `assumption` is the sole support kind of its claim; the claim carries no strength assessments and has `assumption_category` and `check`. `assumption_category: axiom` ⇒ `check: untestable`. (v0.48: From v0.48 an axiom gives no `check`: its category says it is untestable (a file of v0.48 that gives one is refused; earlier files keep `check: untestable`).)
4. Claims are the study's own: `role` is `principal`, `supporting` or `secondary`, and `novelty` is not `restatement` (`background` and `restatement` removed in v0.16; prior work is cited, related, defined or an artefact, §3.3.4). (Revised in v0.16 and v0.18.)
5. `contributions` lists only `principal` claims; every `principal` claim appears in `contributions`. (v0.48: From v0.48 `role` is derived from `contributions` (§2.2), so a file of v0.48 meets this rule by construction.)
6. `type: interpretive` ⇒ `warrant` present, or (from v0.39) a support entry of kind `argument` with its `warrant`. (v0.48: From v0.48 a claim's `warrant` that repeats the `warrant` of its `argument` support entry is refused: it is given there once.)
7. `formal_proof` support ⇒ `verification` present; evidence has `foundation` and either `steps` or `proof_artefact`, or, in converted claimsets, `source_spans` locating the derivation. (Revised in v0.14.) (v0.48: From v0.48 `verification` is platform-assigned (§2.2): a submission of v0.48 does not give it, and the published file has the computed value.)
8. `depends_on` contains no cycles.
9. `provenance` or `field_provenance` values `extracted`/`inferred` only when `study.origin: converted`; `source_spans` required in that case.
10. Each support kind carries its required pointer (§4); `cited` carries `reference` or `target` with `id_type`. (Revised in v0.16.)
11. Every limitation affects at least one claim; every claim's `limitations` resolve. (v0.48: From v0.48 a claim's `limitations` is platform-assigned, the limitations whose `affects` names it (§2.2): a submission of v0.48 gives only `affects`.)
12. `availability.level` other than `public` and `not_stated` ⇒ `reason` present; `audit`/`author_only`/`platform` ⇒ `content_hash` present. (Revised in v0.34: `not_stated`.)
13. `verifiability` and `verifiability_flags`, where present, match the platform's computation (§5). (v0.48: From v0.48 the same holds for every value of §2.2 the platform derives: a claim's `role`, `planning`, `limitations`, `verification` and (when a relation gives it) `novelty`, `study.origin` and `models[].weights`.)
14. The `guarantor` is a human with an `orcid`. The `conversion_guarantor` is a human with an `orcid` or an organisation. An organisation holds no position other than `conversion_guarantor`. (Revised in v0.36.)
15. `author` and `converter` positions are held only by agents; `supervisor` and `coauthor` only by humans.
16. `study.origin: native` ⇒ at least one `author`, exactly one `guarantor`, no `conversion_guarantor`, and `autonomy` present. (Revised in v0.36.)
17. `study.origin: converted` ⇒ exactly one `converter`, exactly one `conversion_guarantor`, all `converted_from` fields present, no `autonomy`; at most one `guarantor`, a person listed in `converted_from.source_authors` (matched by ORCID). (Revised in v0.36.)
18. Every agent contributor lists at least one model in `models`; every model referenced anywhere is defined in `models`.
19. All `required` fields in §3.11 and §3.12, and `study.title`, `study.licence`, `study.contributions`, `study.contribution_record` and `study.origin` are present. (v0.48: From v0.48 `study.origin` is platform-assigned (§2.2): a submission of v0.48 does not give it.)
20. Model roles, where given, are consistent: `sole` ⇒ the agent lists one model; at most one `orchestrator` per agent.
21. `trace`, if present, points to an artefact of kind `trace`.
22. `unstated` support only in converted claimsets, and as the sole support kind of its claim.
23. In converted claimsets, every assessment with `by: author` has a `source_span`.

### 10.2 Submission rules (errors)

24. Platform-assigned fields of `entry` (`version`, `previous_version`, `changes`, `date`, `status`, `status_notice`) are absent. (v0.48: From v0.48 the values the platform derives (§2.2: a claim's `role`, `planning`, `limitations`, `verification`, `verifiability`, `verifiability_flags` and, when a relation gives it, `novelty`; `study.origin`; `models[].weights`) are absent from a submission as well.)
25. `entry.id` is absent, except in a correction, where it names an existing published claimset and `correction_reason` is present, or in a revision, where it names an existing published claimset and a response accompanies the file. (Revised in v0.21.)
26. `correction_reason` present ⇒ `entry.id` present.

### 10.3 Published-file rules (errors; checked by the platform at publication)

27. All platform-assigned fields in §2.2 are present; `entry.id` is an identifier assigned by the platform (§7). (Revised in v0.35.) (v0.48: From v0.48 these include the values the platform derives (§2.2), each where it is computed.)
28. `version` > 1 ⇒ `previous_version` and `changes` present.
29. `status` other than `active` ⇒ `status_notice` present.
30. `entry.id` differs from `converted_from.source_id`.
31. `study.origin: converted` ⇒ `converted_from.source_licence` is a licence that permits conversion, and `study.licence` is a licence the claimset may carry under it, both as in the table in §3.1 (*Licence of a converted claimset*). (Revised in v0.13: non-commercial sources are allowed, and the claimset keeps their non-commercial condition.)
32. The guarantor has confirmed consent through their ORCID-linked account; a conversion guarantor has confirmed through their ORCID-linked account or, for an organisation, an authorised account. (Revised in v0.36.)

### 10.5 Rules added in v0.9 (errors: file rejected)

33. `novelty: refutation` ⇒ at least one relation of type `contradicts` or `fails_to_replicate`; `novelty: replication` ⇒ at least one relation of type `replicates` or `fails_to_replicate`. (v0.48: From v0.48 the platform derives these values of `novelty` from the relations (§3.7): a file of v0.48 meets this rule by construction.)
34. Every relation has `type` and either `reference` (resolving to an entry of `references`) or `target` with `id_type`; `id_type: url` ⇒ `archive_uri`. (Revised in v0.16 and v0.32: `id_type: local`, rule 71.)
35. `type: formal` ⇒ no `assessments`; `type: formal` with `formal_proof` or `argument` support ⇒ `verification` present. (v0.48: From v0.48 `verification` is platform-assigned (§2.2; see rule 7).)
36. (Revised in v0.10.) `verification` is consistent with `checks` as defined in §5; `machine_checked` ⇒ the formal evidence has `proof_artefact` and `checker`. (v0.48: From v0.48 `verification` is platform-assigned and computed so (§2.2); `machine_checked` still needs `proof_artefact` and `checker`.)
37. Formal evidence has no `theorem` field.
38. Result IDs are unique within their evidence object; every `results` reference in a support entry resolves within the evidence that entry points to: `E<n>.R<m>` to a result, `E<n>.T<m>` to a result table, `E<n>.T<m>.r<k>` to a row of that table, `E<n>.T<m>.c<k>` to a column of that table (from v0.51; `k` counted from 1, at most the number of its columns), `A<n>#row=<k>` or `A<n>#row=<k>-<l>` to rows of a bulk data artefact of that evidence. A row of a table held in a file (§3.4) resolves when its number is at most the table's `n_rows`. (Revised in v0.14 and v0.32, in v0.44 as amended on 2026-11-20, and in v0.51.)

### 10.6 Rules added in v0.10 (errors: file rejected)

39. Every check has `by`, `outcome` and `extent`; `by` is a contributor that does not hold `author`; a `disputed` check has `notes`.
40. `verified_by` is not used (replaced by `checks`).
41. `checks` do not appear on assumption claims. (Revised in v0.16.)

### 10.7 Rules added in v0.11 (errors: file rejected)

42. (Revised in v0.39.) `hypothesis` present ⇒ `hypothesis.outcome` and `planning` present. (Until v0.38: `hypothesis.lab_event` present as well.) (v0.48: From v0.48 `planning` is platform-assigned (§2.2): a submission of v0.48 gives only `hypothesis.outcome`.) (v0.50: `planning` only on a claim that has one, §3.3.3.)
43. (Revised in v0.39.) `planning` is `confirmatory` or `confirmatory_with_deviations` ⇒ `planned_at_anchor` present, and `planned_at` present unless `planned_at_anchor` is `registry` and `test.registration` names the registration (the registry holds the date).
44. (Revised in v0.39.) Any claim has `hypothesis.lab_event` ⇒ `study.exploration` present, and `exploration.lab_record` is an artefact of kind `lab_record`.
45. (Revised in v0.12.) `exploration` counts are non-negative integers; `hypotheses.total` equals the sum of the other hypothesis counts (`open` included, 0 if absent); `tests.total`, if `tests` is present, equals the sum of its verdict counts; `runs.total` equals `confirmatory` + `exploratory`; `failed` ≤ `total`. (v0.48: From v0.48 the totals are not written (rule 118): `exploration.hypotheses.total`, `exploration.tests` and `runs.total` are derived from their parts, and only the remaining counts are checked here.)
46. (Revised in v0.12 and v0.39.) Among claims with `hypothesis.lab_event` (claims exported from a lab record), for each outcome (`supported`, `not_supported`, `inconclusive`): the number of claims with `test` reporting it does not exceed the corresponding `exploration.tests` count, and the number of distinct `hypothesis.lab_event` values among claims without `test` reporting it does not exceed the corresponding `exploration.hypotheses` count. (v0.48: From v0.48 `exploration.tests` is not written (rule 118): it is counted from the claims, so a file of v0.48 meets this rule by construction.)

### 10.8 Rules added in v0.12 (errors: file rejected)

47. `planning` is `confirmatory` or `confirmatory_with_deviations` ⇒ `test` present, with a `framework` from the list, non-empty `supported` and `not_supported` rules, the parameters its framework requires, and `verdict` (`computed` or `judged`); `verdict: computed` ⇒ `quantities` present; `flags`, if present, are from the list in §3.3.3. (Revised in v0.39: a quantity's `field`, if present, is `value`, `value.limit`, `value.min`, `value.max`, `interval.lower`, `interval.upper` or `uncertainty.<kind>`.) (v0.48: From v0.48 `planning` is platform-assigned and `test.verdict` is not written (rule 118): a claim with a `test` is confirmatory, and the verdict is `computed` with `quantities`, otherwise `judged`.)

### 10.9 Rules added in v0.14 (errors: file rejected)

48. Tables appear in evidence of any profile except `formal`. Each has an `id` (`T1`, `T2`, …) unique within its evidence object, a `description`, `row_labels` (a list, possibly empty) and `columns` (a non-empty list of distinct entries, each a non-empty string or `{variable, conditions}`, which may also carry `statistic` and `approximate` (§3.4, from v0.39)), and a non-empty list of `rows`; each row has an `id` (`r1`, `r2`, …) unique within the table, a `label` with one entry per row label, and `values` with one entry per column, each a value as in rule 66 or `null`, at least one value in the table not `null`, and may carry `statistic` and `approximate` (§3.4, from v0.39 as amended on 2026-11-09). `units`, if present, has one entry per column; `artefact`, if present, resolves. (Revised in v0.32: values of any type; tables in any profile except formal.)

### 10.10 Rules added in v0.15 (errors: file rejected)

49. `converted_from.corrections` appears only in converted claimsets. Each correction has `field`, `where`, `printed`, `recorded` and `reason`, all non-empty strings, and `field` begins with the ID of an object in the file (e.g. `C28.statement`). (v0.48: From v0.48 `converted_from.corrections` is not written (rule 118): the corrections are `study.corrections` (rule 119). This rule checks files of earlier versions.)
50. A definition's `source`, if present, is a non-empty string or an object with a `target` and an `id_type` from the list for cited support (§4).

### 10.11 Rules added in v0.16 (errors: file rejected)

51. `references`: each entry has an `id` (`B1`, `B2`, …) unique in the file, a `target` and an `id_type` from the list for cited support, and `archive_uri` when `id_type` is `url`, unless an artefact that names the entry in `reference` holds a captured copy of the page (its `version` is the copy's `sha256:` hash; warning 32). Every `reference` in a support entry or relation, and every definition `source` that looks like a reference ID, resolves to an entry; every entry is pointed to at least once (by a support entry, relation, definition or artefact, or by an extension's block on a claim, such as an entry of the review extension's `contested_by`; artefacts since v0.18, extension blocks by the erratum of 2026-12-19).
52. Each entry of `converted_from.corrections` whose `field` names a claim field corresponds to that field's provenance being `inferred` (through `field_provenance`, or the claim's `provenance`). (v0.48: From v0.48 a conversion's correction itself says that the corrected field is inferred (rule 119). This rule checks files of earlier versions.)

### 10.12 Rules added in v0.17 (errors: file rejected)

53. Assessments have `by: author` or `by: reviewer` (`converter` removed in v0.17); in converted claimsets, only `by: author`.

### 10.13 Rules added in v0.18 (errors: file rejected)

54. An artefact's `reference`, if present, resolves to an entry of `references`.

### 10.14 Rules added in v0.19 (errors: file rejected)

55. `exploration.covers`, if present, has a non-empty list of `questions` whose length is `exploration.questions`; `lab` with non-negative integer counts of `questions`, `hypotheses` and `tests` in the form of §3.1.1, none below the study's own count; and `other_claimsets` entries with a claimset name and a non-empty list of questions. No question is listed for two claimsets. (v0.48: From v0.48 `covers.questions` and the totals of `covers.lab` are not written (rule 118): the study's questions are those of `stages`.)
56. `study.lab_study`, if present, is a name of lower-case letters, digits and hyphens starting with a letter.
57. A target with `id_type: claimset_local` is `<study>/<claimset>.claimset.json`, optionally followed by `#C<n>`. When the file lies in a `claimset/` folder, the named file exists there and holds the named claim. Published files contain none: the platform replaces them with global IDs.

### 10.15 Rules added in v0.20 (errors: file rejected)

58. `from_exploration` in `exploration.hypotheses` or in `exploration.covers.lab.hypotheses`, if present, is an integer from 0 to that object's `total`. (v0.48: From v0.48 `total` is not written (rule 118): `from_exploration` is at most the sum of the other hypothesis counts.)

### 10.16 Rules added in v0.21 (errors: file rejected)

59. Review-comment references are global IDs `<claimset ID>@v<n>/RV<k>.c<m>`: each entry of a claim's `test.addresses` and of an operation's `addresses` in `entry.changes`. `entry.answers`, if present, is a response ID `<entry.id>@v<entry.version>/RP<k>`.

### 10.17 Rules added in v0.22 (errors: file rejected)

60. A claim that is not an assumption has a `novelty`; an assumption claim (support of kind `assumption`) has none. The value `new` of earlier versions is `no_prior_found`. (v0.48: From v0.48 a claim related to another work by `contradicts`, `fails_to_replicate`, `replicates` or `extends` gets its `novelty` from the platform (§3.7); the others give `no_prior_found` or another value the relations do not determine.)

### 10.18 Rules added in v0.23 (errors: file rejected)

61. (Revised in v0.30 and v0.34.) Every evidence object whose profile is not `formal` has a `setup`, with only the keys `studied`, `cases`, `procedure`, `lens` and `context`, each a non-empty list of IDs of definitions, at least one key present; formal evidence has no `setup`.

### 10.19 Rules added in v0.24 (errors: file rejected)

62. Each open question has an `id` `O<n>`, a non-empty `question` that follows the text rules, and only the fields of §3.14; its `claims`, if present, resolve to claims.

### 10.20 Rules added in v0.30 (errors: file rejected)

63. Every definition has a `kind`, one of the values of §3.2. (Revised in v0.34: required of every definition, not only those named in a setup or a claim's `about`.)
64. `about`: every principal claim has one; no assumption claim has one. It has `subject` and `relation`, each a non-empty string, and `conditions`, a list (possibly empty); `object` and `comparator` are present, each `null` or a slot value; `object` may instead be a non-empty list of IDs of definitions of kind `variable` (`measure` until v0.31). A slot value is a non-empty string: when it has the form of a definition ID (`D` followed by digits) it resolves to a definition, and that definition is marked in the claim's statement (`[[Dn:…]]`). `relation` is text, never an ID.

### 10.21 Rules added in v0.31 (errors: file rejected)

65. A definition's `members`, if present, is a non-empty list of IDs of other definitions, each of the same `kind` as the definition, which has one; no definition is a member of itself, directly or through other definitions' members.

### 10.22 Rules added in v0.32 (errors: file rejected)

66. Observations. Results appear in evidence of any profile except `formal`. Each result has an `id` and a `variable` (a non-empty string; `quantity` is not used) and a `value` that is a number, a non-empty string, a boolean, an excerpt with a non-empty `text` and `locator` and only the fields of §3.4, or (from v0.39) a limit (`bound` `upper` or `lower`, a number `limit`, optional `level` between 0 and 1, no other fields) or a range (numbers `min` ≤ `max`, optional `level` between 0 and 1, no other fields). Every string of the form of a definition ID in a result's or table's `variable`, `conditions` (keys and values), `row_labels`, `columns` and row labels resolves to a definition; a `variable` that names a definition names one of kind `variable` or `concept`, or a group of them; a condition or row label whose dimension is a group is one of its members or (from v0.39) a definition of the group's kind, a control or baseline compared with them; `read_from`, if present, names an artefact of kind `figure` or `recording` and has a `precision`. Evidence of profile `qual` has no `exemplars`.
67. Artefacts and figures. A `figure` has a `function`; `shows`, if present, is a list of references that resolve as in rule 38, given only for a `data_plot`; `encoding`, if present, has only the keys of §3.6; a support entry's `artefacts` names no figure of function `diagram`. `columns`, if present, is a list of `{name, variable, dimension, unit}` with a non-empty `name` and exactly one of `variable` and `dimension`, each resolving as in rule 66 when it is a definition ID. (v0.48: From v0.48 `shows` names no result whose `read_from` names the figure: the figure shows it already, §3.6.)
68. Definitions. A definition's `kind` is not `measure` (renamed `variable` in v0.32); `part_of` and `broader`, if present, are non-empty lists of IDs of other definitions, and neither link forms a cycle (no term is part of, or a kind of, itself, directly or through others); a definition with `broader` has the kind of each broader definition that has one; its `identifiers`, if present, is a list of compact identifiers `prefix:local`, the prefix of lower-case letters, digits, dots, hyphens and underscores, starting with a letter. A target with `id_type: curie` has the same form.
69. Declarations. `study.declarations`, if present, has only `funding`, `competing_interests`, `ethics` and `consent`; each funding entry has a non-empty `funder`; each ethics entry has a non-empty `body` and a `decision` from the list of §3.1; `competing_interests` and `consent` are non-empty text. (Revised in v0.39: a funding entry has only `funder`, `funder_id`, `award`, `kind` and `role`; `kind`, if present, is `grant` or `in_kind`; `role`, if present, is non-empty text.)
70. Package. When the claimset is validated as part of a package (§2.5): every artefact whose `uri` is a relative path names a file of the package, its `version` is `sha256:` followed by that file's checksum, and the file is in the package's manifest with the same checksum. When it is submitted alone, outside a package, no artefact has a relative `uri` (checked where a file is submitted: by the platform and `claimset submit`; `claimset validate` of a file beside its files does not check it). A published file has no relative `uri`. (Amended 2026-11-11: a claimset submitted alone.)

71. Relations within the claimset. A relation with `id_type: local` has a `target` that is the ID of another claim of this claimset and a `type` from `supports`, `contradicts`, `refines`, `explains`, `qualifies` and (from v0.39) `disputes_evidence`; the relations `explains` among the claimset's claims form no cycle; a claim does not both `explains` a claim and list it in `depends_on`.
72. Derived evidence. Each entry of an evidence object's `derived_from` names another evidence object of this claimset and has a `how` from the list of §3.4; `derived_from` forms no cycle.
73. Assumptions of a term. A definition's `assumptions`, if present, is a non-empty list of IDs of assumption claims (support of kind `assumption`).
74. Contrasts. A `comparator` in an observation's conditions (of a result, a table, a row label or a column) is a definition ID or text; when it is a definition ID and another condition of the observation has a value that is a member of a group, the comparator is a member of the same group.

### 10.23 Rules added in v0.34 (errors: file rejected)

75. Availability. Every evidence object and every artefact has an `availability` with a `level` from §3.10.

### 10.24 Rules added in v0.35 (errors: file rejected)

76. Claimset identifiers. `entry.id`, where present, is a claimset identifier: `doi:` followed by a DOI prefix (`10.` and four to nine digits) and `/claimset.<year>.<number>`, or `entrylib:<year>.<number>`; `<year>` is four digits and `<number>` at least six. A `target` with `id_type: claimset` is a claimset identifier, optionally followed by `@v<n>` (n ≥ 1) and then optionally by `#` and a local ID.
77. Package limits. A package (§2.5) keeps within the limits of §2.5: the number of files, the size of each file and of the payload, the form of every path, the manifest listing exactly the files of `data/`, and the file types. A zip is checked before it is unpacked: its entries' sizes and paths, and that it holds no links.
78. Excerpt locators. A structured excerpt `locator` has only `artefact`, `start`, `end` and `lab_event`; `artefact` resolves to an artefact; `start` and `end` are integers with 0 ≤ `start` < `end`; `lab_event`, if present, is a lab record event ID (`CD3`, `AC2.CD3`, `0000-0002-1825-0097.CD3`; §3.4, `lab_runs`). When the claimset is validated as part of a package and the artefact is a packaged text file, the excerpt's `text` is that file's characters `start` to `end`.

### 10.25 Rules added in v0.37 (errors: file rejected)

79. Specification version. `schema_version` names a version of this specification from the baseline (v0.39) to the validator's own (§2.6). A file following an earlier version is refused, and `claimset migrate` brings it to the current one. A file following a later version is refused because its rules are not known to the validator: the file may be valid, and a current validator can check it.

### 10.26 Rules added in v0.38 (errors: file rejected)

80. Extensions (§2.7). `extensions`, if present, is an object whose keys are extension names (lower-case letters, digits and hyphens, starting with a letter) and whose values are versions (`<major>.<minor>`). Each declared extension, at the version declared, is known to the validator; one that is not is refused with a message saying that the validator does not know it, and that a current validator may. `ext` appears only on the objects listed in §2.7, is an object, and each of its keys is a declared extension whose specification allows it on that object; each block is an object. The rules of each extension apply to its blocks.

### 10.27 Rules added in v0.39 (errors: file rejected)

81. Plans of confirmatory tests. A claim with `planning` `confirmatory` or `confirmatory_with_deviations` has `hypothesis`, and its `test` names the plan: `lab_plan` or `registration`, or both. `test.registration`, if present, is the ID of an entry in `references`. `planned_at_anchor: registry` ⇒ `test.registration` present. (v0.48: From v0.48 the claim is confirmatory because it has a `test` (§2.2), and a test that names no plan is refused (rule 117).)

82. Intervals and uncertainty (§3.4). An `interval` of a result or of an evidence object's estimate has only `level`, `lower`, `upper` and `kind`; `lower` and `upper` are numbers with `lower` ≤ `upper`; `level`, if present, is a number between 0 and 1; `kind`, if present, is `confidence`, `credible` or `prediction`. `uncertainty`, if present, is a non-empty list of components, each with a `kind` from §3.4 and either `value` or both `plus` and `minus`, all non-negative numbers; `level`, if present, is between 0 and 1; `label`, if present, is non-empty text; two components of the same kind have different labels; no other fields. An interval or uncertainty is given only with a numeric value. A table column's condition `uncertainty` is a kind from §3.4.

83. Locations and constructs (§3.2). `location`, if present, is on a definition of kind `setting` and is a non-empty list of points with only `latitude` (a number from -90 to 90), `longitude` (a number from -180 to 180) and an optional non-empty `label`. `measures`, if present, is on a definition of kind `variable` and is a non-empty list of IDs of definitions of kind `concept`.

84. `novelty: not_applicable` only on claims whose `role` is not `principal`.

85. `study.collaborations`, if present, is a non-empty list; each entry has a non-empty `name` and optionally `identifiers`, a non-empty list of compact identifiers; no other fields.

86. Types. Every field has the type this specification gives it: one ID or a piece of text is a string, a list is a list, an object an object. A value of another type is an error under the rule of its field and, where no rule names that field's type, under this rule. This rule states what every version assumed, and applies to files of every version (the errata of v0.38 say so).

87. Statistics (§3.4). `statistic`, if present on a result, a table column object or a table row, is a name from the list in §3.4, or an object whose `name` is one and whose other fields are only the parameters that name takes: on `mean`, `kind` (one of the list in §3.4) and, with kind `trimmed` or `winsorised`, `trim`, a number above 0 and below 0.5; on `quantile` and `expectile`, `probability`, required, a number above 0 and below 1; on `moment`, `order`, required, a whole number of at least 1, and `central`, a boolean; on `kurtosis`, `excess`, a boolean; on any name, `label`, non-empty text, required on `other`. No cell of a table has a statistic from both its row and its column. `approximate`, if present, is `true`. (Revised on 2026-11-09: names grouped and added, families with parameters, statistics on rows.)

88. Units and targets (§3.2). `unit`, if present, is on a definition of kind `variable` or `setting` and is non-empty text. `targets`, if present, is on a definition of kind `intervention` and is a non-empty list of IDs of definitions of kind `substance`, `organism`, `biological_material`, `entity` or `process`.

89. Observation evidence (§3.4). Evidence of profile `observation` has `records`, a non-empty list; each record has a `kind` from the list in §3.4 and only `kind`, `artefact` (the ID of an artefact) and `description` (non-empty text). Evidence of other profiles has no `records`.

### 10.28 Rules added in v0.40 (errors: file rejected)

90. Highlights (§3.1). `study.highlights`, if present, is a list of one to five distinct IDs, each the ID of a claim listed in `study.contributions` or of a definition without `source`.

### 10.29 Rules added in v0.41 (errors: file rejected)

91. Quantities bind (§3.3.3). For a claim whose `test` has `verdict: computed`, each quantity (other than a count of the qualitative extension) binds exactly one observation of the evidence objects the claim's support names: a result entry, or a table cell with its table's, row's and column's conditions, whose variable is the quantity's, whose conditions include every condition the quantity gives, and whose statistic is the quantity's `statistic` when it gives one; the observation has a number at the quantity's `field`; `statistic`, if given, is a statistic of §3.4. A quantity may bind nothing, or an observation without that number, only when `hypothesis.outcome` is `inconclusive` (warning 41).

92. Outcome of a computed test (§3.3.3). When every quantity of a computed test binds, its `supported` and `not_supported` rules, evaluated on the bound values and the numeric parameters, give `hypothesis.outcome`: `supported` when only `supported` holds, `not_supported` when only `not_supported` holds, `inconclusive` when both or neither hold. Rules that cannot be evaluated are an error under this rule.
93. An agent's `label` (§3.11) is a string of 1 to 60 characters; only agents have one.
94. `study.summary` (§3.1), when present, is a string with text.

### 10.30 Rules added in v0.42 (errors: file rejected)

95. Planned estimates (§3.3.3). A claim with `planning: planned_estimate` has `estimate` and `planned_at_anchor`, and `planned_at` unless `planned_at_anchor` is `registry` and `estimate.registration` names the registration; it has no `hypothesis` and no `test`. `estimate` is an object with only `estimands`, `not_obtained`, `runs`, `lab_plan`, `registration` and `flags`: `estimands` is a non-empty object; it names its plan by `lab_plan` or `registration` (the ID of an entry in `references`), or both; `runs`, if present, is a positive integer; `flags`, if present, is a list of test flags (§3.3.3); `not_obtained`, if present, is a list of names of its estimands. A claim with `estimate` has `planning: planned_estimate`. (v0.48: From v0.48 the claim is a planned estimate because it has an `estimate` (§2.2), and a claim gives a test or an estimate, not both (rule 117).)

96. Estimands bind (§3.3.3). Each estimand of a planned estimate is an object with a `variable` and optionally `conditions`, `statistic`, `field`, `run` and (from v0.44) `table` (a boolean), as a test's quantity, and binds exactly one observation of the evidence objects the claim's support names, with a number at its `field`, as rule 91 says of quantities; a table estimand (`table: true`) binds at least one, each with a number at its `field`; an estimand listed in `not_obtained` binds none. (Revised in v0.44.)
97. `study.published_as` (§3.1) appears only in native claimsets; it is an object whose `id_type` is one of `doi`, `arxiv`, `handle`, `pmid`, `isbn`, `url` and whose `id` is a string with text; `version`, when present, is a string.
98. `novelty: synthesis` (from v0.43): the claim has `cited` support, or depends (`depends_on`) on a claim labelled `synthesis` or with `cited` support (§3.7), or, from v0.48, on a cited claim (§3.15).
99. `study.exploration.not_claimed` (§3.1.1), when present, is a list of objects, each with a non-empty `lab_event` and `lab_plan`, an `outcome` (`supported`, `not_supported` or `inconclusive`; for `because: defective` it may be absent), a `because` (`reworded`, `revised`, `abandoned`, `defective` or, as amended on 2026-12-10, `moved`), a non-empty `why`, `into` the ID of a claim of the file when `because` is `reworded` or `defective`, optionally when it is `revised`, and never when it is `abandoned`; when it is `moved`, `into` the versioned global ID of a claim of another entry, which rule 124 asks to be listed in `cited_claims`; and, when present, `runs` a list of non-empty strings; `statement`, when present, is non-empty text on one line of at most 200 characters, with no term marks (`[[D4:…]]`). (Amended on 2026-11-17 and 2026-11-20.) (v0.48: From v0.48 an entry names its plan by `plan`, an item of `plans`, in place of `lab_plan` (rule 127); this rule checks it as read with its plan's `lab_plan`.)
100. Corrections to the published paper (§3.1, from v0.44). `study.published_as.corrections`, when present, is a list; each entry is an object whose `kind` is `misprint` or `correction`; whose `field`, `where`, `printed`, `recorded` and `reason` are non-empty strings; whose `field` begins with the ID of an object in the file; and whose `found_by`, when present, is the ID of a contributor. (v0.48: From v0.48 `published_as.corrections` is not written (rule 118): the corrections are `study.corrections` (rule 119). This rule checks files of earlier versions.)
101. A claim's `name` (§3.3), when present, is a non-empty string on one line, of at most 100 characters; no two claims of the file have the same name, compared without regard to case and to spaces at its ends. (From v0.44 as amended on 2026-11-17, as rules 102 to 104.)
102. A claim's `summary` (§3.3), when present, is a string with text.
103. A definition's `symbol` (§3.2), when present, is a string that holds one inline formula, `$…$`, and nothing else.
104. `results` in a relation (§3.7) appears only where the relation's `id_type` is `local`. It is a non-empty list of strings, each of which resolves, as a support entry's `results` do (rule 38), to a result, a table, a table row or rows of a bulk data artefact of evidence that a support entry of the same claim points to.
105. `study.sections` (§3.1), when present, is a non-empty list of objects with the fields `title` and `claims` and no others. `title` is a non-empty string on one line, of at most 80 characters; no two sections of the file have the same title, compared without regard to case and to spaces. `claims` is a non-empty list of IDs of claims of the file that are not assumptions; no claim is in two sections. (From v0.44 as amended on 2026-11-18.)
106. Tables held in a file (§3.4). A table has `rows` or `rows_file`, not both. `rows_file` is the ID of an artefact of kind `data` whose `uri` is a relative path ending in `.csv` (in a published file, the `https` location the platform stored it at, ending in `.csv`; erratum of 2026-11-20), and comes with `n_rows`, a positive integer; `n_rows` appears only with `rows_file`. Where the file is at hand (in a package, or beside the claimset file), it has a header line and `n_rows` further lines, each with one field per row label and per column, and each field a value or empty. A test's quantity, and an estimand that is not a table estimand, does not bind a cell of a table held in a file (rules 91 and 96), in files before v0.51 (§10.33). (From v0.44 as amended on 2026-11-20.)
107. `entry.based_on` (§3.1, §9; from v0.44 as amended on 2026-11-21), when present, is a string `<entry.id>@v<n>`: the file's own `entry.id`, then `@v` and a version number n ≥ 1. It appears only in a correction or revision submission (with `entry.id`), or in a published file, where n is below `entry.version`. (v0.48: From v0.48 `based_on` appears only in a correction submission (with `correction_reason`): a revision names the version it is built from in its response's `revises.version`, and a published file in `previous_version`.)
108. A definition's `tables` (§3.2), when present, is a non-empty list of objects with the fields `description`, `columns` and `rows` and no others. `description` is a string with text; `columns` is a non-empty list of strings with text; `rows` is a non-empty list, each row a list of strings with as many entries as `columns` has. A term mark (`[[D4:…]]`) in a table names a definition of the file, as in a definition's text (rule 1). (From v0.44 as amended on 2026-11-23.)
109. A definition's `short` (§3.2, from v0.45), when present, is a non-empty string on one line of at most 30 characters, plain text with no formula (no `$`).
110. A claim whose `role` is `principal` has `planning` (§3.3.3, from v0.46); from v0.50, unless it is formal, or interpretive with no test or estimate. (v0.48: From v0.48 `planning` and `role` are platform-assigned (§2.2): a file of v0.48 meets this rule by construction.)
111. A claim's `planning_changed` (§3.3.3, from v0.46), when present, is an object with the fields `from` and `reason` and no others: `from` is a value of `planning` other than the claim's own `planning`, and `reason` a string with text.
112. A claim's `exploration` (§3.3.3, from v0.46), when present, is on a claim whose `planning` is `exploratory`; it is an object with exactly one of `lab_plan` (a lab-record plan's ID, as `test.lab_plan`) and `registration` (the ID of an item of `references`), and no other field; and the claim has `planned_at` and `planned_at_anchor`. (v0.48: From v0.48 `planning` is platform-assigned: a claim with `exploration` and no `test` or `estimate` is exploratory.)
113. The study and the entry (§3.1, from v0.47). The file has a top-level `study`, an object, and no `paper`; `entry`, when present, is an object. `entry` holds only the fields of the entry table of §3.1 (`id`, `version`, `previous_version`, `changes`, `answers`, `correction_reason`, `based_on`, `status`, `status_notice`, `date`), and `study` holds none of them. A file of v0.46 or earlier has `paper` instead, checked by its own version's rules (§2.6).
114. Withdrawn before release. (A claim's `stage`, in drafts of v0.48: the stage is recorded once, for its question, in `exploration.stages`.)
115. A hypothesis's `basis` (§3.3.3, from v0.48), when present, is an object with the field `kind` and optionally `ref` and `text`, and no others. `kind` is one of `literature`, `theory`, `supervisor`, `brief`, `review`, `exploration`, `other`; `ref` and `text`, when present, are non-empty strings; a basis of kind `other` has `text`; a basis of kind `review` has no `ref` (the comment is the test's `addresses`).
116. `study.exploration.stages` (§3.1.1, from v0.48), when present, is a non-empty list of objects with the fields `question`, `stage`, `since` and `since_anchor`, and no others. `question` is a non-empty string, and no question is listed twice; `stage` is `exploration` or `confirmation`; `since` is a date and time (ISO 8601); `since_anchor` is one of the values of `planned_at_anchor`, and is required when `stage` is `confirmation`. An entry of a question of a lab record begun before lab record v0.25 gives only `question` (it has no stage); `since` is then absent, and `stage` and `since` are required whenever one of `stage`, `since` and `since_anchor` is given.

### 10.31 Rules added in v0.48 (errors: file rejected)

117. Tests and plans (§3.3.3). A claim's `test` names the plan it was fixed in: `lab_plan` or `registration`, or both. A claim gives `test` or `estimate`, not both. `planned_at` and `planned_at_anchor` appear only on a claim with `test`, `estimate` or `exploration`. From v0.48 these hold of the claim as read with its plan (rule 128).
118. Fields removed in v0.48 are absent, each fact being written once (§2.2, *Derived values*): `study.exploration.hypotheses.total`, `study.exploration.tests`, `study.exploration.runs.total`, `study.exploration.questions` when `stages` is present, `study.exploration.covers.questions`, the `total` of `study.exploration.covers.lab.hypotheses` and `.tests`; `study.converted_from.converter`; `study.converted_from.corrections` and `study.published_as.corrections`; a claim's `test.verdict`; an evidence object's `preregistered`, and a `quant` evidence object's `estimand`, `estimate`, `interval` and `uncertainty`; an artefact's `underlying_data`. `claimset migrate` converts each.
119. Corrections of a source (§3.1). `study.corrections`, when present, is a non-empty list, in a converted claimset or one with `study.published_as`; each entry is an object with only `kind`, `field`, `where`, `printed`, `recorded`, `reason` and `found_by`; `kind` is `misprint` or `correction`, and `misprint` in a converted claimset; `field`, `where`, `printed`, `recorded` and `reason` are non-empty strings; `field` begins with the ID of an object in the file and, in a converted claimset, gives a field path (`C28.statement`); a corrected claim field is not also marked `inferred` in `field_provenance` (the correction says so); `found_by`, when present, is the ID of a contributor.
120. Units (§3.2, §3.4). A result (an observation included), table column or artefact column whose variable is a definition with a `unit` does not give the same unit again.
121. A `manuscript` artefact is an unpublished version of the work (§3.6): its `uri` does not name a published paper (a DOI, an arXiv identifier or their resolver addresses). The published paper is named in `study.published_as`. (In place of warning 49.)
122. Cited claims (§3.15). `cited_claims`, when present, is a non-empty list of objects with the field `target` and optionally `name` and `statement`, and no others. `target` is the versioned global ID of a claim of an entry: a claimset identifier (§7), `@v` and a version number, `#C` and a number (`entrylib:2026.000013@v6#C4`); an ID without its version is refused. No two entries have the same target. `name` and `statement`, when present, are non-empty strings; in a published file `statement` is present, and `name` too when the cited claim has one (many claims have none, and then neither has its cited copy).
123. Cited definitions (§3.15). `cited_definitions`, when present, is a non-empty list of objects with the field `target` and optionally `term`, `definition`, `symbol` and `short`, and no others. `target` is the versioned global ID of a definition of an entry (`entrylib:2026.000013@v6#D5`), never one without its version, and no two entries have the same target. `term` and `definition`, when present, are non-empty strings, and in a published file both are present; `symbol` and `short`, when present, have the forms of rules 103 and 109.
124. Naming cited items (§3.15). An item of `depends_on` that is not a claim of the file is the target of a cited claim; one that names a claim of an entry without its version is refused. A hypothesis's `basis.ref` that is a global claim ID of an entry is the target of a cited claim. So is the `into` of an entry of `study.exploration.not_claimed` whose `because` is `moved` (as amended on 2026-12-10). A term marker with a global ID (`[[2026.000013@v6#D5:weight]]`) names a cited definition: the marker's ID, with the target's prefix, is the target of one. A slot of `about` that is the target of a cited definition is marked in the claim's statement.
125. A claim of an entry is not `cited` support (§4, from v0.48): no `cited` support entry has a `target` that is a global claim ID of an entry (`#C` and a number), or points to a reference whose `target` is one. The claim names it in `depends_on`, as a cited claim; `claimset migrate` converts a file of v0.47.
126. Plans (§3.3.3, *Plans*; from v0.48). `plans`, when present, is a list of objects, each with only `id`, `planned_at`, `planned_at_anchor`, `ext` (from v0.49, §2.7) and exactly one of `test`, `estimate` and `exploration`, an object. `id` is `G` followed by a number, unique among the plans; `planned_at`, when present, is an ISO 8601 date and time; `planned_at_anchor` is a value of §3.3.3. A `test` has only `framework`, `parameters`, `quantities`, `supported`, `not_supported`, `runs`, `lab_plan`, `registration`, `addresses` and `flags`. No two plans name the same `lab_plan`. The rest of what a body gives (the plan it names, its fields, its values) is checked of the claims that name the plan, as their own (rules 47, 81, 95, 112 and 117; rule 128), and of an entry of `not_claimed` by rule 127.
127. Claims and their plans (§3.3.3, *Plans*; from v0.48). A claim's `plan`, when present, is the ID of an item of `plans`. Every plan is named by a claim's `plan` or by an entry of `study.exploration.not_claimed`, whose `plan` names an item of `plans` whose body is a `test` or an `estimate` and gives `lab_plan`. A claim's `rules`, when present, is an object with only `framework`, `parameters`, `supported` and `not_supported`, `supported` and `not_supported` among them, on a claim whose plan's body is a `test`; it repeats no value of that test (its `framework`, or a parameter with the same value). When one claim of a plan gives `rules`, every claim of the plan gives them, and the plan's `test` gives no `supported` and no `not_supported`.
128. A claim of v0.48 or later gives no `test`, `estimate`, `exploration`, `planned_at` or `planned_at_anchor` (§3.3.3, *Plans*), and an entry of `study.exploration.not_claimed` gives no `lab_plan`: its plan holds them. The rules on a claim's test, estimate and exploration (rules 43, 47, 81, 91, 92, 95, 96, 112 and 117) check the claim as read with its plan: its plan's body as its own, with its `rules`, and its plan's `planned_at` and `planned_at_anchor`. `claimset migrate` converts a file of v0.47.

### 10.32 Rules added in v0.49 (errors: file rejected)

129. Retired versions of extensions (§2.7, from v0.49). A file of v0.49 or later declares no version of an extension that the registry (`spec/extensions/README.md`) retires for files of its version or earlier: the review and qualitative extensions at version 0.2 or later, not 0.1. The validator refuses a retired version with a message naming the version to declare and `claimset migrate`, which converts the blocks; it does not check the blocks of a retired version.
130. An evidence object's `name` (§3.4), when present, is a non-empty string on one line, of at most 100 characters; no two evidence objects of the file have the same name, compared without regard to case and to spaces at its ends. (From v0.50 as amended on 2026-12-10.)

In files of v0.49 rule 80 lets a plan and a support entry carry `ext` (§2.7), and rule 126 lets a plan give `ext`.

### 10.33 Rules added in v0.51 (errors: file rejected)

131. Results that a table can hold (§3.4, *Tables are the standard form*). An evidence object has at most five result entries that a table can hold: entries whose value is a number, a category or a boolean, with no `read_from` and no `ext`, whose `interval`, if any, gives its `level` and `kind`, and whose `uncertainty`, if any, has at most one component of each kind, each `{kind, value}` without `label` or `level`. More are recorded as one or more tables, their intervals, `n` and uncertainties in columns with `field` (rule 133).
132. Long tables are held in a file (§3.4, *Tables held in a file*). A table that gives `rows` has at most ten rows, unless a cell or a row label is an object (an excerpt, a limit or a range). A table of more rows gives `rows_file` and `n_rows` (rule 106).
133. Parts of an observation in a table (§3.4). A column's `field`, when present, is `interval.lower`, `interval.upper`, `n` or `uncertainty.<kind>` with a kind of §3.4; the table has a value column with the same variable, conditions and statistic and no `field`, and no two columns of one value column have the same `field`. A value column with columns of field `interval.lower` and `interval.upper` gives `interval`, `{level, kind}`, `level` a number between 0 and 1 and `kind` one of `confidence`, `credible`, `prediction`; `interval` appears only on such a column. A column's conditions do not have the key `uncertainty` (before v0.51 the way to hold an uncertainty; `claimset migrate` converts it).

134. Alternatives (§3.3, from v0.51 as amended on 2026-12-19). A claim's `alternatives`, when present, is a non-empty list of objects with the fields `option` and `reason`, both non-empty strings, and no others; no two give the same `option`.
135. Prescriptive claims (§3.3.1, from v0.51 as amended on 2026-12-19). A claim of type `prescriptive` has no `test`, `estimate`, `hypothesis`, `plan` or `rules`.
136. Randomness (§3.4, from v0.51 as amended on 2026-12-20). An evidence object's `randomness`, when present, is `repetitions` or `test_cases`, and the evidence has profile `simulation`.

In files of v0.51 rules 91 and 96 let a test's quantity, and an estimand that is not a table estimand, bind a cell of a table held in a file (§3.4): where the file is at hand it is bound and checked as an inline cell is; where it is not, the binding is not checked.

### 10.4 Warnings (file accepted, warning recorded)

1. A `recommended` field in §3.11 or §3.12 is missing. (v0.48: a model's `weights` is platform-assigned, §2.2, and is not asked.)
2. An agent's `record_source` is absent or `self_reported`.
3. `study.contribution_record` is `partial` or `unknown`.
4. `autonomy: human_supervised` without a `supervisor`, or `autonomy: human_assisted` without a human `contributor`.
5. No `study.classification.keywords` in a submission.
6. Three or more claims share an identical `scope` object (often a sign of scope copied by section; check each claim).
7. `novelty: extension` without an `extends` relation.
8. Quant, observation (from v0.39) or simulation evidence with neither `estimate`, `results` nor `tables`.
9. An artefact without `licence`, unless it names the cited work it is taken from (`reference`) and is not a file of the submission package (§2.5). (Revised in v0.33.)
10. An agent contributor that is not an `author` has the AI task `writing`; agents that produced the claimset's content are authors.
11. A check was made by an agent that runs on the same model as an `author` agent.
12. A number in a claim's statement cannot be matched to the results the claim cites, at the precision stated (heuristic; a percentage matches a value given as a fraction, 0.767, or in percent, 76.7). Applies to cited result entries; cited tables and rows are not checked.
13. `planning: exploratory` on a principal claim: exploratory findings can be principal, but readers should be told so in the claim's assessment rationale. Given only when no assessment's rationale says `exploratory` (erratum of 2026-11-12). (Dropped in v0.48: the reading view gives a claim's planning first, §2.3. Files of earlier versions keep it.)
14. `id_type: reference` in a native claimset: give the cited work's identifier. Not given for an unpublished work, whose text says "Unpublished" (§3.13; as amended on 2026-12-10).
15. A `supporting` claim that no principal claim rests on, directly or through other claims (by `depends_on` or `assumptions`, including the assumptions of the evidence a principal claim cites and the assumptions it inherits from the terms it rests on, §3.2 *Assumptions of a term*): link it to the claim that rests on it, or make it `secondary`. (Revised in v0.32 and v0.33.)
16. A principal or supporting claim rests on a `secondary` claim (by `depends_on` or `assumptions`): a claim that a contribution rests on is `supporting`.
17. A number in the statement of a claim with `empirical_quant`, `empirical_obs` (from v0.39) or `simulation` support matches, at the precision stated, no value in: the results (value, interval, uncertainty, conditions) and tables (conditions, cells, row labels) of the evidence the claim cites; that evidence's `estimate`, `interval`, `uncertainty` and `n`; the claim's `test.parameters` and `scope`; the definitions its statement references. Evidence descriptions do not count. Numbers inside LaTeX, `[[D…]]` markers and model notation (`ETS(A,N,A)`, `AR(1)`), and numbers of sections, tables, figures, equations and theorems, are ignored, as are words that mix letters and digits, alone or joined by hyphens (`M4`, `GPT-4o`, `claimset-haiku-2`; erratum of 2026-11-12); a number in scientific notation (`1e-5`) is a number. The reverse of warning 12: a number a statement reports is a recorded result, or a setting in the scope.
18. Two evidence objects have the same `execution.code_version` and the same results (quantity, value and conditions): one computation recorded twice. Record it once and cite it from every claim it supports.
19. `novelty: no_prior_found` on a claim whose only support is `consensus`: if established knowledge already shows the claim, the claim is known (cite it, or relate to it); if it is not, give the support that shows it. (Revised in v0.22.)
20. In a native claimset, a principal claim lists a limitation with `impact: could_reverse` and `mitigation: none`, and its author assessment neither has strength `low` or `very_low` nor names that limitation by ID in its rationale: say how the risk was weighed, or lower the strength.
21. A public artefact's `uri` is on a git host and contains no full (40-hexadecimal-digit) commit hash: a branch or tag link can change what it shows.
22. A statement shows a sign of holding more than one claim (§8 rule 1): a semicolon, a word of contrast, addition or explanation, a side clause with `, which`, a parenthesis holding `and`, `also` or `is`/`are`, a recommendation added to a finding (a recommending word with another of these signs, with a colon after it introducing its reason, or with `, so` joining a finding to it; erratum of 2026-11-13), or results cited from more than one evidence object. Check it: if one part could be true and another false, split it into claims, each self-contained. A comparison that states where a method is better and where it is not stays one claim.
23. A claim that is not principal, has no warrant and is not formal, whose only support is `argument`, `consensus`, `expert_judgement` or `unstated`, and on which no claim rests (by `depends_on` or `assumptions`): the claimset neither shows nor uses it (§8 rule 9). Support it and link it, record it as an open question, or leave it out; in a converted claimset, check that the source's argument uses it. The message names rhetorical wording when the statement has some: importance framing ("crucial", "paramount"), promise ("promising", "paves the way"), sweeping generalisation ("always", "it is well known"), speculation ("may", "could"). The wording alone never raises the warning.
24. The statement of a claim with `empirical_quant`, `empirical_obs` (from v0.39) or `simulation` support repeats three or more values of the result tables it cites (§3.4, *Tables and claims*): state the pattern the study concludes and cite the table or rows, repeating a value only when the conclusion turns on it; or, if the claim only retells the table, remove it and cite the table from the claims that use it. Numbers are found as for warning 17.
25. A `secondary` `descriptive` claim with `empirical_quant`, `empirical_obs` (from v0.39) or `simulation` support (a result, not a conclusion drawn from results) on which nothing rests: no claim depends on it or lists it in `assumptions`, no warrant names it as a premise, no open question concerns it, and it stands in no relation to another claim of the claimset (it neither `explains`, `qualifies`, `supports`, `contradicts` nor `refines` one, nor is the target of such a relation, §3.7). Keep it only if it states a loss, limit or null result of the study's own method; otherwise the result table of its evidence holds it (§3.3, *Secondary claims in converted claimsets*). (Revised in v0.33.)
26. A definition without `source` (a term of the study's own) is named in the statement of a `formal` claim and contains no mathematics (`$…$`): if it is the study's own method or model, give its defining equations (§3.2, *The study's own method or model*).
27. A supporting or secondary claim that is not an assumption has no `about` (§3.3.5). Also: a slot of `about` holds text that equals, ignoring case, the `term` of a definition in the file: give the definition's ID instead.
28. A definition is named in a claim's `about` and in no setup of the non-formal evidence that claim's support cites, although its kind is `method`, `intervention`, `population`, `data`, `design`, `variable`, `substance`, `organism`, `biological_material`, `entity` or `source` (a part of the study that the setup leaves out; the last five from v0.39). A definition counts as named when the setup names it, names a group it is a member of, or names every member of it (§3.2, *Groups*). (Revised in v0.31.) In v0.34 an evidence object without a setup is an error (rule 61).
29. A native claimset has no `declarations`, or its declarations leave out `funding` or `competing_interests`: ask the guarantor and record what they declare (an empty funding list and "None declared." are declarations).
30. A `data_plot` figure without `shows` or `underlying_data` (from v0.48, nor an observation read from it); a `specimen` from which no observation is read (`read_from`); or a result whose `variable` or a table column whose variable is text equal, ignoring case, to the `term` of a definition in the file (give the ID).
31. A converted claimset lies in a `claimset/` folder and its file is not named `<name>.claimset.json` with the name made from its source's identifier (§2.4). The message gives the name.
32. A `url` reference has no `archive_uri`, and an artefact naming it holds a captured copy (a page behind a sign-in, or not yet archived): the copy, with its hash, stands in for the archive; give `archive_uri` if the page can be archived.
33. An extension is declared in `extensions` and no object has a block of it (§2.7).
34. A claim with `planning: confirmatory_with_deviations` lists no limitation of category `deviation`: record each departure from the plan (§3.3.3).
35. In a native claimset, an interval without `kind`, or an uncertainty component of kind `unspecified`: say what the interval or the ± is (§3.4).
36. A registered test without `planned_at`: give the registration's date as the registry records it (§3.3.3).
37. A record of observation evidence without `artefact`: name the figure that shows it and, better, the original file (§3.4).
38. A statistic named `other`: check whether a name in the list fits with its parameters (a geometric mean is a `mean` of kind `geometric`, a percentile a `quantile`); the labels of `other` are gathered for the next version's list (§3.4).
39. A native submission without `study.highlights`: ask the guarantor which principal claims and which of the study's own terms a reader should take first, at most five (§3.1). Leave the field out only if the guarantor prefers none. (New in v0.40.)
40. An evidence object has more than eight result entries that share a variable, or more than eight that share a condition key: record them as a table, rows the compared units and columns the variables, and cite its rows (§3.4, *Tables are the standard form*). (New in v0.40, amended 2026-11-10.)
41. A quantity of a computed test whose outcome is `inconclusive` binds no observation of the evidence the claim's support names, or binds one without a number at its `field` (§3.3.3): an inconclusive outcome may rest on no value (a run that failed); if values were recorded, bind each quantity to its result entry or table cell. (New in v0.40, amended 2026-11-11, where it also covered what rule 91 makes an error from v0.41.)
42. (Files of v0.40 only.) The rules of a computed test, evaluated on the values its quantities bind, give another outcome than the claim's `hypothesis.outcome`. From v0.41 this is rule 92.
43. An agent's `name` ends in parentheses ("Claude Code (drafting agent)"): the name is the system's; what the agent did goes in `label` (§3.11).
44. A formula written in a sentence (`$…$` or `\(…\)`) shows more than 30 symbols (a LaTeX command counts as one; braces, `^`, `_`, spacing and layout commands as none): set it on a line of its own, `$$…$$` (§8 rule 6). In a sentence it cannot break across lines, and runs past a narrow screen.
45. `study.summary` has more than 250 words (§3.1): a reader outside the field reads it whole; the claims carry the detail. (Revised on 2026-11-17: 150 words before.)
46. A limitation restates the claimset's competing-interest declaration: it names a competing or conflicting interest, or at least half of its words (of four letters or more, and at least three) are the declaration's. A competing interest is declared, not listed as a limitation (§3.9). (Amended on 2026-11-12.)
47. A principal claim, neither `formal` nor an assumption, has no `scope`, or an empty one: say where it holds (§3.3). (Amended on 2026-11-12.)
48. No limitation affects a principal claim, neither `formal` nor an assumption, nor any claim it rests on through `depends_on` and `assumptions`: declare what could bias, reverse or limit it within its scope (§3.9). (Amended on 2026-11-12.)
49. A native claimset's `manuscript` artefact names a published paper (its `uri` is a DOI, an arXiv identifier or their resolver addresses) and `study.published_as` is absent (§3.1): give it, so that readers and platforms can tell a converted claimset from a draft. (From v0.48 an error, rule 121. Files of earlier versions keep the warning.)
50. A number in a claim's statement is written with thousands separators (`1,000`, `10 000`): write it as it is recorded (`1000`; §8 rule 10). From v0.44.
51. A native claimset with `study.published_as` lists an agent before one of the published paper's authors (a `guarantor` or `coauthor`): list the paper's authors first, in the order of its byline, then anyone else, agents last (§3.11). From v0.44.
52. A claim's `summary` has more than 50 words (§3.3): one or two plain sentences; the statement carries the detail. (From v0.44 as amended on 2026-11-17, as warning 53.)
53. Two definitions give the same `symbol` (§3.2): one symbol, one meaning. Give each quantity its own symbol, or define the term once.
54. The claimset cites no work: `references` is missing or empty (§3.13). A claimset places its findings in its field by citing the works they build on, test or depart from: at the least, the works that define the methods it uses and the results it tests. Relations to claimsets do not count, since a claimset is cited by its claims' global IDs in relations, not listed in `references`; when a study tests or extends a claimset, the works that claimset cites are where to start. From v0.44 as amended on 2026-11-17.
55. A submission proposes no subfield (`study.classification.subfield`, §3.1): choose the claimset's OpenAlex subfield from the list, tell the guarantor its name, and give its ID once they agree. (From v0.44 as amended on 2026-11-17, as warning 56.)
56. A submission's `study.classification.subfield` is not the ID of an OpenAlex subfield (§3.1): a platform cannot use it.
57. `study.sections` is given and a claim that is not an assumption is in no section (§3.1): place each claim in the section it belongs to. (From v0.44 as amended on 2026-11-18, as warning 58.)
58. A definition names, by `[[D4:term]]`, a definition listed after it (§3.2): list definitions in the order a reader needs them, what the claimset is about first and in full, a term built on another after it.
59. An entry of `study.exploration.not_claimed` without `statement` (§3.1.1): say in a few words what its verdict decided, so that a reader sees more than a lab ID. (From v0.44 as amended on 2026-11-20.)
60. A claimset without `summary` (§3.1): give the claimset in a few sentences of plain language, at most 250 words, for a reader outside its field. (From v0.44 as amended on 2026-11-20.)
61. Claims without `name` (§3.3), assumptions aside, listed in one warning: give each a name, what its statement says in a few words. (From v0.44 as amended on 2026-11-20.)
62. A correction or revision without `entry.based_on` (§9): give the global ID of the version it was made from, which must be the current version, so that it does not undo the versions published after it. (From v0.44 as amended on 2026-11-21.) (v0.48: From v0.48 a correction only: a revision's response names the version in `revises.version`.)
63. A text holds a `$` that opens or closes no formula (§8 rule 6): three or more in a row (`$$$`), or one left without its pair. A formula is `$…$` or `$$…$$`; a dollar sign in prose is written `\$`. (From v0.44 as amended on 2026-11-23.)
64. A text holds mathematics outside a formula (§8 rule 6): a LaTeX command (`\alpha`, `\hat{c}`), a subscript or superscript (`s_1`, `c_{h-j}`, `x^2`), a Unicode mathematical sign (`Σ`, `≤`, `²`, a combining hat; not the minus sign `−`, which a negative number in prose may carry), or a Greek letter standing alone as a symbol (`α = 0.6`). Write it in LaTeX inside `$…$` or `$$…$$`. Checked in the texts of warning 63 (except a proof step written as one bare formula, §3.4) and in a claim's `summary`, `about` and `scope`, the `notes` of its checks, the cells of a definition's `tables`, and the `printed`, `recorded` and `reason` of each correction to the published paper (`study.published_as.corrections`). Code is not mathematics: code spans and fenced blocks (`` `…` ``, three backticks) are not checked, and the operators of programming languages (`!=`, `>=`, `==`) are not warned wherever they stand. URLs and the text of term markers (`[[D2:…]]`, which is plain, §8 rule 5) are not checked either. (From v0.44 as amended on 2026-11-23.)
65. A text holds code written as prose (§8 rule 12): a call with empty brackets (`Arima()`), a call with a named argument (`adam(y, h = 12)`), a dotted call (`np.mean(x)`, `auto.arima(y)`), a namespace (`smooth::adam`), an R assignment (`x <- 1`), or a comparison or logical operator of code (`==`, `!=`, `&&`, `||`). Write it in backticks, or in a fenced block for several lines. Checked in the texts of warning 64 and in artefacts' `description`; code spans, fenced blocks, formulas, URLs and the text of term markers are not checked. (From v0.44 as amended on 2026-11-23.)
66. A citation marker (`[[B12:…]]`, §8 rule 14) names no reference of the file. Checked in the texts of warning 65. (From v0.44 as amended on 2026-11-23.)
67. A term or citation marker holds a formula, `[[D46:$I_n$]]` (§8 rule 5): its text is plain words; write the formula after the marker, `the [[D46:identity matrix]] $I_n$`. Checked in the texts of warning 65. (From v0.44 as amended on 2026-11-23.)
68. A text holds a control character other than a line break (§8 rule 6): a tab, form feed, backspace, carriage return or another character below U+0020, or one of U+007F to U+009F. Before letters it is usually a LaTeX command a JSON writer left with one backslash (`\frac` read as a form feed and "rac"): write the backslash twice in JSON. (From v0.44 as amended on 2026-11-27.)
69. Definitions that a table (its columns, conditions, row labels or cells), a result's variable or a condition names have terms longer than 30 characters, neither a `symbol` nor a `short` label, and a term the rules of §3.2 (*Shortening a term*) cannot bring to 30 characters (§3.2, from v0.45 as amended on 2026-11-29), listed in one warning: give each a `short` label, at most 30 characters, so that the key under a table names it briefly.
70. An evidence table, or a figure whose `function` is `data_plot` or `specimen`, that no claim cites: no claim's support names the table (`E2.T1`), one of its rows (`E2.T1.r3`) or its evidence object without naming results; for a figure, no claim's support names the figure or an observation it `shows` (from v0.48, or that is read from it) (§3.4, *Tables and claims*; from v0.45 as amended on 2026-11-30). Write the claim that says what the table or figure shows (its pattern, not its values), or move a file of values out of the evidence into an artefact.
71. A claim with `planning: planned_estimate` whose statement is still the draft that `claimset lab export` writes: it begins `Under plan PL…,` and names the estimands' variables as the plan wrote them (§3.3.3; from v0.45 as amended on 2026-11-30). Rewrite it as a sentence a reader understands alone, saying what the values show.
72. A result (an observation included), table column or artefact column gives a unit different from the `unit` of its variable's definition (§3.2, from v0.48): check that the value is in another unit, or remove the unit.
73. A cited claim or cited definition (§3.15, from v0.48) that the claimset names nowhere: no claim's `depends_on` or `basis.ref`, and no `moved` entry of `not_claimed`, names a cited claim, no marker or `about` slot names a cited definition. Name it where the claimset uses it, or leave it out.
74. A field of a claim's `scope` (§3.3.2, from v0.48), or an item of its `conditions` or `excludes`, whose text is the term or the `short` label of a definition that the claim's `about.conditions` names (compared trimmed and without regard to case; a cited definition's as well): the scope restates what `about` already says. Remove it from the scope, which records only what narrows the claim further.
75. A figure that a support entry names in `artefacts` and that plots nothing the entry cites: its `shows`, with the results read off it (§3.6), shares no observation with the entry's `results` (the same reference, a row of a table cited whole, the table of a row cited, or the evidence object), or, for an entry without `results`, names nothing of its evidence object (§4, from v0.49 as amended on 2026-12-09). The figure would be shown as support for what it does not plot: name the figure that shows the cited observations, or cite the observations the figure shows.
76. A figure named in the support `artefacts` of two or more claims (§3.6, *One figure per claim*; from v0.49 as amended on 2026-12-09). If the claims say the same thing, merge them; otherwise give each the figure of what it states, drawn from its own evidence.
77. A figure whose `function` is `data_plot` that no claim names in a support entry's `artefacts` (§3.6, *One figure per claim*; from v0.49 as amended on 2026-12-09): a claim's support cites it only through what it shows, or no claim cites it (warning 70). Name it in the support entry of the claim whose statement it plots, or, if it plots no claim's statement, leave it in the lab run's outputs.
78. A figure whose `description` names a lab-record ID (the prefix of a lab event type followed by a number, as `H3`, `RN10`, `PL2`, optionally after its log's prefix; not `Q` and `AR`, whose IDs read as a quarter, `Q1`, and an autoregressive order, `AR1`) or the ID of a claim of the file (`C4`), outside formulae (§3.6, *One figure per claim*; from v0.49 as amended on 2026-12-09). Describe what the figure plots in words; the support entry that names the figure ties it to its claim, and the evidence's `lab_runs` to the runs.
79. A claim's `name` begins with a label of a result's rank or place: `Theorem`, `Lemma`, `Corollary`, `Proposition` or `Conjecture`, whatever follows (`"Lemma 2"`, `"Theorem on bias"`); `Main result`, `Key result`, `Main theorem`; or `Claim` or `Result`, alone or followed by a number or a letter (`"Claim 2"`). Or its `statement` opens with such a label, possibly with a title in parentheses, followed by a full stop or a colon (`"Theorem 2. Let …"`). Name the claim by what it says (`"sMAPE targets a weighted median"`) and state it without the label: a result's rank is its role and what rests on it (§3.3). A result's own title is a name: `"Zorn's lemma"` does not begin with the word. (From v0.50.)
80. The claimset file is larger than 1 MB: more than 1,000,000 bytes written as compact JSON in UTF-8, without `entry.changes` (§2.5). Move long tables into files (§3.4, *Tables held in a file*), results into tables, and data a claim does not cite into data artefacts. (From v0.51.)

## 11. Platform dependencies

Platform functionality is specified in the platform requirements document. The file format depends on the platform for:

- **Identifiers and publication facts:** assigning the claimset's identifier at publication, a provisional identifier until the platform registers DOIs with DataCite (§7), and assigning version, dates and status (§2.2).
- **Guarantor consent:** a claimset is not published until every human guarantor has confirmed through their ORCID-linked account, and every organisation guarantor through an authorised account.
- **Classification:** assigning the OpenAlex topics, and the subfield when a submission proposes none (§3.1).
- **Derived data:** verifiability computation and recomputation, trust scores, claim weights, contradictions, replication status and assessments, stored outside the file.
- **Corrections:** computing the JSON Patch between versions.
- **Source status tracking:** for converted claimsets, the current status of the source is tracked and shown alongside the claimset's own status.
- **Conversion review and claiming:** sampled human review of conversions, and the process by which source authors review, endorse or claim the conversion of their work.
- **Content review:** AI review of each claim's scope against its statement, and independent re-derivation of formal claims; findings are returned to the submitting agent as warnings before publication and stored as platform assessments.
- **Relation resolution:** resolving relation targets to claimsets where they exist, and showing incoming relations (e.g. "contradicted by") on the targets.
- **Artefact archiving:** at publication, archiving each public artefact whose `uri` names a commit on a git host (in Software Heritage or a comparable archive) and recording its `archive_uri`, unless the file gives one.
- **Reference resolution:** resolving printed references (`id_type: reference`) to identifiers where one exists, stored as derived data.
- **Package storage:** storing the files of each submission package by checksum and assigning their permanent locations at publication (§2.5).
- **Independence of evidence:** following `derived_from`, so that results resting on the same data are not counted as independent in claim weights, replication status and syntheses.
- **Term links:** following `members`, `part_of` and `broader`, within a claimset and through the shared entities they resolve to, so that a search for a term also finds what is said about its members, parts and narrower terms, labelled as such.
- **Observation index:** every result, table cell and row of bulk data, with its variable, conditions and value resolved to shared entities, so that observations can be queried and compared across claimsets.
- **Entity resolution:** resolving definitions (by kind, term and `source`) and the text slots of `about` to shared entities across claimsets, so that the M3 monthly data, the MASE or role ambiguity is one entity whichever claimset names it; linking entities to external identifiers (data set and software DOIs, Wikidata, subject thesauri) where they exist. Stored as derived data, never written into the file. Search over claimsets and claims by the entities in their setups and in the slots of `about` depends on it.

## 12. Alignment with existing standards

- **Primary:** nanopublications. Each claim maps to a nanopublication (assertion = claim; provenance = support, evidence and assumptions; publication info = study, entry and contributors). Content-hash identifiers suit immutable versions. A claim's `about` gives the assertion its triple, subject, relation and object, with the comparator and conditions as qualifiers, in the statement model also used by Wikidata.
- **Study frames:** the roles of a setup (§3.4) correspond to PICO (population, intervention, comparator, outcome), used to specify trials and clinical questions, and to SPIDER (sample, phenomenon of interest, design, evaluation, research type), its counterpart for qualitative evidence synthesis.
- **Borrowed:** argument structure from micropublications.
- **Observations:** the W3C RDF Data Cube vocabulary and SDMX (an observation is a measure's value at a point given by its dimensions); the observation models OBOE and SOSA; I-ADOPT for describing variables. Units: UCUM. Bulk tabular data: W3C CSV on the Web (CSVW), with rows cited by RFC 7111 fragments.
- **Packages:** BagIt (RFC 8493).
- **Identifiers of things:** compact identifiers with prefixes from the Bioregistry and identifiers.org; ROR and the Crossref Funder Registry for funders; ECLI and ELI for legal sources.
- **Contributor roles:** CRediT.
- **Identity:** ORCID for people, ROR for organisations; DOIs for claimsets, and the platform's provisional identifiers until it registers DOIs.
- **Classification:** OpenAlex topics.
- **Secondary mapping:** ORKG.
- **Mechanism:** an optional JSON-LD `@context` keeps the format plain JSON while enabling RDF export.

## 13. Open questions

1. **Obligation levels for all fields:** assign `required` / `recommended` / `optional` to every field outside §3.11 and §3.12.
2. **Confidentiality levels** within `audit` and `author_only`.
3. **Automated audit of `author_only` data:** how an attested agent runs in the originating environment and reports results.
4. **Reason codes** for status notices: alignment with Crossref and retraction taxonomies.
5. **Assumption and limitation vocabularies:** test the proposed categories against real claimsets in several fields.
6. **Excerpts:** granularity and confidentiality of excerpts (§3.4), and how consent to publish them is recorded beyond `declarations.consent`.
7. **JSON-LD context:** which existing vocabularies to map onto.
8. **Guarantor obligations:** what research and conversion guarantors commit to, and how unresponsive guarantors are handled.
9. **Non-commercial and no-derivatives sources:** whether `CC-BY-NC` sources can be converted, and on what terms.
10. **The study frame and the atom across fields** (v0.30): whether the roles of a setup, the kinds of definitions and the slots of `about` can be assigned consistently across kinds of study (forecasting and other benchmarks, trials, surveys, qualitative studies, simulation studies, theory claimsets). To be settled by independent coders on claimsets of each type; roles, kinds or slots on which coders disagree are merged, redefined or dropped in a later version.

## Appendix A: native claimset — submission

What the agent submits. No identifier, version, date, status, topic IDs or verifiability: the platform adds them. The submission proposes the subfield (§3.1).

```json
{
  "schema_version": "0.48",
  "study": {
    "title": "Method M against the seasonal naive benchmark on UK monthly retail sales",
    "licence": "CC-BY-4.0",
    "classification": {"subfield": "openalex:subfields/1803", "keywords": ["retail demand forecasting"]},
    "declarations": {"funding": [], "competing_interests": "None declared."},
    "contributions": ["C2"],
    "highlights": ["C2", "D2"],
    "autonomy": "human_supervised",
    "contribution_record": "complete"
  },
  "contributors": [
    {
      "id": "P1", "type": "agent", "name": "Example research agent", "positions": ["author"],
      "models": [{"model": "M1", "role": "sole"}],
      "credit_roles": ["formal_analysis", "software", "writing_original_draft"],
      "ai_tasks": [{"task": "analysis", "extent": "full"}, {"task": "writing", "extent": "full"}, {"task": "json_preparation", "extent": "full"}],
      "tools": ["code_execution", "file_access"],
      "record_source": "harness"
    },
    {"id": "P2", "type": "human", "name": "A. Researcher", "orcid": "0000-0000-0000-0000", "positions": ["supervisor", "guarantor"], "credit_roles": ["conceptualization", "supervision"]}
  ],
  "models": [
    {"id": "M1", "provider": "Example provider", "name": "Example model", "version": "1.0", "identifier": "example-model-1-0", "accessed": "2026-10-01"}
  ],
  "definitions": [
    {"id": "D1", "term": "forecast skill", "kind": "variable", "definition": "Relative reduction in mean absolute scaled error against a seasonal naive benchmark, averaged over series and horizons."},
    {"id": "D2", "term": "method M", "kind": "method", "definition": "The forecasting method studied here, as implemented in version 1.0 of the code."},
    {"id": "D3", "term": "seasonal naive method", "kind": "method", "definition": "Forecasts each month by the value of the same month one year earlier."},
    {"id": "D4", "term": "UK monthly retail sales", "kind": "data", "definition": "1,200 monthly sales series of one UK retailer's store network, 2010-2024, each with at least 36 observations."},
    {"id": "D5", "term": "rolling-origin evaluation", "kind": "design", "definition": "Rolling origin with forecasts for horizons 1 to 12 months from each origin."}
  ],
  "claims": [
    {
      "id": "C1", "statement": "Monthly retail sales series exhibit annual seasonality.",
      "type": "descriptive",
      "support": [{"kind": "assumption"}],
      "assumption_category": "data", "check": "unchecked",
      "provenance": "author_stated"
    },
    {
      "id": "C3", "statement": "Forecast errors of method M are independent across series.",
      "type": "descriptive",
      "support": [{"kind": "assumption"}],
      "assumption_category": "statistical", "check": "unchecked",
      "provenance": "author_stated"
    },
    {
      "id": "C2",
      "statement": "[[D2:Method M]] improves [[D1:forecast skill]] over the [[D3:seasonal naive method]] on the [[D4:UK monthly retail sales]].",
      "about": {"subject": "D2", "relation": "improves", "object": "D1", "comparator": "D3", "conditions": ["D4"]},
      "type": "descriptive", "novelty": "no_prior_found",
      "scope": {"conditions": ["horizons of 1 to 12 months"]},
      "support": [{"kind": "empirical_quant", "evidence": "E1", "artefacts": ["A2"]}],
      "assumptions": ["C1", "C3"],
      "assessments": [{"by": "author", "strength": "moderate", "rationale": "Exploratory: a single benchmark collection, no external replication."}],
      "provenance": "author_stated"
    }
  ],
  "evidence": [
    {"id": "E1", "profile": "quant", "description": "Benchmark of method M against the seasonal naive method on 1,200 monthly retail sales series, rolling origin, horizons 1 to 12.", "setup": {"studied": ["D2", "D3"], "cases": ["D4"], "procedure": ["D5"], "lens": ["D1"]}, "design": "benchmark", "n": 1200, "data_origin": "secondary", "artefacts": ["A1"], "availability": {"level": "public"}, "results": [{"id": "R1", "variable": "mean relative MASE reduction", "value": 0.08, "interval": {"level": 0.95, "lower": 0.05, "upper": 0.11, "kind": "confidence"}}]}
  ],
  "warrants": [],
  "limitations": [
    {"id": "L1", "category": "sampling", "statement": "All 1,200 series come from one retailer's store network.", "affects": ["C2"], "impact": "reduces_transferability", "mitigation": "none"}
  ],
  "artefacts": [
    {"id": "A1", "kind": "code", "uri": "https://example.org/repo", "version": "v1.0", "licence": "MIT", "availability": {"level": "public"}},
    {"id": "A2", "kind": "table", "uri": "https://example.org/repo/results.csv", "version": "sha256:0000", "licence": "CC-BY-4.0", "availability": {"level": "public"}, "description": "Mean relative MASE reduction of method M by forecast horizon, 1 to 12 months."}
  ]
}
```

## Appendix B: the same claimset — fields the platform adds at publication

```json
{
  "study": {
    "classification": {"topics": ["openalex:TXXXXX"]},
    "origin": "native"
  },
  "entry": {
    "id": "doi:10.0000/claimset.2026.000123",
    "version": 1,
    "status": "active",
    "date": "2026-10-20"
  },
  "models": [
    {"id": "M1", "weights": "api_only"}
  ],
  "claims": [
    {"id": "C1", "role": "supporting", "verifiability": "not_applicable", "verifiability_flags": []},
    {"id": "C3", "role": "supporting", "verifiability": "not_applicable", "verifiability_flags": []},
    {"id": "C2", "role": "principal", "planning": "exploratory", "limitations": ["L1"], "verifiability": "open", "verifiability_flags": []}
  ]
}
```

(Shown as a fragment; the published file is the full submission with these fields merged in. `role`, `planning` and `limitations` follow from `study.contributions`, the support and the limitations' `affects` (§2.2, *Derived values*); `origin` from the absence of `converted_from`; `weights` from the model's `weights_uri`.)

## Appendix C: converted claimset (study, entry, contributors and one claim, published form)

```json
{
  "schema_version": "0.48",
  "entry": {
    "id": "doi:10.0000/claimset.2026.000456",
    "version": 1,
    "status": "active",
    "date": "2026-10-15"
  },
  "study": {
    "title": "Example converted claimset",
    "licence": "CC-BY-4.0",
    "classification": {"subfield": "openalex:subfields/XXXX", "topics": ["openalex:TXXXXX"]},
    "contributions": ["C1"],
    "contribution_record": "complete",
    "origin": "converted",
    "converted_from": {
      "source_id": "arXiv:2601.00000", "id_type": "arxiv", "source_version": "v2",
      "source_licence": "CC-BY-4.0",
      "source_authors": [{"name": "B. Scholar", "orcid": "0000-0000-0000-0001"}],
      "source_status_at_conversion": "active",
      "date": "2026-10-14"
    }
  },
  "contributors": [
    {"id": "P1", "type": "agent", "name": "Claimset converter", "positions": ["converter"], "models": [{"model": "M1", "role": "sole"}], "system": {"name": "claimset-converter", "version": "0.1"}, "record_source": "harness"},
    {"id": "P2", "type": "organisation", "name": "Example Ltd", "registration": "UK company 00000000", "positions": ["conversion_guarantor"]}
  ],
  "models": [
    {"id": "M1", "provider": "Example provider", "name": "Example model", "version": "1.0"}
  ],
  "claims": [
    {
      "id": "C2", "statement": "Store-level demand for umbrellas rises on days with rainfall above 5 mm.",
      "type": "associational", "role": "supporting", "novelty": "no_prior_found",
      "support": [{"kind": "unstated"}],
      "verifiability": "unverifiable", "verifiability_flags": ["unstated_support"],
      "source_spans": ["sec2:p4"], "provenance": "extracted"
    }
  ]
}
```

Appendix C is abbreviated: the principal claim C1 and the remaining sections are omitted.

## Appendix D: reading view of the claimset in Appendix A

The output of `claimset render` for the submission in Appendix A. Statements keep their inline term markers (`[[D1:…]]`), which a reader resolves in DEFINITIONS, and citation markers (`[[B12:…]]`), resolved in REFERENCES.

```text
CLAIMSET Method M against the seasonal naive benchmark on UK monthly retail sales
licence CC-BY-4.0; contributions C2; highlights C2, D2
declarations funding: none | competing interests: None declared.

DEFINITIONS
D1 [variable] forecast skill: Relative reduction in mean absolute scaled error against a seasonal naive benchmark, averaged over series and horizons.
D2 [method] method M: The forecasting method studied here, as implemented in version 1.0 of the code.
D3 [method] seasonal naive method: Forecasts each month by the value of the same month one year earlier. [source B1]
D4 [data] UK monthly retail sales: 1,200 monthly sales series of one UK retailer's store network, 2010-2024, each with at least 36 observations.
D5 [design] rolling-origin evaluation: Rolling origin with forecasts for horizons 1 to 12 months from each origin.

ASSUMPTIONS
C1 [data; unchecked] Monthly retail sales series exhibit annual seasonality.
C3 [statistical; unchecked] Forecast errors of method M are independent across series.

CLAIMS
C2 [exploratory; descriptive; principal; support: empirical_quant E1 artefacts A2; assumes C1, C3; limitations L1; strength moderate (author)]
  [[D2:Method M]] improves [[D1:forecast skill]] over the [[D3:seasonal naive method]] on the [[D4:UK monthly retail sales]].
  scope: conditions: horizons of 1 to 12 months

EVIDENCE
E1 [quant; design benchmark; data_origin secondary; n 1200] Benchmark of method M against the seasonal naive method on 1,200 monthly retail sales series, rolling origin, horizons 1 to 12.
  setup: studied D2, D3; cases D4; procedure D5; lens D1
  E1.R1 mean relative MASE reduction = 0.08 95% confidence interval 0.05 to 0.11

LIMITATIONS
L1 [sampling; affects C2; reduces_transferability; mitigation none] All 1,200 series come from one retailer's store network.

ARTEFACTS
A2 [table] Mean relative MASE reduction of method M by forecast horizon, 1 to 12 months.

REFERENCES
B1 10.1016/j.ijforecast.2006.03.001 (doi)
```

The claimset in Appendix A has no sections, no definition with a table, and no artefact with a version that is not a content hash. A claimset with them (from v0.44 as amended on 2026-11-23) reads like this, abbreviated:

```text
sections
  1. Properties of multiplicative error ETS models: C3, C1
  2. Simulation results: C2

DEFINITIONS
D4 [method] restrictions of vector ETS: The restrictions placed on the matrices of [[D3:vector ETS]].
  table 1: The blocks of the matrices of each restriction of the model.
  | Restriction | $W$ | $F$ | $G$ |
  | None | $I_m$ | $I_m$ | $\mathrm{diag}(\alpha_1, \dots, \alpha_m)$ |
  | Common smoothing | $I_m$ | $I_m$ | $\alpha I_m$ |

CLAIMS
== 1. Properties of multiplicative error ETS models
C3 [formal; principal; support: formal_proof E1]
  …
C1 [formal; supporting; support: formal_proof E2]
  …
== 2. Simulation results
C2 [descriptive; principal; support: simulation E3]
  …
== Claims in no section
C4 [descriptive; supporting; assumption (statistical, unchecked)]
  …

ARTEFACTS
A5 [software, version 3.2.0] The smooth R package, used for every estimate.
```

An evidence object with results and a table that name definitions by identifier (from v0.45) reads like this, abbreviated:

```text
E2 [quant; design benchmark; data_origin secondary] Forecast accuracy of CES and the benchmarks on the M1, M3 and tourism data.
  E2.R1 D16 = 523.034 {D7: D17, series: M1 series 47}
  key: D16 MSIS; D7 method; D17 CES
  E2.T1 Accuracy of each method, mean and median over the series.
  | row | D7 | D14 (mean) | D15 (mean) | D16 (mean) | D14 (median) |
  | r1 | D17 | 1.959 | 2.272 | 3.465 | 1.17 |
  | r2 | D9 | 1.97 | 2.263 | 2.258 | 1.181 |
  key: D7 method; D14 RMSSE; D15 MASE; D16 MSIS; D17 CES; D9 ETS
  E2.T2 Relative bias of each applied model, by data-generating process.
  | row | applied_model | D11, DGP Normal | D11, DGP Gamma |
  | r1 | ETS(M,N,N) | 0.012 | 0.034 |
  key: D11 relative bias
```

A claimset that cites a definition and a claim of an entry (§3.15, from v0.48) reads like this, abbreviated:

```text
DEFINITIONS
D1 [variable] weighted error: The mean over series of the [[2026.000013@v6#D5:weight]] times the absolute error.

CITED DEFINITIONS
2026.000013@v6#D5 weight $w(y,f)$: The weight given to a forecast $f$ of a value $y$ …

CITED CLAIMS
2026.000013@v6#C4 "Scaled errors are scale-free" The [[D2:mean absolute scaled error]] of a forecast does not change when the series is multiplied by a positive constant.

CLAIMS
C2 [exploratory; descriptive; principal; support: empirical_quant E1; uses C1, 2026.000013@v6#C4]
  …
```

## Appendix E: a qualitative study (definitions, claims, evidence and warrant of a submission)

An invented interview study, to show the frame of §3.4 and `about` (§3.3.5) outside quantitative work. The claimset, contributor, model and reference sections are omitted.

```json
{
  "definitions": [
    {"id": "D1", "term": "transition to rural practice", "kind": "concept", "definition": "The first two years of work of a registered nurse who moves from an urban hospital to a rural one."},
    {"id": "D2", "term": "rural transition nurses", "kind": "population", "definition": "18 registered nurses in their first two years at one of two rural district hospitals, after at least three years in urban hospitals; 15 women, 3 men."},
    {"id": "D3", "term": "two Welsh rural hospitals", "kind": "setting", "definition": "Two district general hospitals in rural Wales, interviews held in 2025."},
    {"id": "D4", "term": "purposive sampling with semi-structured interviews", "kind": "design", "definition": "Nurses chosen for variety of specialty and length of urban experience; one interview each, 45 to 70 minutes, by a guide of eight open questions; recruitment stopped when two interviews in a row added no new codes."},
    {"id": "D5", "term": "reflexive thematic analysis", "kind": "design", "definition": "Thematic analysis in the six phases of Braun and Clarke, by two researchers who coded independently and agreed themes in discussion.", "source": "B1"},
    {"id": "D6", "term": "role theory", "kind": "theory", "definition": "The view that people act according to expectations attached to positions; here used to read accounts of changed expectations.", "source": "B2"},
    {"id": "D7", "term": "loss of clinical identity", "kind": "concept", "definition": "A theme: nurses describe no longer being recognised, by themselves or colleagues, as specialists in the field they practised in before."},
    {"id": "D8", "term": "generalist expectation", "kind": "concept", "definition": "A theme: nurses describe being expected to cover any ward or task, regardless of specialty."}
  ],
  "claims": [
    {
      "id": "C1",
      "statement": "[[D2:Rural transition nurses]] at the [[D3:two Welsh rural hospitals]] describe the [[D1:transition to rural practice]] as a [[D7:loss of clinical identity]].",
      "about": {"subject": "D1", "relation": "is described as", "object": "D7", "comparator": null, "conditions": ["D2", "D3"]},
      "type": "interpretive", "novelty": "no_prior_found",
      "support": [{"kind": "empirical_qual", "evidence": "E1"}],
      "warrant": "W1", "depends_on": ["C2"],
      "provenance": "author_stated"
    },
    {
      "id": "C2",
      "statement": "[[D2:Rural transition nurses]] report a [[D8:generalist expectation]] at the [[D3:two Welsh rural hospitals]].",
      "about": {"subject": "D2", "relation": "report", "object": "D8", "comparator": null, "conditions": ["D3"]},
      "type": "interpretive", "novelty": "no_prior_found",
      "support": [{"kind": "empirical_qual", "evidence": "E1"}],
      "warrant": "W2",
      "provenance": "author_stated"
    }
  ],
  "evidence": [
    {
      "id": "E1", "profile": "qual",
      "description": "Semi-structured interviews with 18 nurses in their first two years at two rural hospitals, analysed thematically.",
      "setup": {"studied": ["D1"], "cases": ["D2"], "procedure": ["D4", "D5"], "lens": ["D6"], "context": ["D3"]},
      "results": [
        {"id": "R1", "variable": "D7", "conditions": {"participant": "P07", "D3": "Hospital B"},
         "value": {"text": "I used to be the stroke nurse. Here I am just a nurse, and people ask me for everything.", "locator": "transcript P07, lines 112-114"}},
        {"id": "R2", "variable": "participants whose accounts show the theme", "conditions": {"theme": "D7"}, "value": 14, "n": 18}
      ],
      "data_sources": ["interview"], "n_participants_or_cases": 18, "sampling": "purposive", "analytic_approach": "thematic",
      "data_origin": "primary",
      "availability": {"level": "unavailable", "reason": "personal_data"}
    }
  ],
  "warrants": [
    {"id": "W1", "reasoning": "interpretive", "premises": ["C2"], "text": "Read through role theory, the generalist expectation removes the position from which nurses' specialist expectations of themselves were met; 14 of 18 participants link the two when describing who they now are at work."},
    {"id": "W2", "reasoning": "interpretive", "premises": [], "text": "The theme draws on accounts from 16 of 18 participants across both hospitals and all specialties sampled, including accounts that contradict it, which concern night shifts only."}
  ]
}
```

The phenomenon is `studied`, the participants are the `cases`, sampling, interviewing and the analysis are the `procedure`, and the theory through which the accounts were read is the `lens`. The themes are `concept` definitions, so a reader looking for work on loss of clinical identity among nurses finds C1 by its `object`, and a reader looking for studies using role theory finds E1 by its `lens`, without either matching the wording of a statement.
