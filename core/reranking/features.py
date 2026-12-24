"""Question-passage relevance features for the Task 3 reranker."""
from __future__ import annotations

import math
import re

TOKEN_RE = re.compile(r"[\w]+", re.UNICODE)

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can",
    "does", "for", "from", "how", "in", "is", "it", "of",
    "on", "or", "the", "to", "under", "was", "what", "when",
    "which", "with",
}

FEATURE_NAMES = (
    "query_coverage",
    "passage_precision",
    "bigram_coverage",
    "exact_phrase",
    "query_length",
    "passage_length",
)


def tokenize(text: str) -> list[str]:
    return [token.casefold() for token in TOKEN_RE.findall(text)]


def extract_features(question: str, passage: str) -> list[float]:
    """Return deterministic lexical relevance features."""
    query_tokens = [t for t in tokenize(question) if t not in STOPWORDS]
    passage_tokens = tokenize(passage)

    query_terms = set(query_tokens)
    passage_terms = set(passage_tokens)
    matched = query_terms & passage_terms

    query_coverage = len(matched) / max(1, len(query_terms))
    passage_precision = len(matched) / max(1, len(passage_terms))

    query_bigrams = set(zip(query_tokens, query_tokens[1:]))
    passage_bigrams = set(zip(passage_tokens, passage_tokens[1:]))
    bigram_coverage = (
        len(query_bigrams & passage_bigrams) / max(1, len(query_bigrams))
    )

    normalized_question = " ".join(query_tokens)
    normalized_passage = " ".join(passage_tokens)
    exact_phrase = float(
        bool(normalized_question)
        and normalized_question in normalized_passage
    )

    return [
        query_coverage,
        passage_precision,
        bigram_coverage,
        exact_phrase,
        math.log1p(len(query_tokens)),
        math.log1p(len(passage_tokens)),
    ]
