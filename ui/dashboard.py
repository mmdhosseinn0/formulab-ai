"""Executive view of catalog and most recently saved calculation."""

import streamlit as st

from core.formulation import calculate
from database.demo_formula import example_formula
from database.repository import Repository
from ui.presentation import composition, metrics, source_label, target_table


def render(repo: Repository) -> None:
    st.html('''<header class="workspace-hero">
      <div class="eyebrow">FORMULALAB AI &nbsp; / &nbsp; R&amp;D WORKSPACE</div>
      <h1>Formulation overview</h1>
      <p>Design and verify high-protein yogurt blends with wet-basis composition, mass balance, and ingredient costing.</p>
      <span class="hero-tag">High-Protein Yogurt</span>
    </header>''')
    revisions = repo.revisions()
    catalog = repo.ingredients()
    formula = repo.load(revisions[0].id) if revisions else example_formula()
    result = calculate(formula)
    title = "Latest saved formulation" if revisions else "Reference formulation"
    label = revisions[0].label if revisions else formula.name
    st.subheader(title)
    st.text(label)
    st.caption(f"{source_label(result)}  ·  {len(catalog)} catalog materials  ·  {len(revisions)} saved revisions  ·  As-mixed calculations")
    metrics(result)
    left, right = st.columns([1.1, 1], gap="medium")
    with left:
        with st.container(border=True):
            st.subheader("Ingredient composition")
            st.caption("Contribution to actual batch mass")
            composition(formula, result)
    with right:
        with st.container(border=True):
            st.subheader("Target checks")
            st.caption("Calculated vs. formulation brief · wet-basis mass %")
            target_table(result)
    st.caption("R&D use only. Verify supplier specifications, product safety and regulatory compliance separately.")
