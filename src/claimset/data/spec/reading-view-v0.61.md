# Claimset — Reading view, v0.61

Status: working draft · Part of the Claimset specification (`spec/claimset-v0.61.md`), version 0.61

A claimset is stored and exchanged as JSON. A model that reads one is given a plain-text rendering of it, the reading view, made mechanically by `claimset render`. This document says what the reading view holds and how it is laid out. It is part of the format: every tool that renders a claimset for a model renders it this way. How a platform's pages for people look is that platform's own.

## 1. The reading view

A claimset is stored and exchanged as JSON: the canonical file, which tools validate, the platform publishes and corrections patch. A model that reads the claimset is given its **reading view**: a plain-text rendering of the same claimset. JSON field names, quotation marks and the fields that serve tools, audit and publication take a large share of a file and carry nothing a reader needs; the reading view leaves them out.

- **Kept:** the title, summary, licence, source of a converted claimset, declarations, contributions, highlights and exploration counts (in words: `exploration 2 questions; hypotheses 10: 3 supported, …; runs 214: 18 confirmatory, 196 exploratory, 11 failed; lab record A10`), followed by the formal verdicts that give no claim: `; not claimed: H1 under PL5 (supported; reworded, into C1), H11 under PL5 (inconclusive; abandoned)`); definitions with their symbol, kind, members, the wholes they are part of, their broader terms, assumptions, identifiers and tables (each with its description and a pipe table); departures from the claimset's source (`study.departures`, claimset §3.1), each marked under the object it concerns and listed, with what was printed, what is recorded and why, in a section of their own; claims with their name and summary, type, role, novelty (when not `no_prior_found`), support with its pointers and locators, assumptions, `depends_on`, limitations, warrant, strength, verification, verifiability, planning, outcome, scope, relations with their notes and results (relations within the claimset as well), assumptions inherited from the terms they rest on (claimset §3.2, *Assumptions of a term*), and test; evidence with its name, description, design fields, setup, what it is derived from, estimate, observations (results and tables, with their values, units, conditions and where a value was read from) and proof steps; warrants; limitations; open questions; artefact descriptions, figure functions, the observations a figure shows and versions (`[software, version 3.2.0]`; a version that is a content hash, `sha256:…`, is left out); references.
- **Left out:** `about` (the statement says the same in words; `about` serves search), `source_spans`, availability, artefact locations, content hashes and licences, contributors, models, execution records, lab-record identifiers, `schema_version` and the platform's publication fields.

- **Tables and results**: a table's columns are headed by their variable, then their conditions in words, each key and value separated by a space and the conditions by commas, then their statistic and unit in parentheses: `D11, DGP Normal`, `D14 (mean)`, `D9 (GeV)`. A column with `field` (claimset §3.4) is headed by its value column's header followed by the part it holds, `D11 (mean), 95% confidence interval, lower`, `D11 (mean), n`, `D11 (mean), se`. A dimensionless value's unit, `1`, is not written, in a header or after a result. Under a table that names definitions by identifier (in its header, its conditions, its row labels or its cells), and under an evidence object's results that do (in their variables and conditions), a **key**: one line, `key:` followed by each such identifier, in order of first use, with a brief label, the definition's `symbol` if it has one, else its `short` (claimset §3.2), else its term, shortened by the rules of claimset §3.2 (*Shortening a term*) when it is longer than 30 characters: `key: D7 method; D14 RMSSE; D15 MASE; D17 CES`. A term marker (`[[D4:…]]`) carries its own words and is not keyed.
- **Order:** the parts come in this order: the header (title, summary, the line of licence, source, contributions and highlights, sections, declarations, collaborations, extensions, exploration), DEFINITIONS (the terms and their mathematics), CITED DEFINITIONS, ASSUMPTIONS, CITED CLAIMS, CLAIMS, CLAIMS WITHOUT EVIDENCE, EVIDENCE, WARRANTS, LIMITATIONS, OPEN QUESTIONS, ARTEFACTS, CORRECTIONS, REFERENCES. A part with nothing in it is left out.
- **Cited claims and definitions** (claimset §3.15): one line each, headed by the ID by which the claimset's texts name it, the global ID without its prefix (`2026.000013@v6#C4`). A cited definition gives its symbol, or else its `short` label, and its definition: `2026.000013@v6#D5 weight $w(y,f)$: The weight given to …`. A cited claim gives its name in quotation marks and its statement: `2026.000013@v6#C4 "Scaled errors are scale-free" The mean absolute scaled error …`. They carry no score and no bracket: they are another entry's, read there in full. A claim resting on one names it among the claims it uses (`uses C3, 2026.000013@v6#C4`).
- **Assumptions**: the claims whose support is `assumption` (claimset §3.8) are listed under ASSUMPTIONS, after the definitions and before the claims, one line each: the ID, the name in quotation marks, the category and the check in brackets, and the statement (`C12 "The multiplicative error is i.i.d. with mean one" [statistical; unchecked] The multiplicative error term …`). They are the premises of the claims, each of which names those it rests on (`assumes C12, C13`); they appear in no other part.
- **A claim's plan**: the line under a claim that gives its test or estimate begins with the plan's ID, then the lab-record plan or the registration, when it was planned and the anchor: `plan G1: lab plan PL3; planned 2026-11-12T10:04:00Z; anchor git_remote`. Claims with the same plan ID were decided by one plan.
- **A claim's planning first**: each claim's bracket begins with how it was planned, in words: `exploratory`, or `confirmatory`, followed by `estimate` when its plan fixed an estimate and not a test, and by `with deviations` when a limitation of category `deviation` affects it (`confirmatory estimate with deviations`), so that a reader knows at once whether the claim was tested or found: `C5 "…" [exploratory; descriptive; principal; …]`. A claim with no planning begins with its type.
- **Claims without sections:** claims (the assumptions apart) are grouped by role: principal claims, then supporting claims, then secondary claims, each group in file order. Claims that are not principal and whose support is only `argument` or `unstated` follow, under CLAIMS WITHOUT EVIDENCE, so a reader sees at once what the claimset asserts or argues without evidence. Principal claims stay with the principal claims whatever their support.
- **Claims with sections** (`study.sections`, claimset §3.1): CLAIMS lists the claims section by section, in the order of the sections, and the claims of each section in the order the section lists them, whatever their role or support. Each section begins with a line that gives its number (its place in `study.sections`, from 1) and its title: `== 1. Properties of multiplicative error ETS models`. The claims in no section other than the assumptions follow, after the line `== Claims in no section`, grouped by role as above; of these, those that are not principal and whose support is only `argument` or `unstated` go under CLAIMS WITHOUT EVIDENCE. A claimset that opens with its model and its mathematical results is then read in that order.

The reading view is made mechanically from a valid file (`claimset render`); it adds nothing and is never edited. The reading view the platform serves may append, under REVIEW STATUS, each claim's unresolved review comments with their category, severity and state; that is derived data, and `claimset render` of the file alone does not add it. Its layout is the reference rendering in claimset §2. A reader that needs a field left out (a source span to check a claim against its source, an artefact's location) reads the canonical file.

### 1.1 Claim bundles

 A reader that wants one claim is given its **claim bundle**: the claim, the claims it rests on (through `depends_on` and `assumptions`, its own or those of a definition or evidence it rests on), and the definitions, evidence, warrants, limitations, artefacts and references these cite, found by following their IDs, with the cited claims and cited definitions they name (`cited_claims`, `cited_definitions`) and the plans of its claims (`plans`). A relation to another claim of the claimset names that claim without bringing it in. The bundle is JSON (`{bundle_of, schema_version, study, entry, claims, definitions, …}`, with the study's title and licence in `study` and the entry's ID, version, status and date in `entry`), made mechanically from a valid file (`claimset render --claim C4 --bundle`); a bundle is not a claimset and is not validated as one. The reading view of one claim is its file among the split views.

### 1.2 Split views

The reading view may also be given as a set of small plain-text files, so that a reader takes only what it needs. They are made mechanically from a valid file (`claimset render --split DIR`), as the reading view is, and use its layout for every object they show. A publisher serves them from one address (the base) beside the whole reading view, and gives both addresses when it makes them; the claimset holds no address, and without a base the files link to each other by file name.

- `overview.txt`: what the claimset contains. A line with its ID and version, title, licence and the publication it was converted from (a publisher may add its scores to this line); the summary and declarations; the claims section by section (or by role), one line each, the ID and name, a principal claim marked `*`; the assumptions, the same way; the key terms (the definitions `study.highlights` names, then those the principal claims name), by ID and term, with the number of the rest; how many evidence objects, definitions, limitations, references, results not claimed and corrections the claimset has; the full address of each principal claim's file, each evidence object's file and the whole reading view; and a last line for a reader that cannot open addresses: give the person it helps the addresses of the files that would answer their question, each on its own line, and let them choose which to paste back. A publisher may also add a few words beside each claim's ID, in parentheses, such as its score (`C2* (Support 88) …`), so that a reader that cannot open the claims' files can still say how well each is supported.
- `C4.txt`, one per claim (assumptions too): the claim; the limitations that bound it, its warrant, artefacts and references, in full; and, by reference, what it rests on, each in its own file (an assumption or a definition can be long, and many claims share one; a claim cites part or all of an evidence object's tables): its assumptions (its own and those it inherits) and the definitions its texts and `about` name, each by ID, name and file; the evidence it cites, each object in one line (its profile and the first sentence of its description) with its file, then each table it cites by ID and title with the rows it cites (`rows r4–r6 of 9`, `every row (21)`, `the whole table`) and, the columns it cites, each by its number and header (`rows r4–r6 of 9, columns c2 D11 (mean)`; `columns c2 D11 (mean), every row`), then each result it cites, one line each (an object it cites without naming results: `cited as a whole`). A table's rows are in the evidence's file, never in the claim's; the claim's support line names the evidence without the rows; the other claims it uses or relates to, with their files; and the cited claims and cited definitions it names (claimset §3.15), in full, one line each, since they have no file of their own.
- An assumption's file is headed `ASSUMPTION C12 of …` and lists the claims that rest on it, directly or through a definition or evidence object.
- `E2.txt`, one per evidence object: the whole object; the terms it names, each by ID and term; its artefacts and references; and the claims that rest on it.
- `D17.txt`, one per definition: the definition, the references it is taken from, and the claims that name it.
- `references.txt`: every reference, each with the claims that cite it.

Each file begins with a line naming what it is (`CLAIM C14 of entrylib:2026.000017@v1 <title>`), then a line saying which file holds each kind of ID: claims, evidence and definitions their own (`C14.txt`), references `references.txt`, and the whole reading view. An artefact, limitation, warrant or open question has no file of its own: a file that names one shows it, under ALSO NAMED ABOVE when no part above holds it. So every ID in a split view is either shown in it or has a file.

## 2. Reference rendering

The output of `claimset render` for the submission in Appendix A of the claimset specification. Statements keep their inline term markers (`[[D1:…]]`), which a reader resolves in DEFINITIONS, and citation markers (`[[B12:…]]`), resolved in REFERENCES.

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
C2 [exploratory; descriptive; principal; support: empirical_quant E1 artefacts A2; assumes C1, C3; limitations L1; strength moderate]
  [[D2:Method M]] improves [[D1:forecast skill]] over the [[D3:seasonal naive method]] on the [[D4:UK monthly retail sales]].
  scope: D4; horizons of 1 to 12 months

EVIDENCE
E1 [quant; design benchmark; data_origin secondary; n 1200] Benchmark of method M against the seasonal naive method on 1,200 monthly retail sales series, rolling origin, horizons 1 to 12.
  setup: studied D2, D3; cases D4; procedure D5; lens D1
  E1.T1 Mean relative MASE reduction of method M against the seasonal naive method over the 1,200 series and horizons 1 to 12, with its 95% confidence interval.
  | row | mean relative MASE reduction | mean relative MASE reduction, 95% confidence interval, lower | mean relative MASE reduction, 95% confidence interval, upper |
  | r1 | 0.08 | 0.05 | 0.11 |

LIMITATIONS
L1 [sampling; affects C2; reduces_transferability; mitigation none] All 1,200 series come from one retailer's store network.

ARTEFACTS
A2 [table] Mean relative MASE reduction of method M by forecast horizon, 1 to 12 months.

REFERENCES
B1 10.1016/j.ijforecast.2006.03.001 (doi)
```

That claimset has no sections, no definition with a table, and no artefact with a version that is not a content hash. A claimset with them reads like this, abbreviated:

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

An evidence object with a result entry (a range, which no table holds) and tables that name definitions by identifier reads like this, abbreviated:

```text
E2 [quant; design benchmark; data_origin secondary] Forecast accuracy of CES and the benchmarks on the M1, M3 and tourism data.
  E2.R1 D16 = 480 to 560 {D7: D17, series: M1 series 47}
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

A claimset that cites a definition and a claim of an entry (§3.15) reads like this, abbreviated:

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
