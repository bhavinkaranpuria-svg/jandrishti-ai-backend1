import json
from sqlalchemy.orm import Session
from app.models import RootCauseCluster, Recommendation, AuditEvent


def actions_for(category: str) -> list[str]:
    text = (category or "").lower()
    if "water" in text or "पानी" in text:
        return ["Inspect the affected distribution network and document findings.",
                "Compare recurring complaint locations with pipeline maintenance records.",
                "Review supply schedules and communicate verified changes to residents.",
                "Monitor repeat complaints after the intervention."]
    if "electric" in text or "बिजली" in text:
        return ["Review feeder-level outage and maintenance logs.",
                "Inspect repeatedly affected infrastructure locations.",
                "Track repeat grievances after corrective maintenance."]
    if "scholarship" in text or "छात्रवृत्ति" in text:
        return ["Review application processing and document-verification queues.",
                "Identify common rejection or pending reasons.",
                "Publish clear status updates and monitor unresolved applications."]
    if "road" in text or "सड़क" in text:
        return ["Inspect the affected road segments and drainage conditions.",
                "Compare complaint locations with maintenance work orders.",
                "Record completion evidence and monitor repeat reports."]
    return ["Review the affected service process and relevant operational records.",
            "Conduct a focused field or process review in the affected area.",
            "Track repeat complaints after the corrective action."]


def generate_recommendations(db: Session) -> list[Recommendation]:
    clusters = db.query(RootCauseCluster).all()
    created = []
    for cluster in clusters:
        existing = db.query(Recommendation).filter(Recommendation.root_cause_id == cluster.id).first()
        actions = actions_for(cluster.category)
        if existing:
            # Keep officer workflow status, but refresh the evidence as new records arrive.
            existing.title = f"Review recurring {cluster.category.lower()} issue in {cluster.district}"
            existing.description = (f"Investigate the recurring pattern involving {cluster.complaint_count} grievances. "
                                    f"The potential contributing factor is: {cluster.potential_root_cause}. "
                                    "Validate the hypothesis against operational records before deciding on action.")
            existing.suggested_actions = json.dumps(actions, ensure_ascii=False)
            existing.supporting_evidence = cluster.evidence_summary
            existing.confidence_score = cluster.confidence_score
            existing.priority = "High" if cluster.complaint_growth_percentage >= 50 or cluster.repeat_complaint_count >= 15 else "Medium"
            continue
        rec = Recommendation(
            root_cause_id=cluster.id,
            title=f"Review recurring {cluster.category.lower()} issue in {cluster.district}",
            description=(f"Investigate the recurring pattern involving {cluster.complaint_count} grievances. "
                         f"The potential contributing factor is: {cluster.potential_root_cause}. "
                         "Validate the hypothesis against operational records before deciding on action."),
            suggested_actions=json.dumps(actions, ensure_ascii=False),
            department=cluster.department, district=cluster.district,
            priority="High" if cluster.complaint_growth_percentage >= 50 or cluster.repeat_complaint_count >= 15 else "Medium",
            supporting_evidence=cluster.evidence_summary,
            expected_outcome="A verified service-delivery issue may be identified and recurring complaints may reduce after appropriate action.",
            confidence_score=cluster.confidence_score, approval_status="Pending Review")
        db.add(rec)
        db.flush()
        db.add(AuditEvent(event_type="recommendation_generated", entity_type="recommendation",
                          entity_id=rec.id, actor="system", event_summary="Generated from a recurring grievance pattern."))
        created.append(rec)
    db.commit()
    return created
