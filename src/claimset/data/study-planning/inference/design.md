# Inference: design

Version 0.4 (draft, to be reviewed by someone who works in the field) · 2026-12-02

Before the data: what is estimated, and what is fixed in advance, for studies that compare conditions, methods or
groups, or estimate an effect (designed experiments, simulation studies, observational comparisons, causal questions).
The routes are in [README.md](README.md).

## Principle

A conclusion rests on what is estimated and how the comparison was decided. Say first what quantity the claim is
about (the estimand: which effect, on whom, compared with what), then choose the design and the analysis that estimate
it, and fix both before the data are seen (Lundberg, Johnson and Stewart 2021; Nosek et al. 2018). The analysis answers the question the design was built
for, not the one that turned out convenient.

## estimand

- **When:** any comparison or effect.
- **Default:** state the estimand before the design: the population or cases, the conditions compared, the outcome,
  how events after assignment that change or end the outcome are handled (stopping or switching a treatment, a unit
  that drops out of the process studied), and the summary measure (a difference in means, a ratio, a share). This
  is the estimands framework of the ICH E9(R1) addendum for clinical trials (Kahan et al. 2024); outside trials, the same
  questions define the target quantity (Lundberg, Johnson and Stewart 2021). Missing data are a matter of how the estimand is estimated, not of
  what it is.
- **Why:** a precise estimand connects the statistical result to the claim it supports; without it, the same data
  support several different claims, and the analysis can be chosen after the fact (Lundberg, Johnson and Stewart 2021; Nosek et al. 2018).
- **Record:** the estimand: population or cases, conditions compared, outcome, how events after assignment are handled, summary measure.
- **References:** Lundberg, Johnson and Stewart 2021; Kahan et al. 2024; Nosek et al. 2018.

## preregistration

- **When:** any test meant to be confirmatory.
- **Default:** fix the research question, the hypotheses, the design and the analysis plan before the data are seen,
  in a record with a trustworthy time (in a claimset lab, the plan) (Nosek et al. 2018).
- **Why:** a test is a prediction only when it was stated before the outcomes were seen; the same analysis chosen
  afterwards is a postdiction (Nosek et al. 2018).
- **Record:** the question, the hypotheses, the design and the analysis plan, before the data are seen.
- **References:** Nosek et al. 2018.

## simulation-studies

- **When:** methods are evaluated on simulated data.
- **Default:** plan and report by aims, data-generating mechanisms, estimands, methods and performance measures
  (ADEMP); choose the number of repetitions for the Monte Carlo standard error you can accept, and report that error
  with each estimated performance measure (Morris, White and Crowther 2019).
- **Record:** the aims, data-generating mechanisms, estimands, methods and performance measures (ADEMP), and the number of repetitions with the Monte Carlo standard error it gives.
- **References:** Morris, White and Crowther 2019.

## References

- Kahan, B. C., Hindley, J., Edwards, M., Cro, S., and Morris, T. P. (2024). The estimands framework: a primer on the
  ICH E9(R1) addendum. *BMJ*, 384, e076316. [doi:10.1136/bmj-2023-076316](https://doi.org/10.1136/bmj-2023-076316)
- Lundberg, I., Johnson, R., and Stewart, B. M. (2021). What is your estimand? Defining the target quantity connects
  statistical evidence to theory. *American Sociological Review*, 86(3), 532–565.
  [doi:10.1177/00031224211004187](https://doi.org/10.1177/00031224211004187)
- Morris, T. P., White, I. R., and Crowther, M. J. (2019). Using simulation studies to evaluate statistical methods.
  *Statistics in Medicine*, 38(11), 2074–2102. [doi:10.1002/sim.8086](https://doi.org/10.1002/sim.8086)
- Nosek, B. A., Ebersole, C. R., DeHaven, A. C., and Mellor, D. T. (2018). The preregistration revolution.
  *Proceedings of the National Academy of Sciences*, 115(11), 2600–2606. [doi:10.1073/pnas.1708274114](https://doi.org/10.1073/pnas.1708274114)

## Versions

- **0.1** (2026-11-13): first draft, for review by someone in the field.
- **0.2** (2026-11-13): each citation checked against the paper. The estimand entry follows the estimands
  framework (Lundberg, Johnson and Stewart 2021; Kahan et al. 2024) instead of citing a paper on simulation studies;
  CONSORT 2025 replaces CONSORT 2010; Benjamini–Hochberg states its dependence condition; the effect-size, no-difference,
  multiple-tests, preregistration and precedent entries gain the references for what they say.
- **0.3** (2026-12-02): split from experiments.md: estimand, preregistration and simulation studies; unchanged.
- **0.4** (2026-12-02): each entry ends with *Record*, the choices a plan records (those asked of the person who
  supervises marked so); citations in the text are by author and year, the links only under *References*; exceptions to
  a default are a sub-item of it. No default changed.
