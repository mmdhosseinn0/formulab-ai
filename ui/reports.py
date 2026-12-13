"""Download reports for saved formulation revisions."""

import streamlit as st

from database.repository import Repository
from experiments.manager import list_experiments
from experiments.measurements import measurements
from reporting.experiment_report import excel_experiment_report, pdf_experiment_report
from reporting.model_report import evaluation_excel
from ml.registry import evaluations
from reporting.formulation_report import excel_report, pdf_report
from ui.presentation import section


def render(repo: Repository) -> None:
    section("06 / REPORTS", "Reports & export", "Generate a traceable report from the immutable formulation snapshot.")
    revisions = {r.id: r for r in repo.revisions()}
    if not revisions:
        st.info("Save a formulation revision first.")
        return
    selected = st.selectbox("Formulation revision", list(revisions), format_func=lambda key: revisions[key].label)
    revision = revisions[selected]
    formula = repo.load(selected)
    entries = {entry.id: entry for entry in list_experiments(repo) if entry.formulation_id == selected}
    experiment_id = st.selectbox("Include experiment (optional)", [None, *entries],
                                 format_func=lambda key: f"{entries[key].date} · {key[:8]}" if key else "No experiment")
    st.caption("PDF has limited non-Latin font support; use Excel for non-Latin text. No model or optimization run is linked.")
    if experiment_id:
        experiment = entries[experiment_id]
        data = measurements(repo, experiment_id)
        pdf = pdf_experiment_report(formula, revision, experiment, data)
        excel = excel_experiment_report(formula, revision, experiment, data)
    else:
        pdf = pdf_report(formula, revision)
        excel = excel_report(formula, revision)
    left, right = st.columns(2)
    left.download_button("Download PDF", pdf, f"formulation-{selected}.pdf", "application/pdf")
    right.download_button("Download Excel", excel, f"formulation-{selected}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    st.divider()
    st.subheader("Saved model evaluation")
    st.caption("A separate evaluation report is not linked to a formulation or a prediction. It contains metrics and coefficients only.")
    records = {record.id: record for record in evaluations(repo)}
    if records:
        record_id = st.selectbox("Evaluation record", list(records),
                                 format_func=lambda key: f"{records[key].model} · {records[key].target} · {key[:8]}")
        record = records[record_id]
        st.text(f"Data provenance: {record.source}", width="stretch")
        st.download_button("Download evaluation Excel", evaluation_excel(record), f"evaluation-{record_id}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    else:
        st.info("Save an evaluation from the Machine Learning Lab to export it.")
