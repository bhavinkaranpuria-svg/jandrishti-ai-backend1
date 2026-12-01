from datetime import datetime, timedelta, timezone
import random
from sqlalchemy.orm import Session
from app.models import Grievance, AuditEvent
from app.utils.pii_redaction import redact_pii
from app.utils.text import detect_language

DISTRICTS = ["Indore", "Bhopal", "Ujjain", "Dewas", "Jabalpur"]
DEPT_CATEGORY = [
    ("Public Health Engineering", "Water Supply"),
    ("Energy Department", "Electricity"),
    ("Department of Education", "Scholarship"),
    ("Public Works Department", "Roads"),
    ("Health Department", "Healthcare"),
    ("Revenue Department", "Revenue Services"),
]
SAMPLES = {
    "Water Supply": [
        "हमारे क्षेत्र में पिछले कई दिनों से पानी नहीं आ रहा है।",
        "There has been no water supply in our locality for several days.",
        "नल में बहुत कम पानी आता है और सप्लाई नियमित नहीं है।",
        "Water supply stops frequently in our ward, please inspect the pipeline.",
        "हमारे मोहल्ले में पानी की सप्लाई बार बार बंद हो जाती है।",
    ],
    "Electricity": [
        "हमारे इलाके में बार बार बिजली जा रही है।",
        "Frequent power cuts are happening in our area.",
        "बिजली की समस्या कई दिनों से बनी हुई है।",
        "Repeated electricity interruptions in the same locality.",
    ],
    "Scholarship": [
        "मेरी छात्रवृत्ति की राशि अभी तक खाते में नहीं आई है।",
        "My scholarship payment has not been credited yet.",
        "छात्रवृत्ति आवेदन कई सप्ताह से लंबित है।",
        "Scholarship application is pending document verification for weeks.",
    ],
    "Roads": [
        "हमारी कॉलोनी की सड़क में बड़े गड्ढे हैं और मरम्मत नहीं हुई।",
        "The road in our locality has potholes and needs repair.",
        "बारिश के बाद सड़क पर पानी भर जाता है।",
        "Road repair work has not been completed despite repeated complaints.",
    ],
    "Healthcare": [
        "सरकारी अस्पताल में जरूरी दवाइयां उपलब्ध नहीं हैं।",
        "Essential medicines are unavailable at the public health facility.",
        "अस्पताल में जांच के लिए बहुत लंबा इंतजार करना पड़ता है।",
    ],
    "Revenue Services": [
        "आय प्रमाण पत्र के आवेदन की स्थिति कई दिनों से नहीं बदली है।",
        "My income certificate application has been pending for many days.",
        "नामांतरण आवेदन की प्रक्रिया में देरी हो रही है।",
    ],
}


def seed_demo_data(db: Session, count: int = 500, force: bool = False) -> dict:
    existing = db.query(Grievance).count()
    if existing and not force:
        return {"created": 0, "existing": existing, "message": "Database already contains grievances; skipped seeding."}
    if force:
        db.query(Grievance).delete(synchronize_session=False)
        db.commit()

    random.seed(1812026)
    now = datetime.now(timezone.utc)
    # Deliberately concentrated patterns to demonstrate cluster discovery.
    concentrations = [
        ("Indore", "Public Health Engineering", "Water Supply", 100),
        ("Ujjain", "Energy Department", "Electricity", 85),
        ("Bhopal", "Department of Education", "Scholarship", 75),
        ("Dewas", "Public Works Department", "Roads", 70),
        ("Jabalpur", "Health Department", "Healthcare", 55),
    ]
    specs = []
    for district, dept, category, n in concentrations:
        specs.extend([(district, dept, category)] * n)
    while len(specs) < count:
        district = random.choice(DISTRICTS)
        dept, category = random.choice(DEPT_CATEGORY)
        specs.append((district, dept, category))
    specs = specs[:count]
    random.shuffle(specs)

    objects = []
    for idx, (district, dept, category) in enumerate(specs, start=1):
        raw = random.choice(SAMPLES[category])
        redacted = redact_pii(raw)
        days_ago = random.randint(0, 89)
        received = now - timedelta(days=days_ago, hours=random.randint(0, 23))
        repeat = random.random() < (0.30 if category in ("Water Supply", "Electricity", "Roads") else 0.20)
        reopened = random.random() < 0.10
        status = random.choices(["Open", "In Progress", "Resolved", "Closed"], [20, 20, 35, 25])[0]
        resolution_date = received + timedelta(days=random.randint(1, 12)) if status in ("Resolved", "Closed") else None
        locality = f"{district[:3].upper()}-ZONE-{random.randint(1, 8):02d}"
        objects.append(Grievance(
            grievance_reference_id=f"JD-DEMO-{idx:05d}", description_redacted=redacted.text,
            department=dept, category=category, state="Madhya Pradesh", district=district,
            tehsil_or_block=f"{district} Block {random.randint(1, 4)}", locality_code=locality,
            received_at=received, status=status, reopened=reopened, repeat_indicator=repeat,
            resolution_date=resolution_date, resolution_quality_signal=random.choice(["unknown", "citizen_feedback_pending", "satisfactory", None]),
            language=detect_language(redacted.text), source="demo"))
    db.add_all(objects)
    db.add(AuditEvent(event_type="demo_data_seeded", entity_type="dataset", entity_id=None,
                      actor="system", event_summary=f"Seeded {len(objects)} fictional demo grievances."))
    db.commit()
    return {"created": len(objects), "existing": 0, "message": "Synthetic demo data created."}
