"""Reuse validated report-step results; never cache partial or invalid outputs."""

import hashlib

from app.llm.token_budget import json_text
from app.llm.evidence_references import INSTRUCTIONS
from app.repositories.meeting_intelligence_repository import atomic_json

CACHE_VERSION = "report-evidence-references-v1"
SCHEMAS = {"ExtractionBundle", "QualityReview", "Narrative", "Reconciliation", "RecommendationTranslation"}


def cache_path(settings, schema, system, payload):
    if not settings.intelligence_call_cache_enabled or schema.__name__ not in SCHEMAS:
        return None
    identity = json_text([
        CACHE_VERSION, settings.groq_model, settings.llm_temperature, settings.llm_reasoning_effort,
        settings.llm_max_output_tokens, schema.model_json_schema(), INSTRUCTIONS, system, payload,
    ])
    key = hashlib.sha256(identity.encode()).hexdigest()
    return settings.intelligence_storage_path / ".llm-cache" / f"{key}.json"


def load_cached(path, schema):
    if path is None or not path.is_file():
        return None
    try:
        return schema.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save_cached(path, result):
    if path is not None:
        atomic_json(path, result.model_dump(mode="json"))
