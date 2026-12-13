from dataclasses import replace
from io import BytesIO

import pytest
from openpyxl import load_workbook

from catalog_exchange import export_csv, export_excel, parse_catalog
from core.formulation import calculate
from database.demo_formula import example_formula
from database.repository import Repository, StorageError
from database.seed_data import demo_catalog


def test_sqlite_crud_one_time_seed_and_saved_snapshots(tmp_path):
    path = tmp_path / "nested" / "db.sqlite3"
    repo = Repository(path)
    assert len(repo.ingredients()) == 16
    formula = example_formula()
    v1 = repo.save(formula)
    v2 = repo.save(formula)
    assert v1.revision == 1 and v2.revision == 2 and v1.id != v2.id
    assert [r.id for r in repo.revisions()] == [v2.id, v1.id]
    material = formula.items[0].ingredient
    repo.update_ingredient(replace(material, price_per_kg=42))
    assert next(i for i in repo.ingredients() if i.ingredient_id == material.ingredient_id).price_per_kg == 42
    repo.delete_ingredient(material.ingredient_id)
    new = replace(material, ingredient_id="NEW-MILK", demo=False, source="User test reference")
    repo.add_ingredient(new)
    repo.engine.dispose()
    reopened = Repository(path)
    assert material.ingredient_id not in [i.ingredient_id for i in reopened.ingredients()]
    assert new in reopened.ingredients()
    saved = reopened.load(v1.id)
    assert saved == formula
    assert saved.targets[0].source == formula.targets[0].source
    assert calculate(saved).cost == pytest.approx(1217)


def test_import_is_atomic_on_collision(tmp_path):
    repo = Repository(tmp_path / "ingredients.sqlite3")
    existing = repo.ingredients()[0]
    new = replace(existing, ingredient_id="NEW-1")
    with pytest.raises(StorageError, match="already exists"):
        repo.import_ingredients([new, existing], replace_existing=False)
    assert len(repo.ingredients()) == 16
    changed = replace(existing, notes="Revised spec")
    repo.import_ingredients([new, changed], replace_existing=True)
    assert changed in repo.ingredients() and new in repo.ingredients()
    with pytest.raises(StorageError, match="new ID"):
        repo.import_ingredients([replace(new, demo=False)], replace_existing=True)


@pytest.mark.parametrize("extension,export", [("csv", export_csv), ("xlsx", export_excel)])
def test_catalog_round_trip_preserves_provenance_and_literal_text(extension, export):
    items = list(demo_catalog())
    items[0] = replace(items[0], notes="=1+1", supplier="'Quoted, supplier", batch_number="0009")
    restored = parse_catalog(f"ingredients.{extension}", export(items))
    assert len(restored) == len(items)
    for before, after in zip(items, restored, strict=True):
        assert after.solids_pct == pytest.approx(before.solids_pct)
        assert after.price_per_kg == pytest.approx(before.price_per_kg)
        assert replace(after, solids_pct=before.solids_pct, price_per_kg=before.price_per_kg,
                       moisture_pct=before.moisture_pct) == before


def test_import_reports_bad_rows_and_rejects_workbook_formulas():
    item = demo_catalog()[0]
    with pytest.raises(ValueError, match="Row 3: duplicate"):
        parse_catalog("bad.csv", export_csv([item, item]))
    with pytest.raises(ValueError, match="columns"):
        parse_catalog("bad.csv", b"wrong,header\n1,2\n")
    book = load_workbook(BytesIO(export_excel([item])))
    book.active["D2"] = "=50+50"
    output = BytesIO()
    book.save(output)
    book.close()
    with pytest.raises(ValueError, match="formulas"):
        parse_catalog("bad.xlsx", output.getvalue())
