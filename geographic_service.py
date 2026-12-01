from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models import Grievance, RootCauseCluster

DISTRICT_CENTROIDS = {
    "Indore": {"lat": 22.7196, "lng": 75.8577},
    "Bhopal": {"lat": 23.2599, "lng": 77.4126},
    "Ujjain": {"lat": 23.1765, "lng": 75.7885},
    "Dewas": {"lat": 22.9676, "lng": 76.0534},
    "Jabalpur": {"lat": 23.1815, "lng": 79.9864},
}


def district_analytics(db: Session) -> list[dict]:
    rows = db.query(Grievance.district, func.count(Grievance.id)).group_by(Grievance.district).all()
    results = []
    for district, total in rows:
        repeat = db.query(func.count(Grievance.id)).filter(Grievance.district == district,
            (Grievance.repeat_indicator.is_(True)) | (Grievance.reopened.is_(True))).scalar() or 0
        top = db.query(Grievance.category, func.count(Grievance.id)).filter(
            Grievance.district == district).group_by(Grievance.category).order_by(func.count(Grievance.id).desc()).first()
        cluster = db.query(RootCauseCluster).filter(RootCauseCluster.district == district).order_by(
            RootCauseCluster.complaint_count.desc()).first()
        results.append({"district": district, "total_grievances": total, "repeat_complaints": repeat,
            "repeat_complaint_rate": round(repeat / total * 100, 1) if total else 0.0,
            "top_category": top[0] if top else None, "top_category_count": top[1] if top else 0,
            "emerging_issue": cluster.cluster_name if cluster and cluster.complaint_growth_percentage >= 20 else None,
            "coordinates": DISTRICT_CENTROIDS.get(district),
            "data_notice": "District centroid is for aggregate visualization only; complaint-level coordinates are not exposed."})
    return sorted(results, key=lambda x: x["total_grievances"], reverse=True)
