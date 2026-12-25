"""Meeting Intelligence workspace."""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from config.settings import Settings
from frontend.components.layout import page_header
from core.meeting_intelligence.minutes import generate_minutes


ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "artifacts" / "task4_meeting_intelligence" / "transformer"
INITIAL_REPORT = ARTIFACTS / "initial_evaluation.json"
FINAL_REPORT = ARTIFACTS / "final_public_evaluation.json"
TRAINING_LOG = ARTIFACTS / "training_log.json"


def load_json(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"Required Task 4 artifact not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def render(settings: Settings | None = None) -> None:
    page_header(
        "TASK 4 · MEETING INTELLIGENCE",
        "Meeting Intelligence",
        "Fine-tuned 12-role meeting classification, evaluation and source-linked minutes.",
    )

    matter_scope = st.selectbox(
        "Matter workspace",
        ["Client A", "Client B"],
        key="meeting_matter_scope",
    )

    if matter_scope == "Client B":
        st.info(
            "No Client B meeting transcript or minutes are configured. "
            "Client A meeting data and generated outputs are unavailable "
            "in this workspace."
        )
        return

    try:
        result = generate_minutes()
        initial = load_json(INITIAL_REPORT)
        final = load_json(FINAL_REPORT)
        training = load_json(TRAINING_LOG)
    except (FileNotFoundError, ValueError, OSError, KeyError) as exc:
        st.error(f"Meeting Intelligence could not load: {exc}")
        st.stop()

    st.subheader("Model evaluation")

    initial_metrics = initial.get("metrics", initial)
    final_metrics = final.get("metrics", final)

    initial_accuracy = initial_metrics.get("accuracy", 0)
    initial_f1 = initial_metrics.get("macro_f1", 0)
    final_accuracy = final_metrics.get("accuracy", 0)
    final_f1 = final_metrics.get("macro_f1", 0)

    st.caption(
        "Both models were evaluated on the same 337 held-out public evaluation spans. "
        "The initial model uses a pretrained DistilBERT encoder with a newly "
        "initialized 12-label classification head."
    )

    first, second = st.columns(2)
    with first:
        st.markdown("**Initial model**")
        st.metric("Accuracy", f"{initial_accuracy:.2%}")
        st.metric("Macro-F1", f"{initial_f1:.4f}")
    with second:
        st.markdown("**Fine-tuned DistilBERT**")
        st.metric(
            "Accuracy",
            f"{final_accuracy:.2%}",
            delta=f"{final_accuracy - initial_accuracy:+.2%}",
        )
        st.metric(
            "Macro-F1",
            f"{final_f1:.4f}",
            delta=f"{final_f1 - initial_f1:+.4f}",
        )

    st.subheader("Fine-tuning progress")
    epochs = training
    if isinstance(epochs, list) and epochs:
        st.dataframe(epochs, use_container_width=True, hide_index=True)
    else:
        st.json(training)

    st.subheader("Per-class public evaluation")

    per_class = final.get("per_class", final.get("classification_report", {}))
    rows = []

    if isinstance(per_class, dict):
        for label, values in per_class.items():
            if isinstance(values, dict) and ("f1-score" in values or "f1" in values):
                rows.append({
                    "Role": label,
                    "Precision": values.get("precision", 0),
                    "Recall": values.get("recall", 0),
                    "F1": values.get("f1-score", values.get("f1", 0)),
                    "Support": values.get("support", values.get("count", 0)),
                })

    if rows:
        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Precision": st.column_config.NumberColumn(format="%.3f"),
                "Recall": st.column_config.NumberColumn(format="%.3f"),
                "F1": st.column_config.NumberColumn(format="%.3f"),
            },
        )
    else:
        st.warning(
            "Per-class metrics were not found in the expected JSON structure. "
            "The raw evaluation artifact is shown below."
        )
        st.json(final)

    st.subheader("Client A · Generated meeting minutes")
    st.write(f"Meeting date: {result['meeting_date']}")
    st.write(f"Source: `{Path(result['source_file']).name}`")
    st.caption(
        f"Model: {result['model']} · "
        f"{result['turn_count']} turns · "
        f"{result['sentence_count']} sentence segments"
    )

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
        with st.expander(
            f"{title} ({len(items)})",
            expanded=key in {"DECISION", "ACTION_ITEM"},
        ):
            if not items:
                st.caption("No statements classified in this section.")
            for item in items:
                st.markdown(f"**[{item['turn_id']}] {item['speaker']}**")
                st.write(item["text"])
                details = (
                    f"Source: {item['source_file']} · "
                    f"Character offsets: {item['offset_start']}–{item['offset_end']} · "
                    f"Prediction: {item['model_prediction']} · "
                    f"Confidence: {item['model_confidence']:.1%}"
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

    st.download_button(
        "Download public evaluation (JSON)",
        data=json.dumps(final, indent=2),
        file_name="task4_public_evaluation.json",
        mime="application/json",
    )
