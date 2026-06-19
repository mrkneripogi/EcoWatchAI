"""
app/routes/admin.py
Barangay administrator routes. Admins are scoped to their assigned barangay.
"""
from datetime import datetime

from flask import (
    Blueprint, render_template, redirect, url_for, request, flash, abort,
)
from flask_login import login_required, current_user

from extensions import db
from app.models import (
    WasteReport, ReportStatusHistory, CollectionSchedule, Notification,
    REPORT_STATUSES, SCHEDULE_STATUSES, ROLE_BARANGAY_ADMIN,
)
from app.routes import role_required
from app.services.audit import log_action
from app.services import notifications as notif_service
from app.services import analytics

admin_bp = Blueprint("admin", __name__)


def _require_barangay():
    """Ensure the logged-in admin has an assigned barangay."""
    if current_user.barangay_id is None:
        abort(403)
    return current_user.barangay_id


@admin_bp.route("/dashboard")
@role_required(ROLE_BARANGAY_ADMIN)
def dashboard():
    bid = _require_barangay()
    summary = analytics.barangay_summary(bid)
    charts = analytics.barangay_chart_data(bid)
    recent = (WasteReport.query.filter_by(barangay_id=bid)
              .order_by(WasteReport.date_submitted.desc()).limit(8).all())
    schedules = (CollectionSchedule.query.filter_by(barangay_id=bid)
                 .order_by(CollectionSchedule.schedule_date.desc()).limit(5).all())
    return render_template("admin/dashboard.html", summary=summary, charts=charts,
                           recent=recent, schedules=schedules,
                           barangay=current_user.barangay)


@admin_bp.route("/reports")
@role_required(ROLE_BARANGAY_ADMIN)
def reports():
    bid = _require_barangay()
    status = request.args.get("status")
    category = request.args.get("category")
    severity = request.args.get("severity")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    q = WasteReport.query.filter_by(barangay_id=bid).filter(WasteReport.parent_report_id.is_(None))
    if status:
        q = q.filter_by(status=status)
    if category:
        q = q.filter_by(waste_category=category)
    if severity:
        q = q.filter_by(severity=severity)
    if date_from:
        try:
            q = q.filter(WasteReport.date_submitted >= datetime.strptime(date_from, "%Y-%m-%d"))
        except ValueError:
            pass
    if date_to:
        try:
            q = q.filter(WasteReport.date_submitted <= datetime.strptime(date_to, "%Y-%m-%d"))
        except ValueError:
            pass

    items = q.order_by(WasteReport.priority_score.desc(),
                       WasteReport.date_submitted.desc()).all()
    return render_template("admin/reports.html", reports=items,
                           statuses=REPORT_STATUSES,
                           filters=request.args, barangay=current_user.barangay)


@admin_bp.route("/reports/<int:report_id>")
@role_required(ROLE_BARANGAY_ADMIN)
def report_detail(report_id):
    bid = _require_barangay()
    report = db.session.get(WasteReport, report_id)
    if report is None:
        abort(404)
    if report.barangay_id != bid:
        abort(403)  # admins cannot view other barangays' reports
    history = report.history.all()

    import json
    scoring_details = None
    if report.ai_scoring_details:
        try:
            scoring_details = json.loads(report.ai_scoring_details)
        except Exception:
            pass

    return render_template("admin/report_detail.html", report=report,
                           history=history, statuses=REPORT_STATUSES,
                           scoring_details=scoring_details)


@admin_bp.route("/reports/<int:report_id>/update-status", methods=["POST"])
@role_required(ROLE_BARANGAY_ADMIN)
def update_status(report_id):
    bid = _require_barangay()
    report = db.session.get(WasteReport, report_id)
    if report is None:
        abort(404)
    if report.barangay_id != bid:
        abort(403)

    new_status = request.form.get("status")
    note = request.form.get("note", "").strip()

    if new_status not in REPORT_STATUSES:
        flash("Invalid status.", "danger")
        return redirect(url_for("admin.report_detail", report_id=report_id))

    old_status = report.status
    report.status = new_status
    if new_status == "Resolved" and report.date_resolved is None:
        report.date_resolved = datetime.utcnow()
    if new_status != "Resolved":
        report.date_resolved = None

    db.session.add(ReportStatusHistory(
        report_id=report.id, changed_by=current_user.id,
        old_status=old_status, new_status=new_status,
        notes=note or f"Status changed to {new_status}.",
    ))

    # Notify the resident
    notif_service.create_notification(
        report.resident_id,
        f"Report {report.ticket_no} updated",
        f"Status changed from {old_status} to {new_status}." +
        (f" Note: {note}" if note else ""),
        report_id=report.id,
    )
    db.session.commit()

    log_action(current_user.id, "Admin updated status", "report", report.id,
               f"{old_status} -> {new_status}")
    flash(f"Report status updated to {new_status}.", "success")
    return redirect(url_for("admin.report_detail", report_id=report_id))


@admin_bp.route("/schedules")
@role_required(ROLE_BARANGAY_ADMIN)
def schedules():
    bid = _require_barangay()
    items = (CollectionSchedule.query.filter_by(barangay_id=bid)
             .order_by(CollectionSchedule.schedule_date.desc()).all())
    return render_template("admin/schedules.html", schedules=items,
                           statuses=SCHEDULE_STATUSES,
                           barangay=current_user.barangay)


@admin_bp.route("/schedules/create", methods=["POST"])
@role_required(ROLE_BARANGAY_ADMIN)
def create_schedule():
    bid = _require_barangay()
    schedule_date = request.form.get("schedule_date")
    time_slot = request.form.get("time_slot", "").strip()
    vehicle_no = request.form.get("vehicle_no", "").strip()
    crew_notes = request.form.get("crew_notes", "").strip()

    if not schedule_date:
        flash("Schedule date is required.", "danger")
        return redirect(url_for("admin.schedules"))

    try:
        parsed_date = datetime.strptime(schedule_date, "%Y-%m-%d").date()
    except ValueError:
        flash("Invalid date format.", "danger")
        return redirect(url_for("admin.schedules"))

    schedule = CollectionSchedule(
        barangay_id=bid, schedule_date=parsed_date, time_slot=time_slot,
        vehicle_no=vehicle_no, crew_notes=crew_notes,
        status="Planned", created_by=current_user.id,
    )
    db.session.add(schedule)
    db.session.commit()
    log_action(current_user.id, "Admin created schedule", "schedule",
               schedule.id, f"{parsed_date} {time_slot}")
    flash("Collection schedule created.", "success")
    return redirect(url_for("admin.schedules"))


@admin_bp.route("/schedules/<int:schedule_id>/update", methods=["POST"])
@role_required(ROLE_BARANGAY_ADMIN)
def update_schedule(schedule_id):
    bid = _require_barangay()
    schedule = db.session.get(CollectionSchedule, schedule_id)
    if schedule is None:
        abort(404)
    if schedule.barangay_id != bid:
        abort(403)

    new_status = request.form.get("status")
    if new_status not in SCHEDULE_STATUSES:
        flash("Invalid schedule status.", "danger")
        return redirect(url_for("admin.schedules"))

    schedule.status = new_status
    db.session.commit()
    log_action(current_user.id, "Admin updated schedule", "schedule",
               schedule.id, new_status)
    flash(f"Schedule marked as {new_status}.", "success")
    return redirect(url_for("admin.schedules"))


@admin_bp.route("/reports/<int:report_id>/correct-ai", methods=["POST"])
@role_required(ROLE_BARANGAY_ADMIN)
def correct_ai(report_id):
    bid = _require_barangay()
    report = db.session.get(WasteReport, report_id)
    if report is None:
        abort(404)
    if report.barangay_id != bid:
        abort(403)

    new_category = request.form.get("category")
    new_severity = request.form.get("severity")

    if new_category not in ["Biodegradable", "Recyclable", "Hazardous", "Residual"]:
        flash("Invalid category.", "danger")
        return redirect(url_for("admin.report_detail", report_id=report_id))
    if new_severity not in ["Low", "Moderate", "High", "Critical"]:
        flash("Invalid severity.", "danger")
        return redirect(url_for("admin.report_detail", report_id=report_id))

    from app.services.feedback_engine import log_ai_correction
    log_ai_correction(report, current_user.id, new_category, new_severity)

    log_action(current_user.id, "Admin corrected AI classification", "report", report.id,
               f"Corrected to {new_category} ({new_severity})")
    flash("AI classification corrected and logged to training dataset.", "success")
    return redirect(url_for("admin.report_detail", report_id=report_id))
