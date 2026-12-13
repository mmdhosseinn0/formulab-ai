"""Constrained face-centered central composite and Box–Behnken blend designs."""

from dataclasses import replace
from itertools import combinations, product
from math import fsum, isfinite

from core.formulation import Formulation, calculate


def response_surface_blends(formula: Formulation, ranges: dict[str, tuple[float, float]],
                            balance_id: str, design: str, center_replicates: int = 3) -> list[Formulation]:
    """Return all design points or reject the entire plan if any point is infeasible.

    Factor ranges are actual low/high levels; center is their midpoint. A face-centered
    CCD has axial levels ±1. Box–Behnken uses pairwise edges and center points.
    The balance ingredient maintains 100% mass closure. No randomization is applied.
    """
    items = {item.ingredient.ingredient_id: item for item in formula.items}
    if balance_id not in items or items[balance_id].lock_pct is not None:
        raise ValueError("Choose an unlocked balance ingredient in the formula.")
    k = len(ranges)
    if design not in {"Face-centered CCD", "Box–Behnken"}:
        raise ValueError("Unsupported response-surface design.")
    if not (2 <= k <= 6 if design == "Face-centered CCD" else 3 <= k <= 6):
        raise ValueError("Use 2–6 factors for CCD or 3–6 factors for Box–Behnken.")
    if not 1 <= center_replicates <= 10 or balance_id in ranges or not set(ranges).issubset(items):
        raise ValueError("Choose valid distinct factors and 1–10 center replicates.")
    for key, (low, high) in ranges.items():
        item = items[key]
        if item.lock_pct is not None or not all(isfinite(v) for v in (low, high)) or not item.minimum <= low < high <= item.maximum:
            raise ValueError(f"{key}: unlocked factor levels must increase within ingredient bounds.")
    if design == "Face-centered CCD":
        points = list(product((-1, 1), repeat=k))
        points += [tuple(sign if j == i else 0 for j in range(k)) for i in range(k) for sign in (-1, 1)]
    else:
        points = []
        for i, j in combinations(range(k), 2):
            for a, b in product((-1, 1), repeat=2):
                points.append(tuple(a if n == i else b if n == j else 0 for n in range(k)))
    points.extend([(0,) * k] * center_replicates)
    factors = list(ranges)
    output = []
    for index, point in enumerate(points, 1):
        amounts = {key: (ranges[key][0] + ranges[key][1]) / 2 + coded * (ranges[key][1] - ranges[key][0]) / 2
                   for key, coded in zip(factors, point, strict=True)}
        amounts[balance_id] = 100 - fsum(amounts.get(key, item.inclusion_pct) for key, item in items.items() if key != balance_id)
        try:
            candidate = replace(formula, items=tuple(replace(item, inclusion_pct=amounts.get(key, item.inclusion_pct))
                                                      for key, item in items.items()))
            balance = calculate(candidate)
        except ValueError as exc:
            raise ValueError(f"Design point {index} {point} violates a constraint: {exc}") from exc
        if any(not target.within_range for target in balance.targets):
            raise ValueError(f"Design point {index} {point} violates a saved composition target.")
        output.append(candidate)
    return output
