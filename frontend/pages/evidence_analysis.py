
"""Source-grounded evidence comparison and claim checking."""
from __future__ import annotations

import streamlit as st

from config.settings import Settings
from core.evidence_analysis.extractor import extract_client_a_payment_evidence
from core.evidence_analysis.claim_checker import evaluate_claim_checks
from frontend.components.layout import page_header


def _format_value(item: dict) -> str:
    value = item.get("value")
    if value is None:
        return "Not stated in this document"
    if isinstance(value, int):
        return f"INR {value:,.0f}"
    if item.get("status") == "missing":
        return "Not stated in this document"
    return str(value).replace("_", " ").capitalize()


def _show_evidence(label: str, evidence: dict | None) -> None:
    if not evidence:
        st.caption(f"{label}: No source reference available.")
        return

    with st.expander(f"View source: {label}"):
        st.write(f"**Source file:** `{evidence['source_file']}`")
        st.write(f"**Document ID:** `{evidence['document_id']}`")
        st.write(f"**Version:** {evidence['version_id']}")
        st.write(f"**PDF page:** {evidence['page']}")
        st.write(
            f"**Page-text offsets:** "
            f"{evidence['offset_start']}–{evidence['offset_end']}"
        )
        st.info(evidence["exact_text"])


def _render_comparison(data: dict) -> None:
    st.subheader("Payment evidence comparison")
    st.caption(
        "These values represent statements made in the source documents. "
        "They are not independent verification of payment."
    )

    for field in data["fields"]:
        petition = field["petition"]
        response = field["response_v1"]

        with st.container(border=True):
            st.markdown(f"**{field['field'].replace('_', ' ').title()}**")
            left, right = st.columns(2)

            with left:
                st.markdown("**Petition · v1**")
                st.write(_format_value(petition))
                _show_evidence(
                    "Petition",
                    petition.get("evidence"),
                )

            with right:
                st.markdown("**Response · v1**")
                st.write(_format_value(response))
                _show_evidence(
                    "Response v1",
                    response.get("evidence"),
                )

            st.warning(
                field["comparison"].replace("_", " ").capitalize()
            )


def _render_revision(data: dict) -> None:
    revision = data["revision_check"]

    st.subheader("Document revision tracking")
    st.write(
        "The corrected response changes the payment date asserted "
        "in the original response."
    )

    old, new = st.columns(2)
    with old:
        st.metric("Original response · v1", "28 March 2026")
    with new:
        st.metric("Corrected response · v2", "30 March 2026")

    _show_evidence("Corrected response v2", revision["evidence"])
    st.warning(revision["note"])


def _render_claim_checker() -> None:
    st.subheader("Claim checker")
    st.caption(
        "Each prediction uses the claim and its cited evidence. "
        "The expected assessment label is used only after prediction "
        "to calculate evaluation metrics."
    )

    if st.button("Run all claim checks", type="primary"):
        st.session_state["evidence_claim_results"] = (
            evaluate_claim_checks()
        )

    result = st.session_state.get("evidence_claim_results")
    if not result:
        st.info("Run the checker to evaluate the nine supplied cases.")
        return

    if result["reference_status_used_for_prediction"]:
        st.error("Evaluation leakage detected. Do not trust these metrics.")
        return

    a, b, c, d = st.columns(4)
    a.metric("Cases evaluated", result["total"])
    b.metric("Correct decisions", result["correct"])
    c.metric("Accuracy", f"{result['accuracy']:.1%}")
    d.metric(
        "False-acceptance rate",
        f"{result['false_acceptance_rate']:.1%}",
    )

    st.markdown("**Predicted decision counts**")
    for decision, count in result["decision_counts"].items():
        st.write(f"- `{decision}`: {count}")

    st.markdown("**Individual claim results**")
    for item in result["results"]:
        status = "Correct" if item["correct"] else "Mismatch"
        with st.expander(
            f"{item['claim_id']} · {status} · "
            f"{item['predicted_decision']}"
        ):
            st.write("**Claim**")
            st.write(item["claim"])
            st.write("**Predicted decision**")
            st.code(item["predicted_decision"])
            st.write("**Reason**")
            st.write(item["reason"])
            st.write("**Expected decision (evaluation only)**")
            st.code(item["expected_decision"])

    if result["errors"]:
        st.error(f"{len(result['errors'])} evaluation mismatch(es).")
    else:
        st.success("All supplied assessment cases matched their expected labels.")

    st.caption(result["limitation"])


def render(settings: Settings | None = None) -> None:
    page_header(
        "TASK 4 · EVIDENCE ANALYSIS",
        "Evidence Analysis",
        "Compare source documents, inspect exact evidence, track revisions, "
        "and evaluate claims within matter boundaries.",
    )

    matter_scope = st.selectbox(
        "Matter workspace",
        ["Client A", "Client B"],
        key="evidence_matter_scope",
    )

    if matter_scope == "Client B":
        st.info(
            "Client B workspace: no Client B evidence-comparison dataset "
            "or claim-check cases are configured. Client A evidence and "
            "claim results are unavailable in this workspace."
        )
        return

    try:
        data = extract_client_a_payment_evidence()
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.error(f"Evidence extraction could not be completed: {exc}")
        st.stop()

    st.markdown("### Matter A")
    st.write(
        "Active comparison: petition against response v1. "
        "The corrected response v2 is shown separately as a revision."
    )

    _render_comparison(data)
    st.divider()
    _render_revision(data)
    st.divider()
    _render_claim_checker()

    st.divider()
    st.caption(
        "Scope: Matter A source documents and supplied assessment cases. "
        "Party statements are not proof of payment or court findings."
    )
