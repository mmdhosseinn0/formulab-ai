"""Search, compare, maintain and exchange the ingredient catalog."""

from dataclasses import asdict
from datetime import date

import pandas as pd
import streamlit as st

from catalog_exchange import export_csv, export_excel, parse_catalog
from core.ingredients import Ingredient
from database.repository import Repository
from ui.presentation import section

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _label(item: Ingredient) -> str:
    return f"{item.name} · {item.ingredient_id} · {item.data_label}"


def _detail(item: Ingredient) -> dict:
    return {
        "Name": item.name, "Category": item.category, "Data label": item.data_label,
        "Protein (%)": item.protein_pct, "Fat (%)": item.fat_pct,
        "Moisture (%)": item.moisture_pct, "Ash (%)": item.ash_pct,
        "Carbohydrate (%)": item.carbohydrate_pct, "Carbohydrate method": item.carbohydrate_method,
        "Declared solids (%)": item.solids_pct, "Solids used (%)": item.effective_solids_pct,
        "Price (CU/kg)": item.price_per_kg, "Minimum usage (%)": item.min_usage_pct,
        "Maximum usage (%)": item.max_usage_pct, "Supplier": item.supplier,
        "Batch number": item.batch_number, "Data source": item.source,
        "Last updated": item.last_updated, "Technical notes": item.notes,
    }


def _form(repo: Repository, item: Ingredient | None) -> None:
    data = asdict(item) if item else {}
    key = f"catalog-edit:{item.ingredient_id}" if item else "catalog-add"
    with st.form(key):
        identity = st.columns(3)
        ingredient_id = identity[0].text_input("Ingredient ID", data.get("ingredient_id", ""), max_chars=40, disabled=item is not None)
        name = identity[1].text_input("Ingredient name", data.get("name", ""), max_chars=100)
        category = identity[2].text_input("Category", data.get("category", ""), max_chars=60)
        method = st.selectbox("Carbohydrate method", ["by_difference", "direct"],
                              index=int(data.get("carbohydrate_method") == "direct"),
                              format_func=lambda value: "By difference" if value == "by_difference" else "Direct analysis")
        st.caption("Composition · wet-basis mass %. For direct analysis, enter measured carbohydrate; for by difference, leave it blank unless checking a declared value.")
        values = {}
        specs = [("protein_pct", "Protein (%)"), ("fat_pct", "Fat (%)"), ("moisture_pct", "Moisture (%)"),
                 ("ash_pct", "Ash (%)"), ("solids_pct", "Declared solids (%)"), ("carbohydrate_pct", "Carbohydrate (%)")]
        for start in range(0, len(specs), 3):
            for col, (field, label) in zip(st.columns(3), specs[start:start + 3], strict=True):
                initial = data.get(field, 0.0) if field != "carbohydrate_pct" else (
                    data.get(field) if data.get("carbohydrate_method") == "direct" else None)
                values[field] = col.number_input(label, 0.0, 100.0, initial, step=.01, format="%.4f")
        c1, c2, c3 = st.columns(3)
        price = c1.number_input("Price (CU/kg)", min_value=0.0, value=data.get("price_per_kg", 0.0), step=.01, format="%.4f")
        low = c2.number_input("Minimum usage (%)", 0.0, 100.0, data.get("min_usage_pct", 0.0), step=.01, format="%.4f")
        high = c3.number_input("Maximum usage (%)", 0.0, 100.0, data.get("max_usage_pct", 100.0), step=.01, format="%.4f")
        c1, c2, c3 = st.columns(3)
        supplier = c1.text_input("Supplier", data.get("supplier", ""), max_chars=120)
        batch_number = c2.text_input("Batch number", data.get("batch_number", ""), max_chars=80)
        updated = c3.text_input("Last updated (YYYY-MM-DD)", data.get("last_updated", date.today().isoformat()), max_chars=10)
        source = st.text_input("Data source", data.get("source", ""), max_chars=300, placeholder="Supplier spec, test method, document or reference")
        notes = st.text_area("Technical notes", data.get("notes", ""), max_chars=1000)
        demo = st.checkbox("Mark as DEMO DATA", value=data.get("demo", False), disabled=data.get("demo", False))
        if st.form_submit_button("Save changes" if item else "Add ingredient", type="primary"):
            values.setdefault("carbohydrate_pct", None)
            material = Ingredient(ingredient_id=ingredient_id, name=name, category=category,
                                  price_per_kg=price, supplier=supplier, batch_number=batch_number,
                                  source=source, last_updated=updated, min_usage_pct=low, max_usage_pct=high,
                                  notes=notes, carbohydrate_method=method, demo=demo, **values)
            if item:
                repo.update_ingredient(material)
            else:
                repo.add_ingredient(material)
            st.session_state["catalog-message"] = f"Saved {material.ingredient_id} to the catalog."
            st.rerun()


def render(repo: Repository) -> None:
    section("01 / MATERIALS", "Ingredient library", "Search and maintain wet-basis material specifications, provenance and pricing.")
    if message := st.session_state.pop("catalog-message", None):
        st.success(message)
    items = repo.ingredients()
    by_id = {item.ingredient_id: item for item in items}
    view = st.radio("Catalog view", ["Browse & compare", "Add / edit", "Import / export"], horizontal=True)
    if view == "Browse & compare":
        search, filter_col = st.columns([2, 1])
        query = search.text_input("Search ingredients", placeholder="Name, ID, supplier or batch").strip().casefold()
        categories = filter_col.multiselect("Categories", sorted({item.category for item in items}))
        filtered = [i for i in items if (not categories or i.category in categories) and
                    any(query in v.casefold() for v in (i.name, i.ingredient_id, i.supplier, i.batch_number))]
        st.caption(f"Showing {len(filtered)} of {len(items)} materials · DEMO DATA is illustrative; USER DATA is not independently verified.")
        if filtered:
            st.dataframe(pd.DataFrame([{
                "ID": i.ingredient_id, "Ingredient": i.name, "Category": i.category, "Protein (%)": i.protein_pct,
                "Fat (%)": i.fat_pct, "Solids used (%)": i.effective_solids_pct, "Price (CU/kg)": i.price_per_kg, "Provenance": i.data_label,
            } for i in filtered]), hide_index=True, width="stretch")
        else:
            st.info("No ingredients match these filters.")
        compare = st.multiselect("Select ingredients to compare", list(by_id), format_func=lambda k: _label(by_id[k]), max_selections=4)
        if compare:
            st.dataframe(pd.DataFrame({key: {field: str(value) for field, value in _detail(by_id[key]).items()}
                                       for key in compare}), width="stretch")
    elif view == "Add / edit":
        selected = st.selectbox("Catalog record", [None, *by_id], format_func=lambda key: _label(by_id[key]) if key else "Add a new ingredient")
        item = by_id.get(selected)
        with st.container(border=True):
            _form(repo, item)
        if item:
            with st.expander("Remove this catalog record"):
                st.caption("Saved formulation revisions retain their original ingredient snapshot.")
                confirmed = st.checkbox("Confirm deletion", key=f"catalog-confirm:{item.ingredient_id}")
                if st.button("Delete ingredient", disabled=not confirmed):
                    repo.delete_ingredient(item.ingredient_id)
                    st.session_state["catalog-message"] = f"Deleted {item.ingredient_id}."
                    st.rerun()
    else:
        c1, c2 = st.columns(2)
        c1.download_button("Download catalog CSV", export_csv(items), "ingredients.csv", "text/csv")
        c2.download_button("Download catalog Excel", export_excel(items), "ingredients.xlsx", XLSX_MIME)
        st.download_button("Download empty CSV template", export_csv([]), "ingredient-template.csv", "text/csv")
        st.caption("Keep the template headers. Use wet-basis percentages, a common currency, literal values and true/false for the demo field.")
        upload = st.file_uploader("Upload catalog", type=["csv", "xlsx"])
        replace = st.checkbox("Update existing IDs from this file")
        if st.button("Validate and import", type="primary", disabled=upload is None) and upload is not None:
            imported = parse_catalog(upload.name, upload.getvalue())
            repo.import_ingredients(imported, replace_existing=replace)
            st.session_state["catalog-message"] = f"Imported {len(imported)} ingredients."
            st.rerun()
