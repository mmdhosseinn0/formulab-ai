"""SQLite schema. Only recipe revisions, not live catalog entries, own item rows."""

from __future__ import annotations

from sqlalchemy import JSON, ForeignKey, LargeBinary, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class IngredientRow(Base):
    __tablename__ = "ingredients"

    ingredient_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(60))
    protein_pct: Mapped[float]
    fat_pct: Mapped[float]
    moisture_pct: Mapped[float]
    ash_pct: Mapped[float]
    carbohydrate_pct: Mapped[float]
    solids_pct: Mapped[float]
    price_per_kg: Mapped[float]
    supplier: Mapped[str] = mapped_column(String(120))
    batch_number: Mapped[str] = mapped_column(String(80))
    source: Mapped[str] = mapped_column(String(300))
    last_updated: Mapped[str] = mapped_column(String(10))
    min_usage_pct: Mapped[float]
    max_usage_pct: Mapped[float]
    notes: Mapped[str] = mapped_column(String(1000))
    carbohydrate_method: Mapped[str] = mapped_column(String(20))
    demo: Mapped[bool]


class FormulationRow(Base):
    __tablename__ = "formulations"
    __table_args__ = (UniqueConstraint("product", "name", "revision"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    product: Mapped[str] = mapped_column(String(60))
    revision: Mapped[int]
    saved_at: Mapped[str] = mapped_column(String(40), index=True)
    batch_kg: Mapped[float]
    targets: Mapped[list[dict]] = mapped_column(JSON)
    items: Mapped[list[FormulationItemRow]] = relationship(order_by="FormulationItemRow.position")


class FormulationItemRow(Base):
    __tablename__ = "formulation_items"

    formulation_id: Mapped[str] = mapped_column(ForeignKey("formulations.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    ingredient_id: Mapped[str] = mapped_column(String(40))
    ingredient_snapshot: Mapped[dict] = mapped_column(JSON)
    inclusion_pct: Mapped[float]
    minimum: Mapped[float]
    maximum: Mapped[float]
    lock_pct: Mapped[float | None]
    source: Mapped[str] = mapped_column(String(300))


class WorkspaceMeta(Base):
    __tablename__ = "workspace_meta"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)



class ExperimentRow(Base):
    """Laboratory entry linked to an immutable formulation revision."""
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    formulation_id: Mapped[str] = mapped_column(ForeignKey("formulations.id"), index=True)
    date: Mapped[str] = mapped_column(String(10))
    researcher: Mapped[str] = mapped_column(String(120))
    process_conditions: Mapped[str] = mapped_column(String(4000))
    measurement_method: Mapped[str] = mapped_column(String(2000))
    actual_results: Mapped[str] = mapped_column(String(4000))
    notes: Mapped[str] = mapped_column(String(4000))



class ExperimentMeasurementRow(Base):
    __tablename__ = "experiment_measurements"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(ForeignKey("experiments.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    value: Mapped[float]
    unit: Mapped[str] = mapped_column(String(60))
    method: Mapped[str] = mapped_column(String(500))
    conditions: Mapped[str] = mapped_column(String(1000))


class ExperimentAttachmentRow(Base):
    __tablename__ = "experiment_attachments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(ForeignKey("experiments.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(180))
    data: Mapped[bytes] = mapped_column(LargeBinary)



class ModelEvaluationRow(Base):
    """Auditable metrics and training metadata, not a serialized estimator."""
    __tablename__ = "model_evaluations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[str] = mapped_column(String(40), index=True)
    model: Mapped[str] = mapped_column(String(80))
    target: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(300))
    metadata_json: Mapped[dict] = mapped_column(JSON)
