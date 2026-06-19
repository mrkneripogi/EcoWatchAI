-- ============================================================================
-- EcoWatch AI : Migration Script
-- File: 03_migrate_ai_columns.sql
-- Purpose: Adds AI decision, duplicate tracking, and feedback columns to
--          an existing ecowatch_ai database that was created from the
--          original 01_schema.sql (before the AI upgrade).
--
-- Run this ONCE in MySQL Workbench if your database already exists.
-- If you are setting up from scratch, just run the updated 01_schema.sql
-- instead — it already includes these columns.
-- ============================================================================

USE ecowatch_ai;

-- 1. Add new AI & duplicate columns to waste_reports
--    (each ALTER is idempotent: MySQL will error harmlessly if column exists)

ALTER TABLE waste_reports
    MODIFY COLUMN severity ENUM('Low', 'Moderate', 'High', 'Critical') DEFAULT 'Low';

ALTER TABLE waste_reports
    ADD COLUMN ai_status VARCHAR(50) DEFAULT NULL AFTER date_resolved;

ALTER TABLE waste_reports
    ADD COLUMN review_required TINYINT(1) NOT NULL DEFAULT 0 AFTER ai_status;

ALTER TABLE waste_reports
    ADD COLUMN ai_scoring_details TEXT DEFAULT NULL AFTER review_required;

ALTER TABLE waste_reports
    ADD COLUMN parent_report_id INT DEFAULT NULL AFTER ai_scoring_details;

ALTER TABLE waste_reports
    ADD COLUMN prediction_time_ms INT DEFAULT NULL AFTER parent_report_id;

ALTER TABLE waste_reports
    ADD COLUMN duplicate_count INT NOT NULL DEFAULT 1 AFTER prediction_time_ms;

-- 2. Add self-referencing foreign key for duplicate linking
ALTER TABLE waste_reports
    ADD INDEX idx_report_parent (parent_report_id),
    ADD CONSTRAINT fk_report_parent
        FOREIGN KEY (parent_report_id) REFERENCES waste_reports (id)
        ON DELETE SET NULL ON UPDATE CASCADE;

-- 3. Create ai_feedback_logs table for human-in-the-loop correction tracking
CREATE TABLE IF NOT EXISTS ai_feedback_logs (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    report_id           INT          NOT NULL,
    admin_id            INT          DEFAULT NULL,
    original_category   VARCHAR(50)  DEFAULT NULL,
    original_severity   VARCHAR(50)  DEFAULT NULL,
    corrected_category  VARCHAR(50)  DEFAULT NULL,
    corrected_severity  VARCHAR(50)  DEFAULT NULL,
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_aifb_report (report_id),
    INDEX idx_aifb_admin (admin_id),
    CONSTRAINT fk_aifb_report
        FOREIGN KEY (report_id) REFERENCES waste_reports (id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_aifb_admin
        FOREIGN KEY (admin_id) REFERENCES users (id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- End of 03_migrate_ai_columns.sql
-- ============================================================================
