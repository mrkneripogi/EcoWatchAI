"""
app/services/exports.py
CSV export of waste reports for the City Environmental Officer.
Uses the standard library csv module so no extra dependency is required.
"""
import csv
import io
from app.models import WasteReport, Barangay, User


def reports_to_csv():
    """Return a CSV string of all reports with barangay and resident names."""
    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Ticket No", "Title", "Resident", "Barangay", "Category",
        "Severity", "AI Confidence", "Priority", "Status",
        "Latitude", "Longitude", "Address",
        "Date Submitted", "Date Resolved",
    ])

    reports = (
        WasteReport.query
        .join(Barangay, WasteReport.barangay_id == Barangay.id)
        .join(User, WasteReport.resident_id == User.id)
        .order_by(WasteReport.date_submitted.desc())
        .all()
    )

    for r in reports:
        writer.writerow([
            r.ticket_no,
            r.title,
            r.resident.full_name if r.resident else "",
            r.barangay.name if r.barangay else "",
            r.waste_category or "",
            r.severity or "",
            f"{float(r.ai_confidence or 0):.2f}",
            r.priority_score or 0,
            r.status,
            float(r.latitude) if r.latitude is not None else "",
            float(r.longitude) if r.longitude is not None else "",
            r.readable_address or "",
            r.date_submitted.strftime("%Y-%m-%d %H:%M") if r.date_submitted else "",
            r.date_resolved.strftime("%Y-%m-%d %H:%M") if r.date_resolved else "",
        ])

    return output.getvalue()
