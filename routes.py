import csv
import io
import json
import math
from datetime import datetime, timedelta, timezone
from typing import Any
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.core.security import require_admin_key
from app.models import (Grievance, RootCauseCluster, ClusterMembership, Recommendation,
                        Intervention, OfficerFeedback, AuditEvent, ImportJob)
from app.schemas.requests import DecisionRequest, InterventionCreate, InterventionUpdate, FeedbackCreate
from app.services.serializers import grievance_dict, cluster_dict, recommendation_dict, intervention_dict
from app.services.analytics_service import dashboard_data, trend_alerts
from app.services.geographic_service import district_analytics
from app.services.recommendation_service import generate_recommendations
from app.ml.root_cause_analysis import refresh_root_cause_clusters
from app.ml.duplicate_detection import find_similar_texts
from app.ml.classification import classify_grievance
from app.seed.generate_demo_data import seed_demo_data
from app.utils.pii_redaction import redact_pii
from app.utils.text import detect_language

router = APIRouter()


def ok(data: Any, message: str = "Request completed successfully") -> dict:
    return {"success": True, "data": data, "message": message}


def _ensure_clusters(db: Session) -> list[RootCauseCluster]:
    clusters = db.query(RootCauseCluster).all()
    if not clusters and db.query(Grievance).count():
        clusters = refresh_root_cause_clusters(db)
    return clusters


def _ensure_recommendations(db: Session) -> None:
    _ensure_clusters(db)
    generate_recommendations(db)


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


@router.post("/api/classify")
def classify_text(payload: dict):
    description = payload.get("description") or payload.get("text")
    if not isinstance(description, str) or not description.strip():
        raise HTTPException(422, "Provide a non-empty description or text field")
    redacted = redact_pii(description)
    result = classify_grievance(redacted.text)
    result["language"] = detect_language(redacted.text)
    result["redacted_fields"] = redacted.redacted_fields
    return ok(result)


@router.get("/health")
def health():
    return {"status": "ok", "service": "jandrishti-ai-api", "environment": settings.app_env,
            "demo_mode": settings.demo_mode}


@router.get("/api/dashboard")
def get_dashboard(db: Session = Depends(get_db)):
    _ensure_clusters(db)
    return ok(dashboard_data(db))


@router.get("/api/grievances")
def list_grievances(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    search: str | None = None, department: str | None = None, district: str | None = None,
    category: str | None = None, status_filter: str | None = Query(None, alias="status"),
    repeat_only: bool = False, start_date: str | None = None, end_date: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Grievance)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(Grievance.grievance_reference_id.ilike(term), Grievance.description_redacted.ilike(term)))
    if department: query = query.filter(Grievance.department == department)
    if district: query = query.filter(Grievance.district == district)
    if category: query = query.filter(Grievance.category == category)
    if status_filter: query = query.filter(Grievance.status == status_filter)
    if repeat_only: query = query.filter(or_(Grievance.repeat_indicator.is_(True), Grievance.reopened.is_(True)))
    start = _parse_datetime(start_date)
    end = _parse_datetime(end_date)
    if start: query = query.filter(Grievance.received_at >= start)
    if end: query = query.filter(Grievance.received_at <= end)
    total = query.count()
    rows = query.order_by(Grievance.received_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"success": True, "data": [grievance_dict(g) for g in rows],
            "pagination": {"page": page, "page_size": page_size, "total": total,
                           "total_pages": math.ceil(total / page_size) if total else 0}}


@router.get("/api/grievances/{grievance_id}")
def get_grievance(grievance_id: int, db: Session = Depends(get_db)):
    g = db.query(Grievance).filter(Grievance.id == grievance_id).first()
    if not g: raise HTTPException(404, "Grievance not found")
    return ok(grievance_dict(g))


@router.get("/api/grievances/{grievance_id}/similar")
def similar_grievances(grievance_id: int, limit: int = Query(10, ge=1, le=50), threshold: float = Query(settings.similarity_threshold, ge=0, le=1), db: Session = Depends(get_db)):
    source = db.query(Grievance).filter(Grievance.id == grievance_id).first()
    if not source: raise HTTPException(404, "Grievance not found")
    candidates = db.query(Grievance).filter(Grievance.id != grievance_id).limit(1500).all()
    matches = find_similar_texts(source.description_redacted,
        [(g.id, g.description_redacted) for g in candidates], limit=limit, threshold=threshold)
    by_id = {g.id: g for g in candidates}
    return ok([{**grievance_dict(by_id[m["grievance_id"]]), "similarity_score": m["similarity_score"]} for m in matches])


@router.get("/api/root-causes")
def list_root_causes(district: str | None = None, department: str | None = None,
                     min_complaints: int = Query(1, ge=1), db: Session = Depends(get_db)):
    _ensure_clusters(db)
    query = db.query(RootCauseCluster)
    if district: query = query.filter(RootCauseCluster.district == district)
    if department: query = query.filter(RootCauseCluster.department == department)
    query = query.filter(RootCauseCluster.complaint_count >= min_complaints)
    rows = query.order_by(RootCauseCluster.complaint_count.desc()).all()
    return ok([cluster_dict(c) for c in rows])


@router.get("/api/root-causes/{cluster_id}")
def get_root_cause(cluster_id: int, db: Session = Depends(get_db)):
    cluster = db.query(RootCauseCluster).filter(RootCauseCluster.id == cluster_id).first()
    if not cluster: raise HTTPException(404, "Root cause cluster not found")
    return ok(cluster_dict(cluster))


@router.get("/api/root-causes/{cluster_id}/evidence")
def root_cause_evidence(cluster_id: int, db: Session = Depends(get_db)):
    cluster = db.query(RootCauseCluster).filter(RootCauseCluster.id == cluster_id).first()
    if not cluster: raise HTTPException(404, "Root cause cluster not found")
    rows = db.query(Grievance).join(ClusterMembership).filter(ClusterMembership.cluster_id == cluster_id).order_by(Grievance.received_at.desc()).limit(30).all()
    return ok({"cluster": cluster_dict(cluster), "evidence": {
        "related_grievance_count": cluster.complaint_count,
        "repeat_or_reopened_count": cluster.repeat_complaint_count,
        "complaint_growth_percentage": cluster.complaint_growth_percentage,
        "structured_evidence": cluster_dict(cluster).get("structured_evidence", {}),
        "sample_grievances": [grievance_dict(g) for g in rows],
        "interpretation": "These records support a recurring-pattern observation. They do not independently prove the proposed root cause.",
        "model_method": "Department/category/district aggregation with repeat indicators and frequency comparison.",
        "evidence_strength_score_note": "Heuristic evidence-strength score, not a calibrated probability of causation."
    }})


@router.get("/api/root-causes/{cluster_id}/related-grievances")
def root_cause_related(cluster_id: int, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    cluster = db.query(RootCauseCluster).filter(RootCauseCluster.id == cluster_id).first()
    if not cluster: raise HTTPException(404, "Root cause cluster not found")
    query = db.query(Grievance).join(ClusterMembership).filter(ClusterMembership.cluster_id == cluster_id)
    total = query.count()
    rows = query.order_by(Grievance.received_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"success": True, "data": [grievance_dict(g) for g in rows],
            "pagination": {"page": page, "page_size": page_size, "total": total,
                           "total_pages": math.ceil(total / page_size) if total else 0}}


@router.get("/api/geographic-insights")
def geographic_insights(db: Session = Depends(get_db)):
    return ok(district_analytics(db))


@router.get("/api/geographic-insights/{district}")
def geographic_district(district: str, db: Session = Depends(get_db)):
    rows = [r for r in district_analytics(db) if r["district"].lower() == district.lower()]
    if not rows: raise HTTPException(404, "District not found")
    row = rows[0]
    categories = db.query(Grievance.category, func.count(Grievance.id)).filter(
        Grievance.district == row["district"]).group_by(Grievance.category).order_by(func.count(Grievance.id).desc()).all()
    row["category_breakdown"] = [{"category": c, "count": n} for c, n in categories]
    return ok(row)


@router.get("/api/trends")
def get_trends(district: str | None = None, department: str | None = None, db: Session = Depends(get_db)):
    # Return a daily series for the last 30 days with optional filters.
    now = datetime.now(timezone.utc)
    points = []
    for offset in range(29, -1, -1):
        day = (now - timedelta(days=offset)).date()
        start = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)
        end = start + timedelta(days=1)
        q = db.query(func.count(Grievance.id)).filter(Grievance.received_at >= start, Grievance.received_at < end)
        repeat_q = db.query(func.count(Grievance.id)).filter(Grievance.received_at >= start, Grievance.received_at < end,
            or_(Grievance.repeat_indicator.is_(True), Grievance.reopened.is_(True)))
        if district: q = q.filter(Grievance.district == district); repeat_q = repeat_q.filter(Grievance.district == district)
        if department: q = q.filter(Grievance.department == department); repeat_q = repeat_q.filter(Grievance.department == department)
        points.append({"date": day.isoformat(), "grievances": q.scalar() or 0, "repeat_grievances": repeat_q.scalar() or 0})
    return ok({"daily": points, "alerts": trend_alerts(db), "period": "last_30_days"})


@router.get("/api/trends/alerts")
def get_alerts(db: Session = Depends(get_db)):
    return ok(trend_alerts(db))


@router.get("/api/recommendations")
def list_recommendations(district: str | None = None, department: str | None = None, db: Session = Depends(get_db)):
    _ensure_recommendations(db)
    query = db.query(Recommendation)
    if district: query = query.filter(Recommendation.district == district)
    if department: query = query.filter(Recommendation.department == department)
    rows = query.order_by(Recommendation.created_at.desc()).all()
    return ok([recommendation_dict(r) for r in rows])


@router.get("/api/recommendations/{recommendation_id}")
def get_recommendation(recommendation_id: int, db: Session = Depends(get_db)):
    rec = db.query(Recommendation).filter(Recommendation.id == recommendation_id).first()
    if not rec: raise HTTPException(404, "Recommendation not found")
    return ok(recommendation_dict(rec))


@router.post("/api/recommendations/{recommendation_id}/decision")
def recommendation_decision(recommendation_id: int, payload: DecisionRequest, db: Session = Depends(get_db), _auth: None = Depends(require_admin_key)):
    rec = db.query(Recommendation).filter(Recommendation.id == recommendation_id).first()
    if not rec: raise HTTPException(404, "Recommendation not found")
    rec.approval_status = payload.decision
    db.add(AuditEvent(event_type="recommendation_decision", entity_type="recommendation", entity_id=rec.id,
                      actor=payload.actor, event_summary=f"Demo workflow decision: {payload.decision}. {payload.comments or ''}"))
    db.commit()
    db.refresh(rec)
    return ok(recommendation_dict(rec), "Demo workflow decision saved. No external government action was taken.")


@router.get("/api/interventions")
def list_interventions(status_filter: str | None = Query(None, alias="status"), district: str | None = None, department: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Intervention)
    if status_filter: query = query.filter(Intervention.status == status_filter)
    if district: query = query.filter(Intervention.district == district)
    if department: query = query.filter(Intervention.department == department)
    rows = query.order_by(Intervention.created_at.desc()).all()
    output = []
    for row in rows:
        item = intervention_dict(row)
        if row.recommendation_id:
            rec = db.query(Recommendation).filter(Recommendation.id == row.recommendation_id).first()
            cluster = db.query(RootCauseCluster).filter(RootCauseCluster.id == rec.root_cause_id).first() if rec and rec.root_cause_id else None
            if cluster:
                item["before_repeat_count"] = cluster.repeat_complaint_count
                item["after_repeat_count"] = None
                item["impact_note"] = "Post-intervention outcome is not yet available."
        output.append(item)
    return ok(output)


@router.post("/api/interventions")
def create_intervention(payload: InterventionCreate, db: Session = Depends(get_db), _auth: None = Depends(require_admin_key)):
    if payload.recommendation_id and not db.query(Recommendation).filter(Recommendation.id == payload.recommendation_id).first():
        raise HTTPException(404, "Recommendation not found")
    obj = Intervention(**payload.model_dump())
    db.add(obj)
    db.flush()
    db.add(AuditEvent(event_type="intervention_created", entity_type="intervention", entity_id=obj.id,
                      actor="demo-officer", event_summary="Intervention record created in demo workflow."))
    db.commit(); db.refresh(obj)
    return ok(intervention_dict(obj), "Demo intervention record created.")


@router.patch("/api/interventions/{intervention_id}")
def update_intervention(intervention_id: int, payload: InterventionUpdate, db: Session = Depends(get_db), _auth: None = Depends(require_admin_key)):
    obj = db.query(Intervention).filter(Intervention.id == intervention_id).first()
    if not obj: raise HTTPException(404, "Intervention not found")
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items(): setattr(obj, key, value)
    db.add(AuditEvent(event_type="intervention_updated", entity_type="intervention", entity_id=obj.id,
                      actor="demo-officer", event_summary=f"Updated fields: {', '.join(changes.keys())}"))
    db.commit(); db.refresh(obj)
    return ok(intervention_dict(obj), "Demo intervention updated.")


@router.post("/api/officer-feedback")
def create_feedback(payload: FeedbackCreate, db: Session = Depends(get_db), _auth: None = Depends(require_admin_key)):
    if payload.finding_type == "root_cause" and not db.query(RootCauseCluster).filter(RootCauseCluster.id == payload.finding_id).first():
        raise HTTPException(404, "Root cause finding not found")
    if payload.finding_type == "recommendation" and not db.query(Recommendation).filter(Recommendation.id == payload.finding_id).first():
        raise HTTPException(404, "Recommendation not found")
    feedback = OfficerFeedback(**payload.model_dump())
    db.add(feedback); db.flush()
    db.add(AuditEvent(event_type="officer_feedback", entity_type=payload.finding_type, entity_id=payload.finding_id,
                      actor="demo-officer", event_summary=f"Feedback decision: {payload.decision}"))
    db.commit(); db.refresh(feedback)
    return ok({"id": feedback.id, "finding_type": feedback.finding_type, "finding_id": feedback.finding_id,
               "decision": feedback.decision, "comments": feedback.comments,
               "reviewed_at": feedback.reviewed_at.isoformat()}, "Feedback recorded.")


@router.get("/api/officer-feedback")
def list_feedback(finding_type: str | None = None, db: Session = Depends(get_db)):
    query = db.query(OfficerFeedback)
    if finding_type: query = query.filter(OfficerFeedback.finding_type == finding_type)
    rows = query.order_by(OfficerFeedback.reviewed_at.desc()).limit(200).all()
    return ok([{"id": f.id, "finding_type": f.finding_type, "finding_id": f.finding_id,
                "decision": f.decision, "comments": f.comments, "reviewed_at": f.reviewed_at.isoformat()} for f in rows])


@router.get("/api/audit")
def list_audit_events(db: Session = Depends(get_db)):
    rows = db.query(AuditEvent).order_by(AuditEvent.timestamp.desc()).limit(200).all()
    return ok([{"id": a.id, "event_type": a.event_type, "entity_type": a.entity_type,
                "entity_id": a.entity_id, "actor": a.actor, "event_summary": a.event_summary,
                "timestamp": a.timestamp.isoformat()} for a in rows])


@router.post("/api/admin/import-csv", dependencies=[Depends(require_admin_key)])
async def import_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "Please upload a CSV file")
    raw = await file.read()
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File exceeds the {settings.max_upload_mb} MB limit")
    try:
        decoded = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(decoded))
        if not reader.fieldnames: raise ValueError("CSV header row is missing")
    except (UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(400, f"Invalid CSV: {exc}")
    column_map = {name.strip().lower(): name for name in reader.fieldnames if name}
    def get(row, *names):
        for name in names:
            actual = column_map.get(name.lower())
            if actual and row.get(actual) not in (None, ""):
                return row.get(actual).strip()
        return None
    required = ["complaint description", "description", "grievance description", "department", "district"]
    if not any(k in column_map for k in required[:3]) or "department" not in column_map or "district" not in column_map:
        raise HTTPException(400, "CSV must include a complaint description, department and district column")
    job = ImportJob(filename=file.filename, status="processing")
    db.add(job); db.flush()
    total = imported = duplicates = invalid = redacted_fields = 0
    errors = []
    for row_number, row in enumerate(reader, start=2):
        total += 1
        description = get(row, "complaint description", "description", "grievance description")
        department = get(row, "department")
        district = get(row, "district")
        if not description or not department or not district:
            invalid += 1
            if len(errors) < 25: errors.append({"row": row_number, "error": "Missing description, department or district"})
            continue
        ref = get(row, "grievance id", "grievance_reference_id", "complaint id", "reference id") or f"IMP-{job.id}-{row_number}"
        exists = db.query(Grievance).filter(Grievance.grievance_reference_id == ref).first()
        if exists:
            duplicates += 1; continue
        redaction = redact_pii(description)
        redacted_fields += redaction.redacted_fields
        date_value = get(row, "received at", "received_at", "date", "registration date")
        received = _parse_datetime(date_value) if date_value else datetime.now(timezone.utc)
        if date_value and received is None:
            invalid += 1
            if len(errors) < 25: errors.append({"row": row_number, "error": "Invalid date format"})
            continue
        reopened = (get(row, "reopened", "is reopened") or "false").lower() in ("true", "1", "yes", "y")
        repeat = (get(row, "repeat indicator", "repeat", "is repeat") or "false").lower() in ("true", "1", "yes", "y")
        g = Grievance(grievance_reference_id=ref, description_redacted=redaction.text,
            department=department, category=(get(row, "category", "grievance category") or classify_grievance(redaction.text)["category"]),
            subcategory=get(row, "subcategory"), district=district, state="Madhya Pradesh",
            tehsil_or_block=get(row, "block", "tehsil"), locality_code=get(row, "locality code", "ward code"),
            received_at=received, status=get(row, "status") or "Open", reopened=reopened,
            repeat_indicator=repeat, language=detect_language(redaction.text), source="department_import")
        db.add(g); imported += 1
    job.total_rows = total; job.imported_rows = imported; job.duplicate_rows = duplicates
    job.invalid_rows = invalid; job.redacted_fields = redacted_fields
    job.errors_json = json.dumps(errors, ensure_ascii=False); job.status = "completed"
    db.add(AuditEvent(event_type="csv_import", entity_type="import_job", entity_id=job.id,
                      actor="admin", event_summary=f"Imported {imported} redacted grievance records from CSV."))
    db.commit()
    if imported:
        refresh_root_cause_clusters(db)
        generate_recommendations(db)
    return ok({"import_id": job.id, "filename": job.filename, "status": job.status,
        "total_rows": total, "imported_rows": imported, "duplicate_rows": duplicates,
        "invalid_rows": invalid, "redacted_fields": redacted_fields, "errors": errors}, "CSV import completed.")


@router.get("/api/admin/imports/{import_id}")
def get_import_job(import_id: int, db: Session = Depends(get_db)):
    job = db.query(ImportJob).filter(ImportJob.id == import_id).first()
    if not job: raise HTTPException(404, "Import job not found")
    return ok({"import_id": job.id, "filename": job.filename, "status": job.status,
        "total_rows": job.total_rows, "imported_rows": job.imported_rows,
        "duplicate_rows": job.duplicate_rows, "invalid_rows": job.invalid_rows,
        "redacted_fields": job.redacted_fields, "errors": json.loads(job.errors_json or "[]")})


@router.post("/api/admin/seed-demo", dependencies=[Depends(require_admin_key)])
def seed_demo(db: Session = Depends(get_db)):
    result = seed_demo_data(db, force=False)
    if result["created"]:
        refresh_root_cause_clusters(db)
        generate_recommendations(db)
    return ok(result)


@router.get("/api/reports/summary")
def report_summary(db: Session = Depends(get_db)):
    return ok(dashboard_data(db))


@router.get("/api/reports/grievances.csv")
def export_grievances_csv(db: Session = Depends(get_db)):
    rows = db.query(Grievance).order_by(Grievance.received_at.desc()).limit(10000).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["grievance_reference_id", "description", "department", "category", "district", "received_at", "status", "repeat_indicator", "reopened"])
    def safe_cell(value):
        text = "" if value is None else str(value)
        if text.startswith(("=", "+", "-", "@", "\t", "\r")):
            return "'" + text
        return text
    for g in rows:
        writer.writerow([safe_cell(g.grievance_reference_id), safe_cell(g.description_redacted),
                         safe_cell(g.department), safe_cell(g.category), safe_cell(g.district),
                         safe_cell(g.received_at.isoformat() if g.received_at else ""),
                         safe_cell(g.status), safe_cell(g.repeat_indicator), safe_cell(g.reopened)])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=jandrishti_grievances_demo.csv"})
