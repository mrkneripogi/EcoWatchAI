"""
app/services/feedback_engine.py
Human-in-the-loop learning system. Handles AI correction tracking and dataset preparation.
"""
import os
import shutil
import json
from datetime import datetime
from flask import current_app
from extensions import db
from app.models import AIFeedbackLog  # we will add this to models.py

DATASET_DIR = "feedback_dataset"

def log_ai_correction(report, admin_id, new_category, new_severity):
    """
    Saves the correction log, copies image to feedback_dataset/, creates a JSON label file,
    and appends a entry to retraining_logs.txt.
    """
    original_category = report.waste_category
    original_severity = report.severity

    # 1. Log to database
    feedback_log = AIFeedbackLog(
        report_id=report.id,
        admin_id=admin_id,
        original_category=original_category,
        original_severity=original_severity,
        corrected_category=new_category,
        corrected_severity=new_severity
    )
    db.session.add(feedback_log)
    
    # 2. Update report properties
    report.waste_category = new_category
    report.severity = new_severity
    
    # Recalculate priority score
    from app.services.severity_engine import evaluate_severity
    scoring = evaluate_severity(
        category=new_category,
        description=report.description,
        barangay_id=report.barangay_id,
        lat=report.latitude,
        lng=report.longitude
    )
    report.priority_score = scoring["priority_score"]
    report.ai_scoring_details = json.dumps(scoring["scoring_details"])
    report.ai_explanation = f"Manual override: {scoring['explanation']}"
    
    db.session.commit()

    # 3. Create dataset directory
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    dataset_path = os.path.join(base_dir, DATASET_DIR)
    os.makedirs(dataset_path, exist_ok=True)

    # 4. Save file resources if report has an image
    if report.image_filename:
        upload_folder = current_app.config["UPLOAD_FOLDER"]
        src_path = os.path.join(upload_folder, report.image_filename)
        
        if os.path.exists(src_path):
            # Target image path
            dest_image_name = f"report_{report.id}_{report.image_filename}"
            dest_image_path = os.path.join(dataset_path, dest_image_name)
            
            # Copy image
            try:
                shutil.copy2(src_path, dest_image_path)
            except Exception as e:
                print(f"Error copying image to feedback dataset: {e}")
                
            # Create JSON label metadata
            metadata = {
                "report_id": report.id,
                "ticket_no": report.ticket_no,
                "description": report.description,
                "original_category": original_category,
                "original_severity": original_severity,
                "corrected_category": new_category,
                "corrected_severity": new_severity,
                "image_filename": dest_image_name,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            meta_path = os.path.join(dataset_path, f"report_{report.id}_label.json")
            try:
                with open(meta_path, "w") as f:
                    json.dump(metadata, f, indent=4)
            except Exception as e:
                print(f"Error writing label metadata: {e}")

    # 5. Append to retraining log file
    log_file_path = os.path.join(dataset_path, "retraining_logs.txt")
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    log_line = (
        f"[{timestamp}] Report #{report.id} ({report.ticket_no}) corrected by Admin #{admin_id}: "
        f"Category '{original_category}' -> '{new_category}' | "
        f"Severity '{original_severity}' -> '{new_severity}'. "
        f"Data prepared for retraining.\n"
    )
    try:
        with open(log_file_path, "a") as f:
            f.write(log_line)
    except Exception as e:
        print(f"Error appending to retraining logs file: {e}")

    return True
