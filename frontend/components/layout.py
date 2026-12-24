"""Reusable Streamlit visual shell."""
import streamlit as st
CSS="""<style>:root{--ink:#1c2d35;--muted:#65757b;--teal:#176b68;--line:#dce5e3;--paper:#f5f7f5}.stApp{background:var(--paper);color:var(--ink)}.block-container{max-width:1180px;padding-top:2rem;padding-bottom:3rem}h1,h2,h3{color:var(--ink);letter-spacing:-.025em}[data-testid="stSidebar"]{background:#edf2f0;border-right:1px solid var(--line)}.vaidh-kicker{color:var(--teal);font-size:.76rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase}.vaidh-panel{background:white;border:1px solid var(--line);border-radius:14px;padding:1.1rem 1.2rem;min-height:118px}.vaidh-muted{color:var(--muted)}</style>"""
def render_shell():
    st.markdown(CSS,unsafe_allow_html=True)
    with st.sidebar:
        st.markdown("<div class='vaidh-kicker'>Legal intelligence</div>",unsafe_allow_html=True); st.title("VAIDH"); st.caption("Local workspace · foundation build")
def page_header(section,title,subtitle):
    st.markdown(f"<div class='vaidh-kicker'>{section}</div>",unsafe_allow_html=True); st.title(title); st.markdown(f"<p class='vaidh-muted'>{subtitle}</p>",unsafe_allow_html=True)
