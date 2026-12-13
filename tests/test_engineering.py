from dataclasses import replace

import pytest

from core.formulation import FormulaItem, Formulation, Target, calculate
from core.ingredients import Ingredient
from database.seed_data import demo_catalog


def material(ingredient_id, protein, fat, moisture, ash, carb, solids, price):
    return Ingredient(ingredient_id, ingredient_id, "Test fixture", protein, fat, moisture, ash, carb,
                      solids, price, "Fixture", "LOT", "Hand-calculated fixture", "2026-01-01", 0, 100,
                      "Independent analytical example", "direct", False)


@pytest.fixture
def recipe():
    milk = material("MILK-A", 4, 2, 88, 1, 5, 12, 1)
    powder = material("POWDER-B", 80, 5, 5, 5, 5, 95, 8)
    return Formulation("Reference batch", 10, (
        FormulaItem(milk, 90, 0, 100, 90, "Fixed by test brief"),
        FormulaItem(powder, 10, 0, 20, None, "Test bound"),
    ), (Target("protein", 11.6, 12, "Hand check"), Target("fat", 0, 2, "Test brief")))


def test_independent_mass_composition_and_cost(recipe):
    result = calculate(recipe)
    assert result.total_pct == 100
    assert result.total_kg == 10
    assert result.closure_kg == 0
    assert [r.mass_kg for r in result.contributions] == [9, 1]
    assert result.protein_kg == pytest.approx(1.16)
    assert result.fat_kg == pytest.approx(.23)
    assert result.solids_kg == pytest.approx(2.03)
    assert result.protein_pct == pytest.approx(11.6)
    assert result.fat_pct == pytest.approx(2.3)
    assert result.solids_pct == pytest.approx(20.3)
    assert result.moisture_pct == pytest.approx(79.7)
    assert (result.cost, result.cost_per_kg) == (17, 1.7)
    assert [entry.within_range for entry in result.targets] == [True, False]


def test_basis_and_rounding_are_not_silently_normalized(recipe):
    milk, powder = recipe.items
    near = calculate(replace(recipe, items=(milk, replace(powder, inclusion_pct=9.999999))))
    assert near.total_kg < 10
    assert near.closure_kg == pytest.approx(-1e-7)
    with pytest.raises(ValueError, match="100%"):
        calculate(replace(recipe, items=(milk, replace(powder, inclusion_pct=9.99999))))


def test_hard_constraints(recipe):
    milk, powder = recipe.items
    with pytest.raises(ValueError, match="locked at"):
        replace(milk, inclusion_pct=89)
    with pytest.raises(ValueError, match="outside"):
        replace(powder, inclusion_pct=21)
    with pytest.raises(ValueError, match="catalog bounds"):
        replace(powder, ingredient=replace(powder.ingredient, min_usage_pct=5))
    with pytest.raises(ValueError, match="source"):
        replace(powder, source="")
    with pytest.raises(ValueError, match="minimum exceeds"):
        Target("solids", 20, 18, "R&D spec")
    with pytest.raises(ValueError, match="once"):
        replace(recipe, items=(milk, milk))
    with pytest.raises(ValueError, match="greater than zero"):
        replace(recipe, batch_kg=0)


def test_ingredient_closure_methods_and_canonical_solids(recipe):
    ingredient = recipe.items[0].ingredient
    rounded = replace(ingredient, carbohydrate_pct=5.1, solids_pct=12.1)
    assert rounded.effective_solids_pct == 12
    with pytest.raises(ValueError, match="must total"):
        replace(ingredient, carbohydrate_pct=5.11)
    with pytest.raises(ValueError, match="Declared solids"):
        replace(ingredient, solids_pct=13)
    diff = replace(ingredient, carbohydrate_pct=None, carbohydrate_method="by_difference")
    assert diff.carbohydrate_pct == 5
    with pytest.raises(ValueError, match="negative"):
        replace(diff, moisture_pct=96)
    with pytest.raises(ValueError, match="disagrees"):
        replace(diff, carbohydrate_pct=6)
    with pytest.raises(ValueError, match="finite"):
        replace(ingredient, price_per_kg=float("inf"))


def test_demo_catalog_is_complete_and_explicitly_labeled():
    items = demo_catalog()
    assert len(items) == len({i.ingredient_id for i in items}) == 16
    assert all(i.data_label == "DEMO DATA" and i.source.startswith("DEMO DATA") for i in items)
