from fastapi.testclient import TestClient
from app.main import app


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_dashboard_endpoint():
    with TestClient(app) as client:
        response = client.get("/api/dashboard")
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert "kpis" in body["data"]
        assert body["data"]["kpis"]["total_grievances_analysed"] >= 0


def test_grievances_endpoint_has_pagination():
    with TestClient(app) as client:
        response = client.get("/api/grievances?page=1&page_size=5")
        assert response.status_code == 200
        body = response.json()
        assert len(body["data"]) <= 5
        assert "pagination" in body


def test_root_causes_endpoint():
    with TestClient(app) as client:
        response = client.get("/api/root-causes")
        assert response.status_code == 200
        assert isinstance(response.json()["data"], list)


def test_classification_endpoint_supports_hindi():
    with TestClient(app) as client:
        response = client.post("/api/classify", json={"description": "हमारे गांव में पानी नहीं आ रहा है"})
        assert response.status_code == 200
        assert response.json()["data"]["category"] == "Water Supply"
        assert response.json()["data"]["language"] == "Hindi"


def test_root_cause_evidence_endpoint():
    with TestClient(app) as client:
        clusters = client.get("/api/root-causes").json()["data"]
        assert clusters
        response = client.get(f"/api/root-causes/{clusters[0]['id']}/evidence")
        assert response.status_code == 200
        assert "interpretation" in response.json()["data"]["evidence"]


def test_recommendation_decision_and_intervention_workflow():
    with TestClient(app) as client:
        recommendations = client.get("/api/recommendations").json()["data"]
        assert recommendations
        rec = recommendations[0]
        decision = client.post(f"/api/recommendations/{rec['id']}/decision", json={"decision": "Needs Review"})
        assert decision.status_code == 200
        created = client.post("/api/interventions", json={
            "recommendation_id": rec["id"], "title": "Demo inspection action",
            "department": rec["department"], "district": rec["district"], "status": "In Progress"
        })
        assert created.status_code == 200
        intervention_id = created.json()["data"]["id"]
        updated = client.patch(f"/api/interventions/{intervention_id}", json={"status": "Completed"})
        assert updated.status_code == 200
        assert updated.json()["data"]["status"] == "Completed"


def test_officer_feedback_is_saved():
    with TestClient(app) as client:
        clusters = client.get("/api/root-causes").json()["data"]
        response = client.post("/api/officer-feedback", json={
            "finding_type": "root_cause", "finding_id": clusters[0]["id"],
            "decision": "Needs Review", "comments": "Check maintenance records"
        })
        assert response.status_code == 200
        assert response.json()["data"]["decision"] == "Needs Review"


def test_csv_import_redacts_personal_information():
    csv_content = (
        "grievance_id,description,department,category,district,received_at\n"
        "IMPORT-TEST-001,Call 9876543210 for water issue,Public Health Engineering,Water Supply,Indore,2026-11-29T10:00:00+05:30\n"
    )
    with TestClient(app) as client:
        response = client.post("/api/admin/import-csv", files={
            "file": ("test-import.csv", csv_content.encode("utf-8"), "text/csv")
        })
        assert response.status_code == 200
        assert response.json()["data"]["imported_rows"] == 1
        assert response.json()["data"]["redacted_fields"] == 1
