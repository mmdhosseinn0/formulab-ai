"""Shared visual layout and engineering result views."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.formulation import Balance, Formulation, METRICS

CHART_COLORS = ["#3766E9", "#16A68D", "#8DA7F5", "#E4A248", "#8392AC", "#9E77ED"]

STYLE = """
<style>
[data-testid='stMainBlockContainer'] {max-width: 1320px; padding-top: 2.5rem; padding-bottom: 3rem;}
[data-testid='stHeader'] {background: transparent;}
[data-testid='stSidebarContent'] {background:#0E1B33; color:#E5ECFA;}
[data-testid='stSidebar'] [data-testid='stMarkdownContainer'] {color:#B7C7E4;}
[data-testid='stSidebar'] [data-testid='stMarkdownContainer'] p {color:inherit;}
[data-testid='stSidebar'] [data-testid='stRadio'] label p {color:#E5ECFA;}
[data-testid='stSidebar'] [data-testid='stRadio'] label {padding: 4px 0;}
[data-testid='stSidebar'] hr {border-color:#233653;}
.brand-name {font-size:1.45rem;color:#F4F7FF;font-weight:760;letter-spacing:-.04em;}
.brand-mark {display:inline-grid;place-items:center;width:38px;height:38px;margin-right:8px;border-radius:11px;background:#3766E9;color:#fff;vertical-align:middle;font:700 .77rem sans-serif;letter-spacing:.07em;}
.side-label,.eyebrow {font-size:.72rem;font-weight:750;letter-spacing:.13em;text-transform:uppercase;}
.side-label {color:#A3B9E2;margin-bottom:.65rem;}
.sidebar-note {color:#C4D3ED;font-size:.83rem;line-height:1.6;}
.eyebrow {color:#2858DE; margin-bottom:.4rem;}
.workspace-hero {position:relative;overflow:hidden;border-radius:18px;padding:clamp(1.25rem,4vw,2.4rem);background:linear-gradient(113deg,#101F3B,#182F5F);color:#F6F8FF;margin-bottom:.9rem;}
.workspace-hero::before {position:absolute;content:'';inset:0;background-image:linear-gradient(#91AFF62B 1px,transparent 1px),linear-gradient(90deg,#91AFF62B 1px,transparent 1px);background-size:26px 26px;mask-image:linear-gradient(90deg,transparent 43%,#000);pointer-events:none;}
.workspace-hero>* {position:relative;}
.workspace-hero .eyebrow {color:#B1C8FF;}
.workspace-hero h1 {font-size:clamp(2rem,4vw,3rem);letter-spacing:-.045em;line-height:1.05;padding:.4rem 0 .6rem;color:#fff;}
.workspace-hero p {max-width:31rem;margin:.35rem 0 0;color:#D0DDF4;font-size:1rem;}
.workspace-hero .hero-tag {display:inline-block;margin-top:1rem;padding:.25rem .7rem;border:1px solid #567AB6;border-radius:2rem;color:#E4EDFF;font-size:.75rem;font-weight:650;}
[data-testid='stText'] {white-space:pre-wrap; overflow-wrap:anywhere;}
[data-testid='stMetric'] {background:#fff;border-radius:12px;}
[data-testid='stMetricValue'] {font-size:1.43rem;font-weight:700;letter-spacing:-.04em;}
[data-testid='stVerticalBlockBorderWrapper'] {border-radius:13px;}
form[data-testid='stForm'] {background:#fff;border-radius:12px;}
@media(max-width:680px){[data-testid='stMainBlockContainer']{padding-top:3.2rem;}}
</style>
"""


def section(kicker: str, title: str, subtitle: str) -> None:
    st.html(f'<div class="eyebrow">{kicker}</div>')  # kicker is a literal UI label
    st.title(title)
    st.caption(subtitle)


def source_label(result: Balance) -> str:
    return "DEMO DATA" if result.demo else "USER DATA · unverified"


def metrics(result: Balance) -> None:
    for column, (label, value) in zip(st.columns(4), (
        ("Protein · wet basis", f"{result.protein_pct:.2f}%"),
        ("Fat · wet basis", f"{result.fat_pct:.2f}%"),
        ("Total solids · wet basis", f"{result.solids_pct:.2f}%"),
        ("Ingredient cost / kg", f"{result.cost_per_kg:,.2f} CU"),
    ), strict=True):
        column.metric(label, value, border=True)


def composition(formula: Formulation, result: Balance) -> None:
    rows = [row for row in result.contributions if row.mass_kg > 0]
    labels = [r.item.ingredient.name for r in rows]
    figure = go.Figure(go.Pie(
        labels=labels, values=[r.mass_kg for r in rows], sort=False, hole=.72,
        textinfo="none", customdata=[r.item.ingredient.ingredient_id for r in rows],
        hovertemplate="%{label} (%{customdata})<br>%{value:.3f} kg · %{percent}<extra></extra>",
        marker={"colors": [CHART_COLORS[i % len(CHART_COLORS)] for i in range(len(rows))],
                "line": {"color": "white", "width": 2}},
    ))
    figure.update_layout(
        height=270, margin={"t": 12, "b": 4, "l": 12, "r": 12},
        paper_bgcolor="rgba(0,0,0,0)", legend={"orientation": "h", "x": 0, "y": -.02, "font": {"size": 11}},
        font={"color": "#15243C"},
        annotations=[{"text": f"<b>{result.total_kg:,.2f}</b> kg", "x": .5, "y": .5,
                      "showarrow": False, "font": {"size": 17}}],
    )
    st.plotly_chart(figure, width="stretch", config={"displayModeBar": False}, theme=None)
    st.caption(f"{result.total_pct:.6f}% entered · {formula.batch_kg:,.3f} kg requested")


def target_table(result: Balance) -> None:
    if not result.targets:
        st.info("No composition targets are enabled for this formula.")
        return
    for entry in result.targets:
        target = entry.target
        label = METRICS[target.metric]
        cols = st.columns([1.55, 1, 1.55])
        cols[0].markdown(f"**{label}**")
        cols[1].markdown(f"**{entry.actual_pct:.2f}%**")
        cols[2].caption("In range" if entry.within_range else "Outside range")
        st.caption(f"Target {target.minimum:g}–{target.maximum:g}%")
        st.text(target.source, help="User-entered source; not independently verified.", width="stretch")


def detailed_balance(result: Balance) -> None:
    st.dataframe(pd.DataFrame([
        {"Ingredient": row.item.ingredient.name, "ID": row.item.ingredient.ingredient_id,
         "Inclusion (%)": row.item.inclusion_pct, "Mass (kg)": row.mass_kg,
         "Protein (kg)": row.protein_kg, "Fat (kg)": row.fat_kg, "Solids (kg)": row.solids_kg,
         "Cost (CU)": row.cost, "Provenance": row.item.ingredient.data_label}
        for row in result.contributions
    ]), hide_index=True, width="stretch", column_config={col: st.column_config.NumberColumn(format="%.4f")
        for col in ("Inclusion (%)", "Mass (kg)", "Protein (kg)", "Fat (kg)", "Solids (kg)", "Cost (CU)")})
    st.caption(f"Totals: {result.total_kg:,.4f} kg · {result.protein_kg:,.4f} kg protein · "
               f"{result.fat_kg:,.4f} kg fat · {result.solids_kg:,.4f} kg solids · "
               f"{result.moisture_pct:.4f}% moisture · {result.cost:,.2f} CU · mass difference {result.closure_kg:+.3g} kg")
