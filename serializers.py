from app.models import Grievance, RootCauseCluster, Recommendation, Intervention, OfficerFeedback, AuditEvent


def grievance_dict(g: Grievance) -> dict:
    return {
        "id": g.id, "grievance_reference_id": g.grievance_reference_id,
        "description": g.description_redacted, "department": g.department,
        "category": g.category, "subcategory": g.subcategory, "state": g.state,
        "district": g.district, "tehsil_or_block": g.tehsil_or_block,
        "locality_code": g.locality_code, "received_at": g.received_at.isoformat() if g.received_at else None,
        "status": g.status, "reopened": g.reopened, "repeat_indicator": g.repeat_indicator,
        "resolution_date": g.resolution_date.isoformat() if g.resolution_date else None,
        "resolution_quality_signal": g.resolution_quality_signal, "language": g.language,
        "source": g.source,
    }


def cluster_dict(c: RootCauseCluster) -> dict:
    import json
    try:
        structured_evidence = json.loads(c.evidence_json or "{}")
    except json.JSONDecodeError:
        structured_evidence = {}
    return {
        "id": c.id, "cluster_id": c.id, "cluster_name": c.cluster_name, "summary": c.summary,
        "department": c.department, "category": c.category, "district": c.district,
        "complaint_count": c.complaint_count, "related_grievances": c.complaint_count,
        "repeat_complaint_count": c.repeat_complaint_count,
        "complaint_growth_percentage": c.complaint_growth_percentage,
        "confidence_score": c.confidence_score, "potential_root_cause": c.potential_root_cause,
        "evidence_summary": c.evidence_summary, "evidence": c.evidence_summary,
        "structured_evidence": structured_evidence,
        "first_detected_at": c.first_detected_at.isoformat() if c.first_detected_at else None,
        "last_detected_at": c.last_detected_at.isoformat() if c.last_detected_at else None,
        "review_status": c.review_status,
        "interpretation_note": "Potential contributing factor only; this is not a verified causal conclusion.",
    }


def recommendation_dict(r: Recommendation) -> dict:
    import json
    try:
        actions = json.loads(r.suggested_actions or "[]")
    except json.JSONDecodeError:
        actions = []
    return {
        "id": r.id, "recommendation_id": r.id, "root_cause_id": r.root_cause_id,
        "title": r.title, "description": r.description, "suggested_actions": actions,
        "department": r.department, "district": r.district, "priority": r.priority,
        "supporting_evidence": r.supporting_evidence, "expected_outcome": r.expected_outcome,
        "confidence_score": r.confidence_score, "approval_status": r.approval_status,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def intervention_dict(i: Intervention) -> dict:
    return {
        "id": i.id, "intervention_id": i.id, "recommendation_id": i.recommendation_id,
        "title": i.title, "department": i.department, "district": i.district,
        "assigned_officer": i.assigned_officer,
        "start_date": i.start_date.isoformat() if i.start_date else None,
        "target_date": i.target_date.isoformat() if i.target_date else None,
        "completion_date": i.completion_date.isoformat() if i.completion_date else None,
        "status": i.status, "notes": i.notes,
    }
