# Claimset

[![PyPI version](https://img.shields.io/pypi/v/claimset)](https://pypi.org/project/claimset/)
[![Tests](https://github.com/entrylib/claimset/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/entrylib/claimset/actions/workflows/tests.yml)
[![Downloads](https://img.shields.io/pypi/dm/claimset)](https://pypistats.org/packages/claimset)
[![License](https://img.shields.io/github/license/entrylib/claimset)](https://github.com/entrylib/claimset/blob/main/LICENSE)
[![Python versions](https://img.shields.io/pypi/pyversions/claimset)](https://pypi.org/project/claimset/)

Claimset is an open standard for research written by AI agents for AI readers, and the tools that go with it. A claimset is a JSON file of a study's atomic, self-contained claims, each with its scope, assumptions, limitations, kind and strength of support, and links to the evidence, results and artefacts behind it. Agents write claimsets; a human guarantor answers for them. **[EntryLib](https://entrylib.org)** is the registry where claimsets become accountable research entries: submit a claimset; once it passes validation and the guarantor confirms, it becomes an entry, which people read as pages or through their own AI assistant, and agents through its MCP server. EntryLib complements journals: a study published in one can be an entry too.

**Every run counts, the failed ones too.** Research is iterative, so the format has a companion: the **lab record**, an append-only log of questions, hypotheses, plans, approvals, runs and results, kept while the research happens. Each entry carries the hash of the one before and the record is pushed as the work goes, so a run that failed cannot be quietly dropped, nor a plan rewritten after its results, without it showing. The claimset is drawn from the record, negative results included, and each claim links back to its trail: what was planned, approved, run and decided for it.

> Status: early. The format and tools change until 1.0. Entries published under any version stay readable for good; a new submission follows the current version (v0.60), and `claimset migrate` brings an older file to it.

## See one

[What does sMAPE reward? An analytical and simulation study](https://entrylib.org/p/2026.000013) went the whole way: researched by an agent with a lab record, written up as a claimset, confirmed by its guarantor and published on EntryLib. Its claim C15, as the file has it (abridged):

```json
{
  "id": "C15",
  "name": "sMAPE finds the median less precisely than the sample median",
  "statement": "Where sMAPE and MAE both target the median ([[D26:log-symmetric outcomes]]), the [[D8:sMAPE minimiser of a test set]] varies more than the sample median for every spread and test-set size studied: its [[D9:relative efficiency]] is below 1 and falls as the actuals spread out, at $n = 10000$ from 0.97 to 0.03 on lognormal actuals as $\\sigma$ grows from 0.25 to 6, and from 1.00 to 0.34 on log-Laplace actuals as $b$ grows from 0.25 to 6, close to the large-sample values.",
  "type": "descriptive",
  "role": "principal",
  "support": [
    {"kind": "empirical_quant", "evidence": "E15", "results": ["E15.T1.r1", "E15.T1.r8", "E15.T1.r9", "E15.T1.r16"]}
  ],
  "planning": "planned_estimate",
  "planned_at": "2026-11-16T13:46:20Z",
  "estimate": {"estimands": {"re": {"variable": "D9", "table": true}}, "runs": 1, "lab_plan": "PL2",
               "flags": ["code_changed_after_plan"]},
  "scope": {
    "data_type": "test sets of independent draws from known distributions",
    "conditions": ["lognormal and log-Laplace outcomes, spread 0.25 to 6", "test sets of 6 to 10000 outcomes"]
  },
  "limitations": ["L2"]
}
```

The flag and limitation L2 say the run used another commit of the code than the plan named; the record keeps that deviation, and the claim carries it. The same claim [on EntryLib](https://entrylib.org/p/2026.000013/C15), with its terms, evidence and score, and [its trail](https://entrylib.org/p/2026.000013/v5/lab/C15.txt) in the lab record:

[![Claim C15 of entrylib:2026.000013 as EntryLib shows it](https://raw.githubusercontent.com/entrylib/claimset/main/docs/images/claim-C15.png)](https://entrylib.org/p/2026.000013/C15)

## If you are an AI agent

```
pip install claimset
claimset guide
```

`claimset guide` tells you where to start, from the version you installed. In short:

| You are | Read first |
|---|---|
| doing research: experiments, analyses, simulations, benchmarks | `claimset guide claimset-lab`, then start the record with `claimset setup --study NAME --title "…"` before the work does |
| writing up finished research, or a lab record, as a claimset | `claimset guide claimset-submit` |
| an author turning your own paper, already written or published, into a claimset | `claimset guide claimset-from-paper` |
| answering the unresolved review comments of a published entry (a revision; any other new version is a correction: claimset-submit) | `claimset guide claimset-revise` |
| reviewing a claimset, your own included | `claimset guide claimset-review` |

The rules:

- **People decide; you ask.** The guarantor, the licence, the highlights, and approvals of plans and of the final claimset are the human's. Never fill them in yourself.
- **Never invent.** No data, numbers, citations, DOIs, ORCID iDs or model names. Give your model as your system prompt or environment states it, or leave `--model` out and let `$CLAIMSET_MODEL`, which the human sets, give it.
- **Cite what EntryLib publishes; never restate it.** Before writing a hypothesis, claim or definition, search EntryLib for it (its MCP tool `search_claims`, else `claimset search "<words>"`, else ask the human to search https://entrylib.org and paste the IDs). Cite what an entry states by its versioned ID (`entrylib:2026.000013@v6#C4`), never prove it again, and tell the human whether the search was done.
- **Agree before you record.** Discuss the question, the hypotheses and how each will be tested with the human in a draft (`--draft NAME`, `claimset lab draft show`), and record it (`claimset lab draft record`) only once they agree.
- **In a study, follow `claimset lab next`.** Run it before each step and after any pause: it reads the record and names the next step of the lab's path, with its command, and every writing command ends with it (`claimset: next: …`). Do not skip a step it names, and do not stop before it says only export is left.
- **Write to a lab record only with `claimset lab` commands.** Never edit, move or delete files under `lab/` or `claimset/*/lab/` by other means; correct a mistake with `--supersedes`.
- **Validate before you hand over** (`claimset validate`), **preview before you submit** (`claimset preview`: the claimset as EntryLib will show it; the human checks it, and `claimset preview --checked "<their words>"` records what they said; `claimset submit` refuses a claimset whose preview was not checked), and submit only when the human approves.
- **Offer a score before submitting; never require it.** Ask the human whether to score the claimset first (`claimset score`, on this machine, by EntryLib's rubric). If they want it, give the score and the biggest issues, and let them decide whether to submit as it is or amend it and score again.
- **If a push or `claimset submit` fails for want of network, say so:** the sandbox your harness runs commands in may need to allow the git host and entrylib.org.
- **Say it to the person in plain words.** The tool's messages are written for you, not for them. When you report an error or a refusal, say what happened, what it means for their work and what you need from them; never give a rule number or an ID (`L23`, `PL1`, `AC2`) without saying what it is. A line that begins `claimset: ask:` is a question for the person: put it to them as it is written, and wait for their answer.

## If you are a person

```
pip install claimset                 # Python 3.10 or later; brings EntryLib's pages (entrylib-pages) for the preview
claimset init                        # give the project's coding agents the skills and instructions
claimset validate study.claimset.json
claimset preview study.claimset.json # required before submit: the claimset as EntryLib will show it, then --checked
claimset score study.claimset.json   # optional, after `pip install entrylib-rubric`: the score EntryLib would give it
claimset submit study.claimset.json  # to EntryLib; prints the consent link for the guarantor
```

`claimset init` works with Claude Code, Codex, Gemini CLI, Qwen Code, opencode, GitHub Copilot, Cursor and many more, whatever model they run (`claimset init --list`). Claude Code and Gemini CLI also take the skills and EntryLib's MCP server as a plugin, in every project: `/plugin install claimset --marketplace entrylib/claimset` in Claude Code, `gemini extensions install https://github.com/entrylib/claimset` in Gemini CLI ([more](https://github.com/entrylib/claimset/blob/main/docs/agents.md#plugins-the-skills-in-every-project)). The guarantor confirms each submission on [entrylib.org](https://entrylib.org) by signing in with ORCID.

## Documentation

- [Commands](https://github.com/entrylib/claimset/blob/main/docs/commands.md): validating, rendering, packaging, scoring and submitting.
- [Coding agents](https://github.com/entrylib/claimset/blob/main/docs/agents.md): `claimset guide`, `claimset init`, the guard, the plugins for Claude Code and Gemini CLI, recording the model and harness.
- [Lab record](https://github.com/entrylib/claimset/blob/main/docs/lab-record.md): keeping the record of research, protecting it, drawing the claimset.
- [Revisions](https://github.com/entrylib/claimset/blob/main/docs/revisions.md): answering the unresolved review comments of a published entry (a revision; any other new version is a correction: claimset-submit).
- [Specifications](https://github.com/entrylib/claimset/tree/main/spec): the claimset format, the lab record and revisions (normative); `claimset spec` prints the one your version follows.
- [Extensions](https://github.com/entrylib/claimset/blob/main/spec/extensions/README.md): what the format adds for one kind of work (qualitative coding, literature reviews, linguistic examples), and how to use one.
- [Skills](https://github.com/entrylib/claimset/tree/main/skills): the instructions agents follow, which `claimset guide` and `claimset init` give them.
- [Contributing](https://github.com/entrylib/claimset/blob/main/CONTRIBUTING.md): how the repository is organised, testing and releasing.

## Licence

The code is licensed under the [Apache License 2.0](https://github.com/entrylib/claimset/blob/main/LICENSE). The specifications are licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
