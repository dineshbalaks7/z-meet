"""Deterministic provenance checks plus a separate bounded semantic audit."""

from collections.abc import Iterator

from app.schemas.meeting_intelligence import (
    ConfirmationStatus, ExtractionBundle, QualityReview, SupportedItem, VerificationStatus,
)
from app.schemas.transcript import TranscriptSegment

SECTIONS = (
    "requirements", "action_items", "decisions", "decision_proposals", "risks",
    "commitments", "unanswered_questions", "ambiguities",
)
IDENTIFIERS = {
    "requirements": ("requirement_id", "REQ"), "action_items": ("action_id", "ACT"),
    "decisions": ("decision_id", "DEC"), "decision_proposals": ("decision_id", "PROP"),
    "risks": ("risk_id", "RISK"), "commitments": ("commitment_id", "COM"),
    "unanswered_questions": ("question_id", "Q"), "ambiguities": ("ambiguity_id", "AMB"),
}


def iter_items(bundle: ExtractionBundle) -> Iterator[tuple[str, SupportedItem]]:
    yield "summary", bundle.summary
    yield "minutes", bundle.minutes
    for section in SECTIONS:
        for index, item in enumerate(getattr(bundle, section)):
            yield f"{section}:{index}", item


def meaningful(item: SupportedItem) -> bool:
    ignored = {"evidence", "verification_status", "validation_notes"}
    return any(value for key, value in item.model_dump().items() if key not in ignored)


def validate_evidence(bundle: ExtractionBundle, segments: list[TranscriptSegment]):
    bundle = bundle.model_copy(deep=True)
    index = {segment.segment_id: segment for segment in segments}
    failures: dict[str, list[str]] = {}
    dropped = 0
    for ref, item in list(iter_items(bundle)):
        if not meaningful(item):
            continue
        errors = []
        valid = []
        for evidence in item.evidence:
            segment = index.get(evidence.segment_id)
            if segment is None or evidence.quote not in segment.text:
                errors.append("Evidence ID/quote is absent from the original segment")
                continue
            if evidence.speaker is not None and evidence.speaker != segment.speaker:
                errors.append("Evidence speaker attribution is unsupported")
                continue
            if any(
                supplied is not None and supplied != actual
                for supplied, actual in (
                    (evidence.start_time, segment.start_time), (evidence.end_time, segment.end_time)
                )
            ):
                errors.append("Evidence timestamps differ from source")
                continue
            valid.append(evidence.model_copy(update={
                "speaker": segment.speaker, "start_time": segment.start_time, "end_time": segment.end_time,
            }))
        item.evidence = valid
        item.verification_status = VerificationStatus.unverified
        item.validation_notes = []
        if not valid:
            errors.append("Item has no valid supporting evidence")
        else:
            quotes = "\n".join(evidence.quote for evidence in valid)
            speakers = {evidence.speaker for evidence in valid if evidence.speaker}
            for field in ("assigned_to", "requested_by", "decision_maker", "person", "raised_by"):
                owner = getattr(item, field, None)
                if owner and owner not in speakers and owner.casefold() not in quotes.casefold():
                    setattr(item, field, None)
                    errors.append(f"Unsupported {field} removed")
            for field in ("deadline", "expected_completion_date"):
                deadline = getattr(item, field, None)
                if deadline and deadline.casefold() not in quotes.casefold():
                    setattr(item, field, None)
                    errors.append(f"Unsupported {field} removed")
            starts = [e.start_time for e in valid if e.start_time is not None]
            ends = [e.end_time for e in valid if e.end_time is not None]
            if hasattr(item, "start_time"):
                item.start_time = min(starts) if starts else None
                item.end_time = max(ends) if ends else None
            if hasattr(item, "timestamp"):
                item.timestamp = min(starts) if starts else None
        if errors:
            failures.setdefault(ref.split(":")[0], []).extend(errors)
            item.validation_notes.extend(errors)
        if not valid:
            dropped += 1
    # Drop unsupported central claims; leave null/empty narrative placeholders.
    for section in SECTIONS:
        setattr(bundle, section, [item for item in getattr(bundle, section) if item.evidence])
    if not bundle.summary.evidence:
        bundle.summary = type(bundle.summary)()
    if not bundle.minutes.evidence:
        bundle.minutes = type(bundle.minutes)()
    return bundle, failures, dropped


def apply_review(bundle: ExtractionBundle, review: QualityReview):
    bundle = bundle.model_copy(deep=True)
    findings = {}
    duplicates = set()
    for finding in review.findings:
        if finding.item_ref in findings:
            duplicates.add(finding.item_ref)
        findings[finding.item_ref] = finding
    rejected = set()
    failures: dict[str, list[str]] = {}
    for ref, item in iter_items(bundle):
        if not meaningful(item) or not item.evidence:
            continue
        finding = findings.get(ref)
        if finding is None or ref in duplicates or not finding.supported:
            rejected.add(ref)
            failures.setdefault(ref.split(":")[0], []).append("Central claim failed semantic review or was not reviewed")
            continue
        for field in finding.unsupported_fields:
            definition = type(item).model_fields.get(field)
            if field in {"confirmation_status"}:
                item.confirmation_status = ConfirmationStatus.unconfirmed
            elif definition and not definition.is_required() and field not in {
                "evidence", "verification_status", "validation_notes",
            }:
                setattr(item, field, definition.get_default(call_default_factory=True))
            else:
                rejected.add(ref)
            failures.setdefault(ref.split(":")[0], []).append(f"Semantic review rejected {field}")
        item.verification_status = VerificationStatus.evidence_matched
        # Evidence match plus model audit is not a proof of truth. No confidence scores.
        item.validation_notes.append("Quote provenance matched and semantic audit passed; human review may still be needed")
    for section in SECTIONS:
        setattr(bundle, section, [
            item for index, item in enumerate(getattr(bundle, section))
            if f"{section}:{index}" not in rejected
        ])
    if "summary" in rejected:
        bundle.summary = type(bundle.summary)()
    if "minutes" in rejected:
        bundle.minutes = type(bundle.minutes)()
    # Decisions stay separate from suggestions even if extraction put them together.
    proposed = [item for item in bundle.decisions if item.confirmation_status != ConfirmationStatus.confirmed]
    bundle.decisions = [item for item in bundle.decisions if item.confirmation_status == ConfirmationStatus.confirmed]
    bundle.decision_proposals.extend(proposed)
    return bundle, failures, len(rejected)
