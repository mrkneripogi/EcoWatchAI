"""
app/routes/sysadmin.py
System Administrator routes: user management, barangay management, audit logs.
"""
from flask import (
    Blueprint, render_template, redirect, url_for, request, flash, abort,
)
from flask_login import login_required, current_user

from extensions import db
from app.models import (
    User, Barangay, AuditLog,
    ROLE_BARANGAY_ADMIN, ROLE_CITY_OFFICER, ROLE_SYSTEM_ADMIN,
)
from app.routes import role_required
from app.services.audit import log_action
from app.services import analytics

sysadmin_bp = Blueprint("sysadmin", __name__)

CREATABLE_ROLES = [ROLE_BARANGAY_ADMIN, ROLE_CITY_OFFICER]


@sysadmin_bp.route("/dashboard")
@role_required(ROLE_SYSTEM_ADMIN)
def dashboard():
    summary = analytics.system_summary()
    logs = analytics.latest_audit_logs(limit=10)
    return render_template("sysadmin/dashboard.html", summary=summary, logs=logs)


@sysadmin_bp.route("/users")
@role_required(ROLE_SYSTEM_ADMIN)
def users():
    role = request.args.get("role")
    q = User.query
    if role:
        q = q.filter_by(role=role)
    items = q.order_by(User.created_at.desc()).all()
    barangays = Barangay.query.order_by(Barangay.name).all()
    return render_template("sysadmin/users.html", users=items, barangays=barangays,
                           creatable_roles=CREATABLE_ROLES, active_role=role)


@sysadmin_bp.route("/users/create", methods=["POST"])
@role_required(ROLE_SYSTEM_ADMIN)
def create_user():
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role = request.form.get("role")
    barangay_id = request.form.get("barangay_id") or None

    errors = []
    if not full_name:
        errors.append("Full name is required.")
    if not email or "@" not in email:
        errors.append("A valid email is required.")
    if len(password) < 6:
        errors.append("Password must be at least 6 characters.")
    if role not in CREATABLE_ROLES:
        errors.append("Role must be barangay admin or city officer.")
    if role == ROLE_BARANGAY_ADMIN and not barangay_id:
        errors.append("Barangay admins must be assigned a barangay.")
    if User.query.filter_by(email=email).first():
        errors.append("That email is already registered.")

    if errors:
        for e in errors:
            flash(e, "danger")
        return redirect(url_for("sysadmin.users"))

    user = User(
        full_name=full_name, email=email, role=role,
        barangay_id=int(barangay_id) if (barangay_id and role == ROLE_BARANGAY_ADMIN) else None,
        is_active=True,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    log_action(current_user.id, "System admin created user", "user", user.id,
               f"{email} ({role})")
    flash(f"User {email} created as {role}.", "success")
    return redirect(url_for("sysadmin.users"))


@sysadmin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@role_required(ROLE_SYSTEM_ADMIN)
def toggle_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.id == current_user.id:
        flash("You cannot deactivate your own account.", "warning")
        return redirect(url_for("sysadmin.users"))

    user.is_active = not user.is_active
    db.session.commit()
    state = "activated" if user.is_active else "deactivated"
    log_action(current_user.id,
               "User activated" if user.is_active else "User deactivated",
               "user", user.id, user.email)
    flash(f"User {user.email} {state}.", "success")
    return redirect(url_for("sysadmin.users"))


@sysadmin_bp.route("/barangays")
@role_required(ROLE_SYSTEM_ADMIN)
def barangays():
    items = Barangay.query.order_by(Barangay.name).all()
    return render_template("sysadmin/barangays.html", barangays=items)


@sysadmin_bp.route("/barangays/create", methods=["POST"])
@role_required(ROLE_SYSTEM_ADMIN)
def create_barangay():
    name = request.form.get("name", "").strip()
    district = request.form.get("district", "").strip()
    latitude = request.form.get("latitude") or None
    longitude = request.form.get("longitude") or None

    if not name:
        flash("Barangay name is required.", "danger")
        return redirect(url_for("sysadmin.barangays"))
    if Barangay.query.filter_by(name=name).first():
        flash("That barangay already exists.", "danger")
        return redirect(url_for("sysadmin.barangays"))

    barangay = Barangay(
        name=name, district=district or None,
        latitude=float(latitude) if latitude else None,
        longitude=float(longitude) if longitude else None,
    )
    db.session.add(barangay)
    db.session.commit()
    log_action(current_user.id, "System admin created barangay", "barangay",
               barangay.id, name)
    flash(f"Barangay {name} added.", "success")
    return redirect(url_for("sysadmin.barangays"))


@sysadmin_bp.route("/audit-logs")
@role_required(ROLE_SYSTEM_ADMIN)
def audit_logs():
    page = request.args.get("page", 1, type=int)
    pagination = (AuditLog.query.order_by(AuditLog.created_at.desc())
                  .paginate(page=page, per_page=30, error_out=False))
    return render_template("sysadmin/audit_logs.html", logs=pagination.items,
                           pagination=pagination)


@sysadmin_bp.route("/ai-analytics")
@role_required(ROLE_SYSTEM_ADMIN)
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
