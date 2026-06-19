"""
app/services/hotspot_engine.py
Advanced hotspot analytics service providing spatial clustering, trend graphs, and distributions.
"""
from datetime import datetime
from sqlalchemy import func
from extensions import db
from app.models import WasteReport, Barangay

def get_hotspot_analytics(barangay_id=None, date_from=None, date_to=None,
                          category=None, severity=None, status=None):
    """
    Builds a dynamically filtered query and aggregates results.
    Excludes duplicate/linked tickets (parent_report_id is not null) from stats to prevent clutter.
    """
    q = db.session.query(WasteReport).filter(WasteReport.parent_report_id.is_(None))

    # Apply filters
    if barangay_id:
        q = q.filter(WasteReport.barangay_id == int(barangay_id))
    if date_from:
        try:
            dt_from = datetime.strptime(date_from, "%Y-%m-%d")
            q = q.filter(WasteReport.date_submitted >= dt_from)
        except ValueError:
            pass
    if date_to:
        try:
            dt_to = datetime.strptime(date_to, "%Y-%m-%d")
            # Include the entire end day
            q = q.filter(WasteReport.date_submitted <= dt_to.replace(hour=23, minute=59, second=59))
        except ValueError:
            pass
    if category:
        q = q.filter(WasteReport.waste_category == category)
    if severity:
        q = q.filter(WasteReport.severity == severity)
    if status:
        q = q.filter(WasteReport.status == status)

    reports = q.all()

    # 1. Heatmap Points
    heatmap_points = []
    for r in reports:
        if r.latitude is not None and r.longitude is not None:
            heatmap_points.append({
                "lat": float(r.latitude),
                "lng": float(r.longitude),
                "weight": float(r.priority_score or 15) / 100.0,
                "ticket_no": r.ticket_no,
                "category": r.waste_category or "Residual",
                "severity": r.severity
            })

    # 2. Category Distribution
    by_category = {}
    for r in reports:
        cat = r.waste_category or "Unclassified"
        by_category[cat] = by_category.get(cat, 0) + 1

    # 3. Severity Distribution
    by_severity = {}
    for r in reports:
        sev = r.severity or "Low"
        by_severity[sev] = by_severity.get(sev, 0) + 1

    # 4. Barangay Distribution
    by_barangay = {}
    for r in reports:
        b_name = r.barangay.name if r.barangay else "Unknown"
        by_barangay[b_name] = by_barangay.get(b_name, 0) + 1

    # 5. Top Hotspots (Cluster reports matching coordinates to 4 decimal places ~ 11 meters)
    coord_groups = {}
    for r in reports:
        if r.latitude is None or r.longitude is None:
            continue
        # Key on rounded lat,lng
        key = (round(float(r.latitude), 4), round(float(r.longitude), 4))
        if key not in coord_groups:
            coord_groups[key] = {
                "lat": key[0],
                "lng": key[1],
                "reports_count": 0,
                "highest_priority": 0,
                "barangay_name": r.barangay.name if r.barangay else "Unknown",
                "representative_address": r.readable_address or "Parañaque"
            }
        coord_groups[key]["reports_count"] += (r.duplicate_count or 1)
        coord_groups[key]["highest_priority"] = max(coord_groups[key]["highest_priority"], r.priority_score or 0)

    # Sort hotspots by reports_count desc, then priority desc
    sorted_hotspots = sorted(
        coord_groups.values(),
        key=lambda k: (k["reports_count"], k["highest_priority"]),
        reverse=True
    )
    top_10_hotspots = sorted_hotspots[:10]

    # Sort distributions for rankings
    most_common_waste = sorted(by_category.items(), key=lambda kv: kv[1], reverse=True)
    most_reported_barangays = sorted(by_barangay.items(), key=lambda kv: kv[1], reverse=True)

    return {
        "heatmap_points": heatmap_points,
        "by_category": by_category,
        "by_severity": by_severity,
        "by_barangay": by_barangay,
        "top_10_hotspots": top_10_hotspots,
        "most_common_waste_types": most_common_waste,
        "most_reported_barangays": most_reported_barangays,
        "total_filtered_count": len(reports)
    }
