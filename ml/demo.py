"""Reproducible, illustrative yogurt experiments; not laboratory observations."""

import numpy as np
import pandas as pd

COMPOSITION = ["milk_pct", "wpc_pct", "smp_pct", "sugar_pct"]
PROCESS = ["heat_c", "fermentation_c", "fermentation_hours"]
TARGETS = ["protein_pct", "viscosity_demo"]


def simulated_experiments(n: int = 180, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    wpc = rng.uniform(2, 10, n)
    smp = rng.uniform(0, 10, n)
    sugar = rng.uniform(0, 6, n)
    milk = 100 - wpc - smp - sugar
    heat = rng.uniform(80, 95, n)
    fermentation = rng.uniform(39, 44, n)
    hours = rng.uniform(4, 8, n)
    protein = (milk * 3.4 + wpc * 78 + smp * 35) / 100
    # Arbitrary units and deliberately simplified assumptions; no physical calibration.
    viscosity = 100 + 5 * wpc + 2 * smp + 1.5 * (heat - 80) + 3 * hours + rng.normal(0, 6, n)
    return pd.DataFrame({"milk_pct": milk, "wpc_pct": wpc, "smp_pct": smp, "sugar_pct": sugar,
                         "heat_c": heat, "fermentation_c": fermentation, "fermentation_hours": hours,
                         "protein_pct": protein + rng.normal(0, .08, n), "viscosity_demo": viscosity,
                         "measurement_method": "SIMULATED — arbitrary units", "data_label": "SIMULATED DATA"})
