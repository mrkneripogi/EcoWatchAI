"""
app/services/duplicate_detector.py
Duplicate incident detection service using GPS coordinates, timestamp, and image similarity.
"""
import math
import os
from datetime import datetime, timedelta
from PIL import Image
import numpy as np
from app.models import WasteReport
from extensions import db

# Settings
MAX_DISTANCE_METERS = 50.0  # max distance to be considered a duplicate
MAX_TIME_DIFF_HOURS = 48.0   # max time difference to be considered a duplicate
IMAGE_SIMILARITY_MSE_THRESHOLD = 1200.0  # lower is more similar. MSE < 1200 is very similar

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculates distance in meters between two GPS coordinates."""
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return float("inf")
    # Radius of Earth in meters
    R = 6371000.0
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    delta_phi = math.radians(float(lat2) - float(lat1))
    delta_lambda = math.radians(float(lon2) - float(lon1))

    a = math.sin(delta_phi / 2.0)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0)**2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c

def compute_image_similarity(path1, path2):
    """Computes Mean Squared Error (MSE) between two images. Lower means more similar."""
    if not path1 or not path2 or not os.path.exists(path1) or not os.path.exists(path2):
        return float("inf")
    try:
        # Load in grayscale and resize to small dimensions for comparison
        img1 = Image.open(path1).convert("L").resize((32, 32))
        img2 = Image.open(path2).convert("L").resize((32, 32))
        
        arr1 = np.array(img1, dtype=np.float32)
        arr2 = np.array(img2, dtype=np.float32)
        
        mse = np.mean((arr1 - arr2) ** 2)
        return mse
    except Exception as e:
        print(f"Error computing image similarity: {e}")
        return float("inf")

def find_duplicate(lat, lng, category, image_path=None, date_submitted=None):
    """
    Scans active unique reports (parent_report_id IS NULL) in the database and returns
    the ID of the matching duplicate report if found, else None.
    """
    if lat is None or lng is None:
        return None
        
    now = date_submitted or datetime.utcnow()
    cutoff_time = now - timedelta(hours=MAX_TIME_DIFF_HOURS)

    # Fetch active unique reports of the same category within the time window
    candidates = WasteReport.query.filter(
        WasteReport.parent_report_id.is_(None),
        WasteReport.status.in_(["Pending", "In Progress", "Scheduled"]),
        WasteReport.waste_category == category,
        WasteReport.date_submitted >= cutoff_time,
        WasteReport.latitude.isnot(None),
        WasteReport.longitude.isnot(None)
    ).all()

    for report in candidates:
        # 1. Compare GPS coordinates
        dist = haversine_distance(lat, lng, report.latitude, report.longitude)
        if dist > MAX_DISTANCE_METERS:
            continue

        # 2. Compare timing (hours)
        time_diff = abs((now - report.date_submitted).total_seconds()) / 3600.0
        if time_diff > MAX_TIME_DIFF_HOURS:
            continue

        # 3. Compare visual similarity if both have images
        # Get absolute paths to candidate images
        cand_img_path = None
        if report.image_filename:
            from flask import current_app
            cand_img_path = os.path.join(current_app.config["UPLOAD_FOLDER"], report.image_filename)

        if image_path and cand_img_path:
            mse = compute_image_similarity(image_path, cand_img_path)
            if mse <= IMAGE_SIMILARITY_MSE_THRESHOLD:
                # Direct match!
                return report.id
        else:
            # Fallback: if no image is uploaded for either, we count it as a duplicate
            # only if it is extremely close in proximity (< 20 meters) and time (< 24 hours)
            if dist <= 20.0 and time_diff <= 24.0:
                return report.id

    return None
