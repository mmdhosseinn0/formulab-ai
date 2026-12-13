"""Fixed demonstration inputs shared by dashboard and designer."""

from core.formulation import FormulaItem, Formulation, Target
from database.seed_data import demo_catalog

DEMO_REFERENCE = "DEMO DATA — illustrative R&D brief; no regulatory or production significance"


def example_formula() -> Formulation:
    catalog = {i.ingredient_id: i for i in demo_catalog()}
    ingredients = (("DEMO-MILK", 90.0), ("DEMO-WPC", 8.0), ("DEMO-SMP", 2.0))
    return Formulation("Yogurt development blend", 1000.0, tuple(
        FormulaItem(i, inclusion, i.min_usage_pct, i.max_usage_pct, None, i.source)
        for ingredient_id, inclusion in ingredients for i in (catalog[ingredient_id],)
    ), (
        Target("protein", 9.5, 10.5, DEMO_REFERENCE), Target("fat", 1.5, 2.5, DEMO_REFERENCE),
        Target("solids", 18.0, 20.0, DEMO_REFERENCE),
    ))
