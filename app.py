"""VAIDH application shell; AI capabilities are intentionally not wired yet."""
import streamlit as st
from config.logging_config import configure_logging
from config.settings import Settings
from frontend.components.layout import render_shell
from frontend.navigation import PAGES
from frontend.pages import dashboard, document_intelligence, legal_research, system, workspaces, evidence_analysis, meeting_intelligence

def main() -> None:
    settings = Settings.from_env()
    logger = configure_logging(settings.log_level)
    st.set_page_config(page_title="VAIDH | Legal Intelligence", page_icon="§", layout="wide", initial_sidebar_state="expanded")
    render_shell()
    selected = st.sidebar.radio("Workspace", PAGES, label_visibility="collapsed")
    if selected == "Dashboard":
        dashboard.render()
    elif selected == "Document Intelligence":
        document_intelligence.render(settings)
    elif selected == "Legal Research":
        legal_research.render()
    elif selected == "System & Performance":
        system.render(settings)
        logger.info("system_status_viewed")
    elif selected == "Evidence Analysis":
        evidence_analysis.render(settings)
    elif selected == "Meeting Intelligence":
        meeting_intelligence.render(settings)
    else:
        workspaces.render(selected)

if __name__ == "__main__":
    main()
