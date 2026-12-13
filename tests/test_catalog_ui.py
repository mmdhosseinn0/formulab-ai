from pathlib import Path

from streamlit.testing.v1 import AppTest

from database.repository import Repository

APP = Path(__file__).resolve().parents[1] / "app.py"


def _with_label(elements, label):
    return next(element for element in elements if element.label == label)


def test_create_edit_and_delete_catalog_record(tmp_path, monkeypatch):
    path = tmp_path / "catalog.sqlite3"
    monkeypatch.setenv("FORMULAB_DB_PATH", str(path))
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app.sidebar.radio[0].set_value("Ingredient Library").run()
    _with_label(app.radio, "Catalog view").set_value("Add / edit").run()
    for label, value in {
        "Ingredient ID": "TEST-MATERIAL", "Ingredient name": "Lab test material", "Category": "Test",
        "Data source": "Test source",
    }.items():
        _with_label(app.text_input, label).set_value(value)
    _with_label(app.selectbox, "Carbohydrate method").set_value("direct")
    _with_label(app.number_input, "Carbohydrate (%)").set_value(100.0)
    _with_label(app.number_input, "Declared solids (%)").set_value(100.0)
    _with_label(app.button, "Add ingredient").click().run()
    assert not app.exception and not app.error and app.success
    repo = Repository(path)
    assert any(i.ingredient_id == "TEST-MATERIAL" and i.carbohydrate_method == "direct" for i in repo.ingredients())
    _with_label(app.selectbox, "Catalog record").set_value("TEST-MATERIAL").run()
    _with_label(app.number_input, "Price (CU/kg)").set_value(3.25)
    _with_label(app.button, "Save changes").click().run()
    assert not app.exception and not app.error and app.success
    assert next(i for i in repo.ingredients() if i.ingredient_id == "TEST-MATERIAL").price_per_kg == 3.25
    _with_label(app.selectbox, "Catalog record").set_value("TEST-MATERIAL").run()
    _with_label(app.checkbox, "Confirm deletion").check().run()
    _with_label(app.button, "Delete ingredient").click().run()
    assert not app.exception and not app.error and app.success
    assert len(repo.ingredients()) == 16
