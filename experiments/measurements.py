"""Structured laboratory measurements and small, opaque attachments."""

from dataclasses import dataclass
from math import isfinite
from pathlib import PurePath
from uuid import uuid4

from sqlalchemy import select

from core.ingredients import text
from database.models import ExperimentAttachmentRow, ExperimentMeasurementRow, ExperimentRow
from database.repository import Repository, StorageError

MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024


@dataclass(frozen=True)
class Measurement:
    id: str
    experiment_id: str
    name: str
    value: float
    unit: str
    method: str
    conditions: str


@dataclass(frozen=True)
class Attachment:
    id: str
    experiment_id: str
    filename: str
    data: bytes


def measurements(repo: Repository, experiment_id: str) -> list[Measurement]:
    with repo.sessions() as session:
        rows = session.scalars(select(ExperimentMeasurementRow).where(ExperimentMeasurementRow.experiment_id == experiment_id).order_by(ExperimentMeasurementRow.name, ExperimentMeasurementRow.id))
        return [Measurement(r.id, r.experiment_id, r.name, r.value, r.unit, r.method, r.conditions) for r in rows]


def add_measurement(repo: Repository, experiment_id: str, name: str, value: float, unit: str, method: str, conditions: str) -> Measurement:
    name = text("Measurement name", name, 120, required=True)
    unit = text("Measurement unit", unit, 60, required=True)
    method = text("Measurement method", method, 500, required=True)
    conditions = text("Measurement conditions", conditions, 1000)
    if isinstance(value, bool):
        raise ValueError("Measurement value must be finite.")
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Measurement value must be finite.") from None
    if not isfinite(value):
        raise ValueError("Measurement value must be finite.")
    measurement = Measurement(str(uuid4()), experiment_id, name, value, unit, method, conditions)
    with repo.sessions.begin() as session:
        if session.get(ExperimentRow, experiment_id) is None:
            raise StorageError("Experiment no longer exists.")
        session.add(ExperimentMeasurementRow(**vars(measurement)))
    return measurement


def delete_measurement(repo: Repository, experiment_id: str, measurement_id: str) -> None:
    with repo.sessions.begin() as session:
        row = session.get(ExperimentMeasurementRow, measurement_id)
        if row is None or row.experiment_id != experiment_id:
            raise StorageError("Measurement not found for this experiment.")
        session.delete(row)


def attachments(repo: Repository, experiment_id: str) -> list[Attachment]:
    with repo.sessions() as session:
        rows = session.scalars(select(ExperimentAttachmentRow).where(ExperimentAttachmentRow.experiment_id == experiment_id).order_by(ExperimentAttachmentRow.filename, ExperimentAttachmentRow.id))
        return [Attachment(r.id, r.experiment_id, r.filename, r.data) for r in rows]


def add_attachment(repo: Repository, experiment_id: str, filename: str, data: bytes) -> Attachment:
    filename = text("Filename", filename, 180, required=True)
    if PurePath(filename).name != filename or "\\" in filename or filename in {".", ".."}:
        raise ValueError("Attachment filename cannot contain a path.")
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_ATTACHMENT_BYTES:
        raise ValueError("Attachment must contain between 1 byte and 5 MiB.")
    attachment = Attachment(str(uuid4()), experiment_id, filename, data)
    with repo.sessions.begin() as session:
        if session.get(ExperimentRow, experiment_id) is None:
            raise StorageError("Experiment no longer exists.")
        session.add(ExperimentAttachmentRow(**vars(attachment)))
    return attachment


def delete_attachment(repo: Repository, experiment_id: str, attachment_id: str) -> None:
    with repo.sessions.begin() as session:
        row = session.get(ExperimentAttachmentRow, attachment_id)
        if row is None or row.experiment_id != experiment_id:
            raise StorageError("Attachment not found for this experiment.")
        session.delete(row)
