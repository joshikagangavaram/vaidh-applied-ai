"""Local SQLite metadata store and immutable, scope-separated source files."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .models import ExtractionResult

ALLOWED_SCOPES = {"public", "matter-a", "matter-b"}


@dataclass(frozen=True, slots=True)
class DuplicateMatch:
    kind: str
    document_id: str
    version_id: str
    file_name: str


@dataclass(frozen=True, slots=True)
class RegistrationResult:
    document_id: str
    version_id: str
    source_path: Path
    duplicate: DuplicateMatch | None = None
    created: bool = True


class DocumentStore:
    """Every read takes an explicit scope; private scopes never cross-query."""

    def __init__(self, data_dir: Path, database_path: Path | None = None):
        self.data_dir = Path(data_dir).resolve()
        self.files_dir = self.data_dir / "documents"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self.database_path = Path(database_path).resolve() if database_path else self.data_dir / "vaidh.sqlite3"
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _connection(self):
        connection=self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS documents (
                    scope TEXT NOT NULL, document_id TEXT NOT NULL, display_name TEXT NOT NULL,
                    active_version_id TEXT, created_at TEXT NOT NULL,
                    PRIMARY KEY(scope, document_id)
                );
                CREATE TABLE IF NOT EXISTS versions (
                    scope TEXT NOT NULL, document_id TEXT NOT NULL, version_id TEXT NOT NULL,
                    file_name TEXT NOT NULL, source_path TEXT NOT NULL, source_sha256 TEXT NOT NULL,
                    content_fingerprint TEXT, parent_version_id TEXT, page_count INTEGER NOT NULL,
                    status TEXT NOT NULL, created_at TEXT NOT NULL, language TEXT NOT NULL DEFAULT 'eng',
                    PRIMARY KEY(scope, document_id, version_id),
                    FOREIGN KEY(scope, document_id) REFERENCES documents(scope, document_id)
                );
                CREATE INDEX IF NOT EXISTS versions_file_hash ON versions(scope, source_sha256);
                CREATE INDEX IF NOT EXISTS versions_content_hash ON versions(scope, content_fingerprint);
                CREATE TABLE IF NOT EXISTS file_aliases (
                    scope TEXT NOT NULL, source_sha256 TEXT NOT NULL, file_name TEXT NOT NULL,
                    document_id TEXT NOT NULL, version_id TEXT NOT NULL,
                    PRIMARY KEY(scope, source_sha256, file_name),
                    FOREIGN KEY(scope, document_id, version_id) REFERENCES versions(scope, document_id, version_id)
                );
                CREATE TABLE IF NOT EXISTS pages (
                    scope TEXT NOT NULL, document_id TEXT NOT NULL, version_id TEXT NOT NULL,
                    page_number INTEGER NOT NULL, text TEXT NOT NULL, method TEXT NOT NULL,
                    status TEXT NOT NULL, error TEXT, has_images INTEGER NOT NULL,
                    PRIMARY KEY(scope, document_id, version_id, page_number),
                    FOREIGN KEY(scope, document_id, version_id) REFERENCES versions(scope, document_id, version_id)
                );
                CREATE TABLE IF NOT EXISTS entities (
                    scope TEXT NOT NULL, document_id TEXT NOT NULL, version_id TEXT NOT NULL,
                    page_number INTEGER NOT NULL, entity_type TEXT NOT NULL, text TEXT NOT NULL,
                    start_offset INTEGER NOT NULL, end_offset INTEGER NOT NULL, confidence REAL,
                    PRIMARY KEY(scope, document_id, version_id, page_number, start_offset, end_offset, entity_type),
                    FOREIGN KEY(scope, document_id, version_id, page_number) REFERENCES pages(scope, document_id, version_id, page_number)
                );
                CREATE TABLE IF NOT EXISTS passages (
                    scope TEXT NOT NULL, passage_id TEXT NOT NULL, document_id TEXT NOT NULL,
                    version_id TEXT NOT NULL, page_number INTEGER, page_range TEXT, text TEXT NOT NULL,
                    start_offset INTEGER NOT NULL, end_offset INTEGER NOT NULL, offset_unit TEXT NOT NULL,
                    PRIMARY KEY(scope, passage_id),
                    FOREIGN KEY(scope, document_id, version_id) REFERENCES versions(scope, document_id, version_id)
                );
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(versions)")}
            if "language" not in columns:
                db.execute("ALTER TABLE versions ADD COLUMN language TEXT NOT NULL DEFAULT 'eng'")

    @staticmethod
    def _validate_scope(scope: str) -> None:
        if scope not in ALLOWED_SCOPES:
            raise PermissionError("Unknown document scope.")

    @staticmethod
    def _safe_component(value: str) -> str:
        safe = re.sub(r"[^A-Za-z0-9_-]", "_", value)
        if not safe or safe in {".", ".."}:
            raise ValueError("Invalid document path component.")
        return safe[:120]

    def find_exact(self, scope: str, source_sha256: str) -> dict | None:
        self._validate_scope(scope)
        with self._connection() as db:
            row = db.execute("SELECT document_id,version_id,file_name FROM versions WHERE scope=? AND source_sha256=? ORDER BY created_at LIMIT 1", (scope, source_sha256)).fetchone()
        return dict(row) if row else None

    def register(self, result: ExtractionResult, pdf_bytes: bytes, parent_version_id: str | None = None, keep_duplicate_alias: bool = True) -> RegistrationResult:
        self._validate_scope(result.scope)
        if hashlib.sha256(pdf_bytes).hexdigest() != result.file_sha256:
            raise ValueError("Source bytes do not match the extraction hash.")
        with self._connection() as db:
            exact = db.execute("SELECT document_id, version_id, file_name FROM versions WHERE scope=? AND source_sha256=? ORDER BY created_at LIMIT 1", (result.scope, result.file_sha256)).fetchone()
            if exact:
                if keep_duplicate_alias:
                    db.execute("INSERT OR IGNORE INTO file_aliases VALUES (?, ?, ?, ?, ?)", (result.scope, result.file_sha256, Path(result.file_name).name, exact["document_id"], exact["version_id"]))
                return RegistrationResult(exact["document_id"], exact["version_id"], self._version_path(result.scope, exact["document_id"], exact["version_id"]), DuplicateMatch("exact_file", exact["document_id"], exact["version_id"], exact["file_name"]), False)
            if result.content_fingerprint:
                same = db.execute("SELECT document_id, version_id, file_name FROM versions WHERE scope=? AND content_fingerprint=? ORDER BY created_at LIMIT 1", (result.scope, result.content_fingerprint)).fetchone()
                if same:
                    if keep_duplicate_alias:
                        db.execute("INSERT OR IGNORE INTO file_aliases VALUES (?, ?, ?, ?, ?)", (result.scope, result.file_sha256, Path(result.file_name).name, same["document_id"], same["version_id"]))
                    return RegistrationResult(same["document_id"], same["version_id"], self._version_path(result.scope, same["document_id"], same["version_id"]), DuplicateMatch("same_content", same["document_id"], same["version_id"], same["file_name"]), False)

            document_id = result.document_id or str(uuid.uuid4())
            version_id = result.version_id or str(uuid.uuid4())
            existing_version = db.execute("SELECT source_sha256 FROM versions WHERE scope=? AND document_id=? AND version_id=?", (result.scope, document_id, version_id)).fetchone()
            if existing_version:
                raise FileExistsError("That document/version identifier already exists with different source bytes.")
            document = db.execute("SELECT active_version_id FROM documents WHERE scope=? AND document_id=?", (result.scope, document_id)).fetchone()
            if parent_version_id and not db.execute("SELECT 1 FROM versions WHERE scope=? AND document_id=? AND version_id=?", (result.scope, document_id, parent_version_id)).fetchone():
                raise PermissionError("Parent version is not available in this matter.")
            if document is None and parent_version_id:
                raise PermissionError("A version parent must belong to an existing document in this scope.")
            source_path = self._version_path(result.scope, document_id, version_id)
            source_path.parent.mkdir(parents=True, exist_ok=True)
            if source_path.exists():
                raise FileExistsError("Refusing to overwrite a source version.")
            temporary = source_path.with_suffix(source_path.suffix + ".tmp")
            temporary.write_bytes(pdf_bytes)
            try:
                temporary.replace(source_path)
                now = datetime.now(timezone.utc).isoformat()
                db.execute("INSERT OR IGNORE INTO documents VALUES (?, ?, ?, ?, ?)", (result.scope, document_id, Path(result.file_name).name, version_id, now))
                db.execute("INSERT INTO versions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (result.scope, document_id, version_id, Path(result.file_name).name, str(source_path), result.file_sha256, result.content_fingerprint, parent_version_id or (document["active_version_id"] if document else None), len(result.pages), result.status, now, result.language))
                db.execute("UPDATE documents SET active_version_id=? WHERE scope=? AND document_id=?", (version_id, result.scope, document_id))
                db.executemany("INSERT INTO pages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [(result.scope, document_id, version_id, p.page_number, p.text, p.method, p.status, p.error, int(p.has_images)) for p in result.pages])
                db.execute("INSERT OR IGNORE INTO file_aliases VALUES (?, ?, ?, ?, ?)", (result.scope, result.file_sha256, Path(result.file_name).name, document_id, version_id))
            except Exception:
                source_path.unlink(missing_ok=True)
                temporary.unlink(missing_ok=True)
                raise
            return RegistrationResult(document_id, version_id, source_path)

    def _version_path(self, scope: str, document_id: str, version_id: str) -> Path:
        return self.files_dir / self._safe_component(scope) / self._safe_component(document_id) / f"{self._safe_component(version_id)}.pdf"

    def version_path(self, scope: str, document_id: str, version_id: str) -> Path:
        self._validate_scope(scope)
        return self._version_path(scope, document_id, version_id)

    def list_documents(self, scope: str) -> list[dict]:
        self._validate_scope(scope)
        with self._connection() as db:
            rows = db.execute("SELECT d.document_id,d.display_name,d.active_version_id,d.created_at,COUNT(v.version_id) AS versions FROM documents d JOIN versions v USING(scope,document_id) WHERE d.scope=? GROUP BY d.scope,d.document_id ORDER BY d.display_name COLLATE NOCASE", (scope,)).fetchall()
        return [dict(row) for row in rows]

    def list_versions(self, scope: str, document_id: str) -> list[dict]:
        self._validate_scope(scope)
        with self._connection() as db:
            rows = db.execute("SELECT version_id,file_name,source_path,source_sha256,content_fingerprint,parent_version_id,page_count,status,created_at,language FROM versions WHERE scope=? AND document_id=? ORDER BY created_at, rowid", (scope, document_id)).fetchall()
        return [dict(row) for row in rows]

    def get_pages(self, scope: str, document_id: str, version_id: str) -> list[dict]:
        self._validate_scope(scope)
        with self._connection() as db:
            rows = db.execute("SELECT page_number,text,method,status,error,has_images FROM pages WHERE scope=? AND document_id=? AND version_id=? ORDER BY page_number", (scope, document_id, version_id)).fetchall()
        return [dict(row) for row in rows]

    def get_entities(self, scope: str, document_id: str, version_id: str) -> list[dict]:
        self._validate_scope(scope)
        with self._connection() as db:
            rows = db.execute("SELECT page_number,entity_type,text,start_offset,end_offset,confidence FROM entities WHERE scope=? AND document_id=? AND version_id=? ORDER BY page_number,start_offset", (scope, document_id, version_id)).fetchall()
        return [dict(row) for row in rows]

    def get_passages(self, scope: str, document_id: str, version_id: str) -> list[dict]:
        self._validate_scope(scope)
        with self._connection() as db:
            rows = db.execute("SELECT passage_id,page_number,page_range,text,start_offset,end_offset,offset_unit FROM passages WHERE scope=? AND document_id=? AND version_id=? ORDER BY page_number,start_offset", (scope, document_id, version_id)).fetchall()
        return [dict(row) for row in rows]

    def get_pdf_bytes(self, scope: str, document_id: str, version_id: str) -> bytes:
        self._validate_scope(scope)
        with self._connection() as db:
            row = db.execute("SELECT source_path FROM versions WHERE scope=? AND document_id=? AND version_id=?", (scope, document_id, version_id)).fetchone()
        if row is None:
            raise FileNotFoundError("Document version is not available in this scope.")
        path = Path(row["source_path"]).resolve()
        if self.files_dir not in path.parents:
            raise PermissionError("Stored source path escaped the local document store.")
        return path.read_bytes()

    def persist_derivatives(self, scope: str, document_id: str, version_id: str, entities: tuple, passages: tuple) -> None:
        self._validate_scope(scope)
        with self._connection() as db:
            db.executemany("INSERT OR IGNORE INTO entities VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [(scope, e.document_id, e.version_id, e.page_number, e.entity_type, e.text, e.start, e.end, e.confidence) for e in entities])
            db.executemany("INSERT OR IGNORE INTO passages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [(scope, p.passage_id, p.document_id, p.version_id, p.page_number, json.dumps(p.page_range), p.text, p.start, p.end, p.offset_unit) for p in passages])

    def replace_page_derivatives(self, page, entities: tuple, passages: tuple) -> None:
        self._validate_scope(page.scope)
        with self._connection() as db:
            db.execute("UPDATE pages SET text=?,method=?,status=?,error=?,has_images=? WHERE scope=? AND document_id=? AND version_id=? AND page_number=?", (page.text, page.method, page.status, page.error, int(page.has_images), page.scope, page.document_id, page.version_id, page.page_number))
            db.execute("DELETE FROM entities WHERE scope=? AND document_id=? AND version_id=? AND page_number=?", (page.scope, page.document_id, page.version_id, page.page_number))
            db.execute("DELETE FROM passages WHERE scope=? AND document_id=? AND version_id=? AND page_number=?", (page.scope, page.document_id, page.version_id, page.page_number))
            db.executemany("INSERT INTO entities VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [(page.scope, e.document_id, e.version_id, e.page_number, e.entity_type, e.text, e.start, e.end, e.confidence) for e in entities])
            db.executemany("INSERT INTO passages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [(page.scope, p.passage_id, p.document_id, p.version_id, p.page_number, json.dumps(p.page_range), p.text, p.start, p.end, p.offset_unit) for p in passages])

    def list_aliases(self, scope: str, document_id: str, version_id: str) -> list[str]:
        self._validate_scope(scope)
        with self._connection() as db:
            rows = db.execute("SELECT a.file_name FROM file_aliases a JOIN versions v ON v.scope=a.scope AND v.document_id=a.document_id AND v.version_id=a.version_id WHERE a.scope=? AND a.document_id=? AND a.version_id=?", (scope, document_id, version_id)).fetchall()
        return [row["file_name"] for row in rows]


