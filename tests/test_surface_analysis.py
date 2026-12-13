from itertools import product

import numpy as np
import pandas as pd
import pytest

from doe.analysis import fit_surface


def test_quadratic_surface_recovers_known_interaction():
    points = list(product((-1., 0., 1.), repeat=2))
    data = pd.DataFrame(points, columns=["a", "b"])
    data["response"] = 5 + 2 * data.a - 3 * data.b + 4 * data.a**2 + 2 * data.b**2 + 7 * data.a * data.b
    result = fit_surface(data, ["a", "b"], "response")
    assert result.r2 == pytest.approx(1)
    assert result.rmse == pytest.approx(0, abs=1e-12)
    coefficients = result.coefficients.set_index("term")["coefficient"]
    assert coefficients["a × b"] == pytest.approx(7)


def test_surface_rejects_mixture_collinearity_and_missing_values():
    data = pd.DataFrame({"a": np.linspace(1, 9, 10), "b": np.linspace(9, 1, 10), "response": np.arange(10)})
    with pytest.raises(ValueError, match="rank deficient"):
        fit_surface(data, ["a", "b"], "response")
    data.loc[0, "a"] = None
    with pytest.raises(ValueError, match="complete finite"):
        fit_surface(data, ["a", "b"], "response")
