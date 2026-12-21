"""Versioned cache keys include trusted scope, configuration and prompt identity."""

from app.rag.metadata import digest

PROMPT_VERSION = "meeting-rag-answer-v2-compact-strict"


def retrieval_key(question, scope, filters, version, settings):
    return digest([question, scope.model_dump(), filters.model_dump(mode="json"), version,
        settings.gemini_embedding_model, settings.embedding_dimension, settings.qdrant_collection,
        settings.rag_vector_top_k, settings.rag_keyword_top_k, settings.rag_rrf_k,
        settings.rag_min_cosine_similarity])


def answer_key(question, scope, filters, version, language, settings):
    return digest([retrieval_key(question, scope, filters, version, settings), settings.groq_model,
        PROMPT_VERSION, language, settings.rag_context_top_k, settings.rag_max_context_tokens,
        settings.rag_answer_max_output_tokens])
