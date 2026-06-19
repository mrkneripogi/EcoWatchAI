"""
app/routes/resident.py
Resident routes: dashboard, submit report, my reports, report detail,
feedback, notifications.
"""
import os
from datetime import datetime

from flask import (
    Blueprint, render_template, redirect, url_for, request, flash, abort,
    current_app,
)
from flask_login import login_required, current_user

from extensions import db
from app.models import (
    WasteReport, Barangay, ReportStatusHistory, Notification, Feedback,
    User, ROLE_RESIDENT, ROLE_BARANGAY_ADMIN,
)
from app.routes import role_required
from app.services.ai_service import process_report_ai
from app.services.uploads import save_report_image
from app.services.audit import log_action
from app.services import notifications as notif_service
from app.services import analytics

resident_bp = Blueprint("resident", __name__)


def _generate_ticket_no():
    """EW-YYYYMMDD-#### sequential per day-ish using report count."""
    count = WasteReport.query.count() + 1
    return f"EW-{datetime.utcnow().strftime('%Y%m%d')}-{count:04d}"


@resident_bp.route("/dashboard")
@role_required(ROLE_RESIDENT)
def dashboard():
    summary = analytics.resident_summary(current_user.id)
    recent = (WasteReport.query.filter_by(resident_id=current_user.id)
              .order_by(WasteReport.date_submitted.desc()).limit(5).all())
    notifications = (Notification.query.filter_by(user_id=current_user.id)
                     .order_by(Notification.created_at.desc()).limit(5).all())
    return render_template("resident/dashboard.html", summary=summary,
                           recent=recent, notifications=notifications)


@resident_bp.route("/submit", methods=["GET", "POST"])
@role_required(ROLE_RESIDENT)
def submit():
    barangays = Barangay.query.order_by(Barangay.name).all()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        barangay_id = request.form.get("barangay_id") or None
        latitude = request.form.get("latitude") or None
        longitude = request.form.get("longitude") or None
        readable_address = request.form.get("readable_address", "").strip()
        image_file = request.files.get("image")

        errors = []
        if not title:
            errors.append("Report title is required.")
        if not barangay_id:
            errors.append("Please select a barangay.")

        # Save image (optional but recommended)
        filename = rel_path = None
        if image_file and image_file.filename:
            try:
                filename, rel_path = save_report_image(image_file)
            except ValueError as e:
                errors.append(str(e))

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("resident/submit_report.html",
                                   barangays=barangays, form=request.form)

        # Run AI classification (TensorFlow model OR pure NumPy CNN)
        image_abs = (os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
                     if filename else None)
        
        ai_res = process_report_ai(
            image_path=image_abs,
            description=description,
            filename=filename or "",
            barangay_id=int(barangay_id),
            lat=float(latitude) if latitude else None,
            lng=float(longitude) if longitude else None
        )

        # Find a barangay admin to assign (optional)
        assigned_admin = User.query.filter_by(
            role=ROLE_BARANGAY_ADMIN, barangay_id=int(barangay_id), is_active=True
        ).first()

        report = WasteReport(
            ticket_no=_generate_ticket_no(),
            resident_id=current_user.id,
            barangay_id=int(barangay_id),
            title=title,
            description=description,
            image_filename=filename,
            image_path=rel_path,
            latitude=float(latitude) if latitude else None,
            longitude=float(longitude) if longitude else None,
            readable_address=readable_address or None,
            waste_category=ai_res["waste_category"],
            severity=ai_res["severity"],
            ai_confidence=ai_res["ai_confidence"],
            ai_explanation=ai_res["ai_explanation"],
            priority_score=ai_res["priority_score"],
            ai_status=ai_res["ai_status"],
            review_required=ai_res["review_required"],
            parent_report_id=ai_res["parent_report_id"],
            prediction_time_ms=ai_res["prediction_time_ms"],
            status="Pending",
            assigned_admin_id=assigned_admin.id if assigned_admin else None,
        )
        db.session.add(report)
        db.session.flush()  # get report.id before commit

        # Initial status history
        db.session.add(ReportStatusHistory(
            report_id=report.id, changed_by=current_user.id,
            old_status=None, new_status="Pending",
            notes="Report submitted by resident.",
        ))

        # Notify resident
        notif_service.create_notification(
            current_user.id,
            "Report submitted",
            f"Your report {report.ticket_no} was received and classified as "
            f"{ai_res['waste_category']} ({ai_res['severity']} severity).",
            report_id=report.id,
        )
        db.session.commit()

        log_action(current_user.id, "Resident submitted report", "report",
                   report.id, report.ticket_no)

        flash("Report submitted successfully.", "success")
        return redirect(url_for("resident.report_detail", report_id=report.id))

    return render_template("resident/submit_report.html",
                           barangays=barangays, form={})


@resident_bp.route("/reports")
@role_required(ROLE_RESIDENT)
def reports():
    status = request.args.get("status")
    q = WasteReport.query.filter_by(resident_id=current_user.id)
    if status:
        q = q.filter_by(status=status)
    items = q.order_by(WasteReport.date_submitted.desc()).all()
    return render_template("resident/my_reports.html", reports=items,
                           active_status=status)


@resident_bp.route("/reports/<int:report_id>")
@role_required(ROLE_RESIDENT)
def report_detail(report_id):
    report = db.session.get(WasteReport, report_id)
    if report is None:
        abort(404)
    # Residents may only see their own reports
    if report.resident_id != current_user.id:
        abort(403)
    history = report.history.all()
    return render_template("resident/report_detail.html", report=report,
                           history=history)


@resident_bp.route("/reports/<int:report_id>/feedback", methods=["POST"])
@role_required(ROLE_RESIDENT)
def submit_feedback(report_id):
    report = db.session.get(WasteReport, report_id)
    if report is None:
        abort(404)
    if report.resident_id != current_user.id:
        abort(403)
    if report.status != "Resolved":
        flash("Feedback is only available once a report is resolved.", "warning")
        return redirect(url_for("resident.report_detail", report_id=report_id))
    if report.feedback:
        flash("You already submitted feedback for this report.", "info")
        return redirect(url_for("resident.report_detail", report_id=report_id))

    rating = request.form.get("rating", "5")
    comment = request.form.get("comment", "").strip()
    try:
        rating = max(1, min(5, int(rating)))
    except ValueError:
        rating = 5

    db.session.add(Feedback(
        report_id=report.id, resident_id=current_user.id,
        rating=rating, comment=comment,
    ))
    db.session.commit()
    log_action(current_user.id, "Resident submitted feedback", "report",
               report.id, f"rating={rating}")
    flash("Thank you for your feedback!", "success")
    return redirect(url_for("resident.report_detail", report_id=report_id))


@resident_bp.route("/notifications")
@role_required(ROLE_RESIDENT)
def notifications():
    items = (Notification.query.filter_by(user_id=current_user.id)
             .order_by(Notification.created_at.desc()).all())
    notif_service.mark_all_read(current_user.id)
    return render_template("resident/notifications.html", notifications=items)


@resident_bp.route("/notifications/read-all", methods=["POST"])
@role_required(ROLE_RESIDENT)
def mark_all_read():
    notif_service.mark_all_read(current_user.id)
    flash("All notifications marked as read.", "success")
    return redirect(url_for("resident.notifications"))
