"""Meeting Intelligence workspace."""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from config.settings import Settings
from frontend.components.layout import page_header
from core.meeting_intelligence.minutes import generate_minutes


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "artifacts" / "task4_meeting_intelligence" / "evaluation_report.json"


def render(settings: Settings | None = None) -> None:
    page_header(
        "TASK 4 · MEETING INTELLIGENCE",
        "Meeting Intelligence",
        "Classify meeting statements and generate source-linked minutes.",
    )

    try:
        result = generate_minutes()
        report = json.loads(REPORT.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.error(f"Meeting Intelligence could not load: {exc}")
        st.stop()

    metrics = report["models"]["baseline"]["development"]
    public = report["models"]["baseline"]["public_evaluation"]

    a, b, c, d = st.columns(4)
    a.metric("Transcript turns", result["turn_count"])
    b.metric("Sentence segments", result["sentence_count"])
    c.metric("Development macro-F1", f"{metrics['macro_f1']:.1%}")
    d.metric("Public macro-F1", f"{public['macro_f1']:.1%}")

    st.caption(
        "Selected model: baseline · Selection: development macro-F1. "
        "Public evaluation was not used for training or model selection."
    )

    st.subheader(result["meeting_title"])
    st.write(f"Meeting date: {result['meeting_date']}")
    st.write(f"Source: `{Path(result['source_file']).name}`")

    labels = {
        "DECISION": "Decisions",
        "ACTION_ITEM": "Action items",
        "RECOMMENDATION": "Proposals and recommendations",
        "RISK": "Risks and limitations",
        "DOCUMENT_STATUS": "Document status",
        "OPEN_QUESTION": "Open questions",
        "OTHER_RELEVANT_STATEMENTS": "Other relevant statements",
    }

    for key, title in labels.items():
        items = result["sections"][key]
        with st.expander(f"{title} ({len(items)})", expanded=key in {"DECISION", "ACTION_ITEM"}):
            if not items:
                st.caption("No statements classified in this section.")
            for item in items:
                st.markdown(f"**[{item['turn_id']}] {item['speaker']}**")
                st.write(item["text"])
                details = (
                    f"Source: {item['source_file']} · "
                    f"Character offsets: {item['offset_start']}–{item['offset_end']}"
                )
                if item["deadline_mentioned"]:
                    details += f" · Date mentioned: {item['deadline_mentioned']}"
                st.caption(details)

    st.subheader("Limitations")
    for limitation in result["limitations"]:
        st.write(f"- {limitation}")

    payload = json.dumps(result, indent=2, ensure_ascii=False)
    st.download_button(
        "Download meeting minutes (JSON)",
        data=payload,
        file_name="client_a_minutes.json",
        mime="application/json",
        type="primary",
    )
