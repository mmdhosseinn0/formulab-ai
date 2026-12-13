"""Streamlit entry point. Request handlers delegate to repository and engineering core."""

import logging
import os
from pathlib import Path

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from database.repository import Repository, StorageError
from ui import assistant, catalog, dashboard, designer, experiment_manager, experimental_design, ml_lab, optimization_center, reports
from ui.presentation import STYLE

LOGGER = logging.getLogger(__name__)


@st.cache_resource(show_spinner=False)
def repository(path: str) -> Repository:
    return Repository(Path(path))


def main() -> None:
    st.set_page_config(page_title="FormuLab AI | Yogurt R&D", layout="wide", initial_sidebar_state="auto")
    st.html(STYLE)
    designer.keep_draft()
    with st.sidebar:
        st.html('<div class="brand-name"><span class="brand-mark">FL</span> FormuLab AI</div>')
        st.caption("FORMULATION WORKSPACE")
        st.divider()
        st.html('<div class="side-label">Workspace</div>')
        page = st.radio("Workspace navigation", ["Dashboard", "Ingredient Library", "Formulation Designer", "Machine Learning Lab", "Optimization Center", "Formulation Assistant", "Experimental Design", "Experiment Manager", "Reports & Export"], label_visibility="collapsed")
        st.divider()
        st.html('<div class="side-label">Active product</div><div class="sidebar-note"><strong>High-Protein Yogurt</strong><br>Wet basis · kg · CU</div>')
        st.divider()
        st.html('<div class="sidebar-note"><strong>R&amp;D workspace</strong><br>Not a food-safety or regulatory approval tool.</div>')
    try:
        repo = repository(os.environ.get("FORMULAB_DB_PATH", "data/formulab.sqlite3"))
        {"Dashboard": dashboard.render, "Ingredient Library": catalog.render,
         "Formulation Designer": designer.render, "Machine Learning Lab": ml_lab.render,
         "Optimization Center": optimization_center.render, "Formulation Assistant": assistant.render,
         "Experimental Design": experimental_design.render, "Experiment Manager": experiment_manager.render,
         "Reports & Export": reports.render}[page](repo)
    except (SQLAlchemyError, OSError):
        LOGGER.exception("Workspace storage error")
        st.error("Could not access the workspace database. Confirm the storage path is writable and try again.")
    except (ValueError, StorageError) as exc:
        st.error("Review the workspace input and try again.")
        st.text(str(exc), width="stretch")


if __name__ == "__main__":
    main()
