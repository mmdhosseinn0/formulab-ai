from dataclasses import replace
from io import BytesIO

import pytest
from openpyxl import load_workbook

from database.demo_formula import example_formula
from database.repository import Repository
from experiments.manager import Experiment, delete_experiment, list_experiments, save_experiment
from reporting.formulation_report import excel_report, pdf_report


def test_experiment_crud_and_formulation_link(tmp_path):
    repo = Repository(tmp_path / "lab.sqlite3")
    revision = repo.save(example_formula())
    entry = save_experiment(repo, Experiment("", revision.id, "2026-05-12", "Researcher", "Heat 90 C", "Viscometer at 20 C", "120 mPa s", ""))
    assert len(entry.id) == 36
    assert list_experiments(repo) == [entry]
    updated = save_experiment(repo, replace(entry, notes="Replicate pending"))
    assert list_experiments(repo) == [updated]
    with pytest.raises(ValueError):
        save_experiment(repo, replace(entry, date="not-a-date"))
    delete_experiment(repo, entry.id)
    assert list_experiments(repo) == []


def test_report_exports_snapshot_and_literal_strings(tmp_path):
    repo = Repository(tmp_path / "reports.sqlite3")
    formula = example_formula()
    revision = repo.save(formula)
    pdf = pdf_report(formula, revision)
    assert pdf.startswith(b"%PDF-")
    book = load_workbook(BytesIO(excel_report(formula, revision)), data_only=False)
    assert book.sheetnames == ["Summary", "Ingredients", "Targets"]
    assert book["Summary"]["B3"].value == 1
    assert book["Ingredients"]["A2"].value == formula.items[0].ingredient.ingredient_id
    assert book["Ingredients"]["D2"].value == pytest.approx(900)
    book.close()
