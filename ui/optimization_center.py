"""Constrained cost optimization of saved formula revisions."""

import pandas as pd
import plotly.express as px
import streamlit as st

from core.formulation import calculate
from database.repository import Repository
from optimization.linear import optimize
from optimization.tradeoffs import sample_tradeoffs
from ui.presentation import detailed_balance, metrics, section, target_table


def render(repo: Repository) -> None:
    section("04 / OPTIMIZATION", "Optimization center", "Find the minimum ingredient cost inside the constraints of a saved formulation.")
    st.caption("Linear programming considers only ingredient cost, composition, limits and locks. It does not predict quality, safety, processing loss or regulatory compliance.")
    revisions = {r.id: r for r in repo.revisions()}
    if not revisions:
        st.info("Save a formulation revision in the designer first.")
        return
    selected = st.selectbox("Saved formulation", list(revisions), format_func=lambda key: revisions[key].label)
    original = repo.load(selected)
    before = calculate(original)
    st.caption("Saved ingredient snapshots, prices and target sources are used, not the current catalog.")
    if st.button("Optimize ingredient cost", type="primary"):
        try:
            st.session_state["optimized-formula"] = (selected, *optimize(original))
        except ValueError as exc:
            st.error("No candidate was produced.")
            st.text(str(exc), width="stretch")
            st.session_state.pop("optimized-formula", None)
    if st.button("Sample cost / protein trade-offs"):
        try:
            st.session_state["tradeoff-candidates"] = (selected, sample_tradeoffs(original))
        except ValueError as exc:
            st.session_state.pop("tradeoff-candidates", None)
            st.error("Trade-off sampling did not complete.")
            st.text(str(exc), width="stretch")
    tradeoffs = st.session_state.get("tradeoff-candidates")
    if tradeoffs and tradeoffs[0] == selected:
        candidates = tradeoffs[1]
        st.subheader("Sampled non-dominated options")
        st.caption("Minimum-cost solutions at sampled protein thresholds; not the complete Pareto front. The temporary thresholds are not saved as product targets.")
        table = pd.DataFrame([{"Option": i + 1, "Cost (CU)": candidate.balance.cost,
                               "Protein (%)": candidate.balance.protein_pct,
                               "Protein floor (%)": candidate.protein_floor}
                              for i, candidate in enumerate(candidates)])
        st.dataframe(table, hide_index=True, width="stretch")
        st.plotly_chart(px.scatter(table, x="Cost (CU)", y="Protein (%)", text="Option"), width="stretch")
        index = st.selectbox("Inspect sampled option", range(len(candidates)), format_func=lambda value: str(value + 1))
        detailed_balance(candidates[index].balance)
        target_table(candidates[index].balance)
        if st.button("Save sampled option"):
            revision = repo.save(candidates[index].formula)
            st.success(f"Saved {revision.label}.")
    saved = st.session_state.get("optimized-formula")
    if not saved or saved[0] != selected:
        return
    _, candidate, result = saved
    if result.demo:
        st.warning("DEMO DATA — the computed cost and candidate are illustrative, not manufacturing guidance or real market prices.")
    st.caption(f"Original cost: {before.cost:,.2f} CU · Optimized cost: {result.cost:,.2f} CU · Same batch size")
    metrics(result)
    detailed_balance(result)
    target_table(result)
    if st.button("Save optimized revision"):
        revision = repo.save(candidate)
        st.success(f"Saved {revision.label}; open it in the designer to review.")
