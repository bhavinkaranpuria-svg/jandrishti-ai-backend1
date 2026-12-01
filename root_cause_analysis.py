from collections import Counter
import json
from datetime import datetime, timedelta, timezone
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models import Grievance, RootCauseCluster, ClusterMembership

CAUSE_HINTS = {
    "Water Supply": ["Possible pipeline leakage, pressure imbalance, or inconsistent distribution scheduling"],
    "Electricity": ["Possible feeder overload, recurring local faults, or maintenance scheduling issue"],
    "Scholarship": ["Possible document verification, eligibility review, or payment-processing delay"],
    "Roads": ["Possible maintenance backlog, drainage issue, or delayed repair work"],
    "Healthcare": ["Possible facility capacity, staffing, medicine availability, or referral-process issue"],
    "Revenue": ["Possible documentation, application processing, or field-verification delay"],
}


def _cause_for(category: str) -> str:
    for key, values in CAUSE_HINTS.items():
        if key.lower() in (category or "").lower():
            return values[0]
    return "Potential process, capacity, infrastructure, or coordination issue requiring officer investigation"


def _growth_for_group(db: Session, dept: str, category: str, district: str) -> float:
    now = datetime.now(timezone.utc)
    current_start = now - timedelta(days=30)
    previous_start = now - timedelta(days=60)
    current = db.query(func.count(Grievance.id)).filter(
        Grievance.department == dept, Grievance.category == category, Grievance.district == district,
        Grievance.received_at >= current_start).scalar() or 0
    previous = db.query(func.count(Grievance.id)).filter(
        Grievance.department == dept, Grievance.category == category, Grievance.district == district,
        Grievance.received_at >= previous_start, Grievance.received_at < current_start).scalar() or 0
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / previous) * 100, 1)


def refresh_root_cause_clusters(db: Session, min_complaints: int = 5) -> list[RootCauseCluster]:
    """Build evidence-based recurring-pattern clusters from grouped records.

    The resulting cause is a hypothesis derived from category-level heuristics,
    not a verified causal finding. Officer verification is required.
    """
    db.query(ClusterMembership).delete(synchronize_session=False)
    existing_clusters = {c.cluster_key: c for c in db.query(RootCauseCluster).all()}
    groups = db.query(
        Grievance.department, Grievance.category, Grievance.district,
        func.count(Grievance.id)
    ).group_by(Grievance.department, Grievance.category, Grievance.district).all()

    # A portable per-group query avoids relying on database-specific boolean SUM behavior.
    created: list[RootCauseCluster] = []
    for dept, category, district, count in groups:
        if int(count or 0) < min_complaints:
            continue
        rows = db.query(Grievance).filter(
            Grievance.department == dept, Grievance.category == category, Grievance.district == district
        ).order_by(Grievance.received_at.desc()).all()
        repeat_count = sum(1 for row in rows if row.repeat_indicator or row.reopened)
        growth = _growth_for_group(db, dept, category, district)
        repeated_rate = repeat_count / max(len(rows), 1)
        # Heuristic evidence strength, not a calibrated model probability.
        score = min(0.95, 0.48 + min(len(rows), 100) / 500 + repeated_rate * 0.20 + min(abs(growth), 100) / 1000)
        common_words = Counter()
        for row in rows[:250]:
            for word in (row.description_redacted or "").lower().split():
                if len(word) > 3:
                    common_words[word] += 1
        top_terms = [word for word, _ in common_words.most_common(6)]
        locality_counts = Counter(r.locality_code for r in rows if r.locality_code)
        top_localities = [{"locality_code": code, "complaint_count": number}
                          for code, number in locality_counts.most_common(5)]
        resolution_counts = Counter(r.resolution_quality_signal or "not_recorded" for r in rows)
        structured_evidence = {
            "top_terms": top_terms,
            "affected_locality_codes": top_localities,
            "resolution_quality_signals": dict(resolution_counts),
            "repeat_or_reopened_count": repeat_count,
            "total_related_grievances": len(rows),
        }
        key = f"{dept}|{category}|{district}".lower()
        normalized_dates = [r.received_at.replace(tzinfo=timezone.utc) if r.received_at.tzinfo is None else r.received_at for r in rows]
        first_seen = min(normalized_dates)
        last_seen = max(normalized_dates)
        cluster = existing_clusters.get(key)
        if cluster is None:
            cluster = RootCauseCluster(cluster_key=key)
            db.add(cluster)
        cluster.cluster_name = f"Recurring {category} – {district}"
        cluster.summary = f"{len(rows)} grievances share the same department, category and district grouping."
        cluster.department = dept
        cluster.category = category
        cluster.district = district
        cluster.complaint_count = len(rows)
        cluster.repeat_complaint_count = repeat_count
        cluster.complaint_growth_percentage = growth
        cluster.confidence_score = round(score * 100, 1)
        cluster.potential_root_cause = _cause_for(category)
        locality_text = ", ".join(f"{x['locality_code']} ({x['complaint_count']})" for x in top_localities) or "not recorded"
        cluster.evidence_summary = (f"Observed {len(rows)} related grievances; {repeat_count} are marked repeat or reopened. "
                                    f"Top recurring terms: {', '.join(top_terms) if top_terms else 'not available'}. "
                                    f"Most affected locality codes: {locality_text}.")
        cluster.evidence_json = json.dumps(structured_evidence, ensure_ascii=False)
        cluster.first_detected_at = first_seen
        cluster.last_detected_at = last_seen
        cluster.review_status = cluster.review_status or "Pending Officer Verification"
        db.flush()
        for row in rows:
            db.add(ClusterMembership(cluster_id=cluster.id, grievance_id=row.id, similarity_score=None))
        created.append(cluster)
    db.commit()
    return created
