"""
app/models.py
SQLAlchemy ORM models for EcoWatch AI. These mirror the tables defined in
database/01_schema.sql. SQLAlchemy is used for all reads/writes so the app is
protected from SQL injection and stays portable.
"""
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db, login_manager


# Role constants
ROLE_RESIDENT = "resident"
ROLE_BARANGAY_ADMIN = "barangay_admin"
ROLE_CITY_OFFICER = "city_officer"
ROLE_SYSTEM_ADMIN = "system_admin"

REPORT_STATUSES = ["Pending", "In Progress", "Scheduled", "Resolved", "Rejected"]
SEVERITIES = ["Low", "Moderate", "High", "Critical"]
WASTE_CATEGORIES = ["Biodegradable", "Recyclable", "Hazardous", "Residual"]
SCHEDULE_STATUSES = ["Planned", "Ongoing", "Completed", "Cancelled"]


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


class Barangay(db.Model):
    __tablename__ = "barangays"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    district = db.Column(db.String(60))
    latitude = db.Column(db.Numeric(10, 7))
    longitude = db.Column(db.Numeric(10, 7))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    reports = db.relationship("WasteReport", backref="barangay", lazy="dynamic")

    def __repr__(self):
        return f"<Barangay {self.name}>"


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default=ROLE_RESIDENT)
    contact_number = db.Column(db.String(40))
    address = db.Column(db.String(255))
    barangay_id = db.Column(db.Integer, db.ForeignKey("barangays.id"))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    barangay = db.relationship("Barangay", foreign_keys=[barangay_id])
    reports = db.relationship(
        "WasteReport",
        backref="resident",
        lazy="dynamic",
        foreign_keys="WasteReport.resident_id",
    )

    # --- password helpers ---
    def set_password(self, raw_password):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password):
        return check_password_hash(self.password_hash, raw_password)

    # Flask-Login uses this to block deactivated accounts via our login flow.
    @property
    def is_account_active(self):
        return bool(self.is_active)

    def __repr__(self):
        return f"<User {self.email} ({self.role})>"


class WasteCategory(db.Model):
    __tablename__ = "waste_categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), nullable=False, unique=True)
    description = db.Column(db.String(255))
    icon = db.Column(db.String(60))
    color = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<WasteCategory {self.name}>"


class WasteReport(db.Model):
    __tablename__ = "waste_reports"

    id = db.Column(db.Integer, primary_key=True)
    ticket_no = db.Column(db.String(30), nullable=False, unique=True)
    resident_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    barangay_id = db.Column(db.Integer, db.ForeignKey("barangays.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    image_filename = db.Column(db.String(255))
    image_path = db.Column(db.String(255))
    latitude = db.Column(db.Numeric(10, 7))
    longitude = db.Column(db.Numeric(10, 7))
    readable_address = db.Column(db.String(255))
    waste_category = db.Column(db.String(30))
    severity = db.Column(db.String(20), default="Low")
    ai_confidence = db.Column(db.Numeric(5, 2), default=0)
    ai_explanation = db.Column(db.String(500))
    priority_score = db.Column(db.Integer, default=0)
    status = db.Column(db.String(30), nullable=False, default="Pending")
    assigned_admin_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    date_submitted = db.Column(db.DateTime, default=datetime.utcnow)
    date_resolved = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # --- New AI & Duplicate fields ---
    ai_status = db.Column(db.String(50), default=None)
    review_required = db.Column(db.Boolean, nullable=False, default=False)
    ai_scoring_details = db.Column(db.Text, default=None)
    parent_report_id = db.Column(db.Integer, db.ForeignKey("waste_reports.id"))
    prediction_time_ms = db.Column(db.Integer, default=None)
    duplicate_count = db.Column(db.Integer, nullable=False, default=1)

    assigned_admin = db.relationship("User", foreign_keys=[assigned_admin_id])
    parent_report = db.relationship("WasteReport", remote_side="WasteReport.id", backref=db.backref("duplicates", lazy="dynamic"))
    history = db.relationship(
        "ReportStatusHistory",
        backref="report",
        lazy="dynamic",
        cascade="all, delete-orphan",
        order_by="ReportStatusHistory.created_at",
    )
    feedback = db.relationship(
        "Feedback", backref="report", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def category_color(self):
        colors = {
            "Biodegradable": "#6B8E23",
            "Recyclable": "#4F8A8B",
            "Hazardous": "#B5532A",
            "Residual": "#7A7A52",
        }
        return colors.get(self.waste_category, "#7A7A52")

    def __repr__(self):
        return f"<WasteReport {self.ticket_no} {self.status}>"


class ReportStatusHistory(db.Model):
    __tablename__ = "report_status_history"

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("waste_reports.id"), nullable=False)
    changed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    old_status = db.Column(db.String(30))
    new_status = db.Column(db.String(30), nullable=False)
    notes = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    changer = db.relationship("User", foreign_keys=[changed_by])


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    report_id = db.Column(db.Integer, db.ForeignKey("waste_reports.id"))
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", foreign_keys=[user_id])


class CollectionSchedule(db.Model):
    __tablename__ = "collection_schedules"

    id = db.Column(db.Integer, primary_key=True)
    barangay_id = db.Column(db.Integer, db.ForeignKey("barangays.id"), nullable=False)
    schedule_date = db.Column(db.Date, nullable=False)
    time_slot = db.Column(db.String(60))
    vehicle_no = db.Column(db.String(40))
    crew_notes = db.Column(db.String(500))
    status = db.Column(db.String(20), nullable=False, default="Planned")
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    barangay = db.relationship("Barangay", foreign_keys=[barangay_id])
    creator = db.relationship("User", foreign_keys=[created_by])


class Feedback(db.Model):
    __tablename__ = "feedback"

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("waste_reports.id"), nullable=False)
    resident_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False, default=5)
    comment = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    resident = db.relationship("User", foreign_keys=[resident_id])


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(120), nullable=False)
    entity_type = db.Column(db.String(60))
    entity_id = db.Column(db.Integer)
    details = db.Column(db.String(500))
    ip_address = db.Column(db.String(60))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", foreign_keys=[user_id])


class AIFeedbackLog(db.Model):
    __tablename__ = "ai_feedback_logs"

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("waste_reports.id"), nullable=False)
    admin_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    original_category = db.Column(db.String(50))
    original_severity = db.Column(db.String(50))
    corrected_category = db.Column(db.String(50))
    corrected_severity = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    report = db.relationship("WasteReport", foreign_keys=[report_id])
    admin = db.relationship("User", foreign_keys=[admin_id])
