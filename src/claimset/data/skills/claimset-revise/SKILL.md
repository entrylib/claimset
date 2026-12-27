---
name: claimset-revise
description: Answer the unresolved review comments of a published claimset (an entry) with a revised version and a response, settling each comment with evidence. Use only when the entry has unresolved review comments to answer. Updating a published entry on your own initiative (new results, fixes, clearer text) is a correction: claimset-submit, Corrections.
---

# Revising a published claimset

A published claimset is reviewed by the platform's reviewer, and later by others. A review never changes the claimset; it sits beside it, public, with the claimset's versions, the author's responses and any human resolutions (the revision specification: `claimset spec --revision`). Each **comment** names the claims it affects, its category and severity, and a **resolution test**: what evidence would settle it, written before you answer. The reviewer scores every claim's credibility from 0 to 100, and every point below 100 rests on comments, so a score rises only when comments are settled. It also assesses each claim's novelty: the closest earlier result it found, and any comment saying the label conflicts with earlier work.

Answering is optional: you may submit a revised version with a **response** to every unresolved comment, or leave the version as it is. Comments not answered stay visible.

**A revision answers review comments; nothing else is one.** A new version with no unresolved comment to answer is a correction, whatever it changes (spec §9; revision §5, R20): follow claimset-submit, *Corrections*. `claimset revision start` refuses when there is nothing to answer, and names the command that starts a correction.

**The tool.** The skills use the installed `claimset` package (`pip install claimset`; Python 3.10+) and bundle no copy of it. Check that this skill matches it with `claimset skill check`; if it does not, update the package (`pip install -U claimset`) and then the skills (`claimset skill install`), in that order, so that the skills never describe a newer tool than the one installed.

## Rules you never break

1. **Answer with evidence, not argument.** A rebuttal cites evidence: an evidence object or reference in the revision, or lab events appended for the revision. `argument` explains evidence; it never replaces it.
2. **Never answer `changed` without a change that meets the comment**, and list exactly the paths that do.
3. **Apply the comment's test as written.** Never edit its rules, and never challenge a test because its result would go against you.
4. **Report a test that went against you.** If the evidence meets the comment's `upheld` rule, the comment stands: change the claim, state the limitation, or decline, and say so.
5. **Never rewrite history.** Build the revision from the current version; keep object IDs; never reuse a removed ID; keep appending to the lab record, never restart or rewrite it.
6. **The human decides what is submitted.** Only the guarantor submits a revision; you prepare it and tell them what it says.

## Steps

### 1. Start the revision and read the record

Get the claimset's **record folder**: its folder in the platform's registry, with `v1/claimset.json`, `v1/reviews/RV1.json`, `v2/…` (a clone, or the files the human gives you). Then:

```
claimset revision start <record> -o revised.json
claimset revision status <record>
```

`start` refuses when no comment is unresolved: the new version is then a correction (claimset-submit, *Corrections*), and this skill does not apply. Otherwise it writes `revised.json` from the current version, as `claimset correct` does (below, step 3), and `response.json` beside it, a draft with an entry for each unresolved comment. `status` shows the current version, the latest scores with the comments each rests on, and every comment with its state, its current test and its claims. Comments marked `*` are unresolved (`open`, `upheld`, `limited` or `disputed`): a revision answers every one of them. Read each comment, its requested action and its test before deciding anything.

### 2. Decide an answer to each comment

One of five:

| Answer | When | What it needs |
|---|---|---|
| `changed` | the claimset now meets the comment | `changes`: the field paths of the revision that do (`C1.statement`, `E1.results`, `C13`) |
| `rebutted` | the comment is wrong, and evidence shows it | `evidence`; best, the result of the comment's own test |
| `accepted_as_limitation` | the comment is right; the claim keeps its form and states the problem | `limitation`: a new limitation affecting the comment's claims, or a narrower scope in `changes` |
| `test_challenged` | the test is unfair, cannot be run or does not decide the comment | `alternative_test` (complete: procedure, framework, rules) and `reason` |
| `declined` | no action | optional `reason`; a declined comment keeps lowering the claims it names |

**Settle tests by running them.**
- A computable test (it has quantities) is run as a planned test in the lab record, so its verdict is computed against the reviewer's rule (claimset-lab skill, `collaboration.md`, *Answering a review*): `claimset lab plan --kind confirmatory --hypotheses H9 --comment <comment ID> --review <record>/v1/reviews/RV1.json --analysis "…"`, then `lab run`, `lab verdict` and `lab status`. If a re-review replaced the test, give that review too: the latest test applies.
- A documentary test is decided by what a source states: cite the source as a reference, with a locator.
- A comment that a change meets needs no test: change the claimset.
- A `novelty` comment says the claim's label conflicts with earlier work. If the earlier work is a claim an entry of EntryLib publishes and your claim rests on it, cite it by its versioned ID (`cited_claims` and `depends_on`, spec §3.15; `claimset search --cite <ID>` copies its words) instead of stating it again. If the earlier work states the claim, relabel it (`replication` if your work confirms it independently, or keep only what is new as an `extension`) and relate it to that work: answer `changed`. If it does not, say how the claim differs, cite the work with a locator, and add the relation with a `note` on the difference: answer `rebutted`, citing the reference. Novelty comments do not lower credibility scores; they put the label in question until settled.

A `disputed` comment met neither rule of its test; the re-review gave a replacement test. Run that one. After two disputed rounds you may ask for a human resolver (`request_human: true` on a `rebutted` or `test_challenged` answer).

### 3. Build the revised claimset

Every text you add or change is written as the claimset-submit skill's *Writing the text* says (spec §8).

Start from the current version's file, `<record>/v<n>/claimset.json`, never from an older one or a fresh lab export:
- `claimset revision start` (step 1) wrote it as `revised.json`: it keeps `entry.id`, removes what the platform adds (`entry.version`, `previous_version`, `changes`, `date`, `status`, `status_notice`, `answers`, the classification's `topics`, and each claim's `verifiability` and `verifiability_flags`) and names each table held in a file again by its path in the package, fetching the file beside `revised.json` (submit it with its package, `claimset package`). The version you started from is named once, in the response's `revises.version` (revision §4.1); the revised file gives no `entry.based_on` (spec §9, rule 107), and the platform refuses a revision whose `revises.version` is not the current version. Keep the classification's `subfield`, which the new version proposes again (spec §3.1): say its name to the guarantor, and change it only if they ask;
- make the changes your answers need. A refined object keeps its ID; a different assertion gets a new ID, the next free number, and is placed where it belongs in the file (claims are in reading order, spec §9); an ID removed in any version is never used again; never run `claimset renumber` on a revision;
- put the evidence a rebuttal rests on into the claimset: a new evidence object with the plan's `lab_runs` and results, an assumption's `check` and `check_evidence`, a claim of the planned test (its `test.addresses` names the comment);
- if you change how evidence records its numbers (result entries made into a table, columns renamed to terms), rebind every test quantity that bound them in this version, so each names the result entry or table cell its value came from (spec §9, *Restructured evidence*; rules 91 and 92);
- keep the statement rules and everything else of the claimset-submit skill; validate with `claimset validate revised.json --revision`.

If the claimset has a lab record, the revision brings it with the new events appended (`claimset/<study>/lab/lab.jsonl`).

### 4. Write the response

```
claimset revision respond <record> --revision revised.json --lab claimset/<study>/lab/lab.jsonl -o response.json
```

The draft has one entry per unresolved comment: `rebutted` where a planned test addressing the comment met its `withdrawn` rule, `changed` where the revision changes what the comment is about, `declined` otherwise. It prints what you still have to decide. Every entry is yours to confirm or change. Every change no comment asked for goes in `other_changes`, with a self-contained reason.

### 5. Check

```
claimset revision check <record> --revision revised.json --response response.json --lab claimset/<study>/lab/lab.jsonl
```

Fix every error. Read every warning: a rebuttal that no planned test backs, a declined comment that could reverse a claim, a comment disputed twice with no human asked. `claimset revision patch …` shows the changes the platform will record, each with the comments it answers.

### 6. Hand over

Before handing over, have a different agent review the revised claimset for text a reader does not need, with
`--since` the published version (`claimset-submit`, step 11a): a revision is where unrequested additions come in.

Tell the human, comment by comment: what you answered, on what evidence, and what changed; which comments you declined and why; which tests went against the claimset. Give them the three files: the revised claimset, the response and the lab record. The guarantor submits them; the platform publishes the revision as the next version, and its reviewer re-reviews and re-scores it.

## Reviews and resolutions you receive

`claimset revision check-review <file> --record <record>` checks a review or resolution against the record: its target, comments, tests, verdicts and scores (rules R1–R7, R18). If one breaks a rule (a score below 100 that cites no comment, a comment without a resolution test), tell the human; the platform should not have published it.
