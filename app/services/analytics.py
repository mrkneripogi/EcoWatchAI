"""
app/services/analytics.py
Aggregation helpers used by the dashboards and the API endpoints.
All queries go through SQLAlchemy.
"""
from sqlalchemy import func
from extensions import db
from app.models import (
    WasteReport, User, Barangay, AuditLog,
    ROLE_RESIDENT,
)


# ---------------------------------------------------------------------------
# Resident
# ---------------------------------------------------------------------------
def resident_summary(resident_id):
    base = WasteReport.query.filter_by(resident_id=resident_id)
    return {
        "total": base.count(),
        "pending": base.filter_by(status="Pending").count(),
        "in_progress": base.filter_by(status="In Progress").count(),
        "resolved": base.filter_by(status="Resolved").count(),
    }


# ---------------------------------------------------------------------------
# Barangay admin
# ---------------------------------------------------------------------------
def barangay_summary(barangay_id):
    base = WasteReport.query.filter_by(barangay_id=barangay_id)
    return {
        "total": base.count(),
        "pending": base.filter_by(status="Pending").count(),
        "in_progress": base.filter_by(status="In Progress").count(),
        "scheduled": base.filter_by(status="Scheduled").count(),
        "resolved": base.filter_by(status="Resolved").count(),
        "high_severity": base.filter_by(severity="High").count(),
    }


def _count_by(column, **filters):
    q = db.session.query(column, func.count(WasteReport.id)).group_by(column)
    if filters:
        q = q.filter_by(**filters)
    return {str(k): v for k, v in q.all() if k is not None}


def barangay_chart_data(barangay_id):
    return {
        "by_status": _count_by(WasteReport.status, barangay_id=barangay_id),
        "by_category": _count_by(WasteReport.waste_category, barangay_id=barangay_id),
        "by_severity": _count_by(WasteReport.severity, barangay_id=barangay_id),
    }


# ---------------------------------------------------------------------------
# City officer
# ---------------------------------------------------------------------------
def city_summary():
    total = WasteReport.query.count()
    resolved = WasteReport.query.filter_by(status="Resolved").count()
    resolved_rate = round((resolved / total) * 100, 1) if total else 0.0
    return {
        "total": total,
        "barangays": Barangay.query.count(),
        "resolved": resolved,
        "resolved_rate": resolved_rate,
        "high_severity": WasteReport.query.filter_by(severity="High").count(),
    }


def reports_by_barangay():
    rows = (
        db.session.query(Barangay.name, func.count(WasteReport.id))
        .outerjoin(WasteReport, WasteReport.barangay_id == Barangay.id)
        .group_by(Barangay.id, Barangay.name)
        .order_by(func.count(WasteReport.id).desc())
        .all()
    )
    return {name: count for name, count in rows}


def reports_by_category():
    return _count_by(WasteReport.waste_category)


def monthly_trends():
    """Returns ordered list of {'month': 'YYYY-MM', 'count': n}.

    Grouping is done in Python so this works on both MySQL and SQLite without
    relying on database-specific date functions.
    """
    from collections import OrderedDict

    rows = (
        db.session.query(WasteReport.date_submitted)
        .filter(WasteReport.date_submitted.isnot(None))
        .all()
    )
    buckets = OrderedDict()
    for (submitted,) in rows:
        key = submitted.strftime("%Y-%m")
        buckets[key] = buckets.get(key, 0) + 1

    ordered = sorted(buckets.items(), key=lambda kv: kv[0])
    return [{"month": m, "count": c} for m, c in ordered]


def top_barangays(limit=5):
    data = reports_by_barangay()
    items = sorted(data.items(), key=lambda kv: kv[1], reverse=True)
    return items[:limit]


def map_points(barangay_id=None):
    """Return a list of report points for Leaflet maps."""
    q = WasteReport.query.filter(
        WasteReport.latitude.isnot(None), WasteReport.longitude.isnot(None)
    )
    if barangay_id:
        q = q.filter_by(barangay_id=barangay_id)
    points = []
    for r in q.all():
        points.append({
            "id": r.id,
            "ticket_no": r.ticket_no,
            "title": r.title,
            "lat": float(r.latitude),
            "lng": float(r.longitude),
            "category": r.waste_category or "Unclassified",
            "severity": r.severity,
            "status": r.status,
            "color": r.category_color,
        })
    return points


# ---------------------------------------------------------------------------
# System admin
# ---------------------------------------------------------------------------
def system_summary():
    return {
        "total_users": User.query.count(),
        "active_users": User.query.filter_by(is_active=True).count(),
        "residents": User.query.filter_by(role=ROLE_RESIDENT).count(),
        "total_reports": WasteReport.query.count(),
        "total_barangays": Barangay.query.count(),
    }


def latest_audit_logs(limit=15):
    return AuditLog.query.order_by(AuditLog.created_at.desc()).limit(limit).all()


def ai_metrics():
    """Compiles key performance metrics of the AI classification pipeline."""
    from app.models import WasteReport, AIFeedbackLog
    
    # 1. Total predictions
    total_preds = db.session.query(func.count(WasteReport.id)).filter(
        WasteReport.ai_confidence > 0
    ).scalar() or 0

    # 2. Corrected predictions
    corrected_preds = db.session.query(func.count(AIFeedbackLog.id)).scalar() or 0

    # 3. Accuracy rate
    if total_preds > 0:
        accuracy = round(((total_preds - corrected_preds) / total_preds) * 100, 1)
    else:
        accuracy = 100.0

    # 4. Review rate
    needs_review = db.session.query(func.count(WasteReport.id)).filter(
        (WasteReport.review_required == True) | 
        (WasteReport.ai_status.in_(["Needs Review", "Manual Classification Required"]))
    ).scalar() or 0
    review_rate = round((needs_review / total_preds) * 100, 1) if total_preds else 0.0

    # 5. Average confidence
    avg_conf = db.session.query(func.avg(WasteReport.ai_confidence)).filter(
        WasteReport.ai_confidence > 0
    ).scalar()
    avg_confidence = round(float(avg_conf), 1) if avg_conf else 0.0

    # 6. Average response time
    avg_resp = db.session.query(func.avg(WasteReport.prediction_time_ms)).filter(
        WasteReport.prediction_time_ms.isnot(None)
    ).scalar()
    avg_response_time = round(float(avg_resp), 1) if avg_resp else 0.0

    # 7. Common categories
    categories = db.session.query(WasteReport.waste_category, func.count(WasteReport.id))\
        .filter(WasteReport.waste_category.isnot(None))\
        .group_by(WasteReport.waste_category)\
        .order_by(func.count(WasteReport.id).desc())\
        .all()
    most_common = {cat: count for cat, count in categories}

    return {
        "total_predictions": total_preds,
        "accuracy_rate": accuracy,
        "review_rate": review_rate,
        "corrected_predictions": corrected_preds,
        "average_confidence": avg_confidence,
        "average_response_time": avg_response_time,
        "most_common_waste_types": most_common
    }

