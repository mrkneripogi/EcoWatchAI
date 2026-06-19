"""
app/routes/api.py
JSON API endpoints used by the front-end maps and charts.
"""
from flask import Blueprint, jsonify, request, abort
from flask_login import login_required, current_user

from app.models import (
    ROLE_BARANGAY_ADMIN, ROLE_CITY_OFFICER, ROLE_SYSTEM_ADMIN,
)
from app.services import analytics

api_bp = Blueprint("api", __name__)


@api_bp.route("/reports/map-data")
@login_required
def map_data():
    """Map points. Barangay admins are scoped to their barangay."""
    barangay_id = request.args.get("barangay_id", type=int)

    if current_user.role == ROLE_BARANGAY_ADMIN:
        barangay_id = current_user.barangay_id
    elif current_user.role not in (ROLE_CITY_OFFICER, ROLE_SYSTEM_ADMIN,
                                   ROLE_BARANGAY_ADMIN):
        abort(403)

    return jsonify(analytics.map_points(barangay_id=barangay_id))


@api_bp.route("/reports/public-map-data")
def public_map_data():
    """Anonymized map points for the public dashboard."""
    return jsonify(analytics.map_points())



@api_bp.route("/analytics/city")
@login_required
def city_analytics():
    if current_user.role not in (ROLE_CITY_OFFICER, ROLE_SYSTEM_ADMIN):
        abort(403)
    return jsonify({
        "summary": analytics.city_summary(),
        "by_barangay": analytics.reports_by_barangay(),
        "by_category": analytics.reports_by_category(),
        "monthly_trends": analytics.monthly_trends(),
    })


@api_bp.route("/analytics/barangay")
@login_required
def barangay_analytics():
    barangay_id = request.args.get("barangay_id", type=int)
    if current_user.role == ROLE_BARANGAY_ADMIN:
        barangay_id = current_user.barangay_id
    elif current_user.role not in (ROLE_CITY_OFFICER, ROLE_SYSTEM_ADMIN):
        abort(403)
    if not barangay_id:
        abort(400)
    return jsonify({
        "summary": analytics.barangay_summary(barangay_id),
        "charts": analytics.barangay_chart_data(barangay_id),
    })
