"""Constrained factorial and response-surface designs."""

import hashlib
import json

from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st

from core.formulation import calculate
from database.repository import Repository
from doe.analysis import fit_surface
from doe.factorial import factorial_blends
from doe.fractional import half_fraction_blends
from doe.response_surface import response_surface_blends
from ui.presentation import section


def render(repo: Repository) -> None:
    section("06 / EXPERIMENTAL DESIGN", "Experimental design", "Generate constrained factorial and response-surface ingredient designs.")
    revisions = {r.id: r for r in repo.revisions()}
    if not revisions:
        st.info("Save a formulation first to generate a design. You can still analyze measured data below.")
        _surface_analysis()
        return
    selected = st.selectbox("Formulation revision", list(revisions), format_func=lambda key: revisions[key].label)
    formula = repo.load(selected)
    available = {item.ingredient.ingredient_id: item for item in formula.items if item.lock_pct is None}
    if len(available) < 2:
        st.warning("At least two unlocked ingredients are required to generate a design.")
        _surface_analysis()
        return
    labels = lambda key: f"{available[key].ingredient.name} · {key}"
    design_type = st.selectbox("Design type", ["Full factorial", "Half-fraction factorial", "Face-centered CCD", "Box–Behnken"])
    balance = st.selectbox("Balance ingredient", list(available), format_func=labels)
    factors = st.multiselect("Factor ingredients", [key for key in available if key != balance], format_func=labels, max_selections=8 if "factorial" in design_type else 6)
    center_replicates = st.number_input("Center replicates", min_value=1, max_value=10, value=3) if design_type in {"Face-centered CCD", "Box–Behnken"} else 0
    fraction_sign = st.selectbox("Fraction sign", [1, -1], format_func=lambda value: "+" if value == 1 else "−") if design_type == "Half-fraction factorial" else 1
    if design_type == "Half-fraction factorial":
        st.warning("Regular half fraction: the last selected factor equals the chosen sign times the product of the other coded factors. Defining relation: I = sign × product of all factors. With three factors, main effects are aliased with two-factor interactions (resolution III).")
    ranges = {}
    for key in factors:
        item = available[key]
        st.text(labels(key))
        left, right = st.columns(2)
        low = left.number_input("Low (%)", 0.0, 100.0, float(item.minimum), key=f"doe:{selected}:{key}:low")
        high = right.number_input("High (%)", 0.0, 100.0, float(item.maximum), key=f"doe:{selected}:{key}:high")
        ranges[key] = (low, high)
    st.caption("Every point must satisfy saved ingredient bounds, locks, mass closure and targets. Fixed ingredients remain unchanged. Factorial has no replicates; response-surface designs include center replicates. Run order is not randomized.")
    signature = hashlib.sha256(json.dumps([selected, design_type, balance, list(ranges.items()), center_replicates, fraction_sign]).encode()).hexdigest()
    if st.button("Generate design", disabled=not factors, type="primary"):
        st.session_state.pop("doe-result", None)
        try:
            if design_type == "Full factorial":
                designs = factorial_blends(formula, ranges, balance)
            elif design_type == "Half-fraction factorial":
                designs = half_fraction_blends(formula, ranges, balance, fraction_sign)
            else:
                designs = response_surface_blends(formula, ranges, balance, design_type, center_replicates)
        except ValueError as exc:
            st.error("The design was rejected.")
            st.text(str(exc), width="stretch")
            return
        st.session_state["doe-result"] = (signature, designs)
    saved = st.session_state.get("doe-result")
    if saved and saved[0] == signature:
        designs = saved[1]
        rows = []
        for index, design in enumerate(designs, 1):
            result = calculate(design)
            row = {"Run": index, **{item.ingredient.ingredient_id: item.inclusion_pct for item in design.items},
                   "Calculated protein %": result.protein_pct, "Calculated fat %": result.fat_pct,
                   "Calculated solids %": result.solids_pct, "Calculated ingredient cost CU": result.cost}
            rows.append(row)
        frame = pd.DataFrame(rows)
        if result.demo:
            st.warning("DEMO DATA: design calculations use illustrative ingredient specifications and prices.")
        st.dataframe(frame, hide_index=True, width="stretch")
        st.download_button("Download matrix CSV", frame.to_csv(index=False).encode("utf-8-sig"), "factorial-design.csv", "text/csv")

    _surface_analysis()


def _surface_analysis() -> None:
    st.divider()
    st.subheader("Analyze measured response")
    st.caption("Upload a UTF-8 CSV containing actual factor settings and measured response values. A full quadratic fit is exploratory; in-sample metrics do not validate predictions or imply causality. Exclude the dependent balance ingredient from factors.")
    upload = st.file_uploader("Measured experiment data (CSV)", type=["csv"], key="surface-data")
    if upload is None:
        return
    if upload.size > 5 * 1024 * 1024:
        st.error("File exceeds 5 MiB.")
        return
    try:
        frame = pd.read_csv(BytesIO(upload.getvalue()))
    except (ValueError, OSError, UnicodeError) as exc:
        st.error("Unable to read the measured data.")
        st.text(str(exc), width="stretch")
        return
    if len(frame) > 10000 or len(frame.columns) > 100 or not frame.columns.is_unique or len(frame.columns) < 3:
        st.error("Provide at most 10,000 rows and 3–100 unique columns.")
        return
    factors = st.multiselect("Measured factor columns", list(frame.columns), max_selections=6, key="surface-factors")
    choices = [col for col in frame.columns if col not in factors]
    if not choices:
        return
    response = st.selectbox("Measured response column", choices, key="surface-response")
    if st.button("Fit quadratic response surface"):
        try:
            fit = fit_surface(frame, factors, response)
        except ValueError as exc:
            st.error("Unable to fit the response surface.")
            st.text(str(exc), width="stretch")
            return
        st.caption(f"In-sample R² {fit.r2:.4f} · RMSE {fit.rmse:.4f} · {fit.observations} runs · {fit.degrees_of_freedom} residual degrees of freedom")
        st.dataframe(fit.coefficients, hide_index=True, width="stretch")
        chart = pd.DataFrame({"Fitted": fit.fitted, "Residual": fit.residuals})
        st.plotly_chart(px.scatter(chart, x="Fitted", y="Residual", title="In-sample residuals"), width="stretch")
