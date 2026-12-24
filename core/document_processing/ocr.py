"""Local Tesseract OCR adapter. Missing binaries/data are explicit errors."""
from __future__ import annotations

import math
import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Protocol

import pymupdf


class OcrError(RuntimeError):
    pass


class OcrUnavailableError(OcrError):
    pass


class OcrLanguageUnavailableError(OcrError):
    pass


class OcrProvider(Protocol):
    def recognize(self, page: pymupdf.Page, language: str) -> str: ...


@dataclass(slots=True)
class TesseractOcr:
    executable: str | None = None
    dpi: int = 250
    max_pixels: int = 20_000_000

    def _command(self) -> str:
        configured = self.executable or os.getenv("VAIDH_TESSERACT_CMD") or shutil.which("tesseract")
        if not configured:
            raise OcrUnavailableError("Tesseract OCR is not installed or not on PATH.")
        return configured

    def available_languages(self) -> set[str]:
        try:
            result = subprocess.run([self._command(), "--list-langs"], capture_output=True, text=True, timeout=15, check=True)
        except (OSError, subprocess.SubprocessError) as exc:
            raise OcrUnavailableError("Tesseract could not be started.") from exc
        return {line.strip() for line in result.stdout.splitlines() if line.strip() and not line.lower().startswith("list of")}

    def recognize(self, page: pymupdf.Page, language: str) -> str:
        command = self._command()
        required = {part.strip() for part in language.split("+") if part.strip()}
        missing = required - self.available_languages()
        if missing:
            raise OcrLanguageUnavailableError(f"Tesseract language data unavailable: {', '.join(sorted(missing))}.")
        scale = self.dpi / 72
        pixel_count = page.rect.width * scale * page.rect.height * scale
        if pixel_count > self.max_pixels:
            scale *= math.sqrt(self.max_pixels / pixel_count)
        image = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes("png")
        try:
            result = subprocess.run([command, "stdin", "stdout", "-l", language, "--oem", "1", "--psm", "3"], input=image, capture_output=True, timeout=120, check=True)
        except (OSError, subprocess.SubprocessError) as exc:
            raise OcrUnavailableError("Tesseract failed while processing this page.") from exc
        return result.stdout.decode("utf-8", errors="replace")


def ocr_language(language: str | None) -> str:
    value = (language or "eng").lower()
    return {"en": "eng", "en-us": "eng", "hi": "hin"}.get(value, value)

