"""Local PDF ingestion, page evidence, entities, duplicate checks and versions."""
from __future__ import annotations

from pathlib import Path
import sqlite3

import pymupdf
import streamlit as st

from config.settings import Settings
from config.paths import student_pack_root
from core.document_processing.catalog import SampleCatalog, SourceSample
from core.document_processing.corpus import prepare_corpus_passages
from core.document_processing.ocr import TesseractOcr
from core.document_processing.processor import extract_pdf
from core.document_processing.service import DocumentService
from core.document_processing.store import DocumentStore
from frontend.components.layout import page_header

_SCOPE_LABELS = {"Shared public": "public", "Client A": "matter-a", "Client B": "matter-b"}


def _service(settings: Settings, store: DocumentStore) -> DocumentService:
    return DocumentService(store, TesseractOcr(), settings.max_upload_bytes)


def _page_image(pdf_bytes: bytes, page_number: int) -> bytes:
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf:
        page = pdf[page_number - 1]
        scale = 110 / 72
        pixels = page.rect.width * scale * page.rect.height * scale
        if pixels > 8_000_000:
            scale *= (8_000_000 / pixels) ** 0.5
        return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes("png")


def _ingest_sample(sample: SourceSample, catalog: SampleCatalog, service: DocumentService, store: DocumentStore):
    payload = sample.path.read_bytes()
    parent = sample.parent_version_id
    if parent and not any(row["version_id"] == parent for row in store.list_versions(sample.scope, sample.document_id)):
        parent_sample = next((item for item in catalog.samples if item.scope == sample.scope and item.document_id == sample.document_id and item.version_id == parent), None)
        if parent_sample:
            service.ingest(parent_sample.path.name, parent_sample.path.read_bytes(), parent_sample.scope, parent_sample.language, parent_sample.pages, parent_sample.document_id, parent_sample.version_id)
    versions = store.list_versions(sample.scope, sample.document_id)
    if sample.version_id in {row["version_id"] for row in versions}:
        return service.ingest(sample.name, payload, sample.scope, sample.language, sample.pages, sample.document_id, sample.version_id)
    return service.ingest(sample.name, payload, sample.scope, sample.language, sample.pages, sample.document_id, sample.version_id, parent)


def _show_outcome(outcome) -> None:
    result = outcome.extraction
    if outcome.registration and outcome.registration.duplicate:
        duplicate = outcome.registration.duplicate
        label = "Exact file duplicate" if duplicate.kind == "exact_file" else "Same normalized content under another filename"
        st.success(f"{label}: linked to {duplicate.document_id} ? version {duplicate.version_id}. No second extraction was stored.")
        return

    if outcome.registration is None:
        st.error(result.error or f"Processing stopped: {result.status}.")
    else:
        message = f"Stored as {outcome.registration.document_id} ? version {outcome.registration.version_id}."
        if result.status in {"failed", "partial"}:
            st.warning(message + f" Extraction status: {result.status}; inspect each page status before relying on text.")
        else:
            st.success(message)

    st.caption(
        f"Document status: {result.status}. Stored {len(result.pages)} "
        f"requested page result(s); found {outcome.entity_count} rule-tagged "
        f"entities and created {outcome.passage_count} passages."
    )

    if result.status in {"failed", "partial", "unsupported", "too_large",
                         "malformed", "encrypted", "empty",
                         "invalid_page_selection"} or result.error:
        with st.expander("Processing diagnostic and recovery", expanded=True):
            st.write(f"**Status:** `{result.status}`")
            st.write(f"**Scope:** `{result.scope}`")
            st.write(f"**Document ID:** `{result.document_id}`")
            st.write(f"**Version ID:** `{result.version_id}`")
            if result.error:
                st.error(result.error)

            recovery = {
                "unsupported": "Upload a supported PDF document.",
                "too_large": "Choose a PDF within the configured upload size limit.",
                "malformed": "Check that the PDF opens correctly, then export a fresh PDF copy.",
                "encrypted": "Provide an unencrypted PDF that you are authorized to process.",
                "empty": "Check that the PDF contains readable pages.",
                "invalid_page_selection": "Select valid page numbers and retry.",
                "failed": "Check the page-level errors, PDF readability, and OCR availability before retrying.",
                "partial": "Review failed pages individually. Retry OCR only when the required language is installed.",
            }
            st.info("**Suggested recovery:** " + recovery.get(
                result.status, "Review the error details and retry after correcting the source or runtime issue."
            ))

            for page in result.pages:
                if page.error or page.status not in {"extracted", "ocr_extracted"}:
                    st.write(
                        f"Page {page.page_number}: status `{page.status}`, "
                        f"method `{page.method}`"
                    )
                    if page.error:
                        st.caption(page.error)


def render(settings: Settings) -> None:
    page_header("Document workspace", "Document intelligence", "Extract local PDF text, retain page-level source links, and inspect deterministic entity tags and versions.")
    st.caption("Files stay on this machine. Rule-based entity tags are suggestions with source spans; they are not verified facts.")
    try:
        store = DocumentStore(settings.data_dir, settings.database_path)
    except (OSError, sqlite3.Error) as exc:
        st.error(f"Local document storage is unavailable ({type(exc).__name__}). No file was processed.")
        return
    service = _service(settings, store)
    catalog = SampleCatalog(student_pack_root())

    left, right = st.columns([1, 1])
    with left:
        scope_label = st.selectbox("Document scope", tuple(_SCOPE_LABELS), key="document_scope")
    scope = _SCOPE_LABELS[scope_label]
    with right:
        ocr_languages = _available_ocr_languages()
        st.metric("OCR runtime", "Ready" if ocr_languages else "Not installed")
    st.caption(f"Available OCR languages: {', '.join(sorted(ocr_languages)) if ocr_languages else 'none'}. OCR runs only on local pages with no usable embedded text.")

    with st.expander("Add a local PDF", expanded=True):
        uploaded = st.file_uploader("Choose a PDF", type=["pdf"], key="document_pdf_upload")
        languages = {"English": "eng", "Hindi": "hin"}
        language_label = st.selectbox("Document language", tuple(languages), key="document_language")
        documents = store.list_documents(scope)
        choices = {"Create a new document": None}
        choices.update({f"{row['display_name']} Â· {row['document_id']}": row for row in documents})
        target_label = st.selectbox("Version relationship", tuple(choices), help="Choose an existing document only when this upload is a corrected/new version of that same document.")
        if st.button("Process uploaded PDF", type="primary", disabled=uploaded is None, key="process_upload"):
            payload = uploaded.getvalue()
            if len(payload) > settings.max_upload_bytes:
                st.error(f"File exceeds the configured {settings.max_upload_bytes:,} byte limit.")
            else:
                target = choices[target_label]
                try:
                    outcome = service.ingest(uploaded.name, payload, scope, languages[language_label], document_id=target["document_id"] if target else None, parent_version_id=target["active_version_id"] if target else None)
                    _show_outcome(outcome)
                except (OSError, sqlite3.Error, ValueError, PermissionError, FileExistsError) as exc:
                    st.error(f"Processing failed safely ({type(exc).__name__}). The original uploaded bytes were not overwritten.")

    samples = catalog.for_scope(scope)
    if samples:
        with st.expander("Process a local source sample"):
            options = {f"{sample.name} Â· pages {sample.pages or 'all'}": sample for sample in samples}
            selected = st.selectbox("Available PDF", tuple(options), key=f"sample_{scope}")
            sample = options[selected]
            st.caption(f"Requested page(s): {sample.pages or 'all pages'} Â· scope: {scope_label}")
            if st.button("Process selected sample", key=f"process_sample_{scope}"):
                try:
                    _show_outcome(_ingest_sample(sample, catalog, service, store))
                except (OSError, sqlite3.Error, ValueError, PermissionError, FileExistsError) as exc:
                    st.error(f"Sample processing failed safely ({type(exc).__name__}).")

    with st.expander("Prepare public legal library passages"):
        corpus_path = catalog.pack_root / "data" / "clean_corpus" / "documents.jsonl"
        if not corpus_path.is_file():
            st.info("The local legal library is not available in this workspace.")
        else:
            st.write("Create a separate, source-linked passage file from the unchanged legal text. Statutory passage offsets retain their supplied physical page map; judgment passages link to document-global text offsets.")
            if st.button("Prepare passages for all supplied legal records", key="prepare_legal_passages"):
                try:
                    with st.spinner("Segmenting source text locallyâ€¦"):
                        prepared = prepare_corpus_passages(corpus_path, settings.data_dir / "legal_passages.jsonl")
                    st.success(f"Prepared {prepared.passage_count:,} passages from {prepared.record_count:,} records and {prepared.source_words:,} source words.")
                    st.caption(f"Derived local output: {prepared.output_path.name}. Source records were read only.")
                except (OSError, ValueError) as exc:
                    st.error(f"Passage preparation stopped safely ({type(exc).__name__}). The supplied corpus was not changed.")

    documents = store.list_documents(scope)
    st.divider()
    st.subheader("Stored documents in this scope")
    if not documents:
        st.info("No documents have been processed in this scope yet. Upload a PDF or select a local source sample.")
        return
    labels = {f"{row['display_name']} Â· {row['document_id']}": row for row in documents}
    selected_doc = labels[st.selectbox("Document", tuple(labels), key=f"stored_doc_{scope}")]
    versions = store.list_versions(scope, selected_doc["document_id"])
    version_labels = {f"{row['version_id']} Â· {row['file_name']}" + (" Â· current" if row["version_id"] == selected_doc["active_version_id"] else " Â· older") : row for row in versions}
    selected_version = version_labels[st.selectbox("Version", tuple(version_labels), key=f"stored_version_{scope}_{selected_doc['document_id']}")]
    if selected_version["version_id"] != selected_doc["active_version_id"]:
        st.info(f"This is an older source version. A newer version is available: {selected_doc['active_version_id']}. Existing page references still open this copy.")
    st.code(f"vaidh://{scope}/{selected_doc['document_id']}/{selected_version['version_id']}", language="text")

    pages = store.get_pages(scope, selected_doc["document_id"], selected_version["version_id"])
    if not pages:
        st.warning(f"Version status: {selected_version['status']}. No page text was stored for this file.")
        st.json({key: selected_version[key] for key in ("file_name", "source_sha256", "created_at", "parent_version_id", "status")})
        return
    status_counts: dict[str, int] = {}
    for page in pages:
        status_counts[page["status"]] = status_counts.get(page["status"], 0) + 1
    st.caption("Page statuses: " + " Â· ".join(f"{name}: {count}" for name, count in status_counts.items()))
    page_map = {f"Page {row['page_number']} Â· {row['status']} Â· {row['method']}": row for row in pages}
    selected_page = page_map[st.selectbox("Source page", tuple(page_map), key=f"stored_page_{scope}_{selected_doc['document_id']}_{selected_version['version_id']}")]
    source_col, text_col = st.columns([1, 1])
    with source_col:
        try:
            st.image(_page_image(store.get_pdf_bytes(scope, selected_doc["document_id"], selected_version["version_id"]), selected_page["page_number"]), caption=f"Original PDF Â· page {selected_page['page_number']}", use_container_width=True)
        except (pymupdf.FileDataError, IndexError, OSError):
            st.warning("Original page preview could not be rendered. The stored PDF remains unchanged.")
    with text_col:
        st.markdown(f"**Extraction status:** `{selected_page['status']}` Â· method `{selected_page['method']}`")
        if selected_page["error"]:
            st.warning(selected_page["error"])
        st.text_area("Extracted page text", selected_page["text"], height=380, disabled=True, key=f"page_text_{scope}_{selected_doc['document_id']}_{selected_version['version_id']}_{selected_page['page_number']}")
    selected_language_ready = selected_version["language"] in ocr_languages
    if st.button("Re-run this page with OCR", disabled=not selected_language_ready, key=f"retry_ocr_{scope}_{selected_doc['document_id']}_{selected_version['version_id']}_{selected_page['page_number']}"):
        outcome = service.reprocess_page_with_ocr(selected_doc["document_id"], selected_version["version_id"], scope, selected_page["page_number"], selected_version["language"])
        if outcome.extraction.pages and outcome.extraction.pages[0].status == "ocr_extracted":
            st.success("OCR extraction updated for this stored version. The original PDF bytes were unchanged.")
            st.rerun()
        else:
            page_status = outcome.extraction.pages[0].status if outcome.extraction.pages else outcome.extraction.status
            detail = outcome.extraction.pages[0].error if outcome.extraction.pages else outcome.extraction.error
            st.error(f"OCR did not replace the stored extraction ({page_status}). {detail or ''}")

    entities = store.get_entities(scope, selected_doc["document_id"], selected_version["version_id"])
    page_entities = [entity for entity in entities if entity["page_number"] == selected_page["page_number"]]
    st.subheader("Detected entities")
    if not page_entities:
        st.info("No rule-tagged entities were found on this page. This is not a statement that the page contains no names or legal details.")
    else:
        entity_labels = [f"{item['entity_type']} Â· {item['text']} Â· chars {item['start_offset']}â€“{item['end_offset']}" for item in page_entities]
        picked = page_entities[st.selectbox("Inspect entity source", range(len(page_entities)), format_func=lambda i: entity_labels[i], key=f"entity_{scope}_{selected_doc['document_id']}_{selected_page['page_number']}")]
        assert selected_page["text"][picked["start_offset"]:picked["end_offset"]] == picked["text"]
        st.success(f"Exact source text: {picked['text']}")
        st.caption(f"Type: {picked['entity_type']} Â· page {picked['page_number']} Â· offset {picked['start_offset']}:{picked['end_offset']} Â· confidence: not provided by rules")
        st.code(f"vaidh://{scope}/{selected_doc['document_id']}/{selected_version['version_id']}/page/{picked['page_number']}#char={picked['start_offset']}:{picked['end_offset']}", language="text")

    passages = store.get_passages(scope, selected_doc["document_id"], selected_version["version_id"])
    page_passages = [passage for passage in passages if passage["page_number"] == selected_page["page_number"]]
    st.subheader("Source-linked passages")
    if not page_passages:
        st.info("No passage was created for this page because no text was extracted.")
    for passage in page_passages:
        with st.expander(f"{passage['passage_id'][:24]}â€¦ Â· chars {passage['start_offset']}â€“{passage['end_offset']}"):
            st.write(passage["text"])
            st.code(f"vaidh://{scope}/{selected_doc['document_id']}/{selected_version['version_id']}/page/{selected_page['page_number']}#char={passage['start_offset']}:{passage['end_offset']}", language="text")

    with st.expander("Version history and duplicate aliases"):
        st.dataframe([{key: version[key] for key in ("version_id", "file_name", "parent_version_id", "status", "created_at", "source_sha256")} for version in versions], hide_index=True, use_container_width=True)
        aliases = store.list_aliases(scope, selected_doc["document_id"], selected_version["version_id"])
        st.write("Recognized filenames:", ", ".join(aliases) if aliases else selected_version["file_name"])


@st.cache_data(ttl=30)
def _available_ocr_languages() -> tuple[str, ...]:
    try:
        return tuple(sorted(TesseractOcr().available_languages()))
    except Exception:
        return ()
