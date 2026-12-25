"""Task 2 public legal search and source-backed graph review."""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from core.knowledge_graph.legal_graph import LegalGraph
from core.retrieval.legal_search import LegalSearch
from core.retrieval.task2_inputs import petition_question
from config.paths import student_pack_root
from config.settings import Settings
from frontend.components.layout import page_header

PACK = student_pack_root()


@st.cache_resource(show_spinner="Indexing the supplied legal corpus locally...")
def _search() -> LegalSearch:
    return LegalSearch.from_files(PACK / "data/clean_corpus/documents.jsonl", Settings.from_env().data_dir / "legal_passages.jsonl")


def _answer(items: list, graph_items: list = ()) -> str:
    passages = [x["passage"] for x in items] + list(graph_items)
    sentences = []
    for p in passages:
        for sentence in p.text.replace("\n", " ").split(". "):
            clean = " ".join(sentence.split()).strip(" .")
            if len(clean) < 55:
                continue
            if clean not in [s[0] for s in sentences]:
                limiting = any(w in clean.casefold() for w in ("not", "no ", "cannot", "unless", "however", "only", "voluntary", "coercion"))
                sentences.append((clean, p, limiting))
    support = [x for x in sentences if not x[2]][:2]
    limit = [x for x in sentences if x[2]][:1]
    chosen = support + limit
    if not chosen:
        return "The supplied, filtered passages do not provide enough evidence to answer this question."
    lines = []
    for sentence, passage, _ in chosen[:3]:
        lines.append(f"{sentence}. [Source: {passage.document_id}, characters {passage.start}–{passage.end}](#passage-{passage.passage_id})")
    if len(lines) < 2:
        lines.append("The available results do not establish additional supporting and opposing details; inspect the cited text before drawing a conclusion.")
    return "\n\n".join(lines)


def _supporting_and_limits(items: list) -> tuple[list, list]:
    limits, supports = [], []
    for item in items:
        p = item["passage"]
        words = p.text.casefold()
        if any(w in words for w in ("not", "cannot", "no ", "unless", "however", "voluntary", "coercion", "time-barred")):
            limits.append(item)
        else:
            supports.append(item)
    return supports[:2], limits[:2]


def _show_result(item: dict) -> None:
    p = item["passage"]
    st.markdown(f'<a id="passage-{p.passage_id}"></a>', unsafe_allow_html=True)
    st.markdown(f"**{item['rank']}. {p.metadata.get('title') or p.document_id}**  \n`{p.document_id}` · chars {p.start}–{p.end} · score {item['score']:.5f}  \n[Jump to source passage](#passage-{p.passage_id}) · `{p.source_ref}`")
    st.write(p.text)


def render() -> None:
    page_header("Legal Research", "Task 2 · Public corpus search", "Sparse, dense-vector and hybrid search over the supplied legal library.")
    matter_scope = st.selectbox(
        "Matter workspace",
        ["Client A", "Client B"],
        key="legal_research_matter_scope",
    )
    if not st.session_state.get("task2_load_index", False):
        st.info("The public corpus index is prepared locally when requested. This loads all 244 records and their source-linked passages.")
        if st.button("Load legal search indexes", type="primary"):
            st.session_state["task2_load_index"] = True
            st.rerun()
        _show_metrics()
        return
    try:
        search = _search()
    except Exception as exc:
        st.error(f"Search index unavailable: {exc}")
        return
    coverage = search.coverage()
    st.info(f"Sparse and dense indexes cover **{coverage['records']} records / {coverage['words']:,} source words** across {coverage['passages']:,} source-linked passages. Dense retrieval uses local hashed token and character n-gram vectors, not a pretrained semantic model.")
    petition_q = ""
    if matter_scope == "Client A":
        petition_q, petition_found = petition_question(PACK / "data/matters/matter-a/petition.pdf")
        st.markdown("**Question generated from Client A petition**")
        st.code(petition_q)
        if not petition_found:
            st.caption("Petition text could not be confirmed; use a manually entered question.")
    else:
        st.info("Client B workspace: shared public legal search only. Client A petition content is unavailable.")
    question = st.text_area("Search question", value=st.session_state.get("task2_question", ""), height=85, placeholder="Ask about a rule or judgment")
    left, right = st.columns(2)
    if matter_scope == "Client A" and left.button("Use petition-derived question"):
        st.session_state["task2_question"] = petition_q
        st.rerun()
    court = right.selectbox("Court filter", ["All courts", "Supreme Court of India"], index=0)
    d1, d2 = st.columns(2)
    date_to = d1.text_input("Decision date on or before (YYYY-MM-DD)", placeholder="No date limit")
    doc_type = d2.selectbox("Document type", ["All types", "judgment", "statutory_extract"])
    graph_enabled = st.toggle("Add small public knowledge graph evidence", value=False)
    submitted = st.button("Search all methods", type="primary")
    if not submitted:
        _show_metrics()
        return
    q = question.strip() or (petition_q if matter_scope == "Client A" else "")
    if not q:
        st.error("Enter a search question for this workspace.")
        return
    filters = {"court": None if court == "All courts" else court, "decision_date_to": date_to.strip() or None, "document_type": None if doc_type == "All types" else doc_type}
    if filters["decision_date_to"]:
        try:
            from datetime import date
            date.fromisoformat(filters["decision_date_to"])
        except ValueError:
            st.error("Enter a valid ISO date (YYYY-MM-DD).")
            return
    results = {m: search.search(q, m, filters, 5) for m in ("sparse", "dense", "hybrid")}
    tabs = st.tabs(["Sparse (BM25)", "Dense vectors", "Hybrid"])
    for tab, method in zip(tabs, ("sparse", "dense", "hybrid")):
        with tab:
            for item in results[method]:
                _show_result(item)
    graph_result = None
    graph_passages = []
    if graph_enabled:
        graph_result = LegalGraph(search).retrieve(q, filters)
        st.subheader("Knowledge graph path and evidence")
        if graph_result["status"] == "retrieved":
            st.write(" → ".join(graph_result["path"]) + f" · {graph_result['relation']}")
            graph_passages = graph_result["passages"]
            for p in graph_passages:
                st.markdown(f"**{p.document_id} · chars {p.start}–{p.end}** · [Source](#passage-{p.passage_id})")
                st.write(p.text)
        else:
            st.caption("No source-backed graph path survived the active filters. Q09 is statutory-only and has no judgment-to-statute path under that document-type restriction; statutory court/date metadata is absent.")
        if graph_passages:
            st.subheader("Hybrid results with graph evidence added")
            combined, seen = [], set()
            for p in graph_passages + [x["passage"] for x in results["hybrid"]]:
                if p.passage_id not in seen:
                    combined.append(p)
                    seen.add(p.passage_id)
            for rank, p in enumerate(combined[:5], 1):
                st.markdown(f"**{rank}. {p.metadata.get('title') or p.document_id}** · `{p.document_id}` · chars {p.start}–{p.end} · [Source](#passage-{p.passage_id})")
                st.write(p.text)
    st.subheader("Evidence-grounded answer")
    st.markdown(_answer(results["hybrid"], graph_passages if graph_enabled else ()))
    supporting, limiting = _supporting_and_limits(results["hybrid"])
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Potential supporting evidence**")
        for item in supporting:
            st.markdown(f"[{item['passage'].document_id} · chars {item['passage'].start}–{item['passage'].end}](#passage-{item['passage'].passage_id})")
    with c2:
        st.markdown("**Potential limiting or opposing evidence**")
        for item in limiting:
            st.markdown(f"[{item['passage'].document_id} · chars {item['passage'].start}–{item['passage'].end}](#passage-{item['passage'].passage_id})")
        if not limiting:
            st.caption("No clear limiting passage was found in the top five; evidence may be incomplete.")
    st.caption("Answer sentences are selected from retrieved passages. Review both favorable and limiting text; citations point to the displayed source passage.")
    if results["hybrid"]:
        st.subheader("Potentially misleading word match / metadata limits")
        st.caption("The lexical methods may rank a passage for shared words even where its legal issue differs. Court/date filters exclude records with missing metadata when a filter is active; statutory extracts have no court or decision date, and judgment metadata is supplied but not independently verified.")


def _show_metrics() -> None:
    result = Settings.from_env().artifacts_dir / "task2_search_evaluation.json"
    if not result.is_file():
        st.caption("Run `python scripts/evaluate_task2_search.py` to create the reproducible ten-query score table.")
        return
    data = json.loads(result.read_text(encoding="utf-8"))
    st.subheader("Saved evaluation · MRR@5")
    st.dataframe([{"Method": name.title(), "MRR@5": score} for name, score in data["aggregate_mrr_at_5"].items()], hide_index=True, use_container_width=True)
    st.dataframe([{"Case": c["query_id"], "Sparse": c["methods"]["sparse"]["mrr_at_5"], "Dense": c["methods"]["dense"]["mrr_at_5"], "Hybrid": c["methods"]["hybrid"]["mrr_at_5"]} for c in data["cases"]], hide_index=True, use_container_width=True)
    st.caption("Matching deduplicates document IDs before ranking. Known positives are anchors, not an exhaustive relevance set.")
    examples = data.get("error_examples", [])
    missed = next((x for x in examples if x["mrr_at_5"] == 0), None)
    if missed:
        st.markdown("**Possible misleading word-match example**")
        st.caption(f"{missed['query_id']} · {missed['method'].title()} retrieved no supplied known-positive document in its first five distinct records. Retrieved: {', '.join(missed['top_5_document_ids']) or 'none'}; checked anchor: {', '.join(missed['expected_document_ids'])}. Anchors are non-exhaustive, so these are not automatically false positives.")
    graph = data.get("graph", {})
    if graph.get("comparison"):
        st.markdown("**Graph off/on · same three filtered cases**")
        st.dataframe([{"Case": x["query_id"], "Graph": x["graph_status"], "Off MRR@5": x["graph_off_mrr_at_5"], "On MRR@5": x["graph_on_mrr_at_5"]} for x in graph["comparison"]], hide_index=True, use_container_width=True)
        demo = graph.get("unfiltered_path_demo", {})
        if demo.get("status") == "retrieved":
            st.caption("Source-backed unfiltered graph path example: " + " → ".join(demo["path"]) + f" ({demo['relation']}). The filtered evaluation cases can correctly return no path where metadata excludes a node.")
