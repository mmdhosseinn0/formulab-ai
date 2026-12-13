"""Export recorded measurements and immutable formulation snapshots for review."""

import csv
from io import StringIO

from experiments.manager import list_experiments
from experiments.measurements import measurements
from database.repository import Repository


def export_measurements(repo: Repository) -> bytes:
    """One row per measurement; composition and conditions stay explicitly labeled.

    Repeated measurements remain separate rows. Caller must select a compatible
    method, unit and response and group by experiment or batch before training.
    """
    output = StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(["experiment_id", "formulation_revision_id", "date", "researcher", "ingredient_id",
                     "inclusion_pct", "ingredient_provenance", "measurement_id", "property", "value", "unit",
                     "method", "measurement_conditions", "process_conditions"])
    def literal(value):
        if isinstance(value, str) and (value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))):
            return "'" + value
        return value
    for experiment in list_experiments(repo):
        formula = repo.load(experiment.formulation_id)
        for measurement in measurements(repo, experiment.id):
            for item in formula.items:
                row = [experiment.id, experiment.formulation_id, experiment.date, experiment.researcher,
                       item.ingredient.ingredient_id, item.inclusion_pct, item.ingredient.data_label,
                       measurement.id, measurement.name, measurement.value, measurement.unit, measurement.method,
                       measurement.conditions, experiment.process_conditions]
                writer.writerow([literal(value) for value in row])
    return output.getvalue().encode("utf-8-sig")
