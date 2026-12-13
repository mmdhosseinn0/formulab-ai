"""Validated ingredient specifications; no database or UI dependencies."""

from dataclasses import dataclass
from datetime import date
from math import fsum, isfinite
import re

COMPOSITION_TOLERANCE_PP = 0.10
COMPOSITION_LIMIT = COMPOSITION_TOLERANCE_PP + 1e-12


def number(field: str, value: object, minimum: float = 0, maximum: float | None = None) -> float:
    """Parse a finite number without accepting booleans or implicit percent signs."""
    try:
        if isinstance(value, bool):
            raise ValueError
        parsed = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{field}: enter a number.") from None
    if not isfinite(parsed) or parsed < minimum or (maximum is not None and parsed > maximum):
        limit = f"{minimum:g}–{maximum:g}" if maximum is not None else f"at least {minimum:g}"
        raise ValueError(f"{field}: enter a finite number ({limit}).")
    return parsed


def text(field: str, value: object, limit: int, *, required: bool = False) -> str:
    if not isinstance(value, str) or len(value.strip()) > limit or (required and not value.strip()):
        qualifier = "required; " if required else ""
        raise ValueError(f"{field}: {qualifier}use at most {limit} characters.")
    if any(ord(char) < 32 and char not in "\t\n\r" for char in value):
        raise ValueError(f"{field}: remove unsupported control characters.")
    return value.strip()


@dataclass(frozen=True)
class Ingredient:
    """One material on a wet mass basis (%), with price in a common CU/kg."""

    ingredient_id: str
    name: str
    category: str
    protein_pct: float
    fat_pct: float
    moisture_pct: float
    ash_pct: float
    carbohydrate_pct: float | None
    solids_pct: float
    price_per_kg: float
    supplier: str
    batch_number: str
    source: str
    last_updated: str
    min_usage_pct: float
    max_usage_pct: float
    notes: str
    carbohydrate_method: str
    demo: bool

    def __post_init__(self) -> None:
        for field, limit, required in (
            ("ingredient_id", 40, True), ("name", 100, True), ("category", 60, True),
            ("supplier", 120, False), ("batch_number", 80, False), ("source", 300, True),
            ("last_updated", 10, True), ("notes", 1000, False),
        ):
            object.__setattr__(self, field, text(field, getattr(self, field), limit, required=required))
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}", self.ingredient_id):
            raise ValueError("Ingredient ID must use letters, digits, dashes or underscores and start with a letter or digit.")
        if self.ingredient_id.upper().startswith("DEMO-") and not self.demo:
            raise ValueError("DEMO- IDs must be labeled DEMO DATA. Use a new ID for real materials.")
        if not isinstance(self.demo, bool):
            raise ValueError("Demo flag must be true or false.")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.last_updated):
            raise ValueError("Last updated: use YYYY-MM-DD.")
        try:
            date.fromisoformat(self.last_updated)
        except ValueError:
            raise ValueError("Last updated: enter a valid calendar date.") from None
        for field in ("protein_pct", "fat_pct", "moisture_pct", "ash_pct", "solids_pct", "min_usage_pct", "max_usage_pct"):
            object.__setattr__(self, field, number(field, getattr(self, field), 0, 100))
        object.__setattr__(self, "price_per_kg", number("Price per kg", self.price_per_kg))
        if self.min_usage_pct > self.max_usage_pct:
            raise ValueError("Ingredient usage minimum is greater than the maximum.")
        measured = fsum((self.protein_pct, self.fat_pct, self.moisture_pct, self.ash_pct))
        if self.carbohydrate_method == "by_difference":
            difference = 100.0 - measured
            if difference < -1e-12:
                raise ValueError("Carbohydrate by difference is negative; check protein, fat, moisture and ash.")
            difference = max(0.0, difference)
            if self.carbohydrate_pct is not None:
                declared = number("Carbohydrate", self.carbohydrate_pct, 0, 100)
                if abs(declared - difference) > COMPOSITION_LIMIT:
                    raise ValueError("Declared carbohydrate disagrees with the by-difference result.")
            carbohydrate = difference
        elif self.carbohydrate_method == "direct":
            carbohydrate = number("Carbohydrate", self.carbohydrate_pct, 0, 100)
            if abs(fsum((measured, carbohydrate)) - 100) > COMPOSITION_LIMIT:
                raise ValueError("Direct composition (protein, fat, moisture, ash, carbohydrate) must total 100% ±0.10 pp.")
        else:
            raise ValueError("Carbohydrate method must be direct or by_difference.")
        object.__setattr__(self, "carbohydrate_pct", carbohydrate)
        dry_components = fsum((self.protein_pct, self.fat_pct, self.ash_pct, carbohydrate))
        if max(abs(self.solids_pct - self.effective_solids_pct), abs(self.solids_pct - dry_components)) > COMPOSITION_LIMIT:
            raise ValueError("Declared solids must agree with both 100 − moisture and the total of dry components (±0.10 pp).")

    @property
    def effective_solids_pct(self) -> float:
        return 100.0 - self.moisture_pct

    @property
    def data_label(self) -> str:
        return "DEMO DATA" if self.demo else "USER DATA"
