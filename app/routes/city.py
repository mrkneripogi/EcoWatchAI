"""
app/routes/city.py
City Environmental Officer routes: citywide dashboard, all reports, CSV export.
Read-only access to report data across all barangays.
"""
from flask import (
    Blueprint, render_template, request, Response, abort,
)
from flask_login import login_required, current_user

from extensions import db
from app.models import (
    WasteReport, Barangay, REPORT_STATUSES, WASTE_CATEGORIES, SEVERITIES,
    ROLE_CITY_OFFICER,
)
from app.routes import role_required
from app.services import analytics
from app.services.exports import reports_to_csv
from app.services.audit import log_action

city_bp = Blueprint("city", __name__)


@city_bp.route("/dashboard")
@role_required(ROLE_CITY_OFFICER)
def dashboard():
    summary = analytics.city_summary()
    by_barangay = analytics.reports_by_barangay()
    by_category = analytics.reports_by_category()
    trends = analytics.monthly_trends()
    top = analytics.top_barangays(limit=5)
    high_priority = (WasteReport.query
                     .filter(WasteReport.severity == "High")
                     .order_by(WasteReport.date_submitted.desc())
                     .limit(8).all())
    return render_template("city/dashboard.html", summary=summary,
                           by_barangay=by_barangay, by_category=by_category,
                           trends=trends, top=top, high_priority=high_priority)


@city_bp.route("/reports")
@role_required(ROLE_CITY_OFFICER)
def reports():
    barangay_id = request.args.get("barangay_id")
    status = request.args.get("status")
    category = request.args.get("category")
    severity = request.args.get("severity")

    q = WasteReport.query.filter(WasteReport.parent_report_id.is_(None))
    if barangay_id:
        q = q.filter_by(barangay_id=int(barangay_id))
    if status:
        q = q.filter_by(status=status)
    if category:
        q = q.filter_by(waste_category=category)
    if severity:
        q = q.filter_by(severity=severity)

    items = q.order_by(WasteReport.date_submitted.desc()).all()
    barangays = Barangay.query.order_by(Barangay.name).all()
    return render_template("city/reports.html", reports=items, barangays=barangays,
                           statuses=REPORT_STATUSES, categories=WASTE_CATEGORIES,
                           severities=SEVERITIES, filters=request.args)


@city_bp.route("/export/reports.csv")
@role_required(ROLE_CITY_OFFICER)
def export_reports():
    csv_data = reports_to_csv()
    log_action(current_user.id, "CSV exported", "report", None,
               "City officer exported reports.csv")
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=ecowatch_reports.csv"},
    )


@city_bp.route("/reports/<int:report_id>")
@role_required(ROLE_CITY_OFFICER)
def report_detail(report_id):
    report = db.session.get(WasteReport, report_id)
    if report is None:
        abort(404)
    history = report.history.all()
    
    import json
    scoring_details = None
    if report.ai_scoring_details:
        try:
            scoring_details = json.loads(report.ai_scoring_details)
        except Exception:
            pass

    return render_template("city/report_detail.html", report=report,
                           history=history, scoring_details=scoring_details)



@city_bp.route("/ai-analytics")
@role_required(ROLE_CITY_OFFICER)
def ai_analytics():
    barangay_id = request.args.get("barangay_id", type=int)
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    from app.services.hotspot_engine import get_hotspot_analytics
    from app.services.analytics import ai_metrics

    ai_data = get_hotspot_analytics(
        barangay_id=barangay_id,
        date_from=date_from,
        date_to=date_to
    )

    metrics = ai_metrics()
    barangays = Barangay.query.order_by(Barangay.name).all()

    return render_template(
        "admin/ai_analytics.html",
        metrics=metrics,
        hotspots=ai_data["top_10_hotspots"],
        by_category=ai_data["by_category"],
        by_severity=ai_data["by_severity"],
        total_count=ai_data["total_filtered_count"],
        barangays=barangays,
        filters=request.args
    )
