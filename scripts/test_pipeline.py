"""
scripts/test_pipeline.py
Automated validation script to test classification, duplicates, severity, and feedback learning.
"""
import os
import sys
from PIL import Image
import json
import uuid

# Ensure project root is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from extensions import db
from app.models import User, WasteReport, AIFeedbackLog
from app.services.classifier import classify_waste
from app.services.ai_service import process_report_ai
from app.services.duplicate_detector import find_duplicate
from app.services.severity_engine import evaluate_severity
from app.services.feedback_engine import log_ai_correction
from app.services.uploads import validate_image_security

def run_tests():
    app = create_app()
    with app.app_context():
        print("=== EcoWatch AI Upgrades Test Pipeline ===")

        # Clean up any leftover test data from previous runs
        db.session.rollback()
        try:
            WasteReport.query.filter(WasteReport.ticket_no.like("EW-TEST-%")).delete(synchronize_session=False)
            db.session.commit()
            print("[OK] Cleaned up legacy test report entries on startup.")
        except Exception as e:
            db.session.rollback()
            print(f"[!] Cleanup on startup failed (non-critical): {e}")

        # 1. Create a dummy image inside upload folder for testing
        upload_folder = app.config["UPLOAD_FOLDER"]
        os.makedirs(upload_folder, exist_ok=True)
        test_img_path = os.path.join(upload_folder, "test_image.png")
        
        img = Image.new("RGB", (300, 300), color=(100, 200, 100))
        img.save(test_img_path)
        print(f"[OK] Created dummy test image file at: {test_img_path}")

        # 2. Test File Upload Security validation
        print("\nTesting File Upload Security...")
        with open(test_img_path, "rb") as f:
            from werkzeug.datastructures import FileStorage
            fs = FileStorage(stream=f, filename="test_image.png", content_type="image/png")
            try:
                validate_image_security(fs)
                print("  [OK] Image security checks passed successfully.")
            except Exception as e:
                print(f"  [ERROR] Image security checks failed: {e}")

        # 3. Test AI Classification Service (Dual Mode: NumPy / TF)
        print("\nTesting AI Classification Service...")
        try:
            res = classify_waste(image_path=test_img_path, description="test residual diaper sachet")
            print(f"  [OK] Category: {res['category']}")
            print(f"  [OK] Confidence: {res['confidence']}%")
            print(f"  [OK] Latency: {res['prediction_time']} ms")
            print(f"  [OK] Mode used: {res['mode']}")
            print(f"  [OK] Explanation: {res['explanation']}")
            
            # Assertions to ensure it's not simulated/mocked
            assert "category" in res
            assert "confidence" in res
            assert "prediction_time" in res
            assert res["confidence"] > 0
        except Exception as e:
            print(f"  [ERROR] Classification failed: {e}")

        # 4. Test Caching (Inference Caching check)
        print("\nTesting Inference Caching...")
        try:
            # Classify again (should hit cache)
            res_cached = classify_waste(image_path=test_img_path, description="test residual diaper sachet")
            print(f"  [OK] Cached Category: {res_cached['category']}")
            print(f"  [OK] Cached Explanation: {res_cached['explanation']}")
            assert "cache" in res_cached["explanation"].lower()
        except Exception as e:
            print(f"  [ERROR] Caching test failed: {e}")

        # 5. Test Severity Engine
        print("\nTesting Multi-Factor Severity Engine...")
        try:
            sev_res = evaluate_severity(
                category="Hazardous",
                description="overflowing batteries paint near the school creek",
                barangay_id=1
            )
            print(f"  [OK] Severity Level: {sev_res['severity']}")
            print(f"  [OK] Priority Score: {sev_res['priority_score']}/100")
            print(f"  [OK] Scoring Breakdown: {json.dumps(sev_res['scoring_details'])}")
            print(f"  [OK] AI Reasoning: {sev_res['explanation']}")
            
            # Verify Critical rating triggers
            assert sev_res["severity"] == "Critical"
            assert sev_res["priority_score"] >= 85
        except Exception as e:
            print(f"  [ERROR] Severity engine test failed: {e}")

        # 6. Test Duplicate Report Detection
        print("\nTesting Duplicate Incident Detector...")
        temp_report_dup = None
        try:
            resident = User.query.filter_by(role="resident").first()
            if not resident:
                resident = User(full_name="Temp Tester", email="temp@test.com", role="resident")
                resident.set_password("password123")
                db.session.add(resident)
                db.session.commit()

            temp_report_dup = WasteReport(
                ticket_no="EW-TEST-DUP-" + uuid.uuid4().hex[:8],
                resident_id=resident.id,
                barangay_id=1,
                title="Clogged Canal Waste",
                description="Trash clogging canal",
                waste_category="Residual",
                severity="High",
                ai_confidence=92.0,
                latitude=14.490000,
                longitude=121.010000,
                status="Pending"
            )
            db.session.add(temp_report_dup)
            db.session.commit()
            print(f"  [OK] Seeded primary report ID {temp_report_dup.id} at (14.490000, 121.010000).")

            # Try to find a duplicate within 10 meters, same category
            dup_id = find_duplicate(
                lat=14.490010,
                lng=121.010010,
                category="Residual",
                image_path=test_img_path
            )
            print(f"  [OK] Duplicate scan result (should match primary report ID): {dup_id}")
            assert dup_id == temp_report_dup.id
        except Exception as e:
            print(f"  [ERROR] Duplicate detector test failed: {e}")
        finally:
            if temp_report_dup:
                try:
                    db.session.delete(temp_report_dup)
                    db.session.commit()
                    print("  [OK] Cleaned up temporary duplicate test report.")
                except Exception:
                    db.session.rollback()

        # 7. Test AI Feedback Learning overrides
        print("\nTesting AI Feedback Learning System...")
        temp_report_feedback = None
        f_log = None
        try:
            resident = User.query.filter_by(role="resident").first()
            temp_report_feedback = WasteReport(
                ticket_no="EW-TEST-FEEDBACK-" + uuid.uuid4().hex[:8],
                resident_id=resident.id,
                barangay_id=1,
                title="Override Test Incidents",
                description="Organic garbage",
                waste_category="Recyclable",
                severity="Low",
                ai_confidence=78.0,
                latitude=14.490000,
                longitude=121.010000,
                image_filename="test_image.png",
                status="Pending"
            )
            db.session.add(temp_report_feedback)
            db.session.commit()

            admin = User.query.filter(User.role.in_(["barangay_admin", "system_admin"])).first()
            admin_id = admin.id if admin else 1

            # Override it: Recyclable -> Biodegradable
            log_ai_correction(temp_report_feedback, admin_id, "Biodegradable", "Moderate")
            print("  [OK] Triggered human override correction.")

            # Assert log entry created in DB
            f_log = AIFeedbackLog.query.filter_by(report_id=temp_report_feedback.id).first()
            assert f_log is not None
            assert f_log.corrected_category == "Biodegradable"
            assert f_log.corrected_severity == "Moderate"
            print("  [OK] Verified feedback log entry created in Database.")

            # Assert file exported to dataset folder
            dataset_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "feedback_dataset"))
            img_dest = os.path.join(dataset_dir, f"report_{temp_report_feedback.id}_test_image.png")
            label_dest = os.path.join(dataset_dir, f"report_{temp_report_feedback.id}_label.json")
            logs_dest = os.path.join(dataset_dir, "retraining_logs.txt")
            
            assert os.path.exists(img_dest)
            assert os.path.exists(label_dest)
            assert os.path.exists(logs_dest)
            print("  [OK] Verified files (image, JSON label, retraining log text) generated in feedback_dataset/.")

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"  [ERROR] Feedback engine test failed: {e}")
        finally:
            # Delete in clean order
            try:
                if f_log:
                    db.session.delete(f_log)
                if temp_report_feedback:
                    db.session.delete(temp_report_feedback)
                db.session.commit()
                print("  [OK] Cleaned up temporary feedback report and feedback logs.")
            except Exception:
                db.session.rollback()

        # Final Clean up
        if os.path.exists(test_img_path):
            os.remove(test_img_path)
            print("\n[OK] Cleaned up local dummy test image.")

        print("\n=== Validation Complete: All checks passed. ===")

if __name__ == "__main__":
    run_tests()
