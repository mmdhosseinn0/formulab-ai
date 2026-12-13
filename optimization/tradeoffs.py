"""Sample cost/protein trade-offs through constrained linear programs."""

from dataclasses import dataclass, replace

import numpy as np
from scipy.optimize import linprog

from core.formulation import Balance, Formulation, Target, calculate
from optimization.linear import optimize


@dataclass(frozen=True)
class Candidate:
    formula: Formulation
    balance: Balance
    protein_floor: float


def sample_tradeoffs(formula: Formulation, count: int = 8) -> list[Candidate]:
    """Sample minimum-cost solutions at protein floors; not a complete Pareto front."""
    if not 2 <= count <= 30:
        raise ValueError("Choose 2–30 protein thresholds.")
    baseline_formula, baseline = optimize(formula)
    items = formula.items
    bounds = [(item.lock_pct, item.lock_pct) if item.lock_pct is not None else (item.minimum, item.maximum) for item in items]
    protein = np.array([item.ingredient.protein_pct for item in items])
    properties = {"protein": protein, "fat": np.array([item.ingredient.fat_pct for item in items]),
                  "solids": np.array([item.ingredient.effective_solids_pct for item in items])}
    rows, limits = [], []
    for target in formula.targets:
        values = properties[target.metric]
        rows.extend([values, -values])
        limits.extend([target.maximum * 100, -target.minimum * 100])
    max_result = linprog(-protein, A_ub=rows or None, b_ub=limits or None,
                         A_eq=[[1.] * len(items)], b_eq=[100.], bounds=bounds, method="highs")
    if not max_result.success:
        raise ValueError(f"Maximum protein solve did not complete: {max_result.message}")
    maximum = float(protein @ max_result.x / 100)
    if maximum <= baseline.protein_pct + 1e-7:
        return [Candidate(baseline_formula, baseline, baseline.protein_pct)]
    protein_target = next((target for target in formula.targets if target.metric == "protein"), None)
    upper = protein_target.maximum if protein_target else 100.0
    source = protein_target.source if protein_target else "Calculated protein threshold for trade-off sampling; not a regulatory limit"
    candidates = [Candidate(baseline_formula, baseline, baseline.protein_pct)]
    # Stay just inside the numerically solved endpoint to avoid rounding-induced false infeasibility.
    for floor in np.linspace(baseline.protein_pct, max(baseline.protein_pct, maximum - 1e-8), count)[1:]:
        targets = tuple(target for target in formula.targets if target.metric != "protein") + (Target("protein", float(floor), upper, source),)
        candidate, balance = optimize(replace(formula, targets=targets))
        # Restore original specifications: the temporary floor is not a product target.
        candidate = replace(candidate, targets=formula.targets)
        balance = calculate(candidate)
        if not any(max(abs(a.inclusion_pct - b.inclusion_pct) for a, b in zip(candidate.items, existing.formula.items, strict=True)) < 1e-6 for existing in candidates):
            candidates.append(Candidate(candidate, balance, float(floor)))
    return [a for a in candidates if not any(
        b.balance.cost <= a.balance.cost + 1e-7 and b.balance.protein_pct >= a.balance.protein_pct - 1e-7
        and (b.balance.cost < a.balance.cost - 1e-7 or b.balance.protein_pct > a.balance.protein_pct + 1e-7)
        for b in candidates if b is not a)]
