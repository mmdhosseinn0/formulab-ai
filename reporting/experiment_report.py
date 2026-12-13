"""Report additions for a user-selected laboratory experiment."""

from io import BytesIO
from openpyxl import load_workbook

from core.formulation import Formulation
from database.repository import Revision
from experiments.manager import Experiment
from experiments.measurements import Measurement
from reporting.formulation_report import excel_report, pdf_report


def _check(revision: Revision, experiment: Experiment) -> None:
    if experiment.formulation_id != revision.id:
        raise ValueError("The experiment is not linked to the selected formulation revision.")


def excel_experiment_report(formula: Formulation, revision: Revision, experiment: Experiment, results: list[Measurement]) -> bytes:
    _check(revision, experiment)
    book = load_workbook(BytesIO(excel_report(formula, revision)))
    summary = book["Summary"]
    summary["B17"] = experiment.id
    sheet = book.create_sheet("Experiment")
    for row in [("Experiment ID", experiment.id), ("Date", experiment.date), ("Researcher", experiment.researcher),
                ("Process conditions", experiment.process_conditions), ("Measurement method notes", experiment.measurement_method),
                ("Unstructured actual results", experiment.actual_results), ("Notes", experiment.notes),
                ("Prediction", "No validated model linked")]:
        sheet.append(row)
    sheet.append([])
    sheet.append(["Measurement ID", "Actual measured property", "Value", "Unit", "Method", "Conditions"])
    for result in results:
        if result.experiment_id != experiment.id:
            raise ValueError("Measurement belongs to another experiment.")
        sheet.append([result.id, result.name, result.value, result.unit, result.method, result.conditions])
    for row in sheet:
        for cell in row:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    sheet.column_dimensions["A"].width = 28
    sheet.column_dimensions["B"].width = 45
    out = BytesIO()
    book.save(out)
    book.close()
    return out.getvalue()


def pdf_experiment_report(formula: Formulation, revision: Revision, experiment: Experiment, results: list[Measurement]) -> bytes:
    """Generate one PDF containing both formulation and laboratory sections."""
    _check(revision, experiment)
    for result in results:
        if result.experiment_id != experiment.id:
            raise ValueError("Measurement belongs to another experiment.")
    # Use the formulation report builder's extension point rather than concatenating PDFs.
    from reporting.formulation_report import pdf_report
    paragraphs = [("Laboratory experiment", "Heading2"),
                  (f"Experiment ID: {experiment.id}; date: {experiment.date}; researcher: {experiment.researcher}", "BodyText"),
                  (f"Process conditions: {experiment.process_conditions or 'Not recorded'}", "BodyText"),
                  (f"Measurement method notes: {experiment.measurement_method or 'Not recorded'}", "BodyText"),
                  (f"Unstructured actual results: {experiment.actual_results or 'Not recorded'}", "BodyText"),
                  (f"Notes: {experiment.notes or 'None'}", "BodyText"),
                  ("Actual measured results (user-entered, not independently validated)", "Heading2")]
    paragraphs.extend((f"{r.name}: {r.value:g} {r.unit}; method: {r.method}; conditions: {r.conditions or 'Not recorded'}", "BodyText") for r in results)
    if not results:
        paragraphs.append(("No structured measurements recorded.", "BodyText"))
    paragraphs.append(("Prediction: no validated model linked.", "BodyText"))
    return pdf_report(formula, revision, experiment_sections=paragraphs)
