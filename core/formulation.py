"""Independent wet-basis mass balance, composition, and cost calculations."""

from dataclasses import dataclass
from math import fsum, isclose, isfinite

from core.ingredients import Ingredient, number, text

PRODUCT = "High-Protein Yogurt"
METRICS = {"protein": "Protein", "fat": "Fat", "solids": "Total solids"}
CLOSURE_PP = 1e-6
FLOAT_GUARD = 1e-12


@dataclass(frozen=True)
class Target:
    metric: str
    minimum: float
    maximum: float
    source: str

    def __post_init__(self) -> None:
        if self.metric not in METRICS:
            raise ValueError("Choose protein, fat or total solids for the target.")
        label = METRICS[self.metric]
        object.__setattr__(self, "minimum", number(f"{label} target minimum", self.minimum, 0, 100))
        object.__setattr__(self, "maximum", number(f"{label} target maximum", self.maximum, 0, 100))
        object.__setattr__(self, "source", text(f"{label} target source", self.source, 300, required=True))
        if self.minimum > self.maximum:
            raise ValueError(f"{label}: target minimum exceeds maximum.")


@dataclass(frozen=True)
class FormulaItem:
    ingredient: Ingredient
    inclusion_pct: float
    minimum: float
    maximum: float
    lock_pct: float | None
    source: str

    def __post_init__(self) -> None:
        i = self.ingredient
        for field in ("inclusion_pct", "minimum", "maximum"):
            object.__setattr__(self, field, number(f"{i.name} {field}", getattr(self, field), 0, 100))
        object.__setattr__(self, "source", text(f"{i.name} constraint source", self.source, 300, required=True))
        if not i.min_usage_pct <= self.minimum <= self.maximum <= i.max_usage_pct:
            raise ValueError(f"{i.name}: local bounds must be ordered and inside catalog bounds ({i.min_usage_pct:g}–{i.max_usage_pct:g}%).")
        if not self.minimum <= self.inclusion_pct <= self.maximum:
            raise ValueError(f"{i.name}: inclusion is outside its usage bounds ({self.minimum:g}–{self.maximum:g}%).")
        if self.lock_pct is not None:
            lock = number(f"{i.name} locked percentage", self.lock_pct, 0, 100)
            object.__setattr__(self, "lock_pct", lock)
            if not isclose(lock, self.inclusion_pct, rel_tol=0, abs_tol=FLOAT_GUARD):
                raise ValueError(f"{i.name}: locked at {lock:g}%; unlock before changing inclusion.")


@dataclass(frozen=True)
class Formulation:
    name: str
    batch_kg: float
    items: tuple[FormulaItem, ...]
    targets: tuple[Target, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", text("Formulation name", self.name, 100, required=True))
        object.__setattr__(self, "batch_kg", number("Batch size (kg)", self.batch_kg))
        if self.batch_kg <= 0:
            raise ValueError("Batch size must be greater than zero.")
        if not self.items:
            raise ValueError("Select at least one ingredient.")
        if len({x.ingredient.ingredient_id for x in self.items}) != len(self.items):
            raise ValueError("Each ingredient ID may be used only once.")
        if len({t.metric for t in self.targets}) != len(self.targets):
            raise ValueError("Only one target range per metric is allowed.")


@dataclass(frozen=True)
class Contribution:
    item: FormulaItem
    mass_kg: float
    protein_kg: float
    fat_kg: float
    solids_kg: float
    cost: float


@dataclass(frozen=True)
class TargetResult:
    target: Target
    actual_pct: float
    within_range: bool


@dataclass(frozen=True)
class Balance:
    total_pct: float
    total_kg: float
    closure_kg: float
    protein_kg: float
    fat_kg: float
    solids_kg: float
    protein_pct: float
    fat_pct: float
    solids_pct: float
    moisture_pct: float
    cost: float
    cost_per_kg: float
    demo: bool
    contributions: tuple[Contribution, ...]
    targets: tuple[TargetResult, ...]


def calculate(formula: Formulation) -> Balance:
    """Evaluate one submitted blend; never silently scale inclusion percentages."""
    total_pct = fsum(item.inclusion_pct for item in formula.items)
    if abs(total_pct - 100) > CLOSURE_PP + FLOAT_GUARD:
        raise ValueError(f"Ingredient percentages must total 100% (±0.000001 pp); current total is {total_pct:.9f}%.")
    rows = []
    for item in formula.items:
        i = item.ingredient
        mass = formula.batch_kg * (item.inclusion_pct / 100.0)
        rows.append(Contribution(item, mass, mass * (i.protein_pct / 100), mass * (i.fat_pct / 100),
                                 mass * (i.effective_solids_pct / 100), mass * i.price_per_kg))
    try:
        mass, protein, fat, solids, cost = (
            fsum(getattr(row, attr) for row in rows)
            for attr in ("mass_kg", "protein_kg", "fat_kg", "solids_kg", "cost")
        )
    except OverflowError:
        raise ValueError("Batch mass or cost exceeds numerical limits.") from None
    if mass <= 0 or not isclose(mass, formula.batch_kg, rel_tol=1.00001e-8):
        raise ValueError("Ingredient mass does not close against the requested batch mass.")
    unit_cost = cost / mass
    if not all(isfinite(v) for v in (mass, protein, fat, solids, cost, unit_cost)):
        raise ValueError("Batch mass or cost exceeds numerical limits.")
    values = {"protein": 100 * (protein / mass), "fat": 100 * (fat / mass), "solids": 100 * (solids / mass)}
    targets = tuple(TargetResult(t, values[t.metric], t.minimum - FLOAT_GUARD <= values[t.metric] <= t.maximum + FLOAT_GUARD)
                    for t in formula.targets)
    return Balance(total_pct, mass, mass - formula.batch_kg, protein, fat, solids,
                   values["protein"], values["fat"], values["solids"], 100 - values["solids"], cost, unit_cost,
                   any(item.ingredient.demo for item in formula.items), tuple(rows), targets)
