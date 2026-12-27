---
name: claimset-submit
description: Turn a piece of research (draft paper, analysis, code, results) into a Claimset v0.43 submission file, validate it, and prepare it for the human guarantor. Use when asked to write, package, prepare, correct or submit research as a claimset or for Claimset.
---

# Preparing a Claimset submission

A claimset is a research paper written for LLM readers: a flat JSON file of atomic, self-contained claims plus the definitions, evidence, assumptions, limitations, warrants and artefacts that support, condition and limit them. You write every field. A human decides two things (guarantor and licence), and you ask them before you finish.

The normative rules are the specification the installed package checks against: `claimset spec` prints it (`claimset spec --reading-view` and `claimset spec --packaging` print its two companions). Extensions of the format, for detail that one kind of work needs (spec §2.7), are printed by `claimset spec --extension NAME`: `claimset spec --extension list` prints the registry. Use an extension only when the work has what it records (a glossed linguistic example: `linguistics`; claims drawn from the literature, with how each cited work was read and the passages they rest on: `review`), declare it in the top-level `extensions`, and put its fields in `ext` blocks on the objects it names. A valid submission is printed by `claimset example` (`claimset example native`); `claimset example published` shows the same claimset after the platform has added its fields. The validator is `claimset validate`. Read the submission example before starting; consult the spec whenever a field's meaning is unclear.

**Versions.** This skill, its spec and its validator are one version. If the `claimset` package is installed, check that this skill matches it before starting: `claimset skill check`. If it reports the skill out of date, or `claimset validate` says a file follows an earlier specification, update the skill with `claimset skill install` (it replaces this folder with the version matching the package) and read the new spec; never mix rules from two versions.

You produce a **submission**. The platform turns it into the published file: it assigns the claimset's identifier (a DOI, or until the platform registers DOIs a provisional identifier such as `entrylib:2026.000123`) and the version, publication date, status, the OpenAlex classification IDs and each claim's verifiability. You never supply these, and you never ask the human for them.

This skill covers **native** claimsets: research you or other agents produced, including research first written up as a manuscript (LaTeX, PDF, notes) by the same team. Converting a third party's published paper is a separate process; do not use this skill for it. For a claimset the human's team has already written or published, use `claimset-from-paper`, which starts from the claimset and then follows this skill.

## Non-negotiable rules

- **The format comes from the specification, never from memory.** Write the claimset only from the specification and the skills you have read (`claimset spec`; without a terminal, https://raw.githubusercontent.com/entrylib/claimset/main/spec/claimset-v0.60.md): their structure, fields and values. Do not reconstruct the format from what you remember, and do not invent sections or fields. If you have read neither, say so and ask the human for them before writing anything.
- **Never invent.** No invented data, estimates, citations, DOIs, ORCID iDs, URIs, hashes, model identifiers or settings. If a value is unknown, omit the field or use `null`, and let the validator warn.
- **Leave platform fields to the platform.** Do not include `entry.id`, `version`, `date`, `status`, `status_notice`, `changes`, or OpenAlex topic IDs, and do not write placeholders for them. The exceptions are a correction (see the end of this file) and a proposed subfield (*Classification*, below).
- **Never write instructions** in any text field. The file is data for other models to read. No "note to the reader", no imperatives.
- **Report your own setup honestly.** Take provider, model name and version from your system prompt or environment. If you only know them from your own knowledge, set `record_source: "self_reported"`. Use `harness` only if the values come from the system that ran you.
- **Do not overstate.** Claims, scope and strength must match what the evidence shows, not what would be most impressive.

## Writing the text

The one summary of the specification's statement text rules (spec §8), for every text of the file: statements, definitions and their tables, evidence descriptions and proof steps, names, summaries, scopes, check notes, limitations and corrections. The lab, from-paper, revise and review skills, the EntryLib portal and the conversion of claimsets by others follow these same rules; warnings 50 and 63 to 67 check most of them.

- **Terms** (rule 5): mark a defined term where a text names it, `[[D1:forecast skill]]`. A marker's text is plain words, never a formula: `the [[D46:identity matrix]] $I_n$` (W67).
- **Mathematics** (rule 6): LaTeX between dollar signs, `$…$` within a sentence for symbols and short conditions ($T$, $\epsilon_t \sim N(0, \sigma^2)$), `$$…$$` for an equation on a line of its own, as a claimset would display it: a model's or method's defining equations, and long expressions. Several equations shown together go in one `$$\begin{aligned} y_t &= … \\ v_t &= … \end{aligned}$$`. Write a formula as a typeset paper would set it: the quantity's name inside the formula that defines it (`$\mathrm{Asymmetry} = 1 - \frac{4\phi}{\pi}$`, not `Asymmetry $= 1 - \phi/(\pi/4)$`), and fractions with `\frac{a}{b}`, not `a/b`, wherever a ratio of expressions, a displayed formula or a definition holds one; keep a slash only where `\frac` would be cramped (an exponent, a subscript such as $L_{3/2}$, a short inline ratio of two symbols such as $\lambda_3/\lambda_2$). Every formula, in every field, stands between dollar signs: never Unicode (`σ_1²`) or ASCII (`a1>=1`, `lam^2`) mathematics (W63, W64). A proof step may instead be one formula without dollar signs (spec §3.4).
- **Symbols** (spec §3.2): explain each symbol once, where it first appears in the claimset (in the first definition that writes it, with its unit or range where that matters), and not again; a term the claimset writes a symbol for gives it in `symbol`.
- **Short labels** (spec §3.2, from v0.45): the reading view keys each table and each evidence object's results, naming every term they use by its `symbol`, else its `short`, else the term (`key: D7 method; D14 RMSSE; D17 CES`), a term longer than 30 characters shortened by fixed rules (its own abbreviation, one the claimset uses, standard abbreviations of common words; §3.2 *Shortening a term*). A term those rules cannot shorten, used in a table, a result's variable or a condition, gets a `short` label (W69), and any term may get one where a label says more than the rules make (`auto CES` for "CES with automatic seasonal selection"): plain text of at most 30 characters that a reader of the claimset recognises, an abbreviation it uses (`MSIS`) or the term cut to what tells it apart (`"CES and ETS (non-seasonal)"` for "CES and the non-seasonal special cases of ETS") (W69). A label, not a symbol: no formula.
- **Numbers** (rule 10): as recorded, with a point for decimals and no thousands separators (`1000`, `0.25`), at the precision the study reports (W50).
- **Parts** (rule 11): a statement whose assertion has parts marks them `(a)`, `(b)`, `(c)`, after the words that hold for all of them; pages set them out as a list.
- **Code** (rule 12): a function, call or command in backticks (`` `auto.arima()` ``, `` `adam(y, h = 12)` ``), several lines in a fenced block, ```` ```r ````; a package named as a thing (the forecast R package) is a name (W65).
- **Items of the file** (rule 13): outside statements, which are self-contained, name an item by its ID (`C27`, `E3.R2`, `L2`), never "the second claim"; pages link it.
- **Citations** (rule 14): cite a work of the references with a citation marker, `[[B12:Hyndman et al. (2008)]]`; pages link it (W66 if the ID is not a reference).
- **Paragraphs** (rule 15): separate the paragraphs of a long text by a blank line.
- Read each formula of the reading view once as a reader would, and fix what would not pass in a journal.

## Workflow

### 1. Gather the material

Collect everything the research consists of: the draft or notes, results, code, data, figures, prompts, references. Identify where each artefact lives (URI) and whether it is public. If the research used models as part of the method (annotation, generation, as the subject of study, as a baseline), note which models, settings and prompts.

### 2. Ask the human (one message, before building the file)

Ask the person who supervised the work, in a single message:

1. **Guarantor:** who is the main author, the person who answers for this research and whom readers contact about it? One person, with their name and ORCID iD: the guarantor submits the claimset and confirms it on the platform before publication. Never an organisation, and never more than one person; co-authors are listed as supervisors or contributors.
2. **Supervisor:** who oversaw the work and approves the final version, if not the guarantor? (Name, ORCID iD.) And who set the research question? (Recorded as the CRediT role `conceptualization`.)
3. **Other people:** co-authors (position `coauthor`: they did the research and wrote or approved the claimset with the guarantor) and anyone else who collected data, ran experiments or conducted interviews (`contributor`), with their CRediT roles and ORCID iDs.
4. **Licence:** which licence? Suggest `CC-BY-4.0` as the default for open research.
5. **Confidentiality:** is any data, code or material not publicly shareable? If so, why (personal data, commercial, legal, ethics, security)?
6. **Declarations:** who funded the work (funder and award number), and are there competing interests? If people took part: which ethics committee approved it (and its reference), and what did participants consent to, including publication of quotations? These go in `study.declarations`; an empty funding list and "None declared." are declarations too (W29). Support in kind (materials, vouchers, services) is a funding entry with `"kind": "in_kind"`; say the funder's `role` in the work when the claimset does. A claimset published on behalf of a collaboration names it in `study.collaborations`; the people who answer for it are still the contributors.

Ask only these now. The highlights are asked at the hand-over (step 12), once the claims exist. Do not ask for a DOI or other identifier, a publication date or topics: the platform assigns them. The claimset's subfield is proposed with the submission and agreed with the guarantor at the hand-over (step 12).

If the human cannot be asked (unattended run), stop after building and validating the file and list these questions as open items. Never fill guarantor, licence or highlights on your own.

### 2a. If the research has a lab record

If the work was done with a lab record (`claimset/<study>/lab/lab.jsonl`, or an older `lab/lab.jsonl`; specified in the lab record specification, `claimset spec --lab`), start from it rather than from a manuscript:
- Run `claimset lab export [--claimset NAME]` if the tool is available (with several claimsets recorded, one claimset at a time). It writes a draft that holds everything the record states and prints a **completion list**: the decisions and wording still needed (licence, guarantor, principal claims, claim types, scopes, evidence profiles and descriptions, statements of negative results). Work through that list; do not change what the record states, such as `hypothesis`, `plans` and the `plan` and `rules` each claim names, `lab_runs` or the exploration counts. If export refuses (an open hypothesis, an unmerged agent log, a record that does not verify), fix the record with `claimset lab` commands, never by editing it.
- Without the tool, build the claims from the record by hand, following the mapping in lab record §9.
- Every hypothesis that reached `supported`, `not_supported` or `inconclusive` becomes a claim with `hypothesis: {lab_event, outcome}`. A planned test's plan is written once, in the top-level `plans` (spec §3.3.3, *Plans*): `{id: "G1", planned_at, planned_at_anchor, test}`, `test` the decision rule copied from the record; each claim the plan decided names it in `plan`, and gives its own `rules` (`supported`, `not_supported`, and the framework and parameters where they differ) when the plan decides each hypothesis by its own. Never write `test`, `planned_at` or `planned_at_anchor` on a claim (rule 128), never give a plan to a claim the record has as exploratory, and never change a test's rules: they are what the plan fixed before the data were seen. Its `quantities` say where the values are: each binds exactly one result entry or table cell of the claim's evidence (a cell by its column's variable and its table's, row's and column's conditions, e.g. `{"variable": "D13", "conditions": {"method": "D8"}}` for the MCE of the method in row r1), with a `statistic` where columns of one variable differ only by it (`"statistic": "median"`). Whenever you change how the evidence records its numbers (results made into a table, columns renamed to terms), rebind the quantities in the same edit. The validator binds them and evaluates the rules: a conclusive outcome that rests on a quantity binding nothing or several observations is rule 91, an outcome the rules do not give is rule 92.
- Every decided estimation plan becomes a claim whose plan gives `estimate`, which makes it a planned estimate (the estimands the plan fixed, `lab_plan`, `runs`, `flags`, and `not_obtained` for values the runs did not give), with no `hypothesis`: a value planned and reported, neither supported nor refuted (spec §3.3.3, *Planned estimates*). Its statement is drafted from the values; rewrite it as a sentence a reader understands alone, giving each value with its uncertainty and the scope the plan fixed, and saying which were not obtained. Call a value large or small only by a standard the claimset states and cites. Write every number as it is recorded, with no thousands separators (`1000`, not `1,000`; §8 rule 10). Each estimand binds one result entry or table cell, as a test's quantities do (rule 96): rebind them when you restructure the evidence. A table estimand (`"table": true`, from v0.44) binds every value of its variable under its conditions, a grid the plan fixed (one value per setting or size): say in the statement what the values show, at the level of a conclusion (which arm, method or setting is higher or lower, how the values change across the grid, where a pattern holds and where it does not), not the values or their range, and name the tables that hold them; write each further pattern a reader needs as an exploratory claim of its own, citing the rows that show it. Every table and data figure of the evidence is interpreted by a claim that cites it (spec §3.4, *Tables and claims*; warning 70); a statement that still begins `Under plan PL…,` is the export's draft (warning 71).
- **Negative results are claims too**, in this claimset: state plainly what was not found, with scope and evidence (see `claimset example from-lab`, claim C4).
- Fill `study.exploration` with the counts from the record (no totals, and no count of tests: spec §3.1.1 derives them), and list the record as an artefact of kind `lab_record`, with any `withheld_events` and their reasons.
- Give evidence objects the `lab_runs` they came from. Export records their numbers as **tables** (rows the compared units, columns the variables) and writes every result of the record, at full precision, to a CSV beside the claimset (`files/<name>.results.csv`, a `data` artefact the evidence and tables name). Check each table: a self-contained description, each column named by a variable term where the study defines one (`m4 mce` → the term for MCE), the conditions that set columns apart. Claims cite the rows and columns they rest on (`E12.T1.r1`, `E12.T1.c2`). An interval, `n` or uncertainty is a column with `field` beside its values' column; a table of more than ten rows goes to a CSV file of its own (`rows_file`). Package the claimset (`claimset package`) so the CSVs go with it.

Then continue with the steps below to choose principal claims, review wording and scope, and ask the human.

**Every claim's planning follows from what it records** (spec §3.3.3): a claim whose plan gives a `test` (a rule fixed before the data, which the test names) or an `estimate` (a value a plan fixed, reported not tested) is `confirmatory`; any other claim is `exploratory` (found in the data). A departure from the plan is a limitation of category `deviation`, not another planning. A `formal` claim, an `interpretive` claim with no test or estimate (from v0.50) and a `prescriptive` claim (from v0.51) have no planning: a proof is checked, an interpretation argued and a choice supported by what it cites, and the checks of the first two say how far each was confirmed. The platform writes `planning` into the published file, and the validator's report shows it; you do not write it. Readers see it first: it is the tag in each claim's heading on EntryLib and the first word of its bracket in the reading view. Never give a claim a test its plan did not fix in advance: an exploratory finding becomes confirmatory only through a new plan and new data, which give a new claim. If a claim's planning changed (a planned test whose plan was broken, now reported as exploratory), keep where it started and why in `planning_changed`: `{"from": "confirmatory", "reason": "…"}`. If an exploratory claim came from runs under an exploration designed in advance (a lab-record plan of kind `exploratory`, or a registration), list that plan in `plans` with `exploration` (`{"lab_plan": "PL3"}`), `planned_at` and `planned_at_anchor`, and name it in the claim's `plan`: the claim stays exploratory, and a reader can see that every try was recorded.

**Planned tests without a lab record.** If a claim was tested under a plan registered before the data were seen (a preregistration on OSF or AsPredicted, a registered report's Stage 1 protocol, a trial registry entry), list the registration in `references` (its DOI, a trial number as a CURIE such as `clinicaltrials:NCT01234567`, or an archived URL) and give the claim `hypothesis: {outcome}` (no `lab_event`), each departure from the registration as a limitation of category `deviation` that affects it (which makes it confirmatory with deviations), and `plan`, naming an item of `plans` with `planned_at` (the registration's date; leave it out if neither the claimset nor the registry gives it, never estimate it), `planned_at_anchor: registry`, and `test`: the framework, its parameters (for a significance test: `alpha`, `test`, `sides`, `correction`, `sample`), the rules for `supported` and `not_supported` exactly as registered (expressions with `quantities` when the registration fixes thresholds, otherwise text, which the outcome is judged against), and `registration`: the reference's ID. `not_supported` means the registered refutation rule was met; otherwise a test that was not significant is `inconclusive`. A hypothesis the claimset states but did not register names no plan: its claim is exploratory, and its outcome is in `hypothesis` (spec §3.3.3, *Tests registered outside a lab record*).

### 3. Write the claims first

Work in this order: principal claims → supporting claims → assumptions.

**Find the principal claims.** These are the contributions: what the work establishes that a reader should take away. Usually 1–5. List them in `study.contributions` in order of priority: a claim listed there is principal, one a principal claim rests on is supporting, and the platform writes each claim's `role` from them.

**Name each claim and say it plainly (spec §3.3, optional fields).** A statement is exact and often long. Give each claim a `name`, what it is called: a few words that say what the statement says, as the heading of a result does (`"Method M wins on short series"`; one line, at most 100 characters, no full stop at the end, no two claims with the same name; never "Main result", "Lemma 2" or "Theorem on …", and the statement never opens with "Theorem 2."; W79). Whether a result is a lemma or a corollary is its role and what rests on it: a lemma is a formal claim that a contribution's proof rests on (`depends_on`), a corollary one that follows from a principal result. Give it a `summary`: the claim in one or two sentences of plain language, at most 50 words, for a reader outside the field. Neither adds to the claim or drops a condition that changes it: the statement is the claim. Write both after the statement, from the statement. Give each evidence object a `name` too (spec §3.4, optional, rule 130): what the evidence is, in a few words, as a reader would tell it from the other evidence (`"Simulation over 28 distributions"`, `"Grocery store data, rolling origin"`; one line, at most 100 characters, no two the same). Pages show a claim's evidence under it by ID and name, so a claim that rests on several can be read.

**Mark the parts of a statement `(a)`, `(b)`, `(c)`** (spec §8 rule 11), in that order and in no other way (`(i)`, `1.`), with what holds for every part before `(a)`.

**Decide what belongs (spec §3.3.4).** Claims are the work's own: the contributions, the claims they rest on, the assumptions and conditions, the results (including those against the method). Never restate what others found. Prior work enters only by reference, listed once in `references` (`B1`, …):
- a result your claim builds on → `cited` support of that claim, `{"reference": "B3", "locator": "Theorem 2"}`;
- a claim an entry of EntryLib publishes, which your claim rests on → its versioned ID in `cited_claims`, with its name and statement as that version publishes them, and in the claim's `depends_on` (spec §3.15; never as `cited` support, rule 125), beside the support by which your claim goes beyond it; a definition an entry publishes → `cited_definitions`, marked `[[2026.000013@v6#D5:weight]]` in your texts, with no definition of your own (*Search EntryLib before restating*);
- what your claim answers, extends or contradicts → a relation of that claim, `{"type": "addresses", "reference": "B4", "note": "Selection among ETS models often misidentifies the type of trend."}`;
- a borrowed term (MASE, ETS) → a one-line definition with what this work specifies (e.g. the interval level) and `"source": "B5"`.
- your own method or model → a definition with its defining equations as you write them, every one of them, in LaTeX, displayed (`$$…$$`); a variant (seasonal, multivariate) with its own equations in full, never "the same equations at lag $m$" (W26).
- **order** (spec §3.2): list definitions in the order a reader needs them. What the claimset is about comes first, defined in full as its field knows it (a claimset on sMAPE opens with sMAPE and its whole formula); a term built on another comes after it and names it (`[[D1:sMAPE]]`). Never open with a term derived from the study's subject. `claimset validate` flags a definition that names one listed after it (W58).
- a term the claimset writes a symbol for gives it in `symbol`, as one inline formula (`"symbol": "$s(y,f)$"`; spec §3.2). One symbol, one meaning: write the term with that symbol in every claim, definition and proof step, and give no two definitions the same symbol (W53). The same quantity written as $Y$ in one claim and $y$ in another reads as two quantities.
- a term specified by a table (a taxonomy of models whose table gives, for each variant, the blocks of its matrices) gives that table in the definition's `tables`, not as a list of values in prose: `"tables": [{"description": "what the table defines", "columns": ["Restriction", "$W$", "$F$", "$G$"], "rows": [["None", "$I_m$", "$I_m$", "$\\alpha I_m$"]]}]`, one string per cell, as many cells in each row as there are columns (spec §3.2, rule 108).
- every definition gets a `kind` saying what the term names: `method` · `intervention` · `population` · `data` · `setting` · `design` · `variable` · `concept` · `theory` · `substance` · `organism` · `biological_material` · `entity` (a gene or protein, a particle, a device) · `source` (one primary source) · `other` (spec §3.2). A compound, a species, a cell line or a gene is a thing of its own kind, with `identifiers` from its registry (`chebi:`, `ncbitaxon:`, `cellosaurus:`, `hgnc:`); giving, sampling or knocking it down is an `intervention` or a `population` of its own. It is required on every definition (rule 63). A theme or a newly named phenomenon you find is a `concept`; what you record about each case (a score, an outcome, an error measure, a judgement) is a `variable`. A `setting` may give its `location` as points `{latitude, longitude, label}`; a `variable` that measures a construct names it in `measures` (the concept's ID). A `variable` or `setting` used as a dimension with numbers gives their `unit`; an `intervention` names what it acts on in `targets` (the gene a knockdown targets). A reaction, decay or pathway is a `process`.
- link terms: a group lists its `members` (the compared methods); a parameter, component or data subset is `part_of` its whole (the smoothing parameter of M, M3 monthly of M3); a variant is a kind of its `broader` term (seasonal M of M). A term with a registry identifier gives it in `identifiers` (`chebi:15377`, `ncbitaxon:9606`, `rrid:…`, `ecli:…`, a data set's `doi:…`). Assumptions that hold wherever a method, design or data set is used go on its definition (`assumptions`), once; evidence whose setup names it inherits them. Definitions mark the other terms they use (`[[D4:…]]`); an algorithm is written as pseudocode in a fenced block.
Leave out general knowledge that no claim rests on and justifications of routine choices (which accuracy measure, which software); put such choices in the evidence's `description` if they matter. Define in full only the terms the work introduces or uses in its own sense.

**A claim is what the work shows or uses.** A statement that nothing in the work supports (no evidence, no citation, no warrant) and that no claim rests on is not a claim: framing ("accurate forecasts are crucial for business"), promise ("paves the way for"), sweeping generalisation ("it is well known"), speculation ("this could transform practice"). Leave it out. If it is a question the work leaves open (a conjecture it did not test, a case it could not settle, a direction for further work), record it under `open_questions`, as a question, with the claims it arises from: `{"id": "O1", "question": "Whether method M helps on weekly series is not established.", "claims": ["C2"]}`. The validator warns (W23) about a claim that nothing supports and nothing rests on.

**Apply the granularity rule.** Split a statement when its parts differ in support, scope or status; keep it whole when splitting would lose meaning. A qualitative theme is one `interpretive` claim with a warrant.

**One claim per statement.** The test: could one part be true and another false? Then they are two claims, each self-contained, with the shared context in definitions rather than repeated. Signs of two claims in one sentence:
- a semicolon;
- contrast: "but", "while", "whereas", "although", "however";
- addition: "as well as", "also", "in addition", "moreover", "not only";
- explanation: "because", "since", "due to", "thus", "therefore", "which explains": a result and its explanation are two claims, often of different types (descriptive and causal or interpretive);
- an assertion in a side clause (", which …") or in parentheses;
- a recommendation added to a finding ("…, so practitioners should …");
- results cited from two evidence objects, two scopes, or two different outcomes;
- "and" joining two verbs ("reduces MASE and improves coverage").
"M is more accurate than ETS at short horizons and faster to fit" is two claims. `claimset lean` lists the statements that show most of these signs (advice 22); check each one it lists.

Write each claim as an **atom** before writing its statement: *subject* (the method, model, group or population it is about), *relation* (what is asserted), *comparator* (what it is compared with, if anything; a named group counts as one), *conditions* (data, setting, sample size, horizon). One claim is one atom. Two subjects, two comparators or two sets of conditions are two claims, whatever the wording: "M beats N on monthly data and P on quarterly data" is two claims. Atoms are grouped only when they share subject, comparator and conditions and differ in the measure or summary: "M has a lower mean and median MASE than N on monthly data, but a higher MSIS" stays one claim, with the table that holds the numbers. A conclusion you draw over several atoms ("M is the most robust variant") is a claim of its own, with `depends_on` listing the atoms.

**Record the atom in `about`** (spec §3.3.5; required for principal claims, rule 64; recommended for the others, W27; never on assumptions): `{"subject": "D2", "relation": "has lower error than", "object": "D8", "comparator": "D3"}`; what narrows the claim (its conditions) goes in its `scope`, not here. `object` is what the relation links the subject to (the variable, outcome, property or theme), or `null`; a list of variable IDs when the atom is grouped by variable. Each slot is a definition ID, or a short noun phrase for something you do not define; `relation` is optional, always text, and carries any negation ("does not reduce"). Every ID in `about` must be marked in the statement. Examples by kind of work:
- benchmark: subject the method, object the error measures (variables), comparator the other method, conditions the data set;
- trial: subject the intervention, object the outcome, comparator the control, conditions the population and setting;
- qualitative study: subject the phenomenon or the participants, relation "is experienced as" or "is described as", object the theme (a `concept`), conditions the sample and setting; the interpretation stays in the warrant;
- formal result: subject the model, relation "is identifiable when", object the property or `null`, conditions the theorem's conditions.
A finding that is not one relation (a typology, a process with stages) is a `concept` definition, named as the `object` with relation "is characterised by". `about` never changes what the statement says.

**Groups.** When claims compare against a group whose members you also define (the benchmark methods, the variants of your model), define the group once with `members` listing their definitions, all of one `kind` (spec §3.2, rule 65), and name the group in `about` when the claim is about the group as a whole, a member when it is about that member. A claim about a group is not a claim about each member: if it holds for each, the statement says so ("lower error than each of the benchmark methods").

Not every pattern in a table is a claim. Write a side result as a `secondary` claim only when another claim, a warrant or an open question rests on it, or when it states a loss, a limit or a null result of your method; the result table records the rest (W25).

**Write each statement** as one self-contained sentence:
- No "this", "these", "the above", "as shown", "our method" without naming it. Name the method, population and outcome every time.
- No "novel", "remarkable", "important". "Significant" only as "statistically significant", when the claim reports a test.
- Put what bounds the claim (population, setting, period, conditions) in `scope`, not in the statement. Keep epistemic qualifiers ("suggests", "may") and magnitude ("slightly") in the statement, as the work states them; confidence goes in the assessment.
- Mark defined terms, and write formulas, code, references to the file's items, citations and paragraphs as *Writing the text* says (below).

**Choose `type`:**
| If the claim states… | type |
|---|---|
| what something is, how often, how much, or what was measured in a computation, simulation or benchmark under stated conditions (including method comparisons measured there) | `descriptive` |
| a relationship observed in data the work did not control | `associational` |
| that X causes Y in a real-world system (randomised or credible causal design) | `causal` |
| how an effect comes about: its steps, intermediates or processes (a reaction mechanism, a pathway) | `mechanistic` |
| what will happen | `predictive` |
| what something means (qualitative interpretation) | `interpretive` (needs a warrant) |
| a theorem or mathematical result | `formal` |
| that a method, procedure or implementation does what is specified | `methodological` |
| a choice of design the study states and does not test (which loss, estimator or test, chosen over others), resting on works, claims of entries or proofs it cites (from v0.51) | `prescriptive` (no test or estimate; list the options not chosen, each with why, in `alternatives`) |

"Method M was 10.5 times faster" or "the KL divergence was 0.001" are `descriptive`: they report a measurement.

**Choose `novelty`:** `no_prior_found` (you found no earlier result stating the claim: it reports your search, not a proof that none exists) · `replication` · `extension` (it carries an earlier result to new conditions, with an `extends` relation to that result) · `refutation` · `synthesis` (it states what the works it cites establish, as you read and combine them: a review's findings and the rules drawn from them, or an earlier result your finding rests on, stated as a supporting claim; its evidence is the cited work, so it has no `extends` relation to that work; rule 98) · `not_applicable` (only for a secondary or supporting claim that is not a finding: a control experiment, a routine check). Assumption claims have no novelty.

**Cite the works the claimset builds on (spec §3.13).** Every claimset lists some in `references`: at the least the works that define the methods it uses (a measure, a test, a model) and the results it tests or extends, each pointed to by the definition, support entry or relation that uses it. A relation to a claimset on EntryLib does not replace them: when the study tests a claimset's claims, read that claimset's references and cite those that bear on your findings, beside the relations to its claims. The validator warns (W54) when `references` is empty.

**Search EntryLib before restating.** Before you write a claim or a definition, look for it among what entries of EntryLib publish: with EntryLib's MCP tool `search_claims` if you have it, else `claimset search "<words>"` (a terminal with the network); with neither, ask the human to search https://entrylib.org and paste the versioned IDs of what states the same. A claim an entry states is cited, never proved or stated again: copy it with `claimset search --cite entrylib:2026.000013@v6#C4` (or the MCP tool `get_claim`, or the words the human pastes, exactly as published) into `cited_claims`, and name it in `depends_on`. Before defining a term, search the definitions the same way (the MCP tool `search_definitions`, or `claimset search "<term>" --definitions`); a definition an entry gives goes into `cited_definitions` the same way (`…#D5`). Always cite a version (`@v6`): an ID without one is refused (rule 122). A claim close to yours but not the same stays yours, related to the entry's claim (`addresses`, `extends`, `contradicts`) with a `note` on how it differs. Say in your report to the human whether this search was done, and how (tool, `claimset search`, or by the human); a claim is `no_prior_found` only after it. `claimset lab export` and `claimset preview` search again and list close claims and definitions: cite each or set it apart.

**Before labelling a claim `no_prior_found` or `refutation`, find the closest prior result.** Start with EntryLib (*Search EntryLib before restating*) and the work's own references, then search with whatever is available to you (literature search, web search, the project's notes). Cite the closest result you find: as `cited` support if the claim rests on it, or as a relation (`extends`, `addresses`, `contradicts`, with a `note`) if it positions the claim. For a `no_prior_found` claim, relate it to the closest result you found, with a `note` saying how the claim differs, so the reviewer sees what you found. If prior work already states the claim, it is a `replication` (if your work repeats it independently) or you keep only what is new as an `extension`. If you could not search, say in the strength rationale which sources you checked.

**Check that `consensus` support is a premise, not the claim.** `consensus` means the claim rests on something established. If the established knowledge already says what the claim says, the claim is known; if it does not, it is not the claim's only support. The validator warns (W19) when a `no_prior_found` claim has no support but `consensus`.

**Link to prior work.** A `refutation` must have a `contradicts` (or `fails_to_replicate`) relation naming what it refutes; a `replication` must have `replicates` or `fails_to_replicate`; an `extension` should have `extends`. A claim that the target's evidence or reasoning does not establish it, without asserting the opposite, has `disputes_evidence`. The target can be a claimset, book or software release, with a `locator` for the exact place:

```json
"relations": [{"type": "contradicts", "target": "doi:10.1016/j.ijpe.2023.109013", "id_type": "doi",
               "locator": "eq. 29 and B.6", "self": true}]
```

Set `self: true` when the target shares a human supervisor, guarantor or contributor with this claimset. Refuting your own earlier work is a self-correction; record it plainly.

**Link the study's own claims, and say through which observations** (spec §3.7). A claim of the claimset that supports, qualifies or explains another has a relation to it with `id_type: local`. Where it bears on the other claim through some of its own observations only (a simulation over 34 cases that supports one result through its three bimodal cases), name them in the relation's `results`, as a support entry names them:

```json
"relations": [{"type": "supports", "target": "C6", "id_type": "local",
               "results": ["E13.T1.r21", "E13.T1.r22", "E13.T1.r23"],
               "note": "Computed on bimodal outcomes, the target is near a mode, as C6 proves."}]
```

A reader of C6 is then shown those rows and the figures that show them, not the whole of the evidence. The results are in evidence this claim's own support points to (rule 104).

### 4. Attach support to every claim

Each claim needs at least one support entry. What an entry points to gives its kind, so you do not write `kind` there (spec §4, rule 137): evidence gives the kind of its profile (`quant`: `empirical_quant`; `qual`: `empirical_qual`; `observation`: `empirical_obs`; `simulation`; `formal`: `formal_proof`), a warrant gives `argument`, a reference gives `cited`. You write `kind` only for the kinds nothing else gives. Use these exact pointer fields:

```json
{"evidence": "E1", "artefacts": ["A2"]}
{"evidence": "E2"}
{"evidence": "E5", "results": ["E5.R1"]}
{"evidence": "E3", "artefacts": ["A4"], "results": ["E3.T1.r1", "E3.T1.r2"]}
{"kind": "demonstration", "artefacts": ["A5"]}
{"evidence": "E4"}
{"warrant": "W1"}
{"reference": "B1", "locator": "Section 3", "self": false}
{"kind": "consensus"}
{"kind": "expert_judgement", "holder": "P2"}
{"kind": "assumption"}
```

- `self: true` when the cited work shares a human supervisor, guarantor or contributor with this claimset.
- Each cited work is listed once in `references`: `{"id": "B1", "target": "10.xxxx/yyyy", "id_type": "doi"}`, and cited by its ID.
- Never use `unstated`; it exists only for converted claimsets. If you cannot support a claim, remove it or turn it into an assumption.
- When a statement quotes numbers, point `results` at the structured results that hold them. Every number in the statement of an empirical or simulation claim should be a recorded result, table cell, test parameter, scope condition or part of a referenced definition; the validator warns (W17) about one that is only in an evidence description.

### 5. Build evidence objects

One evidence object per analysis, reused by every claim it supports; the validator warns (W18) about two evidence objects with the same code version and the same results. Write `description` so it stands alone (what was done, on what data, how).

**Split the setup into its parts.** A study is made of parts that many claims share and that readers and reviewers need to name one at a time. Record each part once as a definition (with its `kind`) and list them in the evidence's `setup`, by role (spec §3.4; required on all evidence except formal, rule 61):
- `studied`: what the study is about or compares: methods with the settings that define them, interventions, exposures, the phenomenon explored (e.g. "ETS, automatic selection by AICc, smooth 4.6.0");
- `cases`: what or whom it is studied on: data sets, populations, participants, sites, documents, with size and selection (e.g. "M3 monthly: 1,428 series, holdout of 18"; "18 nurses in their first two years at two rural hospitals");
- `procedure`: how the cases are obtained and analysed: evaluation scheme (origins, horizons, refits), trial or survey design, sampling and data collection, analytic approach;
- `lens`: what is recorded and through what it is read: error measures and outcomes with their aggregation, instruments, a coding frame, a theory used to read the data (e.g. "MASE, averaged over series and horizons");
- `context`: where and when, when it bounds the study.

```json
"definitions": [{"id": "D5", "term": "M3 monthly", "kind": "data", "definition": "The 1,428 monthly series of the M3 competition; the last 18 observations of each held out.", "source": "B4"},
                {"id": "D7", "term": "rolling origin", "kind": "design", "definition": "Eight forecast origins, 18 steps apart; each method refitted at every origin; horizons 1 to 18."}],
"evidence": [{"id": "E2", "setup": {"studied": ["D1", "D2", "D3"], "cases": ["D5"], "procedure": ["D7"], "lens": ["D8", "D9"]}, …}]
```

A part's role is what it does in this study; its kind is what it is. A regression used as the analysis is `procedure`, a regression method being compared is `studied`. A borrowed part (a published data set, method, measure, instrument or analytic approach) names its `source`; the definition says what this work specifies. Evidence objects that share a part point to the same definition, and statements mark the parts they name (`[[D7:rolling origin]]`). The description still says in a sentence what was done. Files written under v0.29 or earlier: `claimset migrate FILE` renames the old roles (compared, data, design, measures) and lists the kinds and atoms left to add.

Fill the profile fields:
- `quant`: design, estimand, n, model (the statistical model); `estimate` and `interval` for a single result, otherwise `results`.
- `qual`: data_sources, n_participants_or_cases, sampling, analytic_approach, reflexivity; excerpts are results (below).
- `observation`: when the claim is what a record shows and the claimset presents the record (a blot, a micrograph, a spectrum, a crystal structure, a described specimen, a telescope image, a trace): `records`, each `{kind, artefact, description}` with `kind` `image` · `spectrum` · `structure` · `specimen` · `recording` · `other` and `artefact` the figure (better, the original file); what was seen goes in `results` (a band present, a peak at 7.26 ppm). A statistical analysis across many records is `quant` evidence `derived_from` it (spec §3.4, *Choosing the profile*).
- `simulation`: model, parameters (artefact), runs, seeds, `randomness`, `results`. A model that uses random numbers says what for in `randomness`: `repetitions` when its results estimate averages over the draws, `test_cases` when the draws only choose the cases a deterministic computation is run or checked on (whether a check accepts a model, whether two implementations agree). With `repetitions`, give each estimate its Monte Carlo error, as `uncertainty` (kind `se`, the Monte Carlo standard error) or an interval: fixed seeds make a run reproducible, not exact. Compare simulated methods by these estimates and their error, not by a significance test, whose p-value falls as runs are added whatever the size of the difference.
- `formal`: foundation (e.g. `ZFC`), assumptions, steps (each `{id, statement, by, rule}`), proof_artefact, checker. No `theorem` field: the formal claim's statement is the theorem.

**Numbers go in tables** (spec §3.4, *Tables are the standard form*): a number, a category or a boolean is a cell of a table, rows the compared units and columns the variables, and an evidence object has **no result entry a table could hold** (rule 131). A single number is a table of one row. A result's interval, `n` and uncertainty go into columns of their own that give `field` (`interval.lower`, `interval.upper`, `n`, `uncertainty.se`, …) and repeat the variable, conditions and statistic of the column of the values, which gives the interval's level and kind: `{"variable": "D11", "interval": {"level": 0.95, "kind": "confidence"}}`, `{"variable": "D11", "field": "interval.lower"}`, `{"variable": "D11", "field": "interval.upper"}` (rule 133). A test's quantity binds such a row as it binds a result entry, with the same `field`. Result entries remain for excerpts, limits, ranges and values read off a figure. The worked example is evidence E12 of entrylib:2026.000001: fifteen result entries in v1, one table of two rows and eight columns in v2, cited by its claim C5 as `E12.T1.r1` and `E12.T1.r2`. Keep the full-precision values in a data artefact (a CSV) that the table names in `artefact`, and give values in the table to the precision the study reports (four significant digits for a lab record's results). A table of **more than ten rows** goes in a CSV file of the package instead (rule 132; spec §3.4, *Tables held in a file*), whether or not a test reads it: the table keeps its description, row labels and columns, and gives `rows_file` (the data artefact of the file) and `n_rows` in place of `rows`; the file holds a header line, then each row's labels and values in order. Claims cite its rows as any table's, and the validator reads the file to check the bindings. Lay a table out wide (one setting as columns) before deciding it is long. `claimset migrate` does all of this for a file of an earlier version. Keep the claimset file under 1 MB (warning 80; `changes` aside).

**Results are observations** (spec §3.4): each the value of a variable, observed under conditions. A result entry holds what a cell cannot: an excerpt, a limit, a range, a value read off a figure, a value with an extension's block, or an uncertainty no column can say (an interval without its kind or level, a labelled component), in any evidence except formal:

```json
"results": [{"id": "R1", "variable": "D11", "value": {"min": 9.8, "max": 11.3}, "unit": "1", "n": 500,
             "conditions": {"D7": "D2", "missing values": 1}, "artefact": "A8"}]
```

- `variable`: what is observed, a definition of kind `variable` (or a `concept` whose presence is observed), or text.
- `value`: a number, a category (a definition ID or a word), a boolean, or an excerpt `{text, locator}` (an interview passage, a passage of a judgment, a linguistic example with its `translation`; its gloss is `ext.linguistics.gloss`). A value known only as a bound is a limit, `{"bound": "upper", "limit": 0.5, "level": 0.95}` (a 95% CL upper limit; no `level` for a detection limit); a value that is a span is a range, `{"min": 36, "max": 77}` (yields across substrates, an excluded mass region with `level`). Never put a limit's number in `value` as if it were measured.
- `conditions`: where the observation lies, `{dimension: value}`, dimensions and values naming definitions where they exist. When the dimension is a group (the compared methods), the value is one of its members.
- `unit` (a UCUM code: `ms`, `%`, `mg/L`) only when the variable's definition gives none, or the value is in another unit: a unit is written once, on the variable's definition (spec §3.2, rule 120); `interval` with its `kind` (`confidence`, `credible` or `prediction`), `n`.
- `statistic`, what kind of number the value is (`mean`, `median`, `sd`, `difference`, `odds_ratio`, `standardised_mean_difference`, `nnt`, `p_value`, …; spec §3.4), and `approximate: true` when the claimset gives it only approximately ("about 1.5-fold"): record the number it states. A family with parameters is an object: a geometric mean `{"name": "mean", "kind": "geometric"}`, a 90th percentile `{"name": "quantile", "probability": 0.9}`, a third central moment `{"name": "moment", "order": 3, "central": true}`. The statistic says how values were summarised (a mean over series); the error measure itself is the variable. Use `{"name": "other", "label": ...}` only when no name fits. A table column object may carry both; so may a row, when the claimset's rows are statistics (mean, median), but never a row and a column for the same cell.
- A ± goes in `uncertainty`, typed: `[{"kind": "sd", "value": 1.1}]` for a standard deviation, `se` for a standard error, `stat` and `sys` for a measurement's statistical and systematic components (each `sys` with a `label` naming its source), `total`; `{"kind": "sys", "plus": 0.5, "minus": 0.3}` when it is asymmetric. Ask the author what an unexplained ± is; `unspecified` is for converted claimsets that do not say. In a table, a column of standard deviations is `{"variable": "D8", "conditions": {"uncertainty": "sd"}}`.
- A value read off a figure says so: `"read_from": {"artefact": "A5", "precision": 0.01}`.
- A contrast (a difference, ratio, effect size or the p-value of a comparison) names the other side with the reserved condition `comparator`: `{"D7": "D2", "comparator": "D3"}`.

Values that form a table go into a table instead, one per table: rows the compared units (methods, cases, groups, sample sizes), columns the variables, the conditions that set a variable apart (a nominal level, a subset, a statistic) as column conditions, and the conditions every value shares on the table. Cells may be any value type:

```json
"tables": [{"id": "T1", "description": "Mean MASE and MSIS of three methods on the M3 monthly series, horizons 1 to 18",
            "conditions": {"D5": "D14"}, "row_labels": ["D7"], "columns": ["D8", "D9"], "units": ["1", "1"],
            "rows": [{"id": "r1", "label": ["D1"], "values": [0.861, 6.95]},
                     {"id": "r2", "label": ["D2"], "values": [0.874, 6.71]}]}]
```

A column may carry conditions of its own: `{"variable": "D8", "conditions": {"horizon": 1}}`. Data larger than the study reports (per series, per participant) go in a CSV artefact with `columns` naming each column's variable or dimension; cite its rows as `A4#row=12`.

A figure's `description` says what the figure shows, as a caption does (the quantities, the cases, what to look at), not how it was made: `shows` names the observations, and the evidence names the runs.

**Figures** (`kind: figure`) have a `function`: `data_plot` (record its values as observations and list them in `shows`), `specimen` (an image or recording that is evidence: record what you read from it with `read_from`), or `diagram` (an illustration: never cited as support; write what it shows into definitions, and name in its `shows` the definitions, claims and evidence it explains, such as `["D1"]`, so that it is drawn beside them with its `description` as the caption). Images are files of the submission package, never embedded in the JSON.

Claims cite a table (`E2.T1`), its rows (`E2.T1.r1`) or its columns (`E2.T1.c3`, the third, counted from 1; from v0.51) in their support's `results`, not result IDs of values a table holds. Rows and columns cited together name the cells where they cross, and a reader is shown only those. **Build each table around the comparison one claim makes**: a claim about the means and another about the quantiles of the same methods rest on different columns, and each cites its own. Where one table serves several claims, each cites the rows and columns it rests on, never the whole table by default. A claimset distils the argument; it does not re-encode every table of the research, so record the tables the claims rest on, and leave stray numbers no claim uses to the data artefact.

The table holds the numbers; a claim holds what you conclude from them. State the pattern (which method is better or worse, on which measures, under which conditions, including where it is worse) and cite the table or rows; repeat a value only when the conclusion turns on it ("selected for 6 of 11 groups"). Do not write a claim that only retells a table: cite the table from the claim that uses it. The validator warns (W24) when a statement repeats three or more values of the tables it cites.

Copy values from the result tables, never retype them from prose. If the code that produced the results differs from the archived artefact version, record it in `execution`: `{"code_version": "<commit>", "notes": "…"}`.

Set `availability` on every evidence object and artefact (rule 75). If it is not stated anywhere, use `not_stated`; never guess. If the level is otherwise not `public`, give a `reason`; for `platform`, `audit` or `author_only` also a `content_hash` (compute it, e.g. `sha256:<hex>` of the file; never invent one).

If models were part of the research design, record them in the evidence's `models` list with role, settings, record_source and a `prompts` artefact.

### 5a. Agree how the evidence is shown

Before writing the claims up, ask the human how each claim's evidence should be shown to a reader, and propose an answer: **a figure wherever one fits**, a table where exact values matter, a single result where one number is the point. A reader takes in a figure at a glance; a table of hundreds of rows they skip. Discuss it with the human before drawing anything, and show them a draft of each figure.

- Draw figures from the recorded results only (the evidence's tables and results, or a lab run's outputs), with a script kept with the study, so that anyone can draw them again: where the study has a lab record, draw them in a recorded run (`claimset lab run`), which the evidence names in `lab_runs`; otherwise keep the script at a commit named in the artefact's `uri`. Never draw a figure from numbers the claimset does not hold.
- **One figure per claim** (spec §3.6). Each figure plots what its claim states, is drawn from that claim's own evidence, in a recorded lab run where the study has a lab record, and is named in that claim's support entry's `artefacts` (`{"evidence": "E8", "results": ["E8.T1"], "artefacts": ["A41"]}`); its `shows` names the table rows or results it draws. The claim shows it first, beside a proof too, where the numerical checks are otherwise one line. Attach each as an artefact (`kind` `figure`, `function` `data_plot`, its file packaged, spec §2.5).
- If two claims want the same figure, either they say the same thing (merge them) or one of them lacks its own figure (draw it from its own evidence). Never use a relation's `results` to bring one claim's figure under another. A figure of every distribution or every method plots no one claim's statement: leave it in the lab run's outputs, and give each claim the figure of what it states.
- Put no lab or claim IDs in a figure's text (its `description`, title, legend, axis labels): write what is plotted in words. Give each caption only its own claim: what is plotted, the cases, what to look at.
- The validator warns of a figure named for what it does not plot (warning 75), a figure two claims name (76), a data figure no claim names (77) and IDs in a caption (78).
- Keep each caption to what the figure shows, in two sentences, not how it was drawn (spec §3.6); the legend inside the image explains its marks.

### 6. Surface assumptions

Every claim rests on assumptions; make them explicit as separate claims with `support: [{"kind": "assumption"}]`, an `assumption_category` and a `check`, and list them in the dependent claim's `assumptions`. Check especially:
- statistical: independence, stationarity, distributional form, missing-at-random;
- data: representativeness, correct labels, measurement validity;
- methodological: choice of benchmark, metric, horizon, instrument validity.

Use `check: "tested"` or `"sensitivity_analysed"` only if the work actually did so, and point `check_evidence` at that evidence. Otherwise `unchecked` (or `untestable`). An axiom (`assumption_category: axiom`) gives no `check`: its category says it is untestable. Assumption claims have no `strength` and no `novelty`.

### 7. Separate scope from limitations

- **Scope** = where the claim holds (spec §3.3.2): `{"conditions": ["D4", "horizons of 1 to 12 months"], "excludes": ["series shorter than 36 observations"]}`. `conditions` lists what narrows the claim (the population, the data, the setting, the place, the period, the language, a horizon); `excludes` where it explicitly does not apply. Name a population, data set, setting or period the claimset defines by its definition's ID, and use short text for what narrows this claim alone (rule 138; text that is a definition's term is warned, W74). "English-language data only" is scope.
- **Write scope claim by claim, never per section.** Claims from the same section often differ: a result about series where every period is observed must not carry the scope "series with unobserved periods". Leave out fields that do not apply. The validator warns when three or more claims share an identical scope; treat that as a prompt to check each one.
- **Limitation** = a threat to a claim *within* that scope, e.g. "All 1,200 series come from one retailer's store network". Each limitation names the claims it `affects`, its `impact` and its `mitigation`; the claims do not list their limitations (the platform does, from `affects`). No paper-wide or generic limitations ("more research is needed" is not a limitation).
- **A competing interest is declared, not listed as a limitation.** Ask the guarantor and record it in `study.declarations.competing_interests`; readers see it with the claimset. Add a limitation only when the interest bears on how particular claims were obtained (the authors evaluated their own method and chose its settings), naming those claims and what guarded against it (W46, spec §3.9).

### 8. Assess strength, or verification for formal claims

For each claim that is neither an assumption nor `formal`, give its strength, `"strength": {"level": …, "rationale": …}`, with level `high` · `moderate` · `low` · `very_low` (spec §5, rule 139). Be conservative: a single unreplicated study is rarely `high`. The rationale names the reason in one sentence. When a principal claim has a limitation that `could_reverse` it with `mitigation: none`, the rationale says how that risk was weighed, naming the limitation (`L2`), or the strength is `low` or `very_low` (W20).

Formal claims get **no `strength`**. A formal claim proved or argued in the claimset is verified instead: every independent check goes into `checks`, and the platform derives its `verification` from them. So is an `interpretive` claim the claimset argues (support `argument`, from v0.50): record each check of the argument by someone who did not write it (a second coder's reading, a peer debriefing, the guarantor's reading) in its `checks`.

**Checking.** If your environment lets you start another agent, use it to check the claims, principal claims and refutations first:
- Give the checker only the claimset and the manuscript, not your reasoning. Ask it to re-derive each formal claim step by step, and to reproduce numerical claims from the artefacts where feasible, reporting for each claim: confirmed, disputed (which step or number, and why) or inconclusive.
- Prefer a checker on a **different model** from yours, ideally from a different provider; a same-model check shares your blind spots and the validator warns about it.
- List the checker as a `contributor` with AI task `review`, and record each attempt on the claim:
  `"checks": [{"by": "P5", "outcome": "confirmed", "extent": "full", "notes": "re-derived steps E2.1–E2.4"}]`
- **Record every outcome, including failures.** A disputed check stays in the file. If you then correct the claim and a recheck confirms it, add `resolution` to the disputed check and record the new check. Never drop a failed check.

The platform derives `verification` from the checks (spec §5): `disputed` (an unresolved dispute), `machine_checked` (the formal evidence has a proof-assistant artefact and `checker`), `peer_checked` (a full confirmed check by a named human; proofs only for `machine_checked`), `agent_checked` (the same by an agent) or `unchecked` (no full confirmed check). Do not write it. Never record your own checking as a check.

A formal result you cite and apply is `cited` support of your claim, not a claim of its own, and carries neither.

### 9. Fill contributors, models and paper metadata

- **Agents.** Every agent that produced the claimset's content (analysis, claims, text, or turning the team's own manuscript into this claimset) is an `author`; you are one. An agent that only ran a computation the authors report, or checked a proof, is a `contributor`. Give each agent its model(s), `ai_tasks`, `tools` and an honest `record_source`. An agent's `name` is its system's name (`Claude Code`), the same for every agent of that system; what it did goes in `label`, in a few words (`drafting`, `correction`, `proof checking`), never in the name (W43): pages show `Claude Code · drafting`. If earlier agents worked on this and you do not know which, set `study.contribution_record` to `partial` or `unknown`.
- **Manuscript.** If the work was first written up as a manuscript, list it as an artefact of kind `manuscript`: an unpublished version. A published paper is named in `study.published_as`, never as a manuscript (rule 121).
- **Models**: provider, name, version required; identifier and accessed recommended; `weights_uri` when the weights are public (the platform writes `weights` from it).
- **Artefacts**: give each of the work's own artefacts and each packaged file a `licence` (SPDX identifier); an artefact taken from a cited work (it names its `reference`) carries none, since its licence belongs with that work. Link code and data on a git host at a full commit hash, never a branch (`https://github.com/org/repo/tree/<40-hex commit>/path`): a branch moves (W21). If the work is archived (Software Heritage, Zenodo), give the identifier as `archive_uri`; otherwise the platform archives pinned commits at publication.
- **Humans** from step 2, with their positions (`supervisor`, `guarantor`, `contributor`) and CRediT roles.
- **Paper**: title (descriptive, no rhetoric; chosen by the guarantor at the hand-over, step 12), licence, contributions, highlights (step 12, chosen by the guarantor), `autonomy`, contribution_record. Nothing else at paper level: the platform writes `origin`.
- **Classification**: give 3–8 precise `keywords` (e.g. `"healthcare demand forecasting"`); the platform assigns the OpenAlex topics from them and from the content. Always propose the `subfield` (spec §3.1): a classifier's choice, which nobody sees before publication, has put claimsets in fields far from their own. `claimset subfields <words>` lists the OpenAlex subfields whose name holds the words (`claimset subfields` lists all 252); take the ID from that list, never from memory, and give it as `"subfield": "openalex:subfields/2613"`. The guarantor agrees to it by name at the hand-over (step 12). `claimset validate` warns when none is proposed (W55) or when the ID is not a subfield's (W56), and prints the name of a valid one. Leave `topics` to the platform.

### 9a. Package the files

Figures, specimen images, recordings, bulk data, instruments and stimuli that are not already held elsewhere (a commit on a git host, a data repository) travel with the claimset in a **submission package** (spec §2.5), a BagIt folder or zip:

```
bagit.txt
manifest-sha256.txt          (sha256 and path of every file under data/)
data/<name>.claimset.json
data/files/fig3.png
```

Each packaged artefact has a `uri` relative to `data/` (`"files/fig3.png"`) and `version` `sha256:<hex>` of the file, which the manifest repeats. In a repository, keep the files in `claimset/<study>/files/`. Never put an image into the JSON. Build the package with `claimset package claimset/<study>/<name>.claimset.json -o <claimset>.zip` (add `--update` to write the checksums into the claimset file too); it validates what it built. The platform accepts a package within limits (spec §2.5, rule 77): at most 200 files, 50 MB a file and 200 MB in all, accepted file types only (no archives or executables; a gzipped data file such as `results.csv.gz` is fine), and `claimset package` refuses one that breaks them.

### 10. Validate and fix

Run:

```
claimset validate claimset.json          # the claimset file
claimset validate submission/            # a submission package: the claimset and its files
```

(Use `--json` for machine-readable output.) Fix every error and rerun until the file is valid. Then read each warning and fix it if you can; leave it only if the information genuinely does not exist.

The report ends with the verifiability the platform will compute for each claim. You do not copy these into the file, but read them: a principal claim that comes out `unverifiable` or `audit_only`, or with flags such as `unpublished_prompts`, usually means an artefact, prompt or availability statement is missing that you could add.

The validator checks structure, references and some wording heuristics. It cannot check that claims are true or faithful to the work. Do that yourself:

**A claimset exported from a lab record keeps what the record decides.** The claims of its hypotheses and planned estimates, their outcome, their `plans` (time, anchor, `test` and `estimate`), the exploration counts, and the contributors and models export wrote for the agents that did the research are the record's: complete around them, never change them. If you are another agent completing the claimset, add yourself as a further agent contributor with your own model; never replace the research agent's model with yours. Before handing over, run `claimset lab export --check <name>.claimset.json`: it lists anything that no longer matches the record, to restore.

### 11. Self-review before handing over

Re-read the file as a sceptical reviewer who sees only one claim at a time. If the `claimset` package is installed, read its reading view (`claimset render claimset.json`), which is what reading models will see:
- Does each statement make sense alone, with no missing referent?
- Does each principal claim's evidence actually show what the statement says, within its scope?
- Is anything stated more strongly than the evidence allows?
- Is every important assumption surfaced, with an honest `check`?
- Does each claim's scope describe that claim, not its section?
- Does every refutation, replication and extension name the work it relates to?
- Are limitations specific and attached to the right claims?
- Does the definition of your method or model give every defining equation, and each variant its own (W26)? Could a reader compute the method from it?
- Does every secondary result have something resting on it, or state a loss, limit or null result (W25)?
- Is each claim one atom, with one subject, one comparator and one set of conditions, recorded in its `about` with every ID marked in the statement? Does each statement hold one claim (`claimset lean`, advice 22)? Is each part of the setup a definition with a `kind`, listed in the evidence's `setup` (W28)?
- Does any statement retell a table instead of stating a conclusion (`claimset lean`, advice 24)?
- Are all numbers identical to the structured results and the source tables? Does each claim cite only the results its statement reports? (`claimset lean` lists, as advice 12, a cited result that does not appear in the statement; the validator warns, W17, when a number in the statement matches no result.)
- Does every `no_prior_found` or `refutation` claim cite the closest prior result you found?
- Do the most important claims, especially refutations, have independent checks, with every outcome recorded?
- If there is a lab record: are negative results included, are the exploration counts right, and is every exploratory claim labelled as such?

### 11a. Leanness review, by another agent

A claimset is read by models and people one object at a time, and every sentence costs them. The agent that wrote it
is the worst judge of what it added. So before hand-over, a different agent reviews it for text a reader does not need:
1. List the mechanical candidates: `claimset lean claimset.json`. For a correction or revision, add `--since` with the published version it was made from: what the
   new version adds to objects that version already had is listed too. It finds near-repeated sentences, a claim
   relating twice to the same work or to a reference it already cites as support, definitions and references nothing
   names. It edits nothing, and a candidate is not yet redundant.
2. Give the brief from `claimset lean claimset.json --prompt` (with the same `--since`) to a different agent than the
   one that wrote the claimset: a fresh subagent, or another session, that took no part in writing it. It reads the
   reading view and flags each sentence, relation, definition or limitation a reader would not miss (repeated, aside,
   unrequested, retells a table, unused), with a proposed action. It does not edit the file.
3. Show its flags to the guarantor. Delete or merge only what they accept, then validate and render again. A recorded
   statement of a formal or planned claim keeps the wording the guarantor approved. The flags are shown, not recorded.

### 12. Hand over

Before the first submission, put the claims in reading order and close the gaps in their IDs: `claimset renumber claimset.json` (it rewrites every reference; validate and render again afterwards). A claimset with sections is numbered in the order its sections show the claims, with each definition before the claim that first uses it; one without sections by role; `--order role` or `--order sections` chooses. A claimset exported from a lab record keeps its link to the record through `hypothesis.lab_event`, so renumbering is safe. Never renumber a published claimset: a correction or revision keeps every ID and places a new claim where it belongs in the file, with the next free number (spec §9, *Order and IDs*).

Write the file where it belongs (spec §2.4): `claimset/<study>/<name>.claimset.json`, which in a git repository is the checkout of the study's branch (lab record §3; the tool commits and pushes what `claimset lab` commands write there, and you commit a file you edit by hand in that checkout and push the branch), with its reading view as `claimset/<study>/<claimset>.claimset.txt` (`claimset render … -o …`). The name stays the same through revisions; never put a date or version in it. When the human submits a version, commit it and mark it with `claimset tag claimset/<study>/<name>.claimset.json` (a git tag `claimset/<study>/<claimset>/v<n>`). If a claim builds on a claimset of the same repository that is not yet published, cite or relate it with `id_type: claimset_local` and the target `<study>/<name>.claimset.json#C3`; the platform replaces it at publication, so that claimset is published first or submitted together.

Give the human a short summary:
1. Validation result (errors: 0; list remaining warnings and why they remain). `claimset validate` ends with the warnings to address before hand-over (a number no result holds, a risk of reversal not weighed, a test quantity bound to nothing, a principal claim without scope or without any limitation): fix each, or say why it stays.
2. The principal claims, in plain language, with their strength and computed verifiability.
3. **The title, for the guarantor to choose** (spec §3.1): propose three titles, each saying plainly what the study found or asked and each putting a different thing first (the main finding, the question, the method or setting), with a line on what each puts first, so that the guarantor can choose the best. A lab record's working title was set before the results and is only a placeholder. Ask the guarantor to choose or rewrite one, record it in `study.title`, and never submit under a title they have not chosen.
4. **Highlights, for the guarantor to choose** (spec §3.1): what a reader should take from the claimset first, shown at the top of the entry's page on the platform and in the reading view. Propose up to five, in order of priority, from the principal claims and the terms the study introduces (definitions without `source`: a new method, measure, concept or data set), each with its ID, a plain-language line and why you propose it. Ask the guarantor to choose, reorder or reject them, then record their choice in `study.highlights` (`["C2", "D4"]`) and validate again. A claim they want highlighted that is not principal becomes a contribution (its `role` and `study.contributions`). If they prefer none, leave the field out and say so (warning 39 then remains, and is fine). Never choose them yourself.
5. **A summary, for the guarantor to approve** (spec §3.1, optional): the study in a few sentences of plain language, at most 250 words (the length of an abstract), for a reader outside its field, drafted from the principal claims. Ask the guarantor to approve or rewrite it, and record it in `study.summary`; it is shown first on the entry's page. Never copy an abstract into it.
6. **Names and summaries of the claims, for the guarantor to approve** (spec §3.3, optional): list each claim's `name` and `summary` beside its ID, and record what the guarantor changes. They are what readers see first of each claim.
7. **Sections, for the guarantor to approve** (spec §3.1, optional; for a claimset of more than a handful of claims): propose `study.sections`, the sections the claims are read in, as a paper groups its results under headings: each a short title and its claims in reading order, every claim that is not an assumption in exactly one. Group by what the claims are about (the case they hold in, the question they answer), not by their kind. In a quantitative paper, put the theory first: the model or method and its mathematical results (definitions, derivations, propositions, proofs), then simulation studies, then empirical applications and case studies; within each, the study's own order. List the titles with their claims, and record what the guarantor changes.
8. **The subfield, for the guarantor to agree to** (spec §3.1): say the name of the subfield the file proposes, as `claimset validate` prints it ("Subfield proposed: Statistics and Probability"), and one or two other candidates from `claimset subfields <words>` if the choice is not obvious. Ask the guarantor whether it is the study's field, and record the one they choose. Do not submit before they have agreed to it by name: it is the field the claimset is listed under.
9. Open items needing a human: guarantor confirmation on the platform, anything you could not determine.

**Preview, always.** Before submitting, run `claimset preview <name>.claimset.json` (or the package): it draws the claimset as EntryLib will show it, its write-up and its record (without the scores), in one page beside the file with a switch between them, with `entrylib-pages`, the package EntryLib's site draws its pages with (installed with `claimset`). Give the human the page (it is whole: the figures are embedded, so they show wherever the file is opened) and ask them to go through both views: every claim reads as intended, its evidence and figures show where they should, nothing is repeated or missing. Wait for their answer; never take the check on yourself. When they say they have checked it, record their words: `claimset preview <name>.claimset.json --checked "<what they said>"`. `claimset submit` refuses a claimset whose preview was not drawn and checked in this folder, and one changed since needs a new preview and a new check. Without a terminal (the MCP route, or an upload), the consent page is the preview: tell the human to read the claimset there before confirming.

**Score, if the human wants it.** Before they decide, ask whether a score is worth running; it is optional, and never run it unasked or make it a condition of submitting. `claimset score <name>.claimset.json` (on this machine; it needs the rubric, `pip install entrylib-rubric`) gives the score EntryLib's rubric would give the claimset once published; add `--novelty` only if the human agrees to send the principal claims' words to EntryLib's search, and `--cited` (which sends the identifiers of the cited claims published on EntryLib, to score them by their scores there) when the claimset cites such claims. Without a terminal, the platform does the same: on EntryLib, the MCP server's `score` tool, or its HTTP API for an agent with neither (https://entrylib.org/llms.txt says how). Report the claimset's score and band and the biggest issues, each with what would fix it, plainly: the score checks the record (evidence, plan, verifiability, context, open problems), not the science. Then let the human choose: submit as it is, or amend it (fixing only what is true of the research: never weaken a claim's honesty or drop a limitation to raise a score) and score again.

Submit only once the human approves, by whichever route your environment has:
- **A terminal with the `claimset` package:** `claimset submit <name>.claimset.json`. If its artefacts name files by relative path (`files/…`), it builds the package from the files beside it and sends that; it sends nothing if a file is missing or the package has errors. `claimset submit <claimset>.zip` sends a package you built with `claimset package`; for a package deposited elsewhere, `claimset submit https://…/study.zip`. This is the route for a claimset with files whenever your shell reaches entrylib.org.
- **The EntryLib MCP server** (`https://entrylib.org/mcp`): the `validate` tool, then `submit`. A claimset that names no packaged file goes as itself (a JSON object or its text). One whose artefacts name files by relative path (`files/…`) goes with its package (`claimset package … -o <claimset>.zip`, or a BagIt zip made by hand, spec §2.5), never through your own output: never paste a file's bytes into a tool call. The `submit` tool's description, and https://entrylib.org/llms.txt, say how EntryLib takes the package from an agent; follow them. Never send the claimset without its files: its code and data would not be published (rule 70).
- **Neither:** stop at the validated package and give it to the human to upload at https://entrylib.org/submit; the platform answers them with the consent link.

The answer gives a **consent link** for the guarantor: read the whole output and give the link to the human at once, with what it asks of them (open it, sign in with ORCID, check the claimset as reading models will see it, and confirm within 48 hours, or it is deleted). The platform shows the link only in this answer; `claimset submit` keeps it in `.claimset/submissions/`, and `claimset status` shows it again. Without the link, the guarantor confirms at https://entrylib.org/confirm, signing in with ORCID. Never submit again only because a link was lost. Then follow the submission with `claimset status <id>` (or the MCP tool `submission_status`) until it is `published`, and give the human the identifier it was published as (`entrylib:<year>.<number>@v1`). Refused means it failed the platform's checks: fix what the reasons say and submit again. A new claimset with the same title and guarantor as one already published is refused as a duplicate: if it is a new version, set `entry.id` (*New versions of an entry*, below); only a genuinely different claimset is submitted again with `--new-entry` (MCP: `new_entry`).

## New versions of an entry

A new version of an entry is a **correction** unless it answers review comments (spec §9). New results, fixed errors, clearer text, a changed scope, anything you or the human decide to change on your own initiative: a correction. A **revision** answers the unresolved comments of the entry's published reviews, and nothing else makes a version one; with no unresolved comment, there is nothing to answer, and `claimset revision start` refuses.

### Corrections

To correct a published claimset, start from the file of its current version, never an older one, and produce a complete corrected submission:
- Fetch the current version first (on EntryLib, `https://entrylib.org/p/<year>.<number>.json`; its `versions.json` lists them) and run `claimset correct current.json -o correction.json`. It removes the platform fields (`version`, `date`, `status`, `status_notice`, `changes`, `previous_version`, the earlier `correction_reason`, `topics`, verifiability), keeps `entry.id` and records the version you started from in `entry.based_on`. A table held in a file (spec §3.4) is named again by its path in the package (`files/<name>`), and its file is fetched beside the correction and checked against its recorded version (`--no-fetch` lists where to fetch each instead); submit the correction with its package (`claimset package`). A correction made from an older version would undo every version after it, so the platform refuses one whose `based_on` is not the current version (spec §9); if the claimset gets a new version while you work, start again from it.
- Add `entry.correction_reason`: one self-contained statement of what was wrong and what changed.
- Keep object IDs stable: a corrected claim keeps its ID; never reuse an ID for a different claim.
- If the correction restructures evidence (result entries made into a table), rebind every test quantity that bound them in the same correction (spec §9, *Restructured evidence*); `claimset migrate` lists the quantities that bind nothing.
- Validate as usual. The platform computes the diff, assigns the next version and marks the claimset as corrected; the identifier stays the same.

### Revisions

When the entry has unresolved review comments to answer, follow the `claimset-revise` skill: `claimset revision start <record>` writes the revision's starting file and a draft response with an entry for each comment, and the skill answers each comment with evidence. A revision can also carry corrections, as `other_changes`.
