"""Deterministic assistant over the existing balance and cost solver."""

from dataclasses import dataclass

from core.formulation import Balance, Formulation, calculate
from optimization.linear import optimize


@dataclass(frozen=True)
class Analysis:
    original: Balance
    candidate: Formulation | None
    optimized: Balance | None
    error: str | None
    suggestions: tuple[str, ...]


def analyze(formula: Formulation, optimize_cost: bool = True) -> Analysis:
    """Compute, optionally optimize, and return explicitly non-predictive suggestions."""
    original = calculate(formula)
    candidate = optimized = None
    error = None
    if optimize_cost:
        try:
            candidate, optimized = optimize(formula)
        except ValueError as exc:
            error = str(exc)
    suggestions = ["Confirm ingredient specifications and costs against current supplier or laboratory data.",
                   "Run a bench-scale experiment and record process and measurement conditions.",
                   "Independently evaluate food safety, allergens, shelf life, sensory performance and applicable regulations."]
    if original.demo:
        suggestions.insert(0, "Replace DEMO DATA with verified specifications before any production decision.")
    if any(not result.within_range for result in original.targets):
        suggestions.append("Review the targets missed by the original formula and the assumptions behind them.")
    if error:
        suggestions.append("Review individual bounds, locks and targets; do not treat the failed solve as a valid candidate.")
    return Analysis(original, candidate, optimized, error, tuple(suggestions))
