import numpy as np
import pytest

from ml.demo import COMPOSITION, PROCESS, simulated_experiments
from ml.training import CompositionILR, train_models


def test_ilr_closure_and_zero_handling():
    x = np.array([[50., 25., 25.], [80., 10., 10.]])
    assert CompositionILR().fit_transform(x).shape == (2, 2)
    with pytest.raises(ValueError, match="positive"):
        CompositionILR().fit([[100, 0]])
    with pytest.raises(ValueError, match="sum"):
        CompositionILR().fit([[10, 20]])


def test_grouped_regressions_are_finite_and_report_coefficients():
    data = simulated_experiments(60)
    data["group"] = [f"group-{i // 2}" for i in range(len(data))]
    results = train_models(data, COMPOSITION, PROCESS, "protein_pct", "group")
    assert {r.name for r in results} == {"LASSO", "Ridge", "Elastic Net", "Linear Regression", "Random Forest", "Gradient Boosting", "SVR", "Polynomial Regression"}
    for result in results:
        assert np.isfinite([result.mae, result.rmse, result.cv_mae]).all()
        if result.name in {"LASSO", "Ridge", "Elastic Net", "Linear Regression"}:
            assert len(result.coefficients) == len(COMPOSITION) - 1 + len(PROCESS)
        else:
            assert result.coefficients.empty
        assert not result.cv_table.empty
        assert result.train_rows + result.test_rows == len(data)
    with pytest.raises(ValueError, match="separate"):
        train_models(data, COMPOSITION, PROCESS, "protein_pct", "protein_pct")
