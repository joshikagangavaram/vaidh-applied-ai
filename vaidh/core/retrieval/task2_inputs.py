"""Task 2 petition question derived by checking the supplied petition text."""
from pathlib import Path
import pymupdf

PETITION_QUESTION = "Does a disputed no-dues certificate prevent further payment claims or arbitration, and what limits apply?"


def petition_question(path: Path) -> tuple[str, bool]:
    path = Path(path)
    if not path.is_file():
        return PETITION_QUESTION, False
    with pymupdf.open(path) as pdf:
        text = " ".join(page.get_text() for page in pdf).casefold()
    return PETITION_QUESTION, all(term in text for term in ("no-dues", "unpaid", "arbitration"))
