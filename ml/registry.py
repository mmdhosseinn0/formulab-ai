"""Persist auditable model evaluation metadata, never executable model binaries."""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
from uuid import uuid4

from sqlalchemy import select

from core.ingredients import text
from database.models import ModelEvaluationRow
from database.repository import Repository
from ml.training import ModelResult


@dataclass(frozen=True)
class EvaluationRecord:
    id: str
    created_at: str
    model: str
    target: str
    source: str
    metadata: dict


def save_evaluation(repo: Repository, result: ModelResult, *, target: str, source: str,
                    composition: list[str], process: list[str], group: str) -> EvaluationRecord:
    """Store a summary of the held-out evaluation; does not persist a predictor."""
    target = text("Target", target, 120, required=True)
    source = text("Data provenance", source, 300, required=True)
    group = text("Group column", group, 120, required=True)
    if not composition or any(not isinstance(x, str) or not x.strip() or len(x) > 120 for x in composition + process):
        raise ValueError("Feature names must be nonempty and at most 120 characters.")
    values = (result.cv_mae, result.r2, result.mae, result.rmse)
    if not all(math.isfinite(float(value)) for value in values) or (result.alpha is not None and not math.isfinite(float(result.alpha))):
        raise ValueError("Evaluation metrics must be finite before saving.")
    metadata = {"composition": composition, "process": process, "group_column": group,
                "alpha": result.alpha, "cv_mae": result.cv_mae, "test_r2": result.r2,
                "test_mae": result.mae, "test_rmse": result.rmse,
                "train_rows": result.train_rows, "test_rows": result.test_rows,
                "coefficients": result.coefficients.to_dict(orient="records"),
                "cv_results": result.cv_table.to_dict(orient="records"),
                "scope": "Evaluation summary only; no saved predictor or uncertainty interval"}
    json.dumps(metadata, allow_nan=False)
    record = EvaluationRecord(str(uuid4()), datetime.now(timezone.utc).isoformat(), result.name, target, source, metadata)
    with repo.sessions.begin() as session:
        session.add(ModelEvaluationRow(id=record.id, created_at=record.created_at, model=record.model,
                                       target=record.target, source=record.source, metadata_json=record.metadata))
    return record


def evaluations(repo: Repository) -> list[EvaluationRecord]:
    with repo.sessions() as session:
        rows = session.scalars(select(ModelEvaluationRow).order_by(ModelEvaluationRow.created_at.desc(), ModelEvaluationRow.id))
        return [EvaluationRecord(row.id, row.created_at, row.model, row.target, row.source, row.metadata_json) for row in rows]
