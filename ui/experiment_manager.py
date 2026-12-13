"""Experiment notes UI; measured data are always user-entered."""

from datetime import date

import pandas as pd
import streamlit as st

from database.repository import Repository
from experiments.export import export_measurements
from experiments.manager import Experiment, delete_experiment, list_experiments, save_experiment
from experiments.measurements import add_attachment, add_measurement, attachments, delete_attachment, delete_measurement, measurements
from ui.presentation import section


def render(repo: Repository) -> None:
    section("05 / LABORATORY", "Experiment manager", "Record laboratory observations against a saved formulation revision.")
    revisions = {r.id: r for r in repo.revisions()}
    if not revisions:
        st.info("Save a formulation revision before recording an experiment.")
        return
    entries = {e.id: e for e in list_experiments(repo)}
    if entries:
        st.download_button("Export measurements for review (CSV)", export_measurements(repo), "laboratory-measurements-long.csv", "text/csv")
        st.caption("Long format: one row per ingredient per measured result, not a ready-to-train dataset. Filter compatible methods and units, pivot ingredients, and group repeated measurements by experiment or batch.")
    if entries:
        selected = st.multiselect("Compare experiments", list(entries), format_func=lambda key: f"{entries[key].date} · {entries[key].researcher} · {key[:8]}", max_selections=4)
        if selected:
            st.dataframe(pd.DataFrame([{"ID": e.id, "Formula": revisions[e.formulation_id].label,
                                         "Date": e.date, "Researcher": e.researcher,
                                         "Process conditions": e.process_conditions,
                                         "Method": e.measurement_method, "Actual results": e.actual_results,
                                         "Notes": e.notes} for e in (entries[key] for key in selected)]),
                         hide_index=True, width="stretch")
    entry_id = st.selectbox("Edit entry", [None, *entries], format_func=lambda key: f"{entries[key].date} · {key[:8]}" if key else "Create new experiment")
    entry = entries.get(entry_id)
    with st.form(f"experiment:{entry_id or 'new'}"):
        selected_revision = st.selectbox("Formulation revision", list(revisions),
            index=list(revisions).index(entry.formulation_id) if entry else 0,
            format_func=lambda key: revisions[key].label)
        day = st.date_input("Experiment date", value=date.fromisoformat(entry.date) if entry else date.today())
        researcher = st.text_input("Researcher", value=entry.researcher if entry else "", max_chars=120)
        process = st.text_area("Process conditions and units", value=entry.process_conditions if entry else "", max_chars=4000)
        method = st.text_area("Measurement method and conditions", value=entry.measurement_method if entry else "", max_chars=2000)
        actual = st.text_area("Actual laboratory results and units", value=entry.actual_results if entry else "", max_chars=4000)
        notes = st.text_area("Notes", value=entry.notes if entry else "", max_chars=4000)
        if st.form_submit_button("Save experiment", type="primary"):
            saved = save_experiment(repo, Experiment(entry_id or "", selected_revision, day.isoformat(), researcher, process, method, actual, notes))
            st.session_state["experiment-message"] = f"Saved experiment {saved.id}."
            st.rerun()
    if message := st.session_state.pop("experiment-message", None):
        st.success(message)
    if entry:
        confirmed = st.checkbox("Confirm experiment deletion")
        if st.button("Delete experiment", disabled=not confirmed):
            delete_experiment(repo, entry.id)
            st.session_state["experiment-message"] = "Experiment deleted."
            st.rerun()
    if entry:
        _render_measurements(repo, entry.id)
    st.caption("Measured values and attachments are user-entered and not independently verified. No model predictions are linked.")



def _render_measurements(repo: Repository, experiment_id: str) -> None:
    st.divider()
    st.subheader("Structured measurements")
    recorded = measurements(repo, experiment_id)
    if recorded:
        st.dataframe(pd.DataFrame([{"ID": r.id, "Property": r.name, "Actual value": r.value, "Unit": r.unit,
                                     "Method": r.method, "Conditions": r.conditions} for r in recorded]),
                     hide_index=True, width="stretch")
        selected = st.selectbox("Measurement to remove", [r.id for r in recorded],
                                format_func=lambda key: next(f"{r.name} · {r.id[:8]}" for r in recorded if r.id == key))
        if st.button("Delete measurement"):
            delete_measurement(repo, experiment_id, selected)
            st.rerun()
    with st.form(f"measurement:{experiment_id}", clear_on_submit=True):
        name = st.text_input("Measured property", max_chars=120)
        value = st.number_input("Measured value", value=None, format="%.8g")
        unit = st.text_input("Unit", max_chars=60)
        method = st.text_input("Method", max_chars=500)
        conditions = st.text_area("Measurement conditions", max_chars=1000)
        if st.form_submit_button("Add measurement"):
            add_measurement(repo, experiment_id, name, value, unit, method, conditions)
            st.rerun()
    st.subheader("Attachments")
    st.caption("Files are stored in the database; maximum 5 MiB per file. Download only files you trust.")
    for item in attachments(repo, experiment_id):
        left, right = st.columns([4, 1])
        left.download_button(f"Download {item.filename}", item.data, item.filename, "application/octet-stream", key=f"download:{item.id}")
        if right.button("Delete", key=f"delete-attachment:{item.id}"):
            delete_attachment(repo, experiment_id, item.id)
            st.rerun()
    with st.form(f"attachment:{experiment_id}", clear_on_submit=True):
        uploaded = st.file_uploader("Add attachment (up to 5 MiB)")
        if st.form_submit_button("Save attachment"):
            if uploaded is None:
                st.warning("Select a file first.")
            else:
                add_attachment(repo, experiment_id, uploaded.name, uploaded.getvalue())
                st.rerun()
