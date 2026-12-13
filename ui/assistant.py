"""Assistant view; all values come from existing deterministic engines."""

import streamlit as st

from ai.llm_client import NarrativeError, narrative
from ai.rule_based_agent import analyze
from database.repository import Repository
from ui.presentation import detailed_balance, metrics, section, target_table


def render(repo: Repository) -> None:
    section("05 / ASSISTANT", "Formulation assistant", "Rule-based review of a saved formulation and its minimum-cost candidate.")
    revisions = {r.id: r for r in repo.revisions()}
    if not revisions:
        st.info("Save a formulation first.")
        return
    selected = st.selectbox("Formulation revision", list(revisions), format_func=lambda key: revisions[key].label)
    formula = repo.load(selected)
    do_optimize = st.checkbox("Calculate minimum-cost candidate", value=True)
    if st.button("Analyze formulation", type="primary"):
        st.session_state["agent-analysis"] = (selected, do_optimize, analyze(formula, do_optimize))
    saved = st.session_state.get("agent-analysis")
    if not saved or saved[:2] != (selected, do_optimize):
        return
    analysis = saved[2]
    if analysis.original.demo:
        st.warning("DEMO DATA: numerical values are illustrative, not validated specifications or market prices.")
    st.subheader("Calculated · original formulation")
    metrics(analysis.original)
    target_table(analysis.original)
    if analysis.error:
        st.error("Optimization did not produce a candidate.")
        st.text(analysis.error, width="stretch")
    if analysis.optimized:
        st.subheader("Calculated · cost-minimized candidate")
        metrics(analysis.optimized)
        detailed_balance(analysis.optimized)
        target_table(analysis.optimized)
        if st.button("Save candidate revision"):
            revision = repo.save(analysis.candidate)
            st.success(f"Saved {revision.label}.")
    st.subheader("Predicted properties")
    st.info("None. No validated predictive model is connected to this assistant.")
    st.subheader("Recommendations · rule-based, not measured")
    for suggestion in analysis.suggestions:
        st.write("- " + suggestion)
    st.caption("Rule-based guidance does not establish causality or verify safety or regulatory compliance.")
    with st.expander("Optional AI narrative · Fireworks"):
        st.warning("Unverified AI suggestions may be wrong. The numeric summary and target ranges will be sent to Fireworks. The key is sent to this server and held in your session; use only a trusted HTTPS deployment. This app has no account-level isolation. Requests may incur charges.")
        with st.form("fireworks-narrative", clear_on_submit=True):
            key = st.text_input("Your Fireworks API key", type="password", max_chars=500)
            consent = st.checkbox("I consent to sending this summary to Fireworks")
            submitted = st.form_submit_button("Generate narrative")
        if submitted:
            if not consent:
                st.warning("Consent is required before sending the request.")
            else:
                try:
                    answer = narrative(key, analysis)
                except NarrativeError as exc:
                    st.error(str(exc))
                else:
                    st.subheader("AI-generated narrative · unverified")
                    st.text(answer, width="stretch")
                    st.caption("Check all statements against calculated values above. No model prediction or safety approval is implied.")
