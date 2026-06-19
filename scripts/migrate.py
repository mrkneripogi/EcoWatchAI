"""
scripts/migrate.py
Applies schema migrations to add AI and duplicate tracking fields to MySQL.
"""
import os
import sys

# Ensure project root is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from extensions import db
from sqlalchemy import text

def run_migrations():
    app = create_app()
    with app.app_context():
        print("Starting database schema migration...")
        
        # Helper to check if a column exists
        def column_exists(table, column):
            res = db.session.execute(text(f"SHOW COLUMNS FROM {table} LIKE '{column}'"))
            return res.fetchone() is not None

        # Helper to check if a table exists
        def table_exists(table):
            res = db.session.execute(text(f"SHOW TABLES LIKE '{table}'"))
            return res.fetchone() is not None

        # 1. Alter severity column to VARCHAR(30) to allow 'Critical' safely
        try:
            db.session.execute(text("ALTER TABLE waste_reports MODIFY COLUMN severity VARCHAR(30) DEFAULT 'Low';"))
            db.session.commit()
            print("  [OK] Modified severity column to VARCHAR(30)")
        except Exception as e:
            db.session.rollback()
            print(f"  [ERROR] Failed to modify severity column: {e}")

        # 2. Add columns if they don't exist
        cols_to_add = [
            ("ai_status", "VARCHAR(50) DEFAULT NULL"),
            ("review_required", "TINYINT(1) DEFAULT 0"),
            ("ai_scoring_details", "TEXT DEFAULT NULL"),
            ("parent_report_id", "INT DEFAULT NULL"),
            ("prediction_time_ms", "INT DEFAULT NULL"),
            ("duplicate_count", "INT DEFAULT 1"),
        ]

        for col, col_def in cols_to_add:
            if not column_exists("waste_reports", col):
                try:
                    db.session.execute(text(f"ALTER TABLE waste_reports ADD COLUMN {col} {col_def};"))
                    db.session.commit()
                    print(f"  [OK] Added column {col}")
                except Exception as e:
                    db.session.rollback()
                    print(f"  [ERROR] Failed to add column {col}: {e}")
            else:
                print(f"  [-] Column {col} already exists")

        # 3. Add foreign key for duplicate parent report if not exists
        try:
            # Check if constraint exists (we can just run it, or wrap in try-except)
            db.session.execute(text(
                "ALTER TABLE waste_reports ADD CONSTRAINT fk_reports_parent "
                "FOREIGN KEY (parent_report_id) REFERENCES waste_reports(id) "
                "ON DELETE SET NULL ON UPDATE CASCADE;"
            ))
            db.session.commit()
            print("  [OK] Added foreign key constraint fk_reports_parent")
        except Exception as e:
            db.session.rollback()
            # Constraint might already exist
            print("  [-] Foreign key constraint fk_reports_parent might already exist")

        # 4. Create ai_feedback_logs table
        if not table_exists("ai_feedback_logs"):
            try:
                db.session.execute(text("""
                    CREATE TABLE ai_feedback_logs (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        report_id INT NOT NULL,
                        admin_id INT DEFAULT NULL,
                        original_category VARCHAR(50) DEFAULT NULL,
                        original_severity VARCHAR(50) DEFAULT NULL,
                        corrected_category VARCHAR(50) DEFAULT NULL,
                        corrected_severity VARCHAR(50) DEFAULT NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        CONSTRAINT fk_feedback_log_report FOREIGN KEY (report_id) REFERENCES waste_reports (id) ON DELETE CASCADE,
                        CONSTRAINT fk_feedback_log_admin FOREIGN KEY (admin_id) REFERENCES users (id) ON DELETE SET NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                """))
                db.session.commit()
                print("  [OK] Created table ai_feedback_logs")
            except Exception as e:
                db.session.rollback()
                print(f"  [ERROR] Failed to create table ai_feedback_logs: {e}")
        else:
            print("  [-] Table ai_feedback_logs already exists")

        print("Migration process finished.")

if __name__ == "__main__":
    run_migrations()
