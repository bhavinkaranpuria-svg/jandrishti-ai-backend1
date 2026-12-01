"""Transparent keyword-based baseline for department/category mapping.

This is a starter taxonomy mapper, not a trained classifier. Replace or augment
it with a supervised model once reviewed, labeled grievance data is available.
"""

RULES = [
    ("Water Supply", "Public Health Engineering", ["water", "पानी", "नल", "जल आपूर्ति", "पेयजल", "pipeline", "पाइपलाइन"]),
    ("Electricity", "Energy Department", ["electricity", "power cut", "बिजली", "लाइट", "विद्युत", "transformer", "ट्रांसफॉर्मर"]),
    ("Scholarship", "Department of Education", ["scholarship", "छात्रवृत्ति", "वजीफा", "stipend", "शिक्षा"]),
    ("Roads", "Public Works Department", ["road", "pothole", "सड़क", "गड्ढा", "मार्ग", "drainage", "नाली"]),
    ("Healthcare", "Health Department", ["hospital", "medicine", "दवा", "अस्पताल", "स्वास्थ्य", "doctor", "चिकित्सा"]),
    ("Revenue Services", "Revenue Department", ["income certificate", "नामांतरण", "खसरा", "खतौनी", "आय प्रमाण", "revenue", "भूमि"]),
]


def classify_grievance(text: str) -> dict:
    normalized = (text or "").lower()
    best = None
    best_hits = []
    for category, department, keywords in RULES:
        hits = [keyword for keyword in keywords if keyword.lower() in normalized]
        if len(hits) > len(best_hits):
            best = (category, department)
            best_hits = hits
    if not best:
        return {"category": "Unclassified", "department": None, "confidence_score": 0.0,
                "matched_terms": [], "method": "keyword_taxonomy_baseline",
                "note": "No configured taxonomy terms matched. Human review is required."}
    confidence = min(0.85, 0.50 + 0.12 * len(best_hits))
    return {"category": best[0], "department": best[1], "confidence_score": round(confidence * 100, 1),
            "matched_terms": best_hits, "method": "keyword_taxonomy_baseline",
            "note": "Baseline keyword mapping, not a trained supervised model. Review before use."}
