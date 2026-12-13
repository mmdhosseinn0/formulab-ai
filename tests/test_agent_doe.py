from dataclasses import replace

import pytest

from ai.rule_based_agent import analyze
from core.formulation import Target, calculate
from database.demo_formula import example_formula
from doe.factorial import factorial_blends


def test_assistant_uses_engine_and_labels_unavailable_prediction():
    formula = example_formula()
    result = analyze(formula, optimize_cost=False)
    assert result.original == calculate(formula)
    assert result.optimized is None and result.candidate is None
    assert any("DEMO DATA" in text for text in result.suggestions)


def test_assistant_handles_infeasible_problem():
    formula = replace(example_formula(), targets=(Target("protein", 95, 100, "test"),))
    result = analyze(formula)
    assert result.error and result.candidate is None


def test_full_factorial_closure_and_rejection():
    formula = replace(example_formula(), targets=())
    rows = factorial_blends(formula, {"DEMO-WPC": (4, 8), "DEMO-SMP": (1, 2)}, "DEMO-MILK")
    assert len(rows) == 4
    assert all(calculate(row).total_pct == pytest.approx(100) for row in rows)
    assert {(r.items[1].inclusion_pct, r.items[2].inclusion_pct) for r in rows} == {(4, 1), (4, 2), (8, 1), (8, 2)}
    with pytest.raises(ValueError, match="bounds"):
        factorial_blends(formula, {"DEMO-WPC": (2, 90)}, "DEMO-MILK")
    impossible = replace(formula, targets=(Target("protein", 90, 100, "test"),))
    with pytest.raises(ValueError, match="target"):
        factorial_blends(impossible, {"DEMO-WPC": (4, 8)}, "DEMO-MILK")
