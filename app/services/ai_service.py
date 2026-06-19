"""
app/services/ai_service.py
AI Orchestrator. Coordinates classification, duplicate detection, and severity assessment.
"""
import json
from extensions import db
from app.models import WasteReport
from app.services.classifier import classify_waste
from app.services.severity_engine import evaluate_severity
from app.services.duplicate_detector import find_duplicate

def process_report_ai(image_path=None, description="", filename="",
                       barangay_id=None, lat=None, lng=None, date_submitted=None):
    """
    Coordinates AI classification, duplicate detection, and multi-factor severity scoring.
    Returns a dictionary of fields to be written to the WasteReport model.
    """
    # 1. Image Classification (Phase 1)
    class_res = classify_waste(
        image_path=image_path,
        description=description,
        filename=filename,
    )
    category = class_res["category"]
    confidence = class_res["confidence"]
    prediction_time_ms = class_res["prediction_time"]

    # 2. Duplicate Incident Detection (Phase 5)
    # Scan active reports for spatial-temporal-visual matching
    parent_report_id = None
    if lat is not None and lng is not None:
        parent_report_id = find_duplicate(
            lat=lat,
            lng=lng,
            category=category,
            image_path=image_path,
            date_submitted=date_submitted
        )

    # 3. Multi-Factor Severity Scoring (Phase 3)
    scoring = evaluate_severity(
        category=category,
        description=description,
        barangay_id=barangay_id,
        lat=lat,
        lng=lng
    )
    severity = scoring["severity"]
    priority_score = scoring["priority_score"]
    scoring_details = scoring["scoring_details"]
    ai_explanation = scoring["explanation"]

    # 4. Confidence-Based AI Decision Thresholds (Phase 2)
    # Confidence >= 85% -> "AI Verified"
    # Confidence 60% - 84% -> "Needs Review"
    # Confidence < 60% -> "Manual Classification Required"
    if confidence >= 85.0:
        ai_status = "AI Verified"
        review_required = False
    elif confidence >= 60.0:
        ai_status = "Needs Review"
        review_required = True
    else:
        ai_status = "Manual Classification Required"
        review_required = True

    # If it is a duplicate report, we link it and increment parent count
    if parent_report_id:
        try:
            parent_report = db.session.get(WasteReport, parent_report_id)
            if parent_report:
                parent_report.duplicate_count += 1
                # If parent was marked resolved, but duplicates keep coming, maybe it needs review
                if parent_report.status == "Resolved":
                    parent_report.status = "In Progress"  # reopen it!
                db.session.add(parent_report)
        except Exception as e:
            print(f"Error incrementing parent duplicate count: {e}")

    # Compile result mapping directly to model columns
    return {
        "waste_category": category,
        "ai_confidence": confidence,
        "prediction_time_ms": prediction_time_ms,
        "severity": severity,
        "priority_score": priority_score,
        "ai_scoring_details": json.dumps(scoring_details),
        "ai_explanation": ai_explanation,
        "ai_status": ai_status,
        "review_required": review_required,
        "parent_report_id": parent_report_id
    }
