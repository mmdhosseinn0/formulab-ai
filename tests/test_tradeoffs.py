import pytest

from core.formulation import calculate
from database.demo_formula import example_formula
from optimization.tradeoffs import sample_tradeoffs


def test_tradeoffs_are_feasible_and_preserve_original_targets():
    formula = example_formula()
    candidates = sample_tradeoffs(formula, 5)
    assert candidates
    for candidate in candidates:
        assert candidate.formula.targets == formula.targets
        assert calculate(candidate.formula).total_pct == pytest.approx(100)
        assert candidate.balance.protein_pct + 1e-7 >= candidate.protein_floor
        assert all(t.target.minimum - 1e-7 <= t.actual_pct <= t.target.maximum + 1e-7 for t in candidate.balance.targets)
    with pytest.raises(ValueError, match="threshold"):
        sample_tradeoffs(formula, 1)
