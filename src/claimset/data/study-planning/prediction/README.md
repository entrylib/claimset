# Prediction: forecasting, regression and classification

Guides for any study that evaluates predictions: point forecasts, quantiles, intervals or whole predictive
distributions, of time series, of a regression's outcome, or of a class. Read the route for your kind of study, entry
by entry; no study needs every entry.

| Guide | What it covers | Status |
|---|---|---|
| [design-forecasting.md](design-forecasting.md) | time series: the decision, the split, rolling origin, horizons, benchmarks, data sets, tuning, seeds, reporting | draft, v0.1 |
| [evaluation.md](evaluation.md) | what each kind of prediction is scored by; aggregation over series; comparing many methods | draft, v0.8 |
| design-cross-sectional.md | regression and classification: cross-validation, grouping, stratification, leakage | wanted |

## Routes

### Forecasting experiment (time series)

1. Design, in this order: [decision](design-forecasting.md#decision), [test-set](design-forecasting.md#test-set), [rolling-origin](design-forecasting.md#rolling-origin),
   [horizon](design-forecasting.md#horizon), [measures](design-forecasting.md#measures), [benchmarks](design-forecasting.md#benchmarks),
   [datasets](design-forecasting.md#datasets), [tuning](design-forecasting.md#tuning); for methods that use random numbers,
   [seeds](design-forecasting.md#seeds); then [reporting](design-forecasting.md#reporting).
2. Evaluation, by what the compared methods predict: [mean-forecasts](evaluation.md#mean-forecasts),
   [median-forecasts](evaluation.md#median-forecasts), [quantile-forecasts](evaluation.md#quantile-forecasts),
   [prediction-intervals](evaluation.md#prediction-intervals) or [distribution-forecasts](evaluation.md#distribution-forecasts);
   methods that predict different things: [same-target](evaluation.md#same-target).
3. Many series: [aggregation](evaluation.md#aggregation), [many-series](evaluation.md#many-series).
4. A measure proposed because others used it: [precedent](evaluation.md#precedent).
5. Comparing methods: [significance-level](../inference/analysis.md#significance-level),
   [effect-sizes](../inference/analysis.md#effect-sizes), [multiple-tests](../inference/analysis.md#multiple-tests),
   [no-difference](../inference/analysis.md#no-difference).

### Regression study

1. Design: design-cross-sectional.md (wanted).
2. Evaluation, by what the models predict: [mean-forecasts](evaluation.md#mean-forecasts) (a predicted mean),
   [median-forecasts](evaluation.md#median-forecasts), [quantile-forecasts](evaluation.md#quantile-forecasts),
   [prediction-intervals](evaluation.md#prediction-intervals) or [distribution-forecasts](evaluation.md#distribution-forecasts);
   [same-target](evaluation.md#same-target).
3. Several data sets: [many-series](evaluation.md#many-series); [precedent](evaluation.md#precedent).
4. Comparing models: as for forecasting, step 5.

### Classification study

1. Design: design-cross-sectional.md (wanted).
2. Evaluation: [class-probabilities](evaluation.md#class-probabilities), [same-target](evaluation.md#same-target).
3. Several data sets: [many-series](evaluation.md#many-series); [precedent](evaluation.md#precedent).
4. Comparing classifiers: as for forecasting, step 5.

## Studies

Research that tests these defaults, as claimset lab records on the `claimset/<study>` branches of this repository,
with their code in `claimset-code/`:

- `prediction-good-practice`: [Evaluating forecasts and classifiers: which measures, scoring rules and tests to use](https://entrylib.org/p/2026.000008)
- `measure-rankings`: [Which forecast does each error measure reward?](https://entrylib.org/p/2026.000009)
- `smape-target`: [What does sMAPE reward? An analytical and simulation study](https://entrylib.org/p/2026.000013)
- `prediction-simulations`: in progress.
