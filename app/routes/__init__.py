"""
app/routes/__init__.py
Shared route helpers: role-protection decorators and a blueprint registrar.
"""
from functools import wraps
from flask import abort, redirect, url_for, flash
from flask_login import current_user

from app.models import (
    ROLE_RESIDENT, ROLE_BARANGAY_ADMIN, ROLE_CITY_OFFICER, ROLE_SYSTEM_ADMIN,
)


def role_required(*roles):
    """Allow access only to authenticated users whose role is in `roles`."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("auth.login"))
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def register_blueprints(app):
    from app.routes.auth import auth_bp
    from app.routes.resident import resident_bp
    from app.routes.admin import admin_bp
    from app.routes.city import city_bp
    from app.routes.sysadmin import sysadmin_bp
    from app.routes.api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(resident_bp, url_prefix="/resident")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(city_bp, url_prefix="/city")
    app.register_blueprint(sysadmin_bp, url_prefix="/sysadmin")
    app.register_blueprint(api_bp, url_prefix="/api")
