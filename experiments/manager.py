"""CRUD for user-entered laboratory notes tied to immutable formulations."""

from dataclasses import dataclass, fields
from datetime import date
from uuid import uuid4

from sqlalchemy import select

from core.ingredients import text
from database.models import ExperimentRow, FormulationRow
from database.repository import Repository, StorageError


@dataclass(frozen=True)
class Experiment:
    id: str
    formulation_id: str
    date: str
    researcher: str
    process_conditions: str
    measurement_method: str
    actual_results: str
    notes: str


def list_experiments(repo: Repository) -> list[Experiment]:
    with repo.sessions() as session:
        rows = session.scalars(select(ExperimentRow).order_by(ExperimentRow.date.desc(), ExperimentRow.id))
        return [Experiment(**{f.name: getattr(row, f.name) for f in fields(Experiment)}) for row in rows]


def save_experiment(repo: Repository, experiment: Experiment) -> Experiment:
    """Validate and atomically create or update an experiment."""
    identifier = experiment.id or str(uuid4())
    text("Experiment ID", identifier, 36, required=True)
    try:
        if date.fromisoformat(experiment.date).isoformat() != experiment.date:
            raise ValueError
    except ValueError:
        raise ValueError("Experiment date must use YYYY-MM-DD.") from None
    for field, limit, required in (("researcher", 120, True), ("process_conditions", 4000, False),
                                    ("measurement_method", 2000, False), ("actual_results", 4000, False),
                                    ("notes", 4000, False)):
        text(field, getattr(experiment, field), limit, required=required)
    with repo.sessions.begin() as session:
        if session.get(FormulationRow, experiment.formulation_id) is None:
            raise StorageError("Selected formulation revision no longer exists.")
        row = session.get(ExperimentRow, identifier)
        if row is None:
            row = ExperimentRow(id=identifier)
            session.add(row)
        for field in fields(Experiment):
            if field.name != "id":
                setattr(row, field.name, getattr(experiment, field.name))
    return Experiment(identifier, experiment.formulation_id, experiment.date, experiment.researcher,
                      experiment.process_conditions, experiment.measurement_method, experiment.actual_results, experiment.notes)


def delete_experiment(repo: Repository, identifier: str) -> None:
    with repo.sessions.begin() as session:
        row = session.get(ExperimentRow, identifier)
        if row is None:
            raise StorageError("Experiment no longer exists.")
        session.delete(row)
