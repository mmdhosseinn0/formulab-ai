"""Transactional catalog and immutable formulation revisions."""

from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import URL, create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload, sessionmaker

from core.formulation import PRODUCT, FormulaItem, Formulation, Target, calculate
from core.ingredients import Ingredient
from database.models import Base, FormulationItemRow, FormulationRow, IngredientRow, WorkspaceMeta
from database.seed_data import demo_catalog


class StorageError(RuntimeError):
    """A storage operation that the UI can report without exposing internals."""


@dataclass(frozen=True)
class Revision:
    id: str
    name: str
    revision: int
    saved_at: str

    @property
    def label(self) -> str:
        return f"{self.name} · v{self.revision}"


def _ingredient(row: IngredientRow) -> Ingredient:
    return Ingredient(**{f.name: getattr(row, f.name) for f in fields(Ingredient)})


def _revision(row: FormulationRow) -> Revision:
    return Revision(row.id, row.name, row.revision, row.saved_at)


class Repository:
    def __init__(self, path: Path) -> None:
        path = path.expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(URL.create("sqlite+pysqlite", database=str(path)), connect_args={"timeout": 10})

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _record) -> None:
            cursor = connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys = ON")
            finally:
                cursor.close()

        self.sessions = sessionmaker(self.engine)
        Base.metadata.create_all(self.engine)
        with self.sessions.begin() as session:
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
            if session.get(WorkspaceMeta, "catalog_seeded") is None:
                for item in demo_catalog():
                    if session.get(IngredientRow, item.ingredient_id) is None:
                        session.add(IngredientRow(**asdict(item)))
                session.add(WorkspaceMeta(key="catalog_seeded"))

    def ingredients(self) -> list[Ingredient]:
        with self.sessions() as session:
            return [_ingredient(row) for row in session.scalars(select(IngredientRow).order_by(IngredientRow.name, IngredientRow.ingredient_id))]

    def add_ingredient(self, item: Ingredient) -> None:
        self.import_ingredients([item], replace_existing=False)

    def update_ingredient(self, item: Ingredient) -> None:
        with self.sessions.begin() as session:
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
            row = session.get(IngredientRow, item.ingredient_id)
            if row is None:
                raise StorageError(f"Ingredient {item.ingredient_id} no longer exists.")
            self._update(row, item)

    def delete_ingredient(self, ingredient_id: str) -> None:
        with self.sessions.begin() as session:
            row = session.get(IngredientRow, ingredient_id)
            if row is None:
                raise StorageError(f"Ingredient {ingredient_id} no longer exists.")
            session.delete(row)

    @staticmethod
    def _update(row: IngredientRow, item: Ingredient) -> None:
        if row.demo and not item.demo:
            raise StorageError(f"{item.ingredient_id} is labeled DEMO DATA; enter real material under a new ID.")
        for key, value in asdict(item).items():
            if key != "ingredient_id":
                setattr(row, key, value)

    def import_ingredients(self, items: list[Ingredient], *, replace_existing: bool) -> None:
        """Apply the full file in a single transaction or roll back every row."""
        if len({i.ingredient_id for i in items}) != len(items):
            raise StorageError("Ingredient IDs in the import must be unique.")
        try:
            with self.sessions.begin() as session:
                session.connection().exec_driver_sql("BEGIN IMMEDIATE")
                for item in items:
                    row = session.get(IngredientRow, item.ingredient_id)
                    if row is None:
                        session.add(IngredientRow(**asdict(item)))
                    elif replace_existing:
                        self._update(row, item)
                    else:
                        raise StorageError(f"Ingredient ID {item.ingredient_id} already exists. No rows were imported.")
        except IntegrityError as exc:
            raise StorageError("Conflicting catalog records. No rows were imported.") from exc

    def save(self, formula: Formulation) -> Revision:
        calculate(formula)
        with self.sessions.begin() as session:
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
            previous = session.scalar(select(func.max(FormulationRow.revision)).where(
                FormulationRow.product == PRODUCT, FormulationRow.name == formula.name,
            ))
            row = FormulationRow(
                id=str(uuid4()), name=formula.name, revision=(previous or 0) + 1,
                product=PRODUCT, saved_at=datetime.now(timezone.utc).isoformat(),
                batch_kg=formula.batch_kg, targets=[asdict(t) for t in formula.targets],
                items=[FormulationItemRow(
                    position=index, ingredient_id=item.ingredient.ingredient_id,
                    ingredient_snapshot=asdict(item.ingredient), inclusion_pct=item.inclusion_pct,
                    minimum=item.minimum, maximum=item.maximum, lock_pct=item.lock_pct, source=item.source,
                ) for index, item in enumerate(formula.items)],
            )
            session.add(row)
            revision = _revision(row)
        return revision

    def revisions(self) -> list[Revision]:
        with self.sessions() as session:
            query = select(FormulationRow).where(FormulationRow.product == PRODUCT).order_by(FormulationRow.saved_at.desc())
            return [_revision(row) for row in session.scalars(query)]

    def load(self, revision_id: str) -> Formulation:
        with self.sessions() as session:
            query = select(FormulationRow).where(FormulationRow.id == revision_id, FormulationRow.product == PRODUCT)
            row = session.scalar(query.options(selectinload(FormulationRow.items)))
            if row is None:
                raise StorageError("Saved formulation not found.")
            return Formulation(row.name, row.batch_kg, tuple(FormulaItem(
                Ingredient(**item.ingredient_snapshot), item.inclusion_pct, item.minimum,
                item.maximum, item.lock_pct, item.source,
            ) for item in row.items), tuple(Target(**target) for target in row.targets))
