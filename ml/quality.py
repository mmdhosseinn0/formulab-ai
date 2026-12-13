"""Training-data quality checks, without fitting models or dropping observations."""

import numpy as np
import pandas as pd


def quality_summary(data: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Report Tukey fences as screening flags, not proof of erroneous measurements."""
    rows = []
    for column in columns:
        series = pd.to_numeric(data[column], errors="coerce").replace([np.inf, -np.inf], np.nan)
        valid = series.dropna()
        if valid.empty:
            rows.append({"feature": column, "missing_or_invalid": len(series), "potential_outliers": None})
            continue
        q1, q3 = valid.quantile([.25, .75])
        iqr = q3 - q1
        flags = int(((valid < q1 - 1.5 * iqr) | (valid > q3 + 1.5 * iqr)).sum())
        rows.append({"feature": column, "missing_or_invalid": int(series.isna().sum()), "potential_outliers": flags})
    return pd.DataFrame(rows)
