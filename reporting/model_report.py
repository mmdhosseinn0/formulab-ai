"""Standalone, auditable spreadsheet of a saved evaluation summary."""

from io import BytesIO

from openpyxl import Workbook

from ml.registry import EvaluationRecord


def evaluation_excel(record: EvaluationRecord) -> bytes:
    meta = record.metadata
    book = Workbook()
    sheet = book.active
    sheet.title = "Evaluation"
    for row in [("Field", "Value"), ("Evaluation ID", record.id), ("Created UTC", record.created_at),
                ("Model", record.model), ("Target", record.target), ("Data provenance", record.source),
                ("Composition columns", ", ".join(meta["composition"])), ("Process columns", ", ".join(meta["process"])),
                ("Grouping column", meta["group_column"]), ("Alpha", meta["alpha"]),
                ("Grouped CV MAE", meta["cv_mae"]), ("Held-out R2", meta["test_r2"]),
                ("Held-out MAE", meta["test_mae"]), ("Held-out RMSE", meta["test_rmse"]),
                ("Training rows", meta["train_rows"]), ("Test rows", meta["test_rows"]),
                ("Limitations", meta["scope"]), ("Validation", "Metrics do not establish industrial validity or uncertainty coverage")]:
        sheet.append(row)
    coefficients = book.create_sheet("Coefficients")
    coefficients.append(["Feature", "Standardized coefficient"])
    for row in meta["coefficients"]:
        coefficients.append([row["feature"], row["coefficient_standardized"]])
    cross_validation = book.create_sheet("Cross validation")
    cross_validation.append(["Parameters", "Mean CV MAE", "Std CV MAE"])
    for row in meta["cv_results"]:
        cross_validation.append([row.get("parameters", str(row.get("alpha", ""))), row["mean_cv_mae"], row["std_cv_mae"]])
    for ws in book.worksheets:
        ws.freeze_panes = "A2"
        ws.column_dimensions["A"].width = 35
        ws.column_dimensions["B"].width = 70
        for row in ws:
            for cell in row:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
    output = BytesIO()
    book.save(output)
    book.close()
    return output.getvalue()
