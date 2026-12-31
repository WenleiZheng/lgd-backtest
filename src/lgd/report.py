"""Runs the backtest on the dbt marts and writes reports/results.md and figures."""

import os
import warnings
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from lgd import backtest
from lgd.metrics import evaluate

ORDER = ["portfolio_mean", "segment_table", "fractional_logit", "gradient_boosting"]


def md(df: pd.DataFrame, digits=3) -> str:
    def fmt(v):
        if isinstance(v, (float, np.floating)):
            return f"{v:.{digits}f}"
        return f"{v:,}" if isinstance(v, (int, np.integer)) and v > 9999 else str(v)

    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in df.astype(object).values]
    return "\n".join(lines)


def pooled(preds: pd.DataFrame) -> pd.DataFrame:
    rows = [{"model": m, **evaluate(g["severity"], g["pred"], g["gross_approval"])}
            for m, g in preds.groupby("model", sort=False)]
    return pd.DataFrame(rows)


def cohort_wins(metrics: pd.DataFrame, a: str, b: str, metric: str = "rmse") -> str:
    wide = metrics.pivot(index="test_fy", columns="model", values=metric)
    gain = wide[b] - wide[a]
    return (f"`{a}` beats `{b}` on {metric.upper()} in {(gain > 0).sum()} of {len(gain)} cohorts "
            f"(gain: median {gain.median():.4f}, worst {gain.min():.4f}, best {gain.max():.4f}).")


def figures(metrics, preds, defaults, vintage, out: Path):
    out.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    first = metrics[metrics["model"] == ORDER[0]]
    ax.plot(first["test_fy"], first["actual_mean"], "ko-", lw=2.5, label="realised")
    for name in ORDER:
        m = metrics[metrics["model"] == name]
        ax.plot(m["test_fy"], m["predicted_mean"], marker=".", label=name)
    ax.set(xlabel="test cohort (approval fiscal year)", ylabel="mean loss severity",
           title="Out-of-time: predicted vs realised severity")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "severity_by_cohort.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.5, 5))
    for name in ORDER[1:]:
        g = preds[preds["model"] == name]
        bins = pd.qcut(g["pred"].rank(method="first"), 10, labels=False)
        c = g.groupby(bins)[["pred", "severity"]].mean()
        ax.plot(c["pred"], c["severity"], marker="o", label=name)
    lo, hi = ax.get_xlim()
    ax.plot([lo, hi], [lo, hi], "k--", lw=1, label="perfect")
    ax.set(xlabel="mean predicted (decile)", ylabel="mean realised", title="Calibration, pooled test cohorts")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "calibration.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    years = (defaults["months_to_charge_off"] // 12).clip(upper=10)
    s = defaults.groupby(years)["severity"].mean()
    ax.bar(s.index, s.values)
    ax.set(xlabel="years from approval to charge-off (10 = 10+)", ylabel="mean severity",
           title="Loss against the approved amount falls the later a loan defaults")
    fig.tight_layout()
    fig.savefig(out / "severity_by_age.png", dpi=150)
    plt.close(fig)


def term_audit(con) -> pd.DataFrame:
    """Share of loans whose term is not a whole number of years, by outcome."""
    return con.execute("""
        select approval_fy // 5 * 5 as cohorts_from,
               avg((term_months % 12 <> 0)::int) filter (where is_default) as charged_off,
               avg((term_months % 12 <> 0)::int) filter (where not is_default) as paid_in_full
        from int_loan_features
        where is_resolved and approval_fy between 1995 and 2019
        group by 1 order by 1""").df()


def flag_audit(con) -> pd.DataFrame:
    """Revolver and collateral flags by outcome: before 2005 they nearly determine default."""
    return con.execute("""
        select approval_fy // 5 * 5 as cohorts_from,
               avg((collateral_flag = 'Y')::int) filter (where is_default) as collateral_charged_off,
               avg((collateral_flag = 'Y')::int) filter (where not is_default) as collateral_paid,
               avg((revolver_flag = 'Y')::int) filter (where is_default) as revolver_charged_off,
               avg((revolver_flag = 'Y')::int) filter (where not is_default) as revolver_paid
        from int_loan_features
        where is_resolved and approval_fy between 1995 and 2019
        group by 1 order by 1""").df()


def main():
    # later cohorts contain processing methods that did not exist at the cut-off
    warnings.filterwarnings("ignore", message="Found unknown categories")
    root = Path(__file__).resolve().parents[2]
    out = Path(os.environ.get("LGD_REPORTS", root / "reports"))
    con = duckdb.connect(os.environ.get("LGD_DB", str(root / "lgd.duckdb")), read_only=True)
    defaults = con.execute("select * from fct_defaults order by loan_key").df()
    vintage = con.execute("select * from mart_vintage order by approval_fy").df()
    smoke = os.environ.get("LGD_SMOKE") == "1"
    limits = {"min_train": 50, "min_test": 20} if smoke else {}
    cutoffs = range(2005, 2017)

    metrics, preds = backtest.run(defaults, cutoffs, **limits)
    _, leaky_preds = backtest.run(defaults, cutoffs, models=backtest.with_leaked_fields, **limits)

    figures(metrics, preds, defaults, vintage, out / "figures")
    cols = ["test_fy", "n", "n_train", "actual_mean", "predicted_mean", "bias", "rmse",
            "spearman", "loss_ratio", "size_psi"]
    parts = [
        "# Backtest results", "",
        "Generated by `python -m lgd.report`. Do not edit by hand.", "",
        "## Portfolio by approval cohort", "",
        md(vintage[vintage["approval_fy"].between(1991, 2019)]), "",
        "## Term audit: share of terms that are not whole years", "", md(term_audit(con)), "",
        "## Pooled out-of-time performance", "", md(pooled(preds)), "",
        cohort_wins(metrics, "gradient_boosting", "segment_table"), "",
        cohort_wins(metrics, "fractional_logit", "segment_table"), "",
        cohort_wins(metrics, "segment_table", "portfolio_mean"), "",
        cohort_wins(metrics, "gradient_boosting", "segment_table", "mae"), "",
        cohort_wins(metrics, "fractional_logit", "segment_table", "mae"), "",
        "## Flag audit: share marked Y, by outcome", "", md(flag_audit(con)), "",
        "## Leakage demonstration: same models with the rewritten fields (do not use)", "", md(pooled(leaky_preds)), "",
    ]
    for name in ORDER:
        parts += [f"## By cohort: {name}", "", md(metrics[metrics["model"] == name][cols]), ""]
    (out / "results.md").write_text("\n".join(parts))
    metrics.to_csv(out / "metrics_by_cohort.csv", index=False, float_format="%.6f")
    print(md(pooled(preds)))


if __name__ == "__main__":
    main()
