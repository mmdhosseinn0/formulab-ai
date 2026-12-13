from dataclasses import replace

import pytest

from core.formulation import Target, calculate
from database.demo_formula import example_formula
from doe.response_surface import response_surface_blends


def test_face_centered_ccd_replicates_and_closes():
    formula = replace(example_formula(), targets=())
    ranges = {"DEMO-WPC": (4, 8), "DEMO-SMP": (1, 2)}
    runs = response_surface_blends(formula, ranges, "DEMO-MILK", "Face-centered CCD", 3)
    assert len(runs) == 11  # 4 factorial + 4 axial + 3 center
    assert all(calculate(run).total_pct == pytest.approx(100) for run in runs)
    assert [r.items[1].inclusion_pct for r in runs[-3:]] == [6, 6, 6]


def test_response_surface_rejects_invalid_targets_and_factor_count():
    formula = replace(example_formula(), targets=())
    ranges = {"DEMO-WPC": (4, 8), "DEMO-SMP": (1, 2)}
    with pytest.raises(ValueError, match="3–6"):
        response_surface_blends(formula, ranges, "DEMO-MILK", "Box–Behnken")
    with pytest.raises(ValueError, match="target"):
        response_surface_blends(replace(formula, targets=(Target("protein", 90, 100, "test"),)), ranges,
                                "DEMO-MILK", "Face-centered CCD")



def test_box_behnken_three_factors_and_center():
    from core.formulation import FormulaItem
    from database.seed_data import demo_catalog

    base = replace(example_formula(), targets=())
    sugar = next(item for item in demo_catalog() if item.ingredient_id == "DEMO-SUGAR")
    formula = replace(base, items=(*base.items, FormulaItem(sugar, 0, 0, 6, None, "demo")))
    ranges = {"DEMO-WPC": (4, 8), "DEMO-SMP": (1, 2), "DEMO-SUGAR": (0, 2)}
    runs = response_surface_blends(formula, ranges, "DEMO-MILK", "Box–Behnken", 3)
    assert len(runs) == 15
    assert all(calculate(run).total_pct == pytest.approx(100) for run in runs)
    assert all((run.items[1].inclusion_pct, run.items[2].inclusion_pct, run.items[3].inclusion_pct) == (6, 1.5, 1) for run in runs[-3:])
