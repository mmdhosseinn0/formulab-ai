"""Manual formulation editor. Drafts are session-local; saved revisions use SQLite."""

from math import fsum

import streamlit as st

from core.formulation import METRICS, PRODUCT, FormulaItem, Formulation, Target, calculate
from core.ingredients import Ingredient
from database.demo_formula import example_formula
from database.repository import Repository
from ui.presentation import detailed_balance, metrics, section, source_label, target_table

PREFIX = "formula-draft:"
ROWS = "formula-materials"


def _key(field: str) -> str:
    return PREFIX + field


def keep_draft() -> None:
    """Keep keyed draft inputs when navigating to another workspace view."""
    for key in tuple(st.session_state):
        if key.startswith(PREFIX):
            st.session_state[key] = st.session_state[key]


def _reset(formula: Formulation | None) -> None:
    for key in tuple(st.session_state):
        if key.startswith(PREFIX):
            del st.session_state[key]
    st.session_state[ROWS] = {row.ingredient.ingredient_id: row.ingredient for row in formula.items} if formula else {}
    st.session_state[_key("name")] = formula.name if formula else "Untitled formulation"
    st.session_state[_key("batch")] = formula.batch_kg if formula else 1000.0
    if formula:
        for row in formula.items:
            key = row.ingredient.ingredient_id
            for field, value in (("inclusion", row.inclusion_pct), ("min", row.minimum), ("max", row.maximum),
                                 ("lock", row.lock_pct), ("source", "" if row.source == row.ingredient.source else row.source)):
                st.session_state[_key(f"{key}:{field}")] = value
        for target in formula.targets:
            for field, value in (("enabled", True), ("min", target.minimum), ("max", target.maximum), ("source", target.source)):
                st.session_state[_key(f"target:{target.metric}:{field}")] = value


def _remove(ingredient_id: str) -> None:
    if st.session_state.get(_key(f"{ingredient_id}:lock")) is not None:
        return
    del st.session_state[ROWS][ingredient_id]
    stem = _key(ingredient_id + ":")
    for key in tuple(st.session_state):
        if key.startswith(stem):
            del st.session_state[key]


def _toggle_lock(ingredient_id: str) -> None:
    lock_key = _key(f"{ingredient_id}:lock")
    inclusion_key = _key(f"{ingredient_id}:inclusion")
    if st.session_state.get(lock_key) is None:
        st.session_state[lock_key] = st.session_state[inclusion_key]
    else:
        st.session_state[lock_key] = None


def _material_row(ingredient_id: str, item: Ingredient) -> dict:
    stem = f"{ingredient_id}:"
    lock = st.session_state.get(_key(stem + "lock"))
    with st.container(border=True):
        name_col, lock_col, remove_col = st.columns([3, 1, 1])
        name_col.text(f"{item.name} · {ingredient_id}")
        name_col.caption(f"{item.data_label} · inherited inclusion {item.min_usage_pct:g}–{item.max_usage_pct:g}%")
        lock_col.button("Unlock" if lock is not None else "Lock", key=f"button-lock:{ingredient_id}",
                        on_click=_toggle_lock, args=(ingredient_id,), width="stretch")
        remove_col.button("Remove", key=f"button-remove:{ingredient_id}", disabled=lock is not None,
                          on_click=_remove, args=(ingredient_id,), width="stretch")
        if lock is not None:
            # The widget key has persistent state; don't allow it to drift from the lock reference.
            st.session_state[_key(stem + "inclusion")] = lock
        x, low, high = st.columns(3)
        inclusion = _percent(x, "Inclusion (%)", stem + "inclusion", item.min_usage_pct, disabled=lock is not None)
        minimum = _percent(low, "Minimum (%)", stem + "min", item.min_usage_pct)
        maximum = _percent(high, "Maximum (%)", stem + "max", item.max_usage_pct)
        with st.expander("Constraint source and ingredient snapshot"):
            st.text(f"Catalog source: {item.source}", width="stretch")
            source = st.text_input("Bound / lock reference", key=_key(stem + "source"), max_chars=300,
                                   placeholder="Optional document or R&D reference")
    if not source.strip():
        custom_limits = (minimum, maximum) != (item.min_usage_pct, item.max_usage_pct)
        source = "User-entered constraint — no external reference" if custom_limits or lock is not None else item.source
    return dict(ingredient=item, inclusion_pct=inclusion, minimum=minimum, maximum=maximum, lock_pct=lock, source=source)


def _percent(column, label: str, field: str, default: float, *, disabled: bool = False) -> float | None:
    key = _key(field)
    st.session_state.setdefault(key, default)
    return column.number_input(label, min_value=0.0, max_value=100.0, step=.01, format="%.7f", key=key, disabled=disabled)


def _targets() -> list[dict]:
    targets = []
    with st.expander("Target ranges & references", expanded=True):
        st.caption("Optional, inclusive ranges (% wet basis). Targets are checked, not solved. Enter a reference for each enabled target.")
        for metric, label in METRICS.items():
            stem = f"target:{metric}:"
            enabled = st.checkbox(f"Check {label.lower()} target", key=_key(stem + "enabled"))
            if enabled:
                c1, c2, c3 = st.columns([1, 1, 2])
                low = _percent(c1, f"{label} minimum (%)", stem + "min", 0.0)
                high = _percent(c2, f"{label} maximum (%)", stem + "max", 100.0)
                source = c3.text_input(f"{label} target source", key=_key(stem + "source"), max_chars=300)
                targets.append(dict(metric=metric, minimum=low, maximum=high, source=source))
    return targets


def render(repo: Repository) -> None:
    section("02 / FORMULATION", "Formulation designer", "Set the batch, enter the blend on a wet basis, and check mass closure and composition against your targets.")
    if ROWS not in st.session_state:
        _reset(example_formula())
    revisions = {r.id: r for r in repo.revisions()}
    actions = st.columns([1, 1, 2, 1], vertical_alignment="bottom")
    actions[0].button("New draft", on_click=_reset, args=(None,), width="stretch")
    actions[1].button("Load demo", on_click=_reset, args=(example_formula(),), width="stretch")
    selected = actions[2].selectbox("Saved revision", list(revisions), index=None,
                                    format_func=lambda key: revisions[key].label, placeholder="Choose a saved formulation")
    if actions[3].button("Open revision", disabled=selected is None, width="stretch"):
        # Reset before rendering any draft widget, on a clean rerun.
        st.session_state["open-formula"] = selected
        st.rerun()
    if revision_id := st.session_state.pop("open-formula", None):
        _reset(repo.load(revision_id))
        st.success(f"Opened {revisions[revision_id].label} using the saved ingredient specifications.")
    if message := st.session_state.pop("formula-message", None):
        st.success(message)
    identity = st.columns([2, 1, 1])
    name = identity[0].text_input("Formulation name", key=_key("name"), max_chars=100)
    batch_kg = identity[1].number_input("Batch size (kg)", min_value=0.0, step=1.0, format="%.6f", key=_key("batch"))
    identity[2].caption("Active product")
    identity[2].text(PRODUCT)
    st.subheader("Ingredients")
    materials = st.session_state[ROWS]
    live = {i.ingredient_id: i for i in repo.ingredients() if i.ingredient_id not in materials}
    add_select, add_action = st.columns([3, 1], vertical_alignment="bottom")
    chosen = add_select.selectbox("Add from catalog", list(live), index=None,
                                  format_func=lambda key: f"{live[key].name} · {key} · {live[key].data_label}")
    if add_action.button("Add to blend", disabled=chosen is None, width="stretch") and chosen is not None:
        materials[chosen] = live[chosen]
        st.rerun()
    rows = [_material_row(key, item) for key, item in materials.items()]
    values = [row["inclusion_pct"] for row in rows]
    if all(value is not None for value in values):
        total_pct = fsum(values)
        st.caption(f"Entered: {total_pct:.7f}% · remaining to 100%: {100 - total_pct:+.7f} percentage points")
    targets = _targets()
    st.divider()
    st.subheader("Calculated results")
    if not rows:
        st.info("Add an ingredient to start calculating.")
        return
    try:
        formula = Formulation(name, batch_kg, tuple(FormulaItem(**row) for row in rows),
                              tuple(Target(**target) for target in targets))
        result = calculate(formula)
    except ValueError as exc:
        st.warning("Correct the draft before saving.")
        st.text(str(exc), width="stretch")
        return
    st.caption(f"{source_label(result)} · mass balance closed · as-mixed, not a prediction")
    metrics(result)
    detailed_balance(result)
    with st.expander("Target checks", expanded=bool(result.targets)):
        target_table(result)
    if any(not target.within_range for target in result.targets):
        st.warning("One or more composition targets were missed. This balanced formulation can still be saved for comparison.")
    if st.button("Save formulation revision", type="primary"):
        revision = repo.save(formula)
        st.session_state["formula-message"] = f"Saved {revision.label}. The dashboard now uses this revision."
        st.rerun()
