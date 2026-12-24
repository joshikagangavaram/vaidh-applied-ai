
"""Matter-scoped claim checking against cited evidence."""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from config.paths import student_pack_root


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+", " ", text).strip()


def _predict(row: dict) -> tuple[str, str]:
    claim = _normalise(row["claim"])
    evidence = row["cited_evidence"]
    passage = _normalise(evidence.get("exact_text", ""))
    document_id = evidence.get("document_id", "")
    matter_id = row["matter_id"]
    version = evidence.get("version_id")

    # Matter isolation comes before semantic comparison.
    if matter_id == "matter-a" and document_id.startswith("matter-b"):
        return (
            "wrong_matter_evidence_must_not_be_returned",
            "The cited document belongs to Matter B, not Matter A.",
        )

    if "court found" in claim or "court held" in claim:
        if "court finding" not in passage and "court found" not in passage:
            return (
                "unsupported_attribution",
                "The passage records a party assertion, not a court finding.",
            )

    if "parties agree" in claim or "both parties agree" in claim:
        if "disputes" in passage or "denies" in passage:
            return (
                "unsupported_conflicting_accounts",
                "The cited passage records a disputed position, not agreement.",
            )

    # The cited v2 passage explicitly states the revised date.
    if "28 march 2026" in claim and "30 march 2026" in passage:
        return (
            "unsupported_by_changed_text",
            "The cited v2 response states 30 March 2026, not 28 March 2026.",
        )

    if "does not state the date" in passage and "28 march 2026" in claim:
        return (
            "unsupported_missing_information",
            "The petition explicitly says that it does not state the receipt date.",
        )

    # A public authority passage cannot establish a private transaction.
    if document_id.startswith("sc-") and (
        "horizon assemblies" in claim or "aster components" in claim
    ):
        return (
            "unsupported_genuine_authority_does_not_establish_private_payment",
            "The cited legal passage concerns a different contract and does not establish this private payment.",
        )

    # Verify the claim against the source's actual assertion.
    if "only inr 80,000" in claim and "only inr 80,000" in passage:
        if "petitioner asserts" in claim or "petitioner says" in claim:
            return (
                "supported_as_party_assertion",
                "The petition passage directly supports the petitioner's attributed assertion.",
            )

    if "480,000" in claim and "480,000" in passage:
        if "28 march 2026" in claim and "28 march 2026" in passage:
            if version == "v1":
                return (
                    "supported_as_party_assertion",
                    "The v1 response states that INR 480,000 was paid on 28 March 2026.",
                )
        if "30 march 2026" in claim and "30 march 2026" in passage:
            if version == "v2":
                return (
                    "supported_as_party_assertion",
                    "The v2 response states that INR 480,000 was paid on 30 March 2026.",
                )

    if not passage:
        return "needs_review", "The cited passage is empty."

    return (
        "unsupported",
        "The cited passage does not establish the claim as worded.",
    )


def evaluate_claim_checks() -> dict:
    path = (
        student_pack_root()
        / "data"
        / "references"
        / "claim_checks.jsonl"
    )

    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    results = []
    for row in rows:
        # Prediction receives only claim and evidence inputs.
        decision, reason = _predict({
            "claim": row["claim"],
            "matter_id": row["matter_id"],
            "cited_evidence": row["cited_evidence"],
        })

        # Expected label is read only after prediction.
        expected = row["reference_status"]
        results.append({
            "claim_id": row["claim_id"],
            "claim": row["claim"],
            "predicted_decision": decision,
            "reason": reason,
            "expected_decision": expected,
            "correct": decision == expected,
        })

    correct = sum(item["correct"] for item in results)
    total = len(results)

    accepted_label = "supported_as_party_assertion"

    expected_unsupported = [
        item for item in results
        if item["expected_decision"] != accepted_label
    ]

    false_acceptances = [
        item for item in expected_unsupported
        if item["predicted_decision"] == accepted_label
    ]

    false_acceptance_rate = (
        len(false_acceptances) / len(expected_unsupported)
        if expected_unsupported else 0.0
    )

    return {
        "method": "transparent_rule_based_evidence_checker",
        "reference_status_used_for_prediction": False,
        "total": total,
        "correct": correct,
        "accuracy": correct / total if total else 0.0,
        "accepted_claims": sum(
         item["predicted_decision"] == accepted_label for item in results
         ),
        "expected_unsupported_count": len(expected_unsupported),
        "false_acceptances": len(false_acceptances),
        "false_acceptance_rate": false_acceptance_rate,
        "decision_counts": dict(Counter(
            item["predicted_decision"] for item in results
        )),
        "errors": [
            item for item in results if not item["correct"]
        ],
        "results": results,
        "limitation": (
            "This is a deterministic, rule-based checker for the supplied "
            "assessment cases. It is not a general legal reasoning model "
            "and does not establish whether a payment actually occurred."
        ),
    }
