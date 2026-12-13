"""Fit an explicitly exploratory quadratic response surface to measured runs."""

from dataclasses import dataclass
from itertools import combinations

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SurfaceFit:
    coefficients: pd.DataFrame
    fitted: np.ndarray
    residuals: np.ndarray
    r2: float
    rmse: float
    observations: int
    degrees_of_freedom: int


def fit_surface(data: pd.DataFrame, factors: list[str], response: str) -> SurfaceFit:
    """Fit full quadratic OLS using actual factor units; reject rank deficiency.

    The descriptive in-sample error is not cross-validation or predictive uncertainty.
    """
    if not 2 <= len(factors) <= 6 or len(set(factors)) != len(factors) or response in factors:
        raise ValueError("Select 2–6 distinct factors and a separate response.")
    if any(col not in data.columns for col in factors + [response]):
        raise ValueError("Selected columns must exist in the data.")
    numeric = data[factors + [response]].apply(pd.to_numeric, errors="coerce")
    values = numeric.to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Selected columns must contain complete finite numeric measurements.")
    x = numeric[factors].to_numpy()
    names = ["Intercept", *factors, *(f"{f}²" for f in factors),
             *(f"{factors[i]} × {factors[j]}" for i, j in combinations(range(len(factors)), 2))]
    matrix = np.column_stack([np.ones(len(x)), x, x ** 2,
                              *(x[:, i] * x[:, j] for i, j in combinations(range(len(factors)), 2))])
    if len(x) <= matrix.shape[1]:
        raise ValueError(f"Need more than {matrix.shape[1]} measured runs for this quadratic model.")
    # Scaling only changes numerical conditioning; transform coefficients back to actual units.
    scales = np.linalg.norm(matrix, axis=0)
    if (scales == 0).any():
        raise ValueError("A model term has no variation; the quadratic model is not identifiable.")
    scaled = matrix / scales
    if np.linalg.matrix_rank(scaled) < matrix.shape[1]:
        raise ValueError("The design matrix is rank deficient; review factors, interactions and mixture closure.")
    coefficients = np.linalg.lstsq(scaled, numeric[response].to_numpy(), rcond=None)[0] / scales
    fitted = matrix @ coefficients
    residuals = numeric[response].to_numpy() - fitted
    sse = float(residuals @ residuals)
    centered = numeric[response].to_numpy() - numeric[response].mean()
    sst = float(centered @ centered)
    if sst <= 0:
        raise ValueError("The measured response must vary to calculate R².")
    return SurfaceFit(pd.DataFrame({"term": names, "coefficient": coefficients}), fitted, residuals,
                      1 - sse / sst, float(np.sqrt(sse / len(x))), len(x), len(x) - matrix.shape[1])
