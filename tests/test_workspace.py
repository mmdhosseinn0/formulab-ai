from pathlib import Path

from streamlit.testing.v1 import AppTest

from database.repository import Repository

APP = Path(__file__).resolve().parents[1] / "app.py"


def _button(app, label):
    return next(button for button in app.button if button.label == label)


def test_reference_catalog_designer_and_saved_revision(tmp_path, monkeypatch):
    monkeypatch.setenv("FORMULAB_DB_PATH", str(tmp_path / "ui.sqlite3"))
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    assert not app.exception and not app.error
    assert app.metric[0].value == "10.00%"
    app.sidebar.radio[0].set_value("Ingredient Library").run()
    assert len(app.dataframe[0].value) == 16
    app.text_input[0].set_value("isolate").run()
    assert list(app.dataframe[0].value["ID"]) == ["DEMO-WPI"]
    app.sidebar.radio[0].set_value("Formulation Designer").run()
    assert not app.exception and not app.error
    assert app.metric[0].value == "10.00%"
    app.button(key="button-lock:DEMO-MILK").click().run()
    assert app.button(key="button-lock:DEMO-MILK").label == "Unlock"
    inclusion = app.number_input(key="formula-draft:DEMO-WPC:inclusion")
    inclusion.set_value(7.0).run()
    assert not any(button.label == "Save formulation revision" for button in app.button)
    app.number_input(key="formula-draft:DEMO-WPC:inclusion").set_value(8.0).run()
    _button(app, "Save formulation revision").click().run()
    assert any("Saved Yogurt development blend" in msg.value for msg in app.success)
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert "Latest saved formulation" in [header.value for header in app.subheader]
    assert app.metric[0].value == "10.00%"
    app.sidebar.radio[0].set_value("Formulation Designer").run()
    assert app.button(key="button-lock:DEMO-MILK").label == "Unlock"
    _button(app, "New draft").click().run()
    assert not app.metric
    revision_picker = next(box for box in app.selectbox if box.label == "Saved revision")
    repo = Repository(tmp_path / "ui.sqlite3")
    revision_picker.set_value(repo.revisions()[0].id).run()
    _button(app, "Open revision").click().run()
    assert not app.exception and not app.error
    assert app.button(key="button-lock:DEMO-MILK").label == "Unlock"
    assert app.metric[0].value == "10.00%"
