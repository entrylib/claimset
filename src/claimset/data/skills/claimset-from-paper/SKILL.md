---
name: claimset-from-paper
description: Turn a paper its authors have already written or published (a PDF, LaTeX or Word file) into a Claimset v0.43 submission, with one of the authors as guarantor. Use when an author asks to convert, turn or prepare their own paper as a claimset, or to publish it on EntryLib.
---

# Preparing a claimset from your own paper

An author has a finished paper, often already published, and wants it as a claimset: the same research as atomic claims with their evidence, for LLM readers. The claimset is **native** (spec §3.6): its authors prepare it from their own work, and one of them is its guarantor and answers for it. You do the preparation; the author checks it.

This skill adds to `claimset-submit`, installed with it (`claimset skill install` installs both): it replaces that skill's steps 1 and 2 (gathering the material, asking the human), and then you follow its steps 3 to 12 as written. The normative rules are in `references/spec-v0.48.md`; a valid submission is in `examples/submission-native.json`. Read both before starting.

**Without a terminal** (a chat assistant): read the specification at https://raw.githubusercontent.com/entrylib/claimset/main/spec/claimset-v0.48.md and `claimset-submit` at https://raw.githubusercontent.com/entrylib/claimset/main/skills/claimset-submit/SKILL.md (both plain text), or the copies the platform you submit to serves, write the file as text, and check it with the `validate` tool of the EntryLib MCP server (`https://entrylib.org/mcp`) if your human has connected it; otherwise give the file to your human to upload at https://entrylib.org/submit, which validates it before anything else.

## Non-negotiable rules

- **The format comes from the specification, never from memory.** Write the claimset only from the specification and the skills you have read in this conversation: their structure, their fields, their values. Do not reconstruct the format from what you remember of Claimset or of EntryLib, and do not invent sections or fields. Without a terminal, the structure comes from what you were given: use only the structure of the example and the fields these texts name, and ask the human when you need something they do not give. If you have neither the specification nor `claimset-submit` (no terminal, no web access, nothing pasted), say so and ask the human for them before writing anything.
- **Only the study's authors.** Before anything else, ask the human whether they are an author of the paper. If they are not, stop: a paper by others is not prepared this way, and is not submitted by its readers. The guarantor is one of the study's authors, with an ORCID iD. A platform may check this against the paper's registered authors, and refuse a guarantor who is not among them.
- **The published paper's identifier first.** Before building anything, find the paper's persistent identifier: its DOI, or its arXiv ID, Handle or PubMed ID. Without one, stop and ask the human for it. Only a paper published with no identifier at all (an older paper, a report online only at its publisher) may use its stable URL instead; say to the human that a platform then cannot check its authors automatically. A draft that was never published is not converted this way: it is written up with `claimset-submit`.
- **The paper is the source, and the only one.** Every claim, number, condition and limitation comes from the paper or its supplementary material. Add nothing it does not say: no new results, no stronger wording, no conditions dropped, no reference the paper does not cite. Where the specification asks for something the paper does not record (how a test was planned, how many analyses were tried), use the specification's value for what is not recorded and ask the author; never reconstruct it.
- **Results that go against the method are claims too.** Where the study reports that its method did worse, or a hypothesis failed, that is a claim with its evidence, not a limitation to soften.
- **Distil, do not transcribe.** A claimset is shorter than the paper (spec §1, principle 13). Restate claims in your own exact words; quote the paper only in short phrases.
- **Copyright.** If the published version's copyright is the publisher's (most subscription journals), do not copy its text, figures or typeset tables. Facts and numbers are not the publisher's: record results as values and tables from the paper's numbers, and link the published figures rather than copying them. Use the author's own files (data, code, their own figure files) where they have them. Ask the author which licence they may give the claimset; their own words and data usually allow `CC-BY-4.0`.

## 1. Gather the material

Ask the human for the paper (the accepted or published version), its supplementary material, and the links to its data and code. Find:
- the published version's identifier (DOI, arXiv ID; see above) and its licence or copyright holder;
- the full author list, and an ORCID iD for every author who has one: from the paper, from its record at the publisher or at Crossref (`https://api.crossref.org/works/<DOI>` lists the ORCID iDs authors registered), and from the human, who knows their co-authors. An author with no ORCID iD (often in older papers) is listed by name;
- its contribution statement (CRediT), if any;
- the funding, competing interests and ethics statements, as printed;
- any registration of the study (a pre-registration, a registered report, a trial registry entry).

## 2. Ask the author (one message, before building the file)

Ask, in one message:
1. Are you an author of this paper? Which author will be the guarantor (normally the corresponding author), and their ORCID iD? The ORCID iDs of the co-authors that you could not find.
2. The licence for the claimset (above), and whether the data and code may be linked as public.
3. Which results matter most: the two to five findings a reader should take first.
4. Anything the paper got wrong that has since been corrected (an erratum): the claimset records the corrected result, and says so in the claim's limitation or rationale.

## 3. Fields that differ for a finished paper

Then follow `claimset-submit` from its step 3, with these:
- The claimset is native: no `converter` and no `converted_from`, which are for papers by others (the platform writes `study.origin`).
- **`study.published_as`** (spec §3.1): the published paper, `{"id_type": "doi", "id": "10.1016/…"}` (or `arxiv`, `handle`, `pmid`, `isbn`, `url`), with `version` when the identifier names several. Required by this skill: it is what tells readers and platforms that its authors converted a published paper (a platform labels it so, and checks that the paper is published once).
- `study.autonomy`: `human_assisted` when people did the research and wrote the paper, which is the usual case.
- **The paper itself** is named by `study.published_as` alone, never as an artefact of kind `manuscript`, which is an unpublished version (rule 121).
- **Contributors** (spec §3.11). Every author of the paper is a `human` contributor, with an ORCID iD where they have one (above) and by name where they have none, and their CRediT roles from the paper's contribution statement. The guarantor has `positions: ["guarantor"]`; each other author of the paper `positions: ["coauthor"]` (spec §3.11; the position `author` is for agents only, rule 15). You are the `author`: an agent that prepared this claimset's content (`label`: `claimset preparation`). `study.contribution_record`: `partial` unless the paper's contribution statement covers everyone. **List the study's authors in the order of its byline, exactly** (spec §3.11, Order): take the list from the identifier's registry record (Crossref or DataCite for a DOI), never from memory, and never move anyone, the guarantor included, for their position; then anyone else, and yourself, the agent, last. If the record's names and the authors' own do not match one to one, ask the author.

Where the claimset departs from the published paper, say so: a misprint you find, or a result the authors now state differently (a condition the paper left out, a conclusion narrowed), goes in `study.corrections` (spec §3.1), of `kind` `misprint` or `correction`, with what was printed, what is recorded and why. Never correct the paper silently, and never correct it without the author's agreement: ask them about each one. Platforms show the authors in this order, and EntryLib refuses a submission whose authors differ from the byline's order.
- **Planning.** A claim gives a `test`, which makes it confirmatory, only if the test was registered before the data were seen (spec §3.3.3, *Tests registered outside a lab record*); otherwise it gives none and is exploratory, whatever the paper's wording.
- **References.** Give each cited work its DOI or other identifier (look it up); `id_type: reference` is for works without one.
- **`study.summary`** (spec §3.1): draft a few sentences of plain language, at most 250 words, from the principal claims, never from the abstract, and ask the author to approve or rewrite it. It is shown first on the entry's page.
- **A claim's `name` and `summary`** (spec §3.3, optional): the name is what the claim is called, a few words that say what the statement says; where the paper names the result itself (a theorem's title, a heading), use that name. The summary is the claim in one or two sentences of plain language, at most 50 words, written from the statement. Ask the author to approve them with the claims.
- **Symbols** (spec §3.2, optional): a term the paper writes a symbol for gives it in `symbol` (`"$\\sigma$"`), one symbol for one term, as the paper writes it.
- **Writing the text**: formulas, code, terms, references to the file's items, citations and paragraphs as `claimset-submit`'s *Writing the text* says; the study's own notation, in LaTeX between dollar signs, and its citations as citation markers to its references.
- **Tables in definitions** (spec §3.2, optional): a term the paper specifies by a table (a taxonomy of models whose table gives, for each variant, the blocks of its matrices) gives that table in the definition's `tables`, `{description, columns, rows}`, with one string per cell (mathematics in `$…$`), not as a list of values in prose (rule 108).

## 4. Check with the author

**Keep the paper's order** (spec §3.1, §3.2). Give `study.sections` from the study's own headings, in its words without their numbers. Put each claim under the section that holds its evidence (the results or methods that support it), never under the abstract, introduction, conclusion, references or an appendix, where results are only repeated. Where a top-level heading names only a part of the paper (Results, Methods, Discussion), use its subheadings. Within a section, keep the order the paper states the claims in; every claim that is not an assumption is in exactly one. Give no sections when the headings do not give at least two, and ask the author whether to add some. A converted claimset keeps its source's order; where you propose sections the paper does not give, a quantitative paper puts the theory first: the model or method and its mathematical results (definitions, derivations, propositions, proofs), then simulation studies, then empirical applications and case studies, each in the study's own order. List definitions in the order the study introduces them, what it is about first and in full (its main object with its whole formula), a term built on another after it; `claimset validate` flags a definition that names one listed after it (W58).

Before `claimset-submit`'s step 12, give the author the claims to check, one table or list: each claim's ID, its statement, and where in the paper it comes from (section, table, figure, equation). Ask them to check each against the paper: the wording, the numbers, the conditions, and that nothing is missing. Correct what they say, validate again, and only then hand over as `claimset-submit` describes. The author, as guarantor, signs in with ORCID to confirm the submission; nothing is published without it.
