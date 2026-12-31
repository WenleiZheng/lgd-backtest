# lgd-backtest

Out-of-time backtest of loss-severity models (how much of a defaulted loan is lost) on 1.57 million US
small-business loans (SBA 7(a), approved fiscal years 1991–2019), built with dbt + DuckDB and Python.

**The headline result is a leakage finding.** The published loan term looks like a very strong
predictor. It appears to be rewritten for loans that end in charge-off, so it encodes the outcome.

![Share of loan terms that are not whole years, charged off against paid in full](reports/figures/term_leak.png)

## In 30 seconds

| | |
|---|---|
| **Problem** | How much of a defaulted small-business loan is lost, using only what is known at approval? |
| **Approach** | Out-of-time backtest on 1.57M public SBA loans, with dbt, DuckDB and Python. |
| **Finding** | The loan term leaks the outcome. Without it, the models are no more accurate overall than a segment table, but err differently in a downturn. |
| **Limit** | Charge-off severity, not a Basel workout LGD. The leak is inferred from the pattern. |

## The term field

A contract term is usually a whole number of years. Share of loans where it is not:

| approval cohorts from | charged off | paid in full |
|---|---|---|
| 1995 | 90% | 15% |
| 2000 | 91% | 17% |
| 2005 | 91% | 19% |
| 2010 | 91% | 14% |
| 2015 | 88% | 14% |

Using it would have improved every score, none of it available on the day of approval:

| gradient boosting, pooled out-of-time | RMSE | Spearman |
|---|---|---|
| with term (leaky) | 0.204 | 0.53 |
| without term | 0.227 | 0.38 |

The headline models exclude it, and a test fails if it comes back. I infer restatement from
this pattern; the data dictionary does not say when the field is updated.

## Results without the leak

111,179 defaulted loans, twelve test cohorts (FY2006–FY2017).

| model | RMSE | MAE | bias | Spearman | predicted / realised loss |
|---|---|---|---|---|---|
| portfolio mean | 0.261 | 0.228 | −0.089 | −0.14 | 1.07 |
| segment table (revolver × size × collateral) | 0.228 | 0.187 | −0.042 | 0.39 | 0.94 |
| fractional logit | 0.226 | 0.173 | +0.013 | 0.37 | 0.97 |
| gradient boosting | 0.227 | 0.171 | +0.017 | 0.38 | 0.96 |

The portfolio mean is constant within a cohort; its pooled Spearman reflects only differences between cohorts.

- **Complexity buys little, and not consistently.** Both models beat the segment table on RMSE in only
  4 of 12 cohorts. Their pooled MAE is clearly better (0.17 against 0.19), but that comes mostly from the
  2006–2008 cohorts, which hold 71% of the test loans; on MAE they win 6 (logit) and 7 (boosting) of 12.
- **It does change where the errors are.** In 2006–2008 the segment table under-predicts mean severity by
  5 to 7 points; the other two stay within about 2. In the recovery cohorts the order reverses: the segment
  table is closer, and the others over-predict by up to 8 points.
- **Currency loss is under-predicted in the downturn.** For 2006–2008 all four models fall short of the
  realised loss amount (ratio 0.86–0.99), including those whose mean severity is about right, so the
  shortfall sits in the larger loans.
- **My choice would be the fractional logit:** explainable, close to unbiased in the downturn, and erring
  high in the recovery. That is a judgement about which error costs more, not a score it wins outright.

![severity by cohort](reports/figures/severity_by_cohort.png)

Full tables: [reports/results.md](reports/results.md) (generated, not hand-written).

## Method

```mermaid
flowchart LR
    C[SBA CSV] --> S[stg_loans<br>names and addresses<br>not selected] --> F[int_loan_features<br>known at approval] --> D[fct_defaults<br>severity] --> B[rolling-origin backtest] --> R[report]
```

- **Target:** gross charge-off / approved amount, capped at 1 (2.7% of defaults are capped).
- **Backtest:** at each 30 September from 2005 to 2016, fit on charge-offs booked by that
  date; score the loans approved in the next fiscal year.
- **No tuning on test data.** Hyperparameters are fixed in `src/lgd/models.py`. The segment
  keys were changed once, after the leak was found, to remove the term band.

## Design decisions

- **Out-of-time, not random split.** At each cut-off the models see only charge-offs booked by then.
- **The leak is guarded by a test**, so the term cannot come back into the headline models unnoticed.
- **A segment table is the benchmark to beat**, being the simplest thing a risk team could explain.
- **The report is generated**, so the numbers in `reports/` are not typed by hand.

## What this is not

- **Not a Basel workout LGD.** There are no recovery cash flows, no discounting and no
  exposure at default. Severity against the approved amount falls from 0.94 for defaults in
  the first year to 0.50 after ten, most likely because the loan has amortised.
- **Training data is young.** At each cut-off only early defaults of recent loans are known.
- **Later cohorts are incomplete.** Undisclosed (still active) loans are 0.6% of the FY2006
  cohort and 15% of FY2017.
- **No loan identifier** in the source; 1,527 rows are exact duplicates and are kept.
- **Other features** were screened for the same kind of restatement (amount, guarantee share,
  revolver, collateral) with no comparable pattern. That is a screen, not proof.
- A portfolio study, not a model for any lending decision.

## Run it

```sh
make data     # download about 700 MB and verify checksums
make build    # dbt models, data tests, unit test (a few minutes)
make report   # backtest, tables, figures
make test     # lint and pytest
make smoke    # whole pipeline on synthetic data, no download (what CI runs)
```

Needs [uv](https://docs.astral.sh/uv/). Data: [SBA 7(a) & 504 FOIA](https://data.sba.gov/dataset/7a-504-foia),
US Government Works, as of 30 September 2026. It is not redistributed here.
