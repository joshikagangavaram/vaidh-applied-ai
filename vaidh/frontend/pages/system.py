"""Runtime and performance status page."""
import streamlit as st
from config.settings import Settings
from frontend.components.layout import page_header
from services.health import get_health

def render(settings: Settings) -> None:
    page_header("Runtime", "System & performance", "Local runtime status and configuration. Model readiness is separate from application health.")
    report = get_health(settings).to_dict()
    first, second, third = st.columns(3)
    first.metric("Python", report["python_version"])
    second.metric("Platform", report["platform"])
    third.metric("Disk available", f"{report['disk_free_bytes'] / (1024 ** 3):.1f} GiB")
    st.write("Data directory:", "Available" if report["data_directory_exists"] else "Not created")
    st.subheader("AI module readiness")
    st.json(report["ai_modules"])
    st.caption("No model is loaded; AI features are not operational.")
