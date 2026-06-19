"""
app/routes/auth.py
Public + authentication routes: landing, register, login, logout.
"""
from flask import (
    Blueprint, render_template, redirect, url_for, request, flash,
)
from flask_login import login_user, logout_user, login_required, current_user

from extensions import db
from app.models import (
    User, Barangay, CollectionSchedule,
    ROLE_RESIDENT, ROLE_BARANGAY_ADMIN, ROLE_CITY_OFFICER, ROLE_SYSTEM_ADMIN,
)
from app.services.audit import log_action
from app.services import analytics

auth_bp = Blueprint("auth", __name__)


def _dashboard_for(role):
    return {
        ROLE_RESIDENT: "resident.dashboard",
        ROLE_BARANGAY_ADMIN: "admin.dashboard",
        ROLE_CITY_OFFICER: "city.dashboard",
        ROLE_SYSTEM_ADMIN: "sysadmin.dashboard",
    }.get(role, "auth.login")


@auth_bp.route("/")
def landing():
    if current_user.is_authenticated:
        return redirect(url_for(_dashboard_for(current_user.role)))
    return render_template("landing.html")


@auth_bp.route("/dashboard/public")
def public_dashboard():
    # Fetch citywide summary & charts
    summary = analytics.city_summary()
    by_category = analytics.reports_by_category()
    
    from app.models import WasteReport
    from sqlalchemy import func
    status_counts = db.session.query(WasteReport.status, func.count(WasteReport.id)).group_by(WasteReport.status).all()
    by_status = {str(status): count for status, count in status_counts if status is not None}
    
    top_bar = analytics.top_barangays(limit=5)
    
    return render_template("auth/public_dashboard.html", 
                           summary=summary, 
                           by_category=by_category, 
                           by_status=by_status,
                           top_barangays=top_bar)


@auth_bp.route("/crew/schedule")
def crew_schedule():
    barangay_id = request.args.get("barangay_id", type=int)
    vehicle_no = request.args.get("vehicle_no", "").strip()
    
    q = CollectionSchedule.query.filter(CollectionSchedule.status.in_(["Planned", "Ongoing"]))
    
    if barangay_id:
        q = q.filter_by(barangay_id=barangay_id)
    if vehicle_no:
        q = q.filter(CollectionSchedule.vehicle_no.like(f"%{vehicle_no}%"))
        
    schedules = q.order_by(CollectionSchedule.schedule_date.asc()).all()
    barangays = Barangay.query.order_by(Barangay.name).all()
    
    return render_template("crew/schedule.html", 
                           schedules=schedules, 
                           barangays=barangays, 
                           filters=request.args)



@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(_dashboard_for(current_user.role)))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html")

        if not user.is_active:
            flash("This account has been deactivated. Contact the administrator.",
                  "warning")
            return render_template("auth/login.html")

        login_user(user)
        log_action(user.id, "User login", "user", user.id, f"{user.email} signed in")
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/"):
            return redirect(next_page)
        return redirect(url_for(_dashboard_for(user.role)))

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for(_dashboard_for(current_user.role)))

    barangays = Barangay.query.order_by(Barangay.name).all()

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        contact_number = request.form.get("contact_number", "").strip()
        address = request.form.get("address", "").strip()
        barangay_id = request.form.get("barangay_id") or None

        errors = []
        if not full_name:
            errors.append("Full name is required.")
        if not email or "@" not in email:
            errors.append("A valid email is required.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")
        if password != confirm:
            errors.append("Passwords do not match.")
        if User.query.filter_by(email=email).first():
            errors.append("That email is already registered.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("auth/register.html", barangays=barangays,
                                   form=request.form)

        user = User(
            full_name=full_name,
            email=email,
            role=ROLE_RESIDENT,
            contact_number=contact_number,
            address=address,
            barangay_id=int(barangay_id) if barangay_id else None,
            is_active=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        log_action(user.id, "Resident registered", "user", user.id, email)
        flash("Registration successful. You can now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", barangays=barangays, form={})


@auth_bp.route("/logout")
@login_required
def logout():
    log_action(current_user.id, "User logout", "user", current_user.id,
               current_user.email)
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.landing"))
