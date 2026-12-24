"""Honest empty states for AI modules that are not implemented yet."""
import streamlit as st
from frontend.components.layout import page_header

PAGES = {
    "Document Intelligence": ("Matter files", "Inspect document versions, source locations and processing status."),
    "Legal Research": ("Research workspace", "Search the public legal library and inspect cited passages."),
    "Evidence Analysis": ("Evidence review", "Compare source-backed statements and review evidence support."),
    "Meeting Intelligence": ("Meeting workspace", "Review transcript spans, semantic roles and source-linked minutes."),
}

def render(name: str) -> None:
    section, subtitle = PAGES[name]
    page_header(section, name, subtitle)
    st.markdown("<div class='vaidh-panel'><b>Module boundary ready</b><p class='vaidh-muted'>The application shell and service contracts are in place. This capability is not operational yet; no result will be fabricated.</p></div>", unsafe_allow_html=True)
    st.caption("Source-backed processing will be added after the module is implemented and evaluated.")
