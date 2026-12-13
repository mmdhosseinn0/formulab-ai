from io import BytesIO

from database.repository import Repository
from ml.demo import COMPOSITION, PROCESS, simulated_experiments
from ml.quality import quality_summary
from ml.registry import evaluations, save_evaluation
from ml.training import train_models
from reporting.model_report import evaluation_excel


def test_evaluation_metadata_and_report_round_trip(tmp_path):
    repo = Repository(tmp_path / "evaluation.sqlite3")
    data = simulated_experiments(60)
    data["group"] = [str(i // 2) for i in range(len(data))]
    result = train_models(data, COMPOSITION, PROCESS, "protein_pct", "group")[0]
    record = save_evaluation(repo, result, target="protein_pct", source="SIMULATED DATA",
                             composition=COMPOSITION, process=PROCESS, group="group")
    assert evaluations(repo)[0] == record
    assert record.metadata["composition"] == COMPOSITION
    assert record.source == "SIMULATED DATA"
    output = evaluation_excel(record)
    from openpyxl import load_workbook
    book = load_workbook(BytesIO(output))
    assert book["Evaluation"]["B2"].value == record.id
    assert book["Coefficients"].max_row == len(result.coefficients) + 1
    book.close()


def test_outlier_screen_does_not_change_dataset():
    data = simulated_experiments(30)
    original = data.copy(deep=True)
    result = quality_summary(data, ["heat_c", "protein_pct"])
    assert list(result.feature) == ["heat_c", "protein_pct"]
    assert data.equals(original)
