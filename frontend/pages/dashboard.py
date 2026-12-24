"""Dashboard page for the local application foundation."""
import streamlit as st
from frontend.components.layout import page_header

def render() -> None:
    page_header("Workspace overview", "A clearer view of the record.", "One local workspace for documents, legal research and matter evidence.")
    st.info("Foundation build: AI processing is not connected yet. No search, OCR, claim decision, or meeting prediction is being produced.")
    columns = st.columns(3)
    cards = (("Document intelligence", "Version-aware files and source locations"), ("Legal research", "Public records, ranked passages and citations"), ("Evidence review", "Compare statements against cited sources"))
    for column, (title, body) in zip(columns, cards):
        with column:
            st.markdown(f"<div class='vaidh-panel'><b>{title}</b><p class='vaidh-muted'>{body}</p><small>Not configured</small></div>", unsafe_allow_html=True)
    st.subheader("Workspace principles")
    st.write("Public legal records are shared. Matter evidence and derived outputs remain scoped to their client. Future results must retain source links and make missing information visible.")
