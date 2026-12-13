from dataclasses import replace

import pytest

from core.formulation import FormulaItem, calculate
from database.demo_formula import example_formula
from database.seed_data import demo_catalog
from doe.fractional import half_fraction_blends


def test_regular_half_fraction_and_aliasing():
    base = example_formula()
    sugar = next(item for item in demo_catalog() if item.ingredient_id == "DEMO-SUGAR")
    formula = replace(base, items=(*base.items, FormulaItem(sugar, 0, 0, 6, None, "demo")), targets=())
    ranges = {"DEMO-WPC": (4, 8), "DEMO-SMP": (1, 2), "DEMO-SUGAR": (0, 2)}
    plus = half_fraction_blends(formula, ranges, "DEMO-MILK")
    minus = half_fraction_blends(formula, ranges, "DEMO-MILK", -1)
    assert len(plus) == len(minus) == 4
    def levels(run):
        values = {i.ingredient.ingredient_id: i.inclusion_pct for i in run.items}
        return tuple(-1 if values[key] == low else 1 for key, (low, _) in ranges.items())
    assert all(a * b * c == 1 for a, b, c in map(levels, plus))
    assert all(a * b * c == -1 for a, b, c in map(levels, minus))
    assert all(calculate(row).total_pct == pytest.approx(100) for row in plus + minus)
    with pytest.raises(ValueError, match="3–8"):
        half_fraction_blends(formula, {"DEMO-WPC": (4, 8)}, "DEMO-MILK")
