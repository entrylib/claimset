# Keeping a lab record: working with others

A part of the claimset-lab skill. Read its first page first (`SKILL.md` beside this file, or `claimset guide claimset-lab`): its rules hold here too. This part covers several agents at once, another person adding to the record, independent checks, answering a review, and moving a record kept in an older place.

## Several agents at once

If you orchestrate other agents that work concurrently:
1. Register each one as an actor in the main log (`claimset lab actor --kind agent … --by AC1`), then run `claimset lab start --by AC3`. From then on, AC3's events go to `lab/agents/AC3.jsonl`, with IDs like `AC3.H1`.
2. Tell each agent its actor ID and to follow this skill. It sees the main log as it was when it started, plus its own events, and can refer only to those.
3. An agent's confirmatory runs are made under plans written in its own log. If it should test one of your hypotheses, it writes the plan itself.
4. When the agents finish, run `claimset lab merge --by AC1`. The merge is refused as a whole if an event no longer fits the main log; the tool says which.
5. An agent log is used once. For new concurrent work, register a new actor.

## Another person adding to the record

A record has one owner, whose log is `lab/lab.jsonl`. Another person who adds to it (carries a study further, checks its runs, takes up a question) is a **contributor** and writes a log of their own (lab record §3.7):
1. The person opens it themselves, in a terminal of their own, in their copy of the study: `claimset lab contribute --orcid 0000-0002-1825-0097 --name "…"` (or `--github ACCOUNT` without an ORCID iD). It registers them as `0000-0002-1825-0097.AC1`. You cannot run it for them: inside an agent harness it is refused.
2. If you work for the contributor, register yourself in their log: `claimset lab actor --kind agent --name … --model … --contributor 0000-0002-1825-0097`. You are then `0000-0002-1825-0097.AC2`, and every event you write goes to their log with IDs carrying their key (`0000-0002-1825-0097.H1`, `….RN1`); work as this skill says otherwise.
3. Commit only `lab/contributors/` and your runs' folders to the study branch. The owner merges the log with `claimset lab merge 0000-0002-1825-0097`. To go on after a merge, the person opens their next log with `claimset lab contribute --orcid …` again; numbering continues.
4. Export credits each person and agent for what their events show (plans: methodology; runs: formal analysis; checks: validation; approvals: supervision), and the completion list asks each person to confirm.

To carry a study on as a new record instead, begin it with `claimset lab init --continues <the earlier log's address at a commit> --continues-head <the header hash of its last event>`.

## Independent checks

A check counts as independent only when someone other than the author makes it, and it is recorded by them. When you ask another agent to check your work (to reproduce runs, re-derive a result, review a draft):
1. Register it as its own actor, with its model: `claimset lab actor --kind agent --name "Claude Code" --label "checking" --model … --by AC1`, then `claimset lab start --by AC5` so it writes to its own log. Do this before it starts, not after: work it did outside the record is its account, not a check.
2. Tell it its actor ID and to follow this skill. Its reproductions and sensitivity analyses (reruns with other seeds, tolerances or settings) are its own runs, `claimset lab run --by AC5 …`; every number it reports comes from one of them.
3. It records each verdict with `claimset lab check <run, result or event> --outcome … --extent … --notes "…" --by AC5`, naming in the notes the runs and results that show it (`Reproduced in AC5.RN2: AC5.RN2.1 to AC5.RN2.40 equal`). A disputed check stays in the record with the correction that answers it.
4. A sensitivity analysis that tests an assumption is that assumption's check: correct the assumption to `--check sensitivity_analysed --check-evidence <the checker's run>` (`claimset lab assume "…" --supersedes AS2 … --by AC1`), so the claimset cites it.
5. Merge its log when it finishes (`claimset lab merge --by AC1`).

Do not summarise a check in a note of your own instead: export takes claims' `checks` from check events, and a check reported only by the author is the author's account.

## Answering a review

When a published claimset is reviewed, each comment carries a resolution test: a procedure and two rules, `upheld` (the comment stands) and `withdrawn` (it falls), written before you answer. Run a computable test as a planned test, so the verdict is computed against the reviewer's rule, not one you chose:
1. Record a hypothesis stating what the comment questions, as you hold it: `claimset lab hypothesis "Method M's forecast errors are at most weakly correlated across series." --question Q3 --basis review --basis-ref doi:…@v1/RV1.c2 --by AC1` (its question in confirmation). The claimset names the comment once, in the test's `addresses`, which the plan's `--comment` gives; its basis is `{"kind": "review"}`.
2. Plan the test from the comment: `claimset lab plan --kind confirmatory --hypotheses H9 --comment doi:…@v1/RV1.c2 --review RV1.json --analysis "…" --by AC1`. The decision rule is the comment's test, unchanged (`supported` is its `withdrawn` rule, `not_supported` its `upheld` rule), the design is its procedure unless you give one, and the plan's `addresses` names the comment. If a re-review replaced the test, give that file too (`--review RV2.json`): the latest test applies. Never edit the rule.
3. Run it (`claimset lab run --plan PL9 …`), read `claimset lab verdict PL9`, and record that verdict. A verdict against you is recorded and reported like any other: the comment then stands, and the claimset says so.
4. Export carries the comment into the claim's `test.addresses`, and `claimset revision respond --lab` cites the plan's runs when you answer the comment (claimset-revise skill).

Tests decided by what a source states (`documentary`) are not run here; answer them in the response. A revision's record is this record continued: keep appending; never start a new record or rewrite the old one for a revision.

## A record in an older place

A record kept on a code branch (from before study branches: in `claimset/<study>/`, `lab/` at the top, or elsewhere such as `.claude/lab`) is moved onto its own branch, with the human's agreement, by the tool, never by hand:
1. If it is not yet in `claimset/<study>/`, move it there first: `claimset lab move --lab <old lab> --study <name> --also <old code folder>=claimset/<name>/code --by AC1`, and commit.
2. `claimset setup --study <name> --adopt --by AC1` makes the branch `claimset/<name>` from that folder, keeps its `code/` on the code branch as `claimset-code/<name>/`, removes the folder from the code branch, checks the branch out in its place and records a `relocation`. Commit the code branch's change (the removal, the code's new place and `.gitignore`) as one commit.
   A study folder that holds only a claimset and its code, with no lab, is adopted with `--title "…"` instead of `--by`: it gets a new record begun now, and the claimset must not present earlier work as recorded.
3. Check with `claimset lab verify --remote`. Other branches that still hold a copy of the record must not be extended: tell the human which ones, so their copies are removed before they are merged.
