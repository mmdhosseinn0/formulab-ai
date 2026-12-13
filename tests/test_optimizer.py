from dataclasses import replace

import pytest

from core.formulation import Target, calculate
from database.demo_formula import example_formula
from optimization.linear import optimize


def test_optimize_respects_mass_targets_bounds_and_cost():
    formula = example_formula()
    candidate, balance = optimize(formula)
    assert balance.total_pct == pytest.approx(100)
    assert all(item.minimum - 1e-8 <= item.inclusion_pct <= item.maximum + 1e-8 for item in candidate.items)
    assert all(entry.target.minimum - 1e-7 <= entry.actual_pct <= entry.target.maximum + 1e-7
               for entry in balance.targets)
    assert balance.cost <= calculate(formula).cost + 1e-7


def test_infeasibility_and_lock():
    formula = example_formula()
    milk = replace(formula.items[0], lock_pct=90)
    locked = replace(formula, items=(milk, *formula.items[1:]))
    candidate, _ = optimize(locked)
    assert candidate.items[0].inclusion_pct == 90
    impossible = replace(formula, targets=(Target("protein", 95, 100, "test"),))
    with pytest.raises(ValueError, match="infeasible"):
        optimize(impossible)
