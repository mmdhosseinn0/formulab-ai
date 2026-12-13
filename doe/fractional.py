"""Regular half-fraction 2^(k-1) design with explicit defining relation."""

from dataclasses import replace
from itertools import product
from math import fsum, isfinite, prod

from core.formulation import Formulation, calculate


def half_fraction_blends(formula: Formulation, ranges: dict[str, tuple[float, float]],
                         balance_id: str, sign: int = 1) -> list[Formulation]:
    """Generate a regular half fraction with last factor = sign × product(others).

    All main effects and interactions follow the defining relation I = sign ×
    A B ... K. For three factors this is resolution III: main effects are aliased
    with two-factor interactions. Reject every run if any point is infeasible.
    """
    items = {item.ingredient.ingredient_id: item for item in formula.items}
    if balance_id not in items or items[balance_id].lock_pct is not None:
        raise ValueError("Choose an unlocked balance ingredient in the formula.")
    if not 3 <= len(ranges) <= 8 or balance_id in ranges or not set(ranges).issubset(items):
        raise ValueError("Choose 3–8 distinct factors besides the balance ingredient.")
    if sign not in (-1, 1):
        raise ValueError("Fraction sign must be +1 or -1.")
    factors = list(ranges)
    for key, (low, high) in ranges.items():
        item = items[key]
        if item.lock_pct is not None or not all(isfinite(v) for v in (low, high)) or not item.minimum <= low < high <= item.maximum:
            raise ValueError(f"{key}: unlocked factor levels must increase within ingredient bounds.")
    candidates = []
    for independent in product((-1, 1), repeat=len(factors) - 1):
        levels = (*independent, sign * prod(independent))
        amounts = {key: ranges[key][0 if level == -1 else 1] for key, level in zip(factors, levels, strict=True)}
        amounts[balance_id] = 100 - fsum(amounts.get(key, item.inclusion_pct) for key, item in items.items() if key != balance_id)
        try:
            candidate = replace(formula, items=tuple(replace(item, inclusion_pct=amounts.get(key, item.inclusion_pct))
                                                     for key, item in items.items()))
            balance = calculate(candidate)
        except ValueError as exc:
            raise ValueError(f"Fractional point {levels} violates a constraint: {exc}") from exc
        if any(not target.within_range for target in balance.targets):
            raise ValueError(f"Fractional point {levels} violates a saved composition target.")
        candidates.append(candidate)
    return candidates
