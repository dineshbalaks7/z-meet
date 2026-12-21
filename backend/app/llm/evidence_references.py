"""Compact report evidence on the wire; restore trusted source quotes locally."""

from copy import deepcopy

from app.llm.token_budget import compact_schema, json_text
from app.schemas.meeting_intelligence import Evidence

REPORT_SCHEMAS = {"ExtractionBundle", "QualityReview", "Narrative", "Reconciliation"}
INSTRUCTIONS = """
Evidence serialization: every evidence array in your response contains ONLY
evidence_ref strings supplied in segments or evidence_catalog. Select references
attached to the source segment or supported note for each claim. Do not output quote objects, speakers,
timestamps or invented references; the server restores those from the source.
Server-owned IDs and meeting metadata omitted from the schema are filled locally.
"""

SERVER_FIELDS = {
    "MinutesOfMeeting": {"title", "meeting_date", "duration_seconds", "started_at", "ended_at", "participants", "decisions", "action_items"},
    "Requirement": {"requirement_id", "start_time", "end_time"},
    "ActionItem": {"action_id", "start_time", "end_time"},
    "Decision": {"decision_id", "timestamp"},
    "Risk": {"risk_id"},
    "Commitment": {"commitment_id", "timestamp", "related_requirement_ids", "related_action_ids"},
    "UnansweredQuestion": {"question_id", "follow_up_source"},
    "RequirementAmbiguity": {"ambiguity_id", "related_requirement_ids", "clarification_source"},
}


def prepare_evidence_references(schema, payload):
    provider_schema = deepcopy(compact_schema(schema))
    if schema.__name__ not in REPORT_SCHEMAS:
        return provider_schema, payload, {}, ""
    sources, identities, in_segments = {}, {}, set()

    def reference(source):
        evidence = Evidence.model_validate(source).model_dump(mode="json")
        identity = json_text(evidence)
        if identity not in identities:
            ref = f"E{len(sources) + 1}"
            identities[identity], sources[ref] = ref, evidence
        return identities[identity]

    def transform(value):
        if isinstance(value, list):
            return [transform(item) for item in value]
        if not isinstance(value, dict):
            return value
        result = {}
        if "segment_id" in value and isinstance(value.get("text"), str):
            ref = reference({
                "segment_id": value["segment_id"], "quote": value["text"],
                **{key: value.get(key) for key in ("speaker", "start_time", "end_time")},
            })
            in_segments.add(ref)
            result["evidence_ref"] = ref
        for key, item in value.items():
            if key == "evidence" and isinstance(item, list):
                result[key] = [reference(source) for source in item]
            else:
                result[key] = transform(item)
        return result

    transformed = transform(payload)
    if not sources:
        return provider_schema, payload, {}, ""
    # Synthesis/reconciliation operate on already verified notes. Keep their
    # evidence identities without repeating every source quote in the prompt;
    # full quotes remain in sources and are re-audited after generation.
    catalog = []
    for ref, source in sources.items():
        if ref in in_segments:
            continue
        if schema.__name__ == "Narrative":
            details = {"segment_id": source["segment_id"]}
        else:
            details = {key: value for key, value in source.items() if key != "quote" or schema.__name__ == "QualityReview"}
        catalog.append({"evidence_ref": ref, **details})
    if catalog:
        transformed["evidence_catalog"] = catalog

    return reference_schema(schema, list(sources)), transformed, sources, INSTRUCTIONS


def reference_schema(schema, refs):
    provider_schema = deepcopy(compact_schema(schema))

    def use_references(node):
        if isinstance(node, list):
            for child in node:
                use_references(child)
        elif isinstance(node, dict):
            properties = node.get("properties", {})
            evidence = properties.get("evidence")
            if isinstance(evidence, dict) and evidence.get("type") == "array":
                evidence["items"] = {"$ref": "#/$defs/EvidenceRef"}
            for child in node.values():
                use_references(child)

    use_references(provider_schema)
    definitions = provider_schema.setdefault("$defs", {})
    for name, fields in SERVER_FIELDS.items():
        if name in definitions:
            definition = definitions[name]
            for field in fields:
                definition.get("properties", {}).pop(field, None)
            definition["required"] = list(definition.get("properties", {}))
    definitions.pop("Evidence", None)
    definitions["EvidenceRef"] = {"type": "string", "enum": refs}
    return provider_schema


def restore_evidence_references(value, sources):
    if isinstance(value, list):
        return [restore_evidence_references(item, sources) for item in value]
    if not isinstance(value, dict):
        return value
    result = {}
    for key, item in value.items():
        if key == "evidence" and isinstance(item, list):
            if any(not isinstance(ref, str) or ref not in sources for ref in item):
                raise ValueError("Response contains an unknown evidence reference")
            result[key] = [dict(sources[ref]) for ref in item]
        else:
            result[key] = restore_evidence_references(item, sources)
    return result
