import csv
from io import StringIO

from database.demo_formula import example_formula
from database.repository import Repository
from experiments.export import export_measurements
from experiments.manager import Experiment, save_experiment
from experiments.measurements import add_measurement


def test_export_uses_snapshots_and_preserves_measurement_identity(tmp_path):
    repo = Repository(tmp_path / "lab.sqlite3")
    revision = repo.save(example_formula())
    entry = save_experiment(repo, Experiment("", revision.id, "2026-01-01", "=name", "90 C", "", "", ""))
    measurement = add_measurement(repo, entry.id, "Viscosity", 12, "mPa s", "method", "20 C")
    rows = list(csv.DictReader(StringIO(export_measurements(repo).decode("utf-8-sig"))))
    assert len(rows) == 3
    assert all(r["measurement_id"] == measurement.id and r["experiment_id"] == entry.id for r in rows)
    assert rows[0]["researcher"] == "'=name"
    assert {r["ingredient_provenance"] for r in rows} == {"DEMO DATA"}
