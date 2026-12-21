"""One-pass answering graph with parallel retrieval and zero-call cache/abstain routes."""

import re
from contextlib import nullcontext
from datetime import date, timedelta
from time import perf_counter

from langgraph.graph import END, START, StateGraph

from app.rag.cache import answer_key, retrieval_key
from app.rag.citation_validator import validate_answer
from app.rag.context_builder import build_context, evidence_sufficient
from app.rag.hybrid_retriever import HybridRetriever
from app.rag.metadata import check_filters, normalize_question
from app.rag.reciprocal_rank_fusion import reciprocal_rank_fusion
from app.schemas.meeting_rag import RagAnswer, RagMetrics, SearchHit
from app.workflows.rag_state import RagState


def resolve_filters(question, filters, today=None):
    filters = filters.model_copy(deep=True)
    today = today or date.today()
    if not filters.date_from and not filters.date_to and re.search(r"\blast week\b|கடந்த வாரம்|पिछले (?:हफ्ते|सप्ताह)", question, re.IGNORECASE):
        monday = today - timedelta(days=today.weekday())
        filters.date_from, filters.date_to = monday - timedelta(days=7), monday - timedelta(days=1)
    if not filters.meeting_ids and not filters.bot_ids and re.search(r"\b(?:latest|last) meeting\b|கடைசி கூட்டம்|पिछली मीटिंग", question, re.IGNORECASE):
        filters.latest_meeting = True
    if not filters.requirement_id:
        match = re.search(r"\bREQ-[\w-]+", question)
        if match:
            filters.requirement_id = match.group()
    if not filters.action_item_id:
        match = re.search(r"\bACT-[\w-]+", question)
        if match:
            filters.action_item_id = match.group()
    if not filters.speakers:
        filters.speakers = list(dict.fromkeys("Speaker " + match.group(1) for match in re.finditer(r"\bspeaker\s+(\d+)\b", question, re.IGNORECASE)))
    return filters


def combine_metrics(parts):
    combined = RagMetrics()
    boolean_or = {"embedding_usage_available", "retrieval_cache_hit", "answer_cache_hit"}
    for metrics in parts:
        for name, value in metrics.model_dump().items():
            if name == "usage_complete":
                combined.usage_complete = combined.usage_complete and value
            elif name in boolean_or:
                setattr(combined, name, getattr(combined, name) or value)
            else:
                setattr(combined, name, getattr(combined, name) + value)
    return combined


class RagWorkflow:
    def __init__(self, service):
        self.service, self.settings, self.repository = service, service.settings, service.repository
        self.retriever = HybridRetriever(self.settings, self.repository, service.embeddings, service.vectors)
        graph = StateGraph(RagState)
        for name, method in (
            ("validate_scope_and_normalize", self.prepare), ("check_caches", self.cache),
            ("embed_query", self.retriever.embed_query), ("semantic_search", self.retriever.semantic),
            ("keyword_search", self.retriever.keyword), ("fuse_rankings", self.fuse),
            ("construct_context", self.context), ("generate_answer", self.generate),
            ("validate_citations", self.validate), ("no_evidence", self.abstain),
            ("persist_cache", self.persist), ("search_done", lambda state: {}),
        ):
            graph.add_node(name, method)
        graph.add_edge(START, "validate_scope_and_normalize")
        graph.add_edge("validate_scope_and_normalize", "check_caches")
        graph.add_conditional_edges("check_caches", self.cache_route,
            [END, "construct_context", "no_evidence", "embed_query", "keyword_search"])
        graph.add_edge("embed_query", "semantic_search")
        graph.add_edge(["semantic_search", "keyword_search"], "fuse_rankings")
        graph.add_edge("fuse_rankings", "construct_context")
        graph.add_conditional_edges("construct_context", self.context_route, ["search_done", "generate_answer", "no_evidence"])
        graph.add_edge("generate_answer", "validate_citations")
        graph.add_edge("validate_citations", "persist_cache")
        graph.add_edge("no_evidence", "persist_cache")
        graph.add_edge("persist_cache", END)
        graph.add_edge("search_done", END)
        self.graph = graph.compile()

    def prepare(self, state):
        question = normalize_question(state["request"].question)
        filters = resolve_filters(question, state["request"].filters)
        check_filters(filters, state["scope"])
        language = getattr(state["request"], "answer_language", None) or self.settings.rag_answer_language
        version = self.repository.version(state["scope"], filters)
        return {"question": question, "filters": filters, "language": language, "version": version,
            "manifests": self.repository.manifest_keys(state["scope"], filters),
            "retrieval_key": retrieval_key(question, state["scope"], filters, version, self.settings),
            "answer_key": answer_key(question, state["scope"], filters, version, language, self.settings)}

    def cache(self, state):
        if not self.settings.rag_cache_enabled:
            return {"answer_cached": False, "retrieval_cached": False}
        if state["mode"] == "ask":
            answer = self.repository.cache_get("answer", state["answer_key"])
            if answer:
                parsed = RagAnswer.model_validate(answer)
                # Cache keys are scoped, but also revalidate active citation access.
                active = self.repository.get_chunks([citation.chunk_id for citation in parsed.citations], state["scope"], state["filters"])
                if all(citation.chunk_id in active for citation in parsed.citations):
                    parsed.metrics = RagMetrics(answer_cache_hit=True)
                    return {"answer": parsed, "answer_cached": True, "metric_parts": [parsed.metrics]}
        cached = self.repository.cache_get("retrieval", state["retrieval_key"])
        if cached:
            return {"answer_cached": False, "retrieval_cached": True,
                "hits": [SearchHit.model_validate(hit) for hit in cached["hits"]],
                "warnings": cached.get("warnings", []), "metric_parts": [RagMetrics(retrieval_cache_hit=True)]}
        return {"answer_cached": False, "retrieval_cached": False}

    def cache_route(self, state):
        if state.get("answer_cached"):
            return END
        if state.get("retrieval_cached"):
            return "construct_context"
        if not state["manifests"]:
            return "no_evidence"
        return ["embed_query", "keyword_search"]

    def fuse(self, state):
        started = perf_counter()
        hits = reciprocal_rank_fusion(state["semantic"], state["keyword"], self.settings.rag_rrf_k,
            self.settings.rag_vector_top_k + self.settings.rag_keyword_top_k)
        metrics = RagMetrics(rrf_latency_seconds=perf_counter() - started)
        if self.settings.rag_cache_enabled:
            ttl = min(30, self.settings.rag_cache_ttl_seconds) if state.get("warnings") else self.settings.rag_cache_ttl_seconds
            self.repository.cache_put("retrieval", state["retrieval_key"], {"hits": [hit.model_dump(mode="json") for hit in hits], "warnings": state.get("warnings", [])}, ttl)
        return {"hits": hits, "metric_parts": [metrics]}

    def context(self, state):
        context, selected = build_context(state.get("hits", []), self.settings)
        return {"context": context, "selected": selected}

    def context_route(self, state):
        if state["mode"] == "search":
            return "search_done"
        return "generate_answer" if evidence_sufficient(state["selected"], self.settings) else "no_evidence"

    async def generate(self, state):
        generated, metrics = await self.service.generate(state["question"], state["language"], state["context"])
        return {"generated": generated, "metric_parts": [metrics]}

    def validate(self, state):
        answer = validate_answer(state["generated"], state["selected"], self.repository,
            state["scope"], state["filters"], state["version"])
        return {"answer": answer}

    def abstain(self, state):
        return {"answer": RagAnswer(knowledge_version=state["version"]), "hits": state.get("hits", [])}

    def persist(self, state):
        if self.settings.rag_cache_enabled and not state.get("warnings") and self.repository.version(state["scope"], state["filters"]) == state["version"]:
            self.repository.cache_put("answer", state["answer_key"], state["answer"].model_dump(mode="json"), self.settings.rag_cache_ttl_seconds)
        return {}

    async def run(self, request, scope, mode):
        started = perf_counter()
        vector_metrics = RagMetrics()
        with self.service.vectors.measure(vector_metrics) if hasattr(self.service.vectors, "measure") else nullcontext():
            state = await self.graph.ainvoke({"request": request, "scope": scope, "mode": mode, "metric_parts": [], "warnings": []}, {"recursion_limit": 20})
        metrics = combine_metrics(state.get("metric_parts", []) + [vector_metrics])
        metrics.total_seconds = perf_counter() - started
        # A concurrent deletion/reindex must not return or cache an obsolete answer.
        if self.repository.version(scope, state["filters"]) != state["version"]:
            state["answer"] = RagAnswer(knowledge_version=self.repository.version(scope, state["filters"]), warnings=["Knowledge changed during retrieval; ask again."])
            state["hits"] = []
        if mode == "ask":
            answer = state.get("answer", RagAnswer(knowledge_version=state["version"]))
            answer.metrics = metrics
            answer.warnings = list(dict.fromkeys(answer.warnings + state.get("warnings", [])))
            return answer
        from app.schemas.meeting_rag import SearchResponse
        return SearchResponse(results=state.get("hits", [])[:request.limit], knowledge_version=state["version"], metrics=metrics, warnings=list(dict.fromkeys(state.get("warnings", []))))
