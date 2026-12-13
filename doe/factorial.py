"""Two-level factorial designs for ingredient blends with a balance ingredient."""

from dataclasses import replace
from itertools import product
from math import fsum, isfinite

from core.formulation import Formulation, calculate


def factorial_blends(formula: Formulation, ranges: dict[str, tuple[float, float]], balance_id: str) -> list[Formulation]:
    """Generate all 2^k corners, rejecting the complete plan if any corner is invalid.

    Non-factor ingredients stay fixed. One unlocked ingredient makes up the balance.
    Targets are checked and must be met; no corners are silently removed.
    """
    items = {item.ingredient.ingredient_id: item for item in formula.items}
    if balance_id not in items or items[balance_id].lock_pct is not None:
        raise ValueError("Choose an unlocked balance ingredient in the formula.")
    if not 1 <= len(ranges) <= 8 or balance_id in ranges or not set(ranges).issubset(items):
        raise ValueError("Choose 1–8 distinct factor ingredients other than the balance ingredient.")
    for key, (low, high) in ranges.items():
        item = items[key]
        if item.lock_pct is not None:
            raise ValueError(f"{key}: locked ingredients cannot be factors.")
        if not all(isfinite(x) for x in (low, high)) or not item.minimum <= low < high <= item.maximum:
            raise ValueError(f"{key}: choose increasing factor levels within the ingredient's saved bounds.")
    factors = list(ranges)
    output = []
    for levels in product((0, 1), repeat=len(factors)):
        amounts = {key: ranges[key][level] for key, level in zip(factors, levels, strict=True)}
        amounts[balance_id] = 100 - fsum(amounts.get(key, item.inclusion_pct) for key, item in items.items() if key != balance_id)
        try:
            candidate = replace(formula, items=tuple(replace(item, inclusion_pct=amounts.get(key, item.inclusion_pct))
                                                      for key, item in items.items()))
            result = calculate(candidate)
        except ValueError as exc:
            raise ValueError(f"Factor levels {dict(zip(factors, levels, strict=True))} violate a balance or ingredient constraint: {exc}") from exc
        if any(not t.within_range for t in result.targets):
            raise ValueError(f"Factor levels {dict(zip(factors, levels, strict=True))} violate a saved composition target; revise ranges before using the full design.")
        output.append(candidate)
    return output
