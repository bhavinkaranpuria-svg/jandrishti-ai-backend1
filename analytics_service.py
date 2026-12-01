from collections import Counter
from datetime import datetime, timedelta, timezone
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models import Grievance, RootCauseCluster, Recommendation, Intervention
from app.services.serializers import cluster_dict, recommendation_dict


DEMO_BRIEFINGS = [
    "Complaint concentrations may indicate recurring service-delivery issues. Review the supporting locations and department records before taking action.",
    "Some grievances are marked resolved but similar complaints continue to appear. Consider reviewing resolution quality and repeat patterns.",
]


def dashboard_data(db: Session) -> dict:
    total = db.query(func.count(Grievance.id)).scalar() or 0
    repeat = db.query(func.count(Grievance.id)).filter(
        (Grievance.repeat_indicator.is_(True)) | (Grievance.reopened.is_(True))).scalar() or 0
    clusters = db.query(RootCauseCluster).order_by(RootCauseCluster.complaint_count.desc()).all()
    recs = db.query(func.count(Recommendation.id)).scalar() or 0
    active_interventions = db.query(func.count(Intervention.id)).filter(
        Intervention.status.in_(["Approved", "In Progress", "Pending Review"])).scalar() or 0
    closed = db.query(func.count(Intervention.id)).filter(Intervention.status == "Completed").scalar() or 0
    all_interventions = active_interventions + closed
    depts = db.query(Grievance.department, func.count(Grievance.id)).group_by(Grievance.department).all()
    categories = db.query(Grievance.category, func.count(Grievance.id)).group_by(Grievance.category).all()
    districts = db.query(Grievance.district, func.count(Grievance.id)).group_by(Grievance.district).all()
    now = datetime.now(timezone.utc)
    trend = []
    for offset in range(29, -1, -1):
        day = (now - timedelta(days=offset)).date()
        start = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)
        end = start + timedelta(days=1)
        day_count = db.query(func.count(Grievance.id)).filter(
            Grievance.received_at >= start, Grievance.received_at < end).scalar() or 0
        repeat_count = db.query(func.count(Grievance.id)).filter(
            Grievance.received_at >= start, Grievance.received_at < end,
            (Grievance.repeat_indicator.is_(True)) | (Grievance.reopened.is_(True))).scalar() or 0
        trend.append({"date": day.isoformat(), "grievances": day_count, "repeat_grievances": repeat_count})
    emerging = [cluster_dict(c) for c in clusters if c.complaint_growth_percentage >= 20][:5]
    return {
        "kpis": {
            "total_grievances_analysed": total,
            "repeat_complaint_rate": round(repeat / total * 100, 1) if total else 0.0,
            "root_cause_clusters": len(clusters),
            "emerging_issues": len(emerging),
            "active_interventions": active_interventions,
            "intervention_closure_rate": round(closed / all_interventions * 100, 1) if all_interventions else 0.0,
            "recommendations_generated": recs,
        },
        "grievance_trend": trend,
        "department_wise": [{"department": k, "count": v} for k, v in depts],
        "category_distribution": [{"category": k, "count": v} for k, v in categories],
        "district_performance": [{"district": k, "total_grievances": v} for k, v in districts],
        "emerging_issues": emerging,
        "ai_intelligence_briefing": [
            {"title": "Recurring patterns require review", "summary": DEMO_BRIEFINGS[0], "severity": "info", "evidence_type": "aggregated grievance patterns"},
            {"title": "Review repeat and reopened grievances", "summary": DEMO_BRIEFINGS[1], "severity": "warning", "evidence_type": "repeat/reopen indicators"},
        ],
        "data_notice": "All seeded records and derived figures are illustrative synthetic demo data.",
    }


def trend_alerts(db: Session) -> list[dict]:
    now = datetime.now(timezone.utc)
    current_start = now - timedelta(days=30)
    previous_start = now - timedelta(days=60)
    groups = db.query(Grievance.department, Grievance.category, Grievance.district).distinct().all()
    alerts = []
    for dept, category, district in groups:
        cur = db.query(func.count(Grievance.id)).filter(Grievance.department == dept,
            Grievance.category == category, Grievance.district == district,
            Grievance.received_at >= current_start).scalar() or 0
        prev = db.query(func.count(Grievance.id)).filter(Grievance.department == dept,
            Grievance.category == category, Grievance.district == district,
            Grievance.received_at >= previous_start, Grievance.received_at < current_start).scalar() or 0
        if cur < 5:
            continue
        change = ((cur - prev) / prev * 100) if prev else (100.0 if cur else 0.0)
        if change >= 25:
            severity = "HIGH" if change >= 75 and cur >= 10 else "MEDIUM"
            alerts.append({"title": f"Increase in {category} grievances", "severity": severity,
                "department": dept, "district": district, "current_period_count": cur,
                "previous_period_count": prev, "percentage_change": round(change, 1),
                "detected_at": now.isoformat(), "evidence": f"{cur} grievances in the last 30 days versus {prev} in the prior 30 days.",
                "caveat": "A trend alert indicates an unusual count change, not a verified cause."})
    return sorted(alerts, key=lambda x: x["percentage_change"], reverse=True)[:50]
