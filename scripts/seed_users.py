"""
scripts/seed_users.py
Create demo user accounts with properly hashed Werkzeug passwords, plus a small
set of sample waste reports, status history, notifications and feedback that
depend on real user IDs.

Run this AFTER importing database/01_schema.sql and database/02_seed_data.sql:

    python scripts/seed_users.py

Safe to re-run: existing demo users are skipped (matched by email).
"""
import os
import sys
from datetime import datetime, timedelta

# Make the project root importable when run as `python scripts/seed_users.py`
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from extensions import db
from app.models import (
    User, Barangay, WasteReport, ReportStatusHistory, Notification, Feedback,
    ROLE_RESIDENT, ROLE_BARANGAY_ADMIN, ROLE_CITY_OFFICER, ROLE_SYSTEM_ADMIN,
)

DEMO_PASSWORD = "password123"

DEMO_USERS = [
    {"full_name": "System Administrator", "email": "admin@ecowatch.test",
     "role": ROLE_SYSTEM_ADMIN, "barangay": None},
    {"full_name": "City Environmental Officer", "email": "city@ecowatch.test",
     "role": ROLE_CITY_OFFICER, "barangay": None},
    {"full_name": "Don Bosco Barangay Admin", "email": "donbosco.admin@ecowatch.test",
     "role": ROLE_BARANGAY_ADMIN, "barangay": "Don Bosco"},
    {"full_name": "BF Homes Barangay Admin", "email": "bfhomes.admin@ecowatch.test",
     "role": ROLE_BARANGAY_ADMIN, "barangay": "BF Homes"},
    {"full_name": "Juan Dela Cruz", "email": "resident@ecowatch.test",
     "role": ROLE_RESIDENT, "barangay": "Don Bosco"},
]


def get_barangay_id(name):
    if not name:
        return None
    b = Barangay.query.filter_by(name=name).first()
    return b.id if b else None


def seed_users():
    created = []
    for spec in DEMO_USERS:
        existing = User.query.filter_by(email=spec["email"]).first()
        if existing:
            print(f"  - skip (exists): {spec['email']}")
            continue
        user = User(
            full_name=spec["full_name"],
            email=spec["email"],
            role=spec["role"],
            barangay_id=get_barangay_id(spec["barangay"]),
            is_active=True,
        )
        user.set_password(DEMO_PASSWORD)
        db.session.add(user)
        created.append(spec["email"])
    db.session.commit()
    for email in created:
        print(f"  + created: {email}")
    return created


def seed_sample_reports():
    """Create a few demo reports only if none exist yet."""
    if WasteReport.query.count() > 0:
        print("  - sample reports already present, skipping.")
        return

    resident = User.query.filter_by(email="resident@ecowatch.test").first()
    don_bosco = Barangay.query.filter_by(name="Don Bosco").first()
    bf_homes = Barangay.query.filter_by(name="BF Homes").first()
    db_admin = User.query.filter_by(email="donbosco.admin@ecowatch.test").first()

    if not (resident and don_bosco and bf_homes):
        print("  ! missing base data, cannot seed reports.")
        return

    samples = [
        {
            "title": "Overflowing trash bin near canal",
            "description": "Pile of mixed garbage overflowing and blocking the canal, smells bad.",
            "barangay": don_bosco, "lat": 14.4884, "lng": 121.0290,
            "category": "Residual", "severity": "High", "conf": 88.0,
            "status": "In Progress", "days_ago": 2,
        },
        {
            "title": "Scattered plastic bottles on sidewalk",
            "description": "Many plastic bottles and cans scattered along the street.",
            "barangay": don_bosco, "lat": 14.4890, "lng": 121.0300,
            "category": "Recyclable", "severity": "Moderate", "conf": 79.0,
            "status": "Pending", "days_ago": 1,
        },
        {
            "title": "Food waste dumped in vacant lot",
            "description": "Organic food and vegetable waste left rotting in a vacant lot.",
            "barangay": bf_homes, "lat": 14.4724, "lng": 121.0190,
            "category": "Biodegradable", "severity": "Low", "conf": 82.0,
            "status": "Resolved", "days_ago": 6,
        },
        {
            "title": "Old paint cans and batteries",
            "description": "Hazardous paint cans and used batteries left near the playground.",
            "barangay": bf_homes, "lat": 14.4730, "lng": 121.0200,
            "category": "Hazardous", "severity": "High", "conf": 91.0,
            "status": "Scheduled", "days_ago": 3,
        },
    ]

    count = 0
    for i, s in enumerate(samples, start=1):
        submitted = datetime.utcnow() - timedelta(days=s["days_ago"])
        assigned = db_admin.id if s["barangay"].name == "Don Bosco" else None
        report = WasteReport(
            ticket_no=f"EW-{submitted.strftime('%Y%m%d')}-{1000 + i:04d}",
            resident_id=resident.id,
            barangay_id=s["barangay"].id,
            title=s["title"],
            description=s["description"],
            latitude=s["lat"], longitude=s["lng"],
            readable_address=f"{s['barangay'].name}, Paranaque City",
            waste_category=s["category"], severity=s["severity"],
            ai_confidence=s["conf"],
            ai_explanation=f"Demo classifier labeled this as {s['category']} "
                           f"with {s['severity']} severity.",
            priority_score={"High": 80, "Moderate": 45, "Low": 25}[s["severity"]],
            status=s["status"],
            assigned_admin_id=assigned,
            date_submitted=submitted,
            date_resolved=(submitted + timedelta(days=1)) if s["status"] == "Resolved" else None,
        )
        db.session.add(report)
        db.session.flush()

        db.session.add(ReportStatusHistory(
            report_id=report.id, changed_by=resident.id,
            old_status=None, new_status="Pending",
            notes="Report submitted by resident.", created_at=submitted,
        ))
        if s["status"] != "Pending":
            db.session.add(ReportStatusHistory(
                report_id=report.id, changed_by=assigned,
                old_status="Pending", new_status=s["status"],
                notes=f"Status updated to {s['status']}.",
                created_at=submitted + timedelta(hours=6),
            ))

        db.session.add(Notification(
            user_id=resident.id, report_id=report.id,
            title="Report submitted",
            message=f"Your report {report.ticket_no} was received.",
            is_read=(s["status"] == "Resolved"),
        ))

        if s["status"] == "Resolved":
            db.session.add(Feedback(
                report_id=report.id, resident_id=resident.id,
                rating=5, comment="Fast response, thank you!",
            ))
        count += 1

    db.session.commit()
    print(f"  + created {count} sample reports.")


def main():
    app = create_app()
    with app.app_context():
        print("Seeding demo users...")
        seed_users()
        print("Seeding sample reports...")
        seed_sample_reports()
        print("\nDone. Demo accounts (password: password123):")
        for spec in DEMO_USERS:
            print(f"  {spec['role']:>15} : {spec['email']}")


if __name__ == "__main__":
    main()
