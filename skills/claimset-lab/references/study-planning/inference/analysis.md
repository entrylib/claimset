# Inference: analysis

Version 0.5 (draft, to be reviewed by someone who works in the field) · 2026-12-02

How a comparison or an effect is tested and reported, for studies that compare conditions, methods or groups, or
estimate an effect. The routes are in [README.md](README.md).

## Principle

A conclusion rests on what is estimated and how the comparison was decided. Say first what quantity the claim is
about (the estimand: which effect, on whom, compared with what), then choose the design and the analysis that estimate
it, and fix both before the data are seen (Lundberg, Johnson and Stewart 2021; Nosek et al. 2018). The analysis answers the question the design was built
for, not the one that turned out convenient.

## effect-sizes

- **When:** reporting any comparison.
- **Default:** report the size of the effect with its interval, not only whether a test rejected (Cumming 2014).
- **Why:** a p-value does not measure the size of an effect or the importance of a result (Wasserstein and Lazar 2016); an estimate with
  its interval shows how large the effect may be, against which its importance can be judged (Cumming 2014).
- **Avoid:** "significant" or "not significant" as the finding (Wasserstein, Schirm and Lazar 2019).
- **Record:** the effect measure and the interval reported with it.
- **References:** Wasserstein and Lazar 2016; Wasserstein, Schirm and Lazar 2019; Cumming 2014.

## no-difference

- **When:** the claim is that there is no difference, or no meaningful one.
- **Default:** an equivalence test against bounds fixed in advance: the smallest difference that would matter
  (Lakens 2017).
- **Why:** failing to reject a null hypothesis is not evidence of no difference (Altman and Bland 1995; Lakens 2017).
- **Record:** the equivalence bounds, the smallest difference that would matter (asked of the person who supervises).
- **References:** Lakens 2017; Altman and Bland 1995.

## multiple-tests

- **When:** several tests decide the claims of one study.
- **Default:** fix the correction in advance. Use Holm's procedure to control the family-wise error rate when each
  claim must stand on its own (Holm 1979); it holds whatever the dependence between the tests. Use Benjamini–Hochberg to
  control the false discovery rate when many tests screen for effects (Benjamini and Hochberg 1995); it is proved for independent or
  positively dependent tests (Benjamini and Yekutieli 2001), and under arbitrary dependence the Benjamini–Yekutieli correction is needed
  (Benjamini and Yekutieli 2001).
- **Why:** without a correction, the chance of a false claim grows with the number of tests; a correction chosen
  after the results are seen can be chosen to fit them (Nosek et al. 2018).
- **Record:** the family of tests and the correction (Holm, Benjamini–Hochberg or Benjamini–Yekutieli).
- **References:** Holm 1979; Benjamini and Hochberg 1995; Benjamini and Yekutieli 2001.

## significance-level

- **When:** a test decides a claim.
- **Default:** the person who supervises the study chooses the significance level, with its reason, before any data
  are analysed; the agent asks for it and records it in the plan, and never chooses it itself. It is not changed after
  the results are seen. Justify the level for the study (the costs of the two kinds of error, the sample size) rather
  than taking 0.05 by default (Maier and Lakens 2022).
- **Why:** the default of 0.05 is often not the best choice, and a level can be justified by balancing the errors of
  both kinds or by lowering it as the sample grows (Maier and Lakens 2022); a level chosen after the results are seen can be chosen to
  fit them (Nosek et al. 2018).
- **Record:** the level and its reason, as the person who supervises gave them (asked, never chosen by the agent).
- **References:** Maier and Lakens 2022; Nosek et al. 2018.

## reporting

- **Default:** follow the reporting guideline for the design: CONSORT 2025 for randomised trials (Hopewell et al. 2025), STROBE for
  observational studies in epidemiology (cohort, case-control and cross-sectional) (von Elm et al. 2007), and others in the
  EQUATOR Network's library (EQUATOR Network). Simulation studies report by ADEMP (Morris, White and Crowther 2019).
- **Record:** the reporting guideline followed.
- **References:** Hopewell et al. 2025; von Elm et al. 2007; Morris, White and Crowther 2019.

## precedent

- **When:** a test or a level is proposed because others used it.
- **Default:** decide by the estimand and the design; a precedent says what others did, not why it fits this study.
  Justify each choice, the significance level included (Lakens et al. 2018).
- **Record:** the source of a test or level taken from a precedent, and why it fits this study.
- **References:** Lakens et al. 2018.

## References

- EQUATOR Network. Library of reporting guidelines for health research. <https://www.equator-network.org>
- Altman, D. G., and Bland, J. M. (1995). Statistics notes: absence of evidence is not evidence of absence. *BMJ*,
  311(7003), 485. [doi:10.1136/bmj.311.7003.485](https://doi.org/10.1136/bmj.311.7003.485)
- Benjamini, Y., and Hochberg, Y. (1995). Controlling the false discovery rate: a practical and powerful approach to
  multiple testing. *Journal of the Royal Statistical Society B*, 57(1), 289–300.
  [doi:10.1111/j.2517-6161.1995.tb02031.x](https://doi.org/10.1111/j.2517-6161.1995.tb02031.x)
- Benjamini, Y., and Yekutieli, D. (2001). The control of the false discovery rate in multiple testing under
  dependency. *The Annals of Statistics*, 29(4), 1165–1188.
  [doi:10.1214/aos/1013699998](https://doi.org/10.1214/aos/1013699998)
- Cumming, G. (2014). The new statistics: why and how. *Psychological Science*, 25(1), 7–29.
  [doi:10.1177/0956797613504966](https://doi.org/10.1177/0956797613504966)
- von Elm, E., Altman, D. G., Egger, M., Pocock, S. J., Gøtzsche, P. C., and Vandenbroucke, J. P. (2007). The
  Strengthening the Reporting of Observational Studies in Epidemiology (STROBE) statement: guidelines for reporting
  observational studies. *The Lancet*, 370(9596), 1453–1457. [doi:10.1016/S0140-6736(07)61602-X](https://doi.org/10.1016/S0140-6736%2807%2961602-X)
- Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*,
  6(2), 65–70. <https://www.jstor.org/stable/4615733>
- Hopewell, S., Chan, A.-W., Collins, G. S., Hróbjartsson, A., Moher, D., Schulz, K. F., et al. (2025). CONSORT 2025
  statement: updated guideline for reporting randomised trials. *BMJ*, 389, e081123.
  [doi:10.1136/bmj-2024-081123](https://doi.org/10.1136/bmj-2024-081123)
- Lakens, D. (2017). Equivalence tests: a practical primer for t tests, correlations, and meta-analyses. *Social
  Psychological and Personality Science*, 8(4), 355–362. [doi:10.1177/1948550617697177](https://doi.org/10.1177/1948550617697177)
- Lakens, D., Adolfi, F. G., Albers, C. J., et al. (2018). Justify your alpha. *Nature Human Behaviour*, 2(3),
  168–171. [doi:10.1038/s41562-018-0311-x](https://doi.org/10.1038/s41562-018-0311-x)
- Lundberg, I., Johnson, R., and Stewart, B. M. (2021). What is your estimand? Defining the target quantity connects
  statistical evidence to theory. *American Sociological Review*, 86(3), 532–565.
  [doi:10.1177/00031224211004187](https://doi.org/10.1177/00031224211004187)
- Maier, M., and Lakens, D. (2022). Justify your alpha: a primer on two practical approaches. *Advances in Methods and
  Practices in Psychological Science*, 5(2). [doi:10.1177/25152459221080396](https://doi.org/10.1177/25152459221080396)
- Morris, T. P., White, I. R., and Crowther, M. J. (2019). Using simulation studies to evaluate statistical methods.
  *Statistics in Medicine*, 38(11), 2074–2102. [doi:10.1002/sim.8086](https://doi.org/10.1002/sim.8086)
- Nosek, B. A., Ebersole, C. R., DeHaven, A. C., and Mellor, D. T. (2018). The preregistration revolution.
  *Proceedings of the National Academy of Sciences*, 115(11), 2600–2606. [doi:10.1073/pnas.1708274114](https://doi.org/10.1073/pnas.1708274114)
- Wasserstein, R. L., and Lazar, N. A. (2016). The ASA's statement on p-values: context, process, and purpose. *The
  American Statistician*, 70(2), 129–133. [doi:10.1080/00031305.2016.1154108](https://doi.org/10.1080/00031305.2016.1154108)
- Wasserstein, R. L., Schirm, A. L., and Lazar, N. A. (2019). Moving to a world beyond "p < 0.05". *The American
  Statistician*, 73(sup1), 1–19. [doi:10.1080/00031305.2019.1583913](https://doi.org/10.1080/00031305.2019.1583913)

## Versions

- **0.1** (2026-11-13): first draft, for review by someone in the field.
- **0.2** (2026-11-13): each citation checked against the paper. The estimand entry follows the estimands
  framework (Lundberg, Johnson and Stewart 2021; Kahan et al. 2024) instead of citing a paper on simulation studies;
  CONSORT 2025 replaces CONSORT 2010; Benjamini–Hochberg states its dependence condition; the effect-size, no-difference,
  multiple-tests, preregistration and precedent entries gain the references for what they say.
- **0.3** (2026-12-02): split from experiments.md: effect sizes, no difference, multiple tests, reporting and precedent; unchanged.
- **0.4** (2026-12-02): a new entry, significance-level: the person who supervises sets the level, with its
  reason, before the data are analysed (Maier and Lakens 2022).
- **0.5** (2026-12-02): each entry ends with *Record*, the choices a plan records (those asked of the person who
  supervises marked so); citations in the text are by author and year, the links only under *References*; exceptions to
  a default are a sub-item of it. No default changed.
