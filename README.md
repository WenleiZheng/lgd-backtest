# lgd-backtest

Out-of-time backtest of loss-severity models (how much of a defaulted loan is lost) on 1.38 million booked US
small-business loans (SBA 7(a), approved fiscal years 1991–2019), built with dbt + DuckDB and Python.

**The headline result is a leakage finding.** Three published fields (loan term, collateral flag, revolver
flag) look like strong predictors. They appear to be rewritten for loans that end in charge-off, so they encode
the outcome.

![Share of loan terms that are not whole years, charged off against paid in full](reports/figures/term_leak.png)

## In 30 seconds

| | |
|---|---|
| **Problem** | How much of a defaulted small-business loan is lost, using only what is known at approval? |
| **Approach** | Out-of-time backtest on 1.38M booked SBA loans, with dbt, DuckDB and Python. |
| **Finding** | Three fields appear to leak the outcome. Without them, logistic regression and boosting are no more accurate than a two-way table of loan size and lending programme. |
| **Limit** | Charge-off severity, not a Basel workout LGD. The leaks are inferred from the pattern. |

## The leaking fields

**Term.** A contract term is usually a whole number of years. Share of loans where it is not:

| approval cohorts from | charged off | paid in full |
|---|---|---|
| 1995 | 90% | 15% |
| 2000 | 91% | 17% |
| 2005 | 91% | 19% |
| 2010 | 91% | 14% |
| 2015 | 88% | 14% |

**Collateral and revolver flags.** In early cohorts, which are the training data of the backtest, they are
marked "Y" almost only on loans that were charged off:

| approval cohorts from | collateral: charged off | paid in full | revolver: charged off | paid in full |
|---|---|---|---|---|
| 1995 | 58% | 0.7% | 4% | 0.3% |
| 2000 | 18% | 0.5% | 23% | 17% |
| 2005 | 21% | 24% | 37% | 38% |

Using all three would improve RMSE, MAE and rank correlation, with information nobody had on the day of approval:

| gradient boosting, pooled out-of-time | RMSE | MAE | Spearman |
|---|---|---|---|
| with the three fields (leaky) | 0.204 | 0.151 | 0.53 |
| without them | 0.230 | 0.176 | 0.32 |

The headline models exclude them, and a test fails if one comes back. I infer restatement from these patterns;
the data dictionary does not say when the fields are updated.

An earlier version of this project removed only the term and said the flags showed no such pattern. That was
wrong: the screen had not looked at the early cohorts separately.

## Results without the leak

111,179 defaulted loans, twelve test cohorts (FY2006–FY2017).

| model | RMSE | MAE | bias | Spearman | predicted / realised loss |
|---|---|---|---|---|---|
| portfolio mean | 0.261 | 0.228 | −0.089 | −0.14 | 1.07 |
| segment table (size × lending programme) | 0.227 | 0.181 | −0.008 | 0.30 | 0.97 |
| fractional logit | 0.229 | 0.178 | +0.009 | 0.30 | 0.97 |
| gradient boosting | 0.230 | 0.176 | +0.013 | 0.32 | 0.96 |

The portfolio mean is constant within a cohort; its pooled Spearman reflects only differences between cohorts.

- **Complexity buys very little.** On RMSE the logit beats the segment table in 4 of 12 cohorts and boosting
  in 3. On MAE they win 9 and 8, but by a median of less than 0.002.
- **The errors are similar too.** In the 2006–2008 cohorts, which hold 71% of the test loans, the segment table
  under-predicts mean severity by 2 to 3 points and the other two stay within 2. In 2010–2015 all three
  over-predict by 2 to 8 points.
- **Currency loss is under-predicted in the downturn.** For 2006–2008 all four models fall short of the realised
  loss amount (ratio 0.89–0.99), including those whose mean severity is about right, so the shortfall sits in the
  larger loans.
- **My choice would be the segment table:** as accurate as the others, and the easiest to explain and to check.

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
  keys were changed after each leak was found. The last change was made with test results in view: of five
  simple tables without leaked fields, the strongest was kept, so that the benchmark is not an easy one.

## Design decisions

- **Out-of-time, not random split.** At each cut-off the models see only charge-offs booked by then.
- **The leaks are guarded by a test**, so a rewritten field cannot come back into the headline models unnoticed.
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
- **Other features** were screened by approval era for values that nearly determine default (programme, business
  age and type, sector, state, size, guarantee share) with nothing comparable. That is a screen, not proof.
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
