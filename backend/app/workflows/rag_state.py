"""Parallel retrieval writes distinct fields and append-only metrics/warning reducers."""

import operator
from typing import Annotated, TypedDict

from app.schemas.meeting_rag import AccessScope, AskRequest, GeneratedAnswer, RagAnswer, RagFilters, RagMetrics, SearchHit, SearchRequest


class RagState(TypedDict, total=False):
    request: AskRequest | SearchRequest
    scope: AccessScope
    mode: str
    question: str
    filters: RagFilters
    language: str
    version: str
    manifests: list[str]
    retrieval_key: str
    answer_key: str
    retrieval_cached: bool
    answer_cached: bool
    vector: list[float] | None
    semantic: list[SearchHit]
    keyword: list[SearchHit]
    hits: list[SearchHit]
    context: list[dict]
    selected: list[SearchHit]
    generated: GeneratedAnswer
    answer: RagAnswer
    metric_parts: Annotated[list[RagMetrics], operator.add]
    warnings: Annotated[list[str], operator.add]
