# Commands

`claimset --help` lists every command and `claimset <command> --help` its options. This page shows them in the order work uses them.

## What a version carries

The package needs Python 3.10 or later and one other package, EntryLib's pages (`entrylib-pages`), which `pip` installs with it and `claimset preview` draws with. It carries the specifications and the agent skills of its version:

```
claimset guide                 # start here: what to do, by situation, and the rules agents follow
claimset guide claimset-submit # one skill's instructions (claimset-lab, claimset-submit, claimset-from-paper, claimset-revise,
                               # claimset-review)
claimset guide claimset-lab/confirmation   # one part of a skill: the lab skill's first page is the pipeline
                               # (`claimset lab next`) and the rules; its parts are exploring, confirmation,
                               # sources and collaboration
claimset spec                  # the claimset specification this version validates against
claimset spec --lab            # the lab record specification
claimset spec --revision       # the revision specification: reviews, responses, revised versions, scores
claimset init                  # set the project up for its coding agents (see agents.md)
claimset skill install         # install or update the skills (--dir for a folder of your choice)
claimset skill check           # are the installed skills this version's?
```

Skills copied into a project do not follow later versions of the package: `claimset skill check` finds an out-of-date copy, and `claimset skill install` (or `claimset init` again) replaces it.

## Validating and preparing a claimset

```
claimset validate claimset.json
claimset validate claimset.json --json        # machine-readable report
claimset validate claimset.json --published   # check a published file
claimset render claimset.json -o claimset.txt  # the reading view: plain text for reading models
claimset render claimset.json --claim C4       # one claim and what it rests on (a claim bundle)
claimset render claimset.json --overview       # what the claimset contains, in a few lines
claimset render claimset.json --split views/ --base https://example.org/p/2026.000001/
                                               # the split views: overview, one file per claim, evidence, definition
claimset renumber claimset.json                # before the first submission: IDs in reading order (--order sections|role)
claimset subfields statistics                  # the OpenAlex subfields whose name holds the words: one is proposed
claimset migrate claimset.json                 # bring a file from an earlier version (below)
claimset correct current.json -o fix.json     # start a correction (a new version) from the current published version
claimset package claimset.json -o study.zip    # the submission package: the claimset and its files (BagIt)
claimset validate study.zip                    # validate a package: files, checksums and the claimset
```

The report lists errors (the file is rejected), warnings (accepted and recorded) and the verifiability the platform will compute for each claim. A file is checked by the rules of the current specification version (v0.60). A file written under an earlier version is refused with the way on: `claimset migrate`; an entry published under one stays readable as it is (`claimset render` reads it).

`claimset migrate` brings a file to the current specification. It makes the changes that need no judgement, then validates the migrated file under the current version, compares it with what the file had under v0.51 where it declared that version, and reports the difference: **must change** (errors the current version raises that the file did not have), **should change** (new warnings), **to decide** (what no rule checks, such as assumptions a claim no longer inherits), and what the file **already** had under its own version. To v0.48, where each fact is written once, it removes each value other fields determine (a claim's `role`, `planning`, `limitations`, `verification`, a test's `verdict`, `study.origin`, a model's `weights`, the exploration's totals) when it agrees with them, moves fields that v0.48 writes elsewhere (`study.corrections`, results, `shows`, and each plan, once, into `plans`, named by its claims' `plan`), and lists under **to decide** every value that disagrees with what is derived, with what to change: a claim marked supporting that no principal claim rests on, a confirmatory claim whose test names no plan, claims whose copies of one plan differ. To v0.49, it brings blocks of the review and qualitative extensions from version 0.1, which v0.49 retires, to 0.2: each extract into the cited support entry it quotes, a reference's `artefact` into the artefact's `reference`, and each claim's counts onto its plan, dropping `flow.identified` and the count quantities, which 0.2 derives. To v0.50 it has nothing to convert: a claim's planning and verification are derived, and a formal claim, or an interpretive one with no test or estimate, has no planning. To v0.51 it moves the numbers into tables: an evidence object's result entries, when more than five could be held in a table, become tables, each interval, `n` and uncertainty in a column with `field` beside its values, and each citation of a moved result names its row and column (`E1.T2.r4`, `E1.T2.c3`); a table of more than ten rows is written to a CSV file beside the claimset (`files/<name>.<evidence>.<table>.csv`) and named by `rows_file`; a column of uncertainties that named its kind by the condition `uncertainty` gives `field` instead. A published entry of 5.8 MB, 4,508 of whose results carried confidence intervals, became a file of 0.2 MB with ten CSV files. It exits with 1 while the migrated file has errors; `--json` gives the report to an agent. A published file is refused, as published versions never change; a correction or revision submission, which names the claimset in `entry.id` without the fields the platform assigns, is migrated like any other file.

### Citing what EntryLib publishes

```
claimset search "scaled error scale-free"      # the claims published on EntryLib matching the words
claimset search "…" --json --limit 20          # as JSON, each {target, name, statement, entry_title, score, url}
claimset search "weight" --definitions         # the definitions entries publish, each by its versioned ID (…#D5)
claimset search "sMAPE" --entries              # the entries, each by its versioned ID, with their principal claims
claimset search --cite entrylib:2026.000013@v6#C4   # the cited_claims entry for one versioned ID (…#D5: cited_definitions)
```

Before stating a claim, search the claims published on EntryLib for one that states it (spec §3.7, §3.15). Each result is named by its versioned ID, with its name, statement and Support score. A claim the study rests on is cited, not restated: list it in `cited_claims` (`--cite` prints the entry, its words copied from that version) and name it in the `depends_on` of the claims that rest on it; a definition used as published goes in `cited_definitions`, marked `[[2026.000013@v6#D5:weight]]` (`--definitions` searches the definitions, by term first). `--entries` searches the entries instead, to find a study before reading its claims. A claim that states nearly the same is related, with a note on how the claim differs. Only the words searched and the IDs read are sent. Without the network (a sandbox), the command says so and how to search by hand: on https://entrylib.org or with its MCP tool `search_claims`, pasting back the versioned IDs.

`claimset correct` starts a correction from the published file of the current version (a new version that answers unresolved review comments is a revision, started with `claimset revision start`, which writes its file the same way, except that its response's `revises.version` names the version and the file gives no `based_on`): it removes the fields the platform assigns, keeps `entry.id`, records the version in `entry.based_on` (spec §9, rule 107) and migrates the file to the current specification. The platform refuses a correction whose `based_on`, or a revision whose `revises.version`, is not the current version, because its difference from the current version would undo the versions in between.

## Submitting to EntryLib

Claimsets are published on [EntryLib](https://entrylib.org).

### A leaner claimset before submitting

```
claimset lean study.claimset.json                          # candidates for text a reader does not need
claimset lean study.claimset.json --since published.json   # a new version: also what it adds to published objects
claimset lean study.claimset.json --prompt                 # the brief for the agent that reviews them
```

`claimset lean` lists where a claimset may say more than a reader needs: sentences that nearly repeat one in another
object, a claim relating twice to the same work or to a reference it already cites as support, definitions and
references nothing names, and, with `--since`, what a new version adds to the objects its published version already
had. It edits nothing and decides nothing. `--prompt` prints the brief for a different agent than the one that wrote
the claimset: it reads the reading view and flags each sentence, relation, definition or limitation a reader would not
miss, with a proposed action; the guarantor decides what goes (the submission skill, step 11a).

### Previewing before submitting (required)

```
claimset preview study.claimset.json           # a claimset file or a package; writes one page beside it and opens it
claimset preview study.zip --no-open           # write it without opening a browser (a sandbox, a server)
claimset preview study.zip --checked "Checked: all claims and figures as intended."   # the person's check, in their words
```

`claimset preview` draws the claimset as EntryLib will show it: its write-up and its record, without the scores
(`claimset score` gives them), in one page, `<claimset>.preview.html`, beside the claimset (for a zip, in a folder
`<claimset>.preview/` beside it, with its files unpacked); a switch at the top shows one view or the other. The page is
whole: its figures are embedded, so it shows them wherever it is opened, alone. It is drawn by
[entrylib-pages](https://github.com/entrylib/pages), the package EntryLib's site draws its pages with, so what the
author sees is what will be published; it is installed with `claimset`, which itself draws no page. Check it with the
person who answers for the claimset: every claim, its evidence and its figures, as a reader will see them.

A checked preview is required. When the person who answers for the claimset has gone through both views, record what they
said with `--checked` (an agent records their words, never its own judgement; it draws nothing). `claimset submit`
refuses a claimset whose preview was not drawn and checked in the folder it is submitted from; one changed since needs
a new preview and a new check, and drawing it again asks for a new check. The preview is recorded in `.claimset/previews/` (a folder git
ignores) under a checksum of the claimset that packaging does not change, so a claimset previewed as a file can be
submitted as its package. A submission by URL, or through EntryLib's MCP server or upload page, is previewed on the
consent page instead, before the guarantor confirms.

### Scoring before submitting (optional)

```
claimset score study.claimset.json             # a claimset file or a package; computed on this machine
claimset score study.claimset.json --novelty   # also compare the principal claims with those published on EntryLib
claimset score study.claimset.json --cited     # score the cited claims published on EntryLib by their scores there
```

`claimset score` gives the scores the claimset would have once published, by EntryLib's [rubric](https://github.com/entrylib/rubric/blob/main/RUBRIC.md): the claimset's Support score, its biggest issues first, then every issue that lowers a score with what would fix it, and every claim's score. It checks the record, not the science. It needs the rubric (`pip install entrylib-rubric`; `claimset` does not install it) and sends nothing: the file is validated, given the verifiability the platform sets at publication, and scored by the same rubric functions EntryLib uses (`rubric.assess`, `rubric.report`). The novelty check needs the published claims, so it runs only with `--novelty`, which sends the words of each principal claim's statement to EntryLib's public search; without it the report says novelty was not checked. A file with errors is not scored. Scoring is optional: submit as it is, or amend and score again. EntryLib scores the claimset again when it publishes it, by the rubric current then. The MCP server's `score` tool does the same for agents without a terminal.


```
claimset submit study.zip                      # a package (zip or folder) or a claimset JSON file; prints the consent link
claimset submit https://zenodo.org/…/study.zip # a package deposited elsewhere: the platform fetches it
claimset status sub_…                          # pending, confirmed, publishing, published, refused or expired
```

A local file is validated first and not sent if it has errors. The answer gives a consent link for the guarantor, who signs in with ORCID within 48 hours and confirms. The platform shows it only once, so `claimset submit` keeps the answer in `.claimset/submissions/<id>.json` (git ignores the folder) and prints the link again at the end; `claimset status` (the latest submission kept, or one by id) shows it again while pending. A guarantor without the link confirms at https://entrylib.org/confirm, signing in with ORCID. A new version of a published claimset sets `entry.id` to its identifier. `--portal` (or `$CLAIMSET_PORTAL`) names another platform. EntryLib also serves an MCP server at https://entrylib.org/mcp for agents without a terminal; how it takes a package from them is in its tools' descriptions and https://entrylib.org/llms.txt. A person can upload a package with the web form at https://entrylib.org/submit.

## Studies in a repository

Studies and claimsets live in the research repository, each study on its own branch `claimset/<study>` that is never merged with the code. The tool checks it out at `claimset/<study>/` (ignored by the code branches), commits it after every change to the record, and pushes it at the points that must be anchored: a plan, a move to confirmation, a deciding run, export (lab record specification §3, §7.1):

```
claimset setup --study <study> --title …   # new study: branch claimset/<study>, checked out at claimset/<study>/
claimset setup                             # in a fresh clone: check out every study branch
claimset setup --ci                        # GitHub check: pull requests never carry study records
claimset studies                           # the studies and their state
claimset tag claimset/<study>/<name>.claimset.json    # mark a submitted version: git tag claimset/<study>/<claimset>/v<n>
```

| Path | What |
|---|---|
| `claimset/<study>/lab/` | the lab record, on the study branch |
| `claimset/<study>/<name>.claimset.json` | a claimset drawn from it (`claimset lab export [--claimset <name>]`) |
| `claimset-code/<study>/` | code only this study uses, on the code branches |
