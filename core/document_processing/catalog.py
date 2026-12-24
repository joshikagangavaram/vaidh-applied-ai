"""Read-only index of the supplied sample PDFs and their allowed page maps."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class SourceSample:
    name: str
    path: Path
    document_id: str
    version_id: str
    scope: str
    language: str
    pages: tuple[int, ...] | None
    parent_version_id: str | None = None


class SampleCatalog:
    def __init__(self, pack_root: Path):
        self.pack_root = Path(pack_root).resolve()
        required_path = self.pack_root / "data" / "required_inputs.json"
        manifest_path = self.pack_root / "data" / "document_manifest.json"
        if not required_path.is_file() or not manifest_path.is_file():
            self.samples: tuple[SourceSample, ...] = ()
            return
        required = json.loads(required_path.read_text(encoding="utf-8"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        by_path = {record["path"]: record for record in manifest.get("public_raw_documents", [])}
        by_path.update({record["path"]: record for record in manifest.get("private_matter_documents", [])})
        selected: list[SourceSample] = []
        for input_record in required.get("pdf_processing_samples", []):
            path = input_record["path"]
            record = by_path.get(path)
            if record:
                selected.append(self._sample(record, "public", input_record.get("language", "en"), tuple(input_record.get("pages", ())) or None))
        duplicate_path = required.get("duplicate_check", {}).get("alias")
        if duplicate_path in by_path:
            selected.append(self._sample(by_path[duplicate_path], "public", by_path[duplicate_path].get("language", "en"), (2,)))
        clients = required.get("client_files", {})
        for key, scope in (("client_a", "matter-a"), ("client_b", "matter-b")):
            for path in clients.get(key, []):
                record = by_path.get(path)
                if record:
                    selected.append(self._sample(record, scope, record.get("language", "en"), None))
        self.samples = tuple(selected)

    def _sample(self, record: dict, scope: str, language: str, pages: tuple[int, ...] | None) -> SourceSample:
        parent = "v1" if record.get("version_id") == "v2" else None
        return SourceSample(Path(record["path"]).name, self.pack_root / record["path"], record["document_id"], record.get("version_id", "v1"), scope, language, pages, parent)

    def for_scope(self, scope: str) -> tuple[SourceSample, ...]:
        return tuple(sample for sample in self.samples if sample.scope == scope and sample.path.is_file())

