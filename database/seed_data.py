"""Fictional catalog for testing the application, not production guidance."""

from core.ingredients import Ingredient

# ID, name, category, protein, fat, moisture, ash, price, maximum inclusion.
DEMO_ROWS = (
    ("MILK", "Milk", "Liquid dairy", 3.4, 2.0, 89.0, 0.7, 0.59, 100),
    ("SMP", "Skim Milk Powder", "Dairy powders", 35, 1, 4, 8, 3.10, 22),
    ("WMP", "Whole Milk Powder", "Dairy powders", 26, 27, 3, 6, 3.75, 20),
    ("WPC", "Whey Protein Concentrate (WPC)", "Proteins", 78, 5, 5, 3, 7.80, 12),
    ("WPI", "Whey Protein Isolate (WPI)", "Proteins", 90, 1, 4, 3, 11.50, 10),
    ("CASEIN", "Casein", "Proteins", 88, 1, 8, 2, 8.40, 10),
    ("FAT", "Milk Fat", "Dairy fats", 0, 99.8, 0.2, 0, 5.80, 12),
    ("CREAM", "Cream", "Dairy fats", 2.2, 35, 59, 0.5, 2.45, 30),
    ("SUGAR", "Sugar", "Sweeteners", 0, 0, 0.05, 0.02, 0.88, 15),
    ("LACTOSE", "Lactose", "Sweeteners", 0, 0, 4, 0.2, 1.20, 10),
    ("PECTIN", "Pectin", "Texturizers", 0, 0, 8, 4, 14.20, 2),
    ("GELATIN", "Gelatin", "Texturizers", 86, 0, 12, 2, 9.20, 3),
    ("MODSTARCH", "Modified Starch", "Texturizers", 0.5, 0.1, 12, 0.5, 2.65, 8),
    ("STARCH", "Native Starch", "Texturizers", 0.4, 0.1, 12, 0.3, 1.65, 8),
    ("STABILIZER", "Stabilizers", "Texturizers", 0, 0, 8, 4, 9.00, 2),
    ("EMULSIFIER", "Emulsifiers", "Emulsifiers", 0, 95, 3, 2, 6.30, 2),
)


def demo_catalog() -> tuple[Ingredient, ...]:
    return tuple(Ingredient(
        ingredient_id=f"DEMO-{code}", name=name, category=category,
        protein_pct=protein, fat_pct=fat, moisture_pct=moisture, ash_pct=ash,
        carbohydrate_pct=None, solids_pct=100 - moisture, price_per_kg=price,
        supplier="Fictional supplier", batch_number=f"DEMO-{code}-01",
        source="DEMO DATA — synthetic catalog; not a specification or market quote",
        last_updated="2026-01-01", min_usage_pct=0, max_usage_pct=maximum,
        notes="Illustrative wet-basis composition, price and example usage bounds. Not a legal limit.",
        carbohydrate_method="by_difference", demo=True,
    ) for code, name, category, protein, fat, moisture, ash, price, maximum in DEMO_ROWS)
