from io import BytesIO

import pytest
from openpyxl import load_workbook

from database.demo_formula import example_formula
from database.repository import Repository
from experiments.manager import Experiment, delete_experiment, save_experiment
from experiments.measurements import add_attachment, add_measurement, attachments, measurements
from reporting.experiment_report import excel_experiment_report, pdf_experiment_report


def test_measurements_attachments_and_linked_reports(tmp_path):
    repo = Repository(tmp_path / "workspace.sqlite3")
    formula = example_formula()
    revision = repo.save(formula)
    experiment = save_experiment(repo, Experiment("", revision.id, "2026-01-05", "Scientist", "90 C", "method A", "", ""))
    result = add_measurement(repo, experiment.id, "Viscosity", 120, "mPa s", "method A", "20 C")
    add_attachment(repo, experiment.id, "lab.txt", b"laboratory note")
    assert measurements(repo, experiment.id) == [result]
    assert attachments(repo, experiment.id)[0].data == b"laboratory note"
    with pytest.raises(ValueError):
        add_measurement(repo, experiment.id, "Protein", float("nan"), "%", "Kjeldahl", "")
    with pytest.raises(ValueError):
        add_attachment(repo, experiment.id, "../unsafe", b"x")
    pdf = pdf_experiment_report(formula, revision, experiment, [result])
    assert pdf.startswith(b"%PDF-")
    book = load_workbook(BytesIO(excel_experiment_report(formula, revision, experiment, [result])))
    assert book["Summary"]["B17"].value == experiment.id
    assert book["Experiment"]["B11"].value == "Viscosity"
    assert book["Experiment"]["C11"].value == 120
    book.close()
    delete_experiment(repo, experiment.id)
    assert not measurements(repo, experiment.id)
    assert not attachments(repo, experiment.id)
