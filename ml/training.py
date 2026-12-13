"""Leakage-safe demonstration regression, with group-aware holdout and validation."""

from dataclasses import dataclass
import math

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import ElasticNet, Lasso, LinearRegression, Ridge
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.svm import SVR
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler


class CompositionILR(BaseEstimator, TransformerMixin):
    """Orthonormal sequential balances; reject zeros rather than invent replacements."""

    def fit(self, X, y=None):
        self.n_features_in_ = np.asarray(X).shape[1]
        if self.n_features_in_ < 2:
            raise ValueError("Select at least two composition columns for ILR.")
        self.transform(X)
        return self

    def transform(self, X):
        x = np.asarray(X, dtype=float)
        if not np.isfinite(x).all() or (x <= 0).any():
            raise ValueError("ILR requires complete positive components; zeros and missing values need an explicit, scientifically justified treatment.")
        if not np.allclose(x.sum(axis=1), 100, atol=0.1, rtol=0):
            raise ValueError("Selected composition columns must sum to 100% ±0.1 pp for every row.")
        logs = np.log(x)
        return np.column_stack([math.sqrt(k / (k + 1)) * (logs[:, :k].mean(axis=1) - logs[:, k])
                                for k in range(1, x.shape[1])])


@dataclass
class ModelResult:
    name: str
    model: object
    alpha: float | None
    cv_mae: float
    r2: float
    mae: float
    rmse: float
    actual: np.ndarray
    predicted: np.ndarray
    coefficients: pd.DataFrame
    train_rows: int
    test_rows: int
    cv_table: pd.DataFrame


def train_models(data: pd.DataFrame, composition: list[str], process: list[str], target: str,
                 group_column: str, *, seed: int = 42) -> list[ModelResult]:
    """Split groups first, then fit all imputers, scalers and tuning within CV folds."""
    if len(composition) < 2 or len(set(composition + process)) != len(composition + process):
        raise ValueError("Choose at least two distinct composition columns and non-overlapping process columns.")
    if target in composition + process or group_column in composition + process or target == group_column:
        raise ValueError("Target and group columns must be separate from all input features.")
    columns = composition + process + [target, group_column]
    if any(col not in data.columns for col in columns):
        raise ValueError("Selected columns are missing from the dataset.")
    frame = data[columns].copy()
    for col in composition + process + [target]:
        original = frame[col]
        frame[col] = pd.to_numeric(original, errors="coerce")
        if (original.notna() & frame[col].isna()).any():
            raise ValueError(f"Column {col} contains non-numeric values.")
        if np.isinf(frame[col]).any():
            raise ValueError(f"Column {col} contains infinite values.")
    if frame[target].isna().any() or frame[group_column].isna().any():
        raise ValueError("Target and group identifiers cannot be missing.")
    if len(frame) < 20 or frame[group_column].nunique() < 6:
        raise ValueError("At least 20 observations and 6 independent groups are required.")
    CompositionILR().fit(frame[composition])
    split = GroupShuffleSplit(n_splits=1, test_size=.2, random_state=seed)
    train_index, test_index = next(split.split(frame, groups=frame[group_column]))
    train, test = frame.iloc[train_index], frame.iloc[test_index]
    if len(test) < 2 or train[group_column].nunique() < 4:
        raise ValueError("The group split produced too few test rows or training groups.")
    if test[target].nunique() < 2:
        raise ValueError("The held-out target must vary to calculate a meaningful R².")
    if process and train[process].isna().all(axis=0).any():
        raise ValueError("Each process feature needs at least one measured value in the training split.")
    transformers = [("composition", Pipeline([("ilr", CompositionILR()), ("scale", StandardScaler())]), composition)]
    if process:
        transformers.append(("process", Pipeline([("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
                                                   ("scale", StandardScaler())]), process))
    candidates = [
        ("LASSO", Lasso(max_iter=50000), {"model__alpha": [0.001, 0.01, 0.1, 1., 10.]}),
        ("Ridge", Ridge(), {"model__alpha": [0.001, 0.01, 0.1, 1., 10.]}),
        ("Elastic Net", ElasticNet(l1_ratio=.5, max_iter=50000), {"model__alpha": [0.001, 0.01, 0.1, 1., 10.]}),
        ("Linear Regression", LinearRegression(), {}),
        ("Random Forest", RandomForestRegressor(n_estimators=100, random_state=seed, n_jobs=1), {"model__min_samples_leaf": [2, 5]}),
        ("Gradient Boosting", GradientBoostingRegressor(random_state=seed), {"model__max_depth": [2, 3]}),
        ("SVR", SVR(), {"model__C": [0.1, 1., 10.]}),
        ("Polynomial Regression", Pipeline([("poly", PolynomialFeatures(degree=2, include_bias=False)), ("ridge", Ridge())]),
         {"model__ridge__alpha": [0.01, 0.1, 1., 10.]}),
    ]
    results = []
    for name, estimator, parameters in candidates:
        pipeline = Pipeline([("features", ColumnTransformer(transformers)), ("model", estimator)])
        cv = GroupKFold(n_splits=min(5, train[group_column].nunique()))
        search = GridSearchCV(pipeline, parameters, scoring="neg_mean_absolute_error", cv=cv, error_score="raise")
        search.fit(train[composition + process], train[target], groups=train[group_column])
        predicted = search.predict(test[composition + process])
        if not np.isfinite(predicted).all():
            raise ValueError("Model returned non-finite predictions.")
        feature_names = [f"ILR balance {k}: geometric mean({', '.join(composition[:k])}) / {composition[k]}"
                         for k in range(1, len(composition))] + process
        fitted = search.best_estimator_["model"]
        if name in ("LASSO", "Ridge", "Elastic Net", "Linear Regression"):
            coefficients = pd.DataFrame({"feature": feature_names, "coefficient_standardized": fitted.coef_})
        else:
            coefficients = pd.DataFrame(columns=["feature", "coefficient_standardized"])
        cv_table = pd.DataFrame({"parameters": [str(p) for p in search.cv_results_["params"]],
                                 "mean_cv_mae": -search.cv_results_["mean_test_score"],
                                 "std_cv_mae": search.cv_results_["std_test_score"]})
        alpha = search.best_params_.get("model__alpha", search.best_params_.get("model__ridge__alpha"))
        results.append(ModelResult(name, search.best_estimator_, float(alpha) if alpha is not None else None,
                                   float(-search.best_score_), float(r2_score(test[target], predicted)),
                                   float(mean_absolute_error(test[target], predicted)),
                                   float(np.sqrt(mean_squared_error(test[target], predicted))),
                                   test[target].to_numpy(), predicted, coefficients, len(train), len(test), cv_table))
    return results
