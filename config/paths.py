"""Shared paths for repository supplied resources."""
from __future__ import annotations

import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def student_pack_root() -> Path:
    """Return the supplied pack location, honoring an optional local override."""
    override = os.getenv("VAIDH_STUDENT_PACK_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return PROJECT_ROOT / "student_pack" / "Applied_AI_Student_Pack"
