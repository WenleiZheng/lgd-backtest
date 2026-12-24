import numpy as np
import pandas as pd


def evaluate(actual, pred, exposure) -> dict:
    actual, pred, exposure = (np.asarray(x, float) for x in (actual, pred, exposure))
    err = pred - actual
    ranks_p, ranks_a = pd.Series(pred).rank(), pd.Series(actual).rank()
    spearman = ranks_p.corr(ranks_a) if ranks_p.nunique() > 1 else np.nan
    return {
        "n": len(actual),
        "actual_mean": actual.mean(),
        "predicted_mean": pred.mean(),
        "bias": err.mean(),
        "mae": np.abs(err).mean(),
        "rmse": np.sqrt((err**2).mean()),
        "spearman": spearman,
        # predicted over realised loss in currency: below 1 means under-reserved
        "loss_ratio": (pred * exposure).sum() / (actual * exposure).sum(),
    }


def psi(expected: pd.Series, observed: pd.Series) -> float:
    """Population stability index between two categorical samples."""
    p = expected.value_counts(normalize=True)
    q = observed.value_counts(normalize=True)
    idx = p.index.union(q.index)
    p, q = p.reindex(idx, fill_value=0) + 1e-6, q.reindex(idx, fill_value=0) + 1e-6
    return float(((q - p) * np.log(q / p)).sum())
