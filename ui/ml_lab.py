"""ML workbench for explicit numerical experimental datasets."""

import hashlib
from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st

from database.repository import Repository
from ml.demo import COMPOSITION, PROCESS, TARGETS, simulated_experiments
from ml.quality import quality_summary
from ml.registry import evaluations, save_evaluation
from ml.training import train_models
from ui.presentation import section


def render(repo: Repository) -> None:
    section("03 / MODELING", "Machine learning lab", "Compare linear, regularized and nonlinear models using grouped holdout evaluation and leakage-safe cross-validation.")
    st.warning("Experimental measurements require documented methods and process conditions. Model association is not evidence of causation. Never use demonstration results as industrial accuracy.")
    source = st.radio("Dataset", ["SIMULATED DATA", "Upload CSV / Excel"], horizontal=True)
    if source == "SIMULATED DATA":
        st.warning("SIMULATED DATA: fictional relationships and arbitrary viscosity units; not experimental evidence.")
        data = simulated_experiments()
        data.insert(0, "experiment_group", [f"SIM-{i + 1:03d}" for i in range(len(data))])
        st.download_button("Download simulated dataset CSV", data.to_csv(index=False).encode(), "simulated-experiments.csv", "text/csv")
    else:
        upload = st.file_uploader("Experimental data (CSV or XLSX, maximum 5 MiB)", type=["csv", "xlsx"])
        if upload is None:
            return
        if upload.size > 5 * 1024 * 1024:
            st.error("File exceeds 5 MiB.")
            return
        try:
            data = pd.read_csv(BytesIO(upload.getvalue())) if upload.name.lower().endswith(".csv") else pd.read_excel(BytesIO(upload.getvalue()), engine="openpyxl")
        except (ValueError, OSError, UnicodeError) as exc:
            st.error("Unable to read dataset.")
            st.text(str(exc))
            return
        if len(data) > 10000 or len(data.columns) > 100 or not data.columns.is_unique:
            st.error("Use at most 10,000 rows and 100 uniquely named columns.")
            return
    st.caption(f"{len(data)} observations · {len(data.columns)} columns · {int(data.duplicated().sum())} duplicate rows")
    with st.expander("Preview and missing-value counts"):
        st.dataframe(data.head(20), hide_index=True, width="stretch")
        st.dataframe(data.isna().sum().rename("missing").to_frame(), width="stretch")
    columns = list(data.columns)
    if len(columns) < 4:
        st.info("Provide composition, target and group columns.")
        return
    demo = source == "SIMULATED DATA"
    composition = st.multiselect("Composition columns (must sum to 100%)", columns, default=COMPOSITION if demo else [])
    process_options = [c for c in columns if c not in composition]
    process = st.multiselect("Process variables", process_options, default=[c for c in PROCESS if c in process_options] if demo else [])
    target_choices = [c for c in columns if c not in composition + process]
    if not target_choices:
        st.info("Leave a target and a group column available.")
        return
    target = st.selectbox("Measured output", target_choices, index=target_choices.index(TARGETS[0]) if demo and TARGETS[0] in target_choices else 0)
    group_choices = [c for c in target_choices if c != target]
    if not group_choices:
        st.info("Select an independent experiment or batch grouping column.")
        return
    group = st.selectbox("Independent batch / experiment group", group_choices,
                         index=group_choices.index("experiment_group") if demo and "experiment_group" in group_choices else 0)
    st.caption("ILR requires positive, complete composition values. Zero values are rejected rather than silently imputed. Process medians and feature scaling are fitted inside each training fold.")
    if composition or process:
        with st.expander("Screen potential outliers"):
            st.caption("Tukey fences flag values for investigation; they do not establish errors and no rows are removed. This descriptive screen includes all uploaded rows, not just training rows.")
            st.dataframe(quality_summary(data, composition + process), hide_index=True, width="stretch")
    fingerprint = hashlib.sha256(pd.util.hash_pandas_object(data, index=True).values.tobytes()).hexdigest()
    signature = (fingerprint, source, tuple(composition), tuple(process), target, group)
    if st.button("Train and compare", type="primary"):
        st.session_state.pop("ml-results", None)
        try:
            results = train_models(data, composition, process, target, group)
        except ValueError as exc:
            st.error("Training could not proceed.")
            st.text(str(exc), width="stretch")
            return
        st.session_state["ml-results"] = (signature, results, target, source, tuple(composition), tuple(process), group)
    saved_result = st.session_state.get("ml-results")
    if not saved_result or saved_result[0] != signature:
        return
    _, results, trained_target, trained_source, trained_composition, trained_process, trained_group = saved_result
    st.info(f"Results for {trained_target} · {trained_source}. Re-train after changing inputs. Predictions are evaluation outputs, not validated deployment predictions.")
    summary = pd.DataFrame([{"Model": r.name, "CV MAE (train)": r.cv_mae, "Test R²": r.r2, "Test MAE": r.mae,
                             "Test RMSE": r.rmse, "Alpha": r.alpha, "Train rows": r.train_rows,
                             "Test rows": r.test_rows} for r in results]).sort_values("CV MAE (train)")
    st.dataframe(summary, hide_index=True, width="stretch")
    choice = st.selectbox("Inspect model", [r.name for r in results])
    result = next(r for r in results if r.name == choice)
    if not result.coefficients.empty:
        st.caption("Coefficients use standardized ILR balances and process variables; zero is conditional on this transform and regularization, not causal feature importance.")
        coeff = result.coefficients.copy()
        coeff["status"] = coeff.coefficient_standardized.map(lambda x: "zero coefficient" if abs(x) < 1e-10 else "nonzero coefficient")
        st.dataframe(coeff, hide_index=True, width="stretch")
        st.plotly_chart(px.bar(coeff, x="coefficient_standardized", y="feature", orientation="h"), width="stretch")
    else:
        st.caption("Linear coefficients are not available for this nonlinear model.")
    st.dataframe(result.cv_table, hide_index=True, width="stretch")
    chart = pd.DataFrame({"Actual": result.actual, "Predicted": result.predicted, "Residual": result.actual - result.predicted})
    left, right = st.columns(2)
    left.plotly_chart(px.scatter(chart, x="Actual", y="Predicted", title="Held-out groups"), width="stretch")
    right.plotly_chart(px.scatter(chart, x="Predicted", y="Residual", title="Residuals"), width="stretch")

    st.caption("Held-out residuals are diagnostic only; they do not constitute calibrated prediction intervals or validate a model for production use.")
    provenance = st.text_input("Dataset provenance for evaluation record", value=trained_source,
                               help="Include the data source and version; simulated data must retain its label.")
    if st.button("Save selected evaluation"):
        if trained_source == "SIMULATED DATA" and "SIMULATED DATA" not in provenance.upper():
            st.error("The provenance of simulated data must retain the SIMULATED DATA label.")
        else:
            saved = save_evaluation(repo, result, target=trained_target, source=provenance,
                                    composition=list(trained_composition), process=list(trained_process), group=trained_group)
            st.success(f"Saved evaluation {saved.id}. This record does not contain a reusable predictor.")
    with st.expander("Saved evaluation records"):
        stored = evaluations(repo)
        if stored:
            st.dataframe(pd.DataFrame([{"ID": r.id, "Created UTC": r.created_at, "Model": r.model,
                                         "Target": r.target, "Provenance": r.source,
                                         "Test MAE": r.metadata["test_mae"]} for r in stored]), hide_index=True, width="stretch")
        else:
            st.caption("No evaluations saved.")
