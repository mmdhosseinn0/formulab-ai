"""Linear cost minimization over a saved formulation's captured constraints."""

from dataclasses import replace
from math import fsum

import numpy as np
from scipy.optimize import linprog

from core.formulation import FormulaItem, Formulation, calculate


def optimize(formula: Formulation) -> tuple[Formulation, object]:
    """Find the least-cost feasible blend; independently re-evaluate the solution."""
    items = formula.items
    bounds = [(item.lock_pct, item.lock_pct) if item.lock_pct is not None else (item.minimum, item.maximum)
              for item in items]
    if fsum(bound[0] for bound in bounds) > 100 + 1e-8:
        raise ValueError("Minimum and locked inclusions exceed 100%; lower a minimum or unlock an ingredient.")
    if fsum(bound[1] for bound in bounds) < 100 - 1e-8:
        raise ValueError("Maximum and locked inclusions total less than 100%; raise a maximum or unlock an ingredient.")
    properties = {"protein": [x.ingredient.protein_pct for x in items],
                  "fat": [x.ingredient.fat_pct for x in items],
                  "solids": [x.ingredient.effective_solids_pct for x in items]}
    A, b = [], []
    for target in formula.targets:
        values = np.array(properties[target.metric], dtype=float)
        A.extend([values, -values])
        b.extend([target.maximum * 100, -target.minimum * 100])
    result = linprog([item.ingredient.price_per_kg for item in items], A_ub=A or None, b_ub=b or None,
                     A_eq=[[1.0] * len(items)], b_eq=[100.0], bounds=bounds, method="highs")
    if result.status == 2:
        raise ValueError("The combined ingredient bounds, locks and composition targets are infeasible. Relax a target range or an ingredient limit and retry; the conflicting constraint cannot be identified uniquely from this result.")
    if not result.success:
        raise ValueError(f"Solver did not complete: {result.message}")
    new_items = []
    for item, amount in zip(items, result.x, strict=True):
        amount = float(amount)
        if amount < item.minimum and item.minimum - amount < 1e-7:
            amount = item.minimum
        if amount > item.maximum and amount - item.maximum < 1e-7:
            amount = item.maximum
        if item.lock_pct is not None:
            amount = item.lock_pct
        new_items.append(replace(item, inclusion_pct=amount))
    candidate = replace(formula, items=tuple(new_items))
    balance = calculate(candidate)
    if any(not (r.target.minimum - 1e-7 <= r.actual_pct <= r.target.maximum + 1e-7) for r in balance.targets):
        raise ValueError("Solver result failed independent target verification; revise tolerances or constraints.")
    return candidate, balance
