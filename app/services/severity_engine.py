"""
app/services/severity_engine.py
Upgraded multi-factor AI severity scoring engine for EcoWatch AI.
"""
from app.models import WasteReport
from extensions import db

# Factors configuration
CATEGORY_SCORES = {
    "Hazardous": 40,
    "Residual": 20,
    "Recyclable": 10,
    "Biodegradable": 5
}

KEYWORD_SCORES = {
    "clog": 25, "canal": 25, "creek": 25, "river": 25, "flood": 25, "waterway": 25, "drain": 25,
    "overflowing": 20, "dumped": 20, "dump": 20, "pile": 20, "accumulation": 20,
    "smelly": 15, "rotting": 15, "stench": 15, "odor": 15,
    "scattered": 10, "messy": 10, "litter": 10
}

LOCATION_KEYWORDS = [
    "school", "playground", "park", "hospital", "clinic", "market",
    "plaza", "church", "canal", "river", "creek", "waterway", "drainage"
]

def evaluate_severity(category, description, barangay_id, lat=None, lng=None):
    """
    Computes priority_score (0-100) and severity ('Low', 'Moderate', 'High', 'Critical')
    based on waste category, user description keywords, report location, and historical hotspot counts.
    """
    description_lower = (description or "").lower()

    # 1. Base Category Score (max 40)
    category_score = CATEGORY_SCORES.get(category, 5)

    # 2. Description/Image Content Analysis (max 25)
    description_score = 0
    matched_desc_words = []
    for word, score in KEYWORD_SCORES.items():
        if word in description_lower:
            # We want to take the highest scoring matched word or sum them up to max 25
            description_score += score
            matched_desc_words.append(word)
    description_score = min(description_score, 25)

    # 3. Location Proximity Check (max 20)
    # Check if user description mentions proximity to sensitive areas or waterways
    proximity_score = 0
    matched_loc_words = []
    for word in LOCATION_KEYWORDS:
        if word in description_lower:
            proximity_score = 20
            matched_loc_words.append(word)
            break  # Max score reached

    # 4. Historical Hotspot Data (max 15)
    # Find how many active reports currently exist in this barangay
    hotspot_score = 0
    active_reports_count = 0
    try:
        active_reports_count = db.session.query(WasteReport).filter(
            WasteReport.barangay_id == barangay_id,
            WasteReport.status.in_(["Pending", "In Progress", "Scheduled"])
        ).count()
        if active_reports_count >= 15:
            hotspot_score = 15
        elif active_reports_count >= 8:
            hotspot_score = 10
        elif active_reports_count >= 3:
            hotspot_score = 5
    except Exception as e:
        print(f"Error querying active reports for hotspot score: {e}")
        hotspot_score = 0

    # Calculate Total Priority Score (0-100)
    total_score = category_score + description_score + proximity_score + hotspot_score
    total_score = min(total_score, 100)

    # Map to Severity levels
    if total_score >= 85:
        severity = "Critical"
    elif total_score >= 60:
        severity = "High"
    elif total_score >= 30:
        severity = "Moderate"
    else:
        severity = "Low"

    # Compile breakdown details
    scoring_details = {
        "category_score": {
            "value": category_score,
            "category": category
        },
        "description_score": {
            "value": description_score,
            "matched_words": matched_desc_words
        },
        "proximity_score": {
            "value": proximity_score,
            "matched_words": matched_loc_words
        },
        "hotspot_score": {
            "value": hotspot_score,
            "active_reports_count": active_reports_count
        },
        "total_score": total_score
    }

    # Generate AI Reasoning/Explanation (Phase 4)
    reasoning_parts = []
    reasoning_parts.append(f"Classified as {category} Waste.")
    
    if matched_desc_words:
        reasoning_parts.append(f"Incident flags detected: {', '.join(matched_desc_words)} (+{description_score} priority).")
    
    if proximity_score > 0:
        reasoning_parts.append(f"Located near high-risk/sensitive areas like: {', '.join(matched_loc_words)} (+{proximity_score} priority).")
        
    if hotspot_score > 0:
        reasoning_parts.append(f"Barangay has {active_reports_count} active reports (+{hotspot_score} priority for recurring hotspot).")

    reasoning_parts.append(f"Severity set to {severity} based on priority score of {total_score}/100.")
    explanation = " ".join(reasoning_parts)

    return {
        "severity": severity,
        "priority_score": total_score,
        "scoring_details": scoring_details,
        "explanation": explanation
    }
