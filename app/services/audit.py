"""
app/services/audit.py
Helper to record audit log entries for important actions.
"""
from flask import request
from extensions import db
from app.models import AuditLog


def log_action(user_id, action, entity_type=None, entity_id=None, details=None):
    """Create and commit an audit log entry. Safe to call inside request context."""
    try:
        ip = request.remote_addr if request else None
    except Exception:
        ip = None

    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=(details or "")[:500],
        ip_address=ip,
    )
    db.session.add(entry)
    db.session.commit()
    return entry
