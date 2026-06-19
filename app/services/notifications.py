"""
app/services/notifications.py
Helpers to create in-app notifications and count unread ones.
"""
from extensions import db
from app.models import Notification


def create_notification(user_id, title, message, report_id=None):
    """Add a notification (commit happens with the surrounding transaction)."""
    notif = Notification(
        user_id=user_id,
        report_id=report_id,
        title=title[:150],
        message=message[:500],
        is_read=False,
    )
    db.session.add(notif)
    return notif


def unread_count(user_id):
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()


def mark_all_read(user_id):
    Notification.query.filter_by(user_id=user_id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()
