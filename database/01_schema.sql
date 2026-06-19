-- ============================================================================
-- EcoWatch AI : Intelligent Waste Monitoring and Collection Assistance System
-- Paranaque City
-- File: 01_schema.sql
-- Target: MySQL 8.x (also works on MySQL 5.7) / MySQL Workbench compatible
-- Engine: InnoDB   Charset: utf8mb4
-- ============================================================================

-- Create and select the database
CREATE DATABASE IF NOT EXISTS ecowatch_ai
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE ecowatch_ai;

-- Drop existing objects in dependency-safe order (useful for re-import)
SET FOREIGN_KEY_CHECKS = 0;
DROP VIEW IF EXISTS vw_monthly_report_trends;
DROP VIEW IF EXISTS vw_report_summary_by_category;
DROP VIEW IF EXISTS vw_report_summary_by_barangay;
DROP TABLE IF EXISTS ai_feedback_logs;
DROP TABLE IF EXISTS audit_logs;
DROP TABLE IF EXISTS feedback;
DROP TABLE IF EXISTS collection_schedules;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS report_status_history;
DROP TABLE IF EXISTS waste_reports;
DROP TABLE IF EXISTS waste_categories;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS barangays;
SET FOREIGN_KEY_CHECKS = 1;

-- ----------------------------------------------------------------------------
-- 1. barangays
-- ----------------------------------------------------------------------------
CREATE TABLE barangays (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(120) NOT NULL,
    district    VARCHAR(60)  DEFAULT NULL,
    latitude    DECIMAL(10, 7) DEFAULT NULL,
    longitude   DECIMAL(10, 7) DEFAULT NULL,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_barangay_name (name),
    INDEX idx_barangay_district (district)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 2. users
-- ----------------------------------------------------------------------------
CREATE TABLE users (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    full_name       VARCHAR(150) NOT NULL,
    email           VARCHAR(150) NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    role            ENUM('resident', 'barangay_admin', 'city_officer', 'system_admin')
                        NOT NULL DEFAULT 'resident',
    contact_number  VARCHAR(40)  DEFAULT NULL,
    address         VARCHAR(255) DEFAULT NULL,
    barangay_id     INT          DEFAULT NULL,
    is_active       TINYINT(1)   NOT NULL DEFAULT 1,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_users_email (email),
    INDEX idx_users_role (role),
    INDEX idx_users_barangay (barangay_id),
    CONSTRAINT fk_users_barangay
        FOREIGN KEY (barangay_id) REFERENCES barangays (id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 3. waste_categories
-- ----------------------------------------------------------------------------
CREATE TABLE waste_categories (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(60) NOT NULL,
    description VARCHAR(255) DEFAULT NULL,
    icon        VARCHAR(60)  DEFAULT NULL,
    color       VARCHAR(20)  DEFAULT NULL,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_category_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 4. waste_reports
-- ----------------------------------------------------------------------------
CREATE TABLE waste_reports (
    id                INT AUTO_INCREMENT PRIMARY KEY,
    ticket_no         VARCHAR(30)  NOT NULL,
    resident_id       INT          NOT NULL,
    barangay_id       INT          NOT NULL,
    title             VARCHAR(200) NOT NULL,
    description       TEXT,
    image_filename    VARCHAR(255) DEFAULT NULL,
    image_path        VARCHAR(255) DEFAULT NULL,
    latitude          DECIMAL(10, 7) DEFAULT NULL,
    longitude         DECIMAL(10, 7) DEFAULT NULL,
    readable_address  VARCHAR(255) DEFAULT NULL,
    waste_category    ENUM('Biodegradable', 'Recyclable', 'Hazardous', 'Residual')
                          DEFAULT NULL,
    severity          ENUM('Low', 'Moderate', 'High', 'Critical') DEFAULT 'Low',
    ai_confidence     DECIMAL(5, 2) DEFAULT 0.00,
    ai_explanation    VARCHAR(500)  DEFAULT NULL,
    priority_score    INT           DEFAULT 0,
    status            ENUM('Pending', 'In Progress', 'Scheduled', 'Resolved', 'Rejected')
                          NOT NULL DEFAULT 'Pending',
    assigned_admin_id INT          DEFAULT NULL,
    date_submitted    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    date_resolved     TIMESTAMP NULL DEFAULT NULL,

    -- AI decision & duplicate tracking columns
    ai_status           VARCHAR(50)  DEFAULT NULL,
    review_required     TINYINT(1)   NOT NULL DEFAULT 0,
    ai_scoring_details  TEXT         DEFAULT NULL,
    parent_report_id    INT          DEFAULT NULL,
    prediction_time_ms  INT          DEFAULT NULL,
    duplicate_count     INT          NOT NULL DEFAULT 1,

    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_report_ticket (ticket_no),
    INDEX idx_report_resident (resident_id),
    INDEX idx_report_barangay (barangay_id),
    INDEX idx_report_status (status),
    INDEX idx_report_severity (severity),
    INDEX idx_report_category (waste_category),
    INDEX idx_report_date (date_submitted),
    INDEX idx_report_parent (parent_report_id),
    CONSTRAINT fk_report_resident
        FOREIGN KEY (resident_id) REFERENCES users (id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_report_barangay
        FOREIGN KEY (barangay_id) REFERENCES barangays (id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_report_admin
        FOREIGN KEY (assigned_admin_id) REFERENCES users (id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_report_parent
        FOREIGN KEY (parent_report_id) REFERENCES waste_reports (id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 5. report_status_history
-- ----------------------------------------------------------------------------
CREATE TABLE report_status_history (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    report_id   INT NOT NULL,
    changed_by  INT DEFAULT NULL,
    old_status  VARCHAR(30) DEFAULT NULL,
    new_status  VARCHAR(30) NOT NULL,
    notes       VARCHAR(500) DEFAULT NULL,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_history_report (report_id),
    CONSTRAINT fk_history_report
        FOREIGN KEY (report_id) REFERENCES waste_reports (id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_history_user
        FOREIGN KEY (changed_by) REFERENCES users (id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 6. notifications
-- ----------------------------------------------------------------------------
CREATE TABLE notifications (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NOT NULL,
    report_id   INT DEFAULT NULL,
    title       VARCHAR(150) NOT NULL,
    message     VARCHAR(500) NOT NULL,
    is_read     TINYINT(1) NOT NULL DEFAULT 0,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_notif_user (user_id),
    INDEX idx_notif_read (is_read),
    CONSTRAINT fk_notif_user
        FOREIGN KEY (user_id) REFERENCES users (id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_notif_report
        FOREIGN KEY (report_id) REFERENCES waste_reports (id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 7. collection_schedules
-- ----------------------------------------------------------------------------
CREATE TABLE collection_schedules (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    barangay_id   INT NOT NULL,
    schedule_date DATE NOT NULL,
    time_slot     VARCHAR(60) DEFAULT NULL,
    vehicle_no    VARCHAR(40) DEFAULT NULL,
    crew_notes    VARCHAR(500) DEFAULT NULL,
    status        ENUM('Planned', 'Ongoing', 'Completed', 'Cancelled')
                      NOT NULL DEFAULT 'Planned',
    created_by    INT DEFAULT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_schedule_barangay (barangay_id),
    INDEX idx_schedule_date (schedule_date),
    CONSTRAINT fk_schedule_barangay
        FOREIGN KEY (barangay_id) REFERENCES barangays (id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_schedule_creator
        FOREIGN KEY (created_by) REFERENCES users (id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 8. feedback
-- ----------------------------------------------------------------------------
CREATE TABLE feedback (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    report_id   INT NOT NULL,
    resident_id INT NOT NULL,
    rating      TINYINT NOT NULL DEFAULT 5,
    comment     VARCHAR(500) DEFAULT NULL,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_feedback_report (report_id),
    CONSTRAINT fk_feedback_report
        FOREIGN KEY (report_id) REFERENCES waste_reports (id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_feedback_resident
        FOREIGN KEY (resident_id) REFERENCES users (id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT chk_feedback_rating CHECK (rating BETWEEN 1 AND 5)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 9. audit_logs
-- ----------------------------------------------------------------------------
CREATE TABLE audit_logs (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT DEFAULT NULL,
    action      VARCHAR(120) NOT NULL,
    entity_type VARCHAR(60)  DEFAULT NULL,
    entity_id   INT          DEFAULT NULL,
    details     VARCHAR(500) DEFAULT NULL,
    ip_address  VARCHAR(60)  DEFAULT NULL,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_audit_user (user_id),
    INDEX idx_audit_action (action),
    INDEX idx_audit_date (created_at),
    CONSTRAINT fk_audit_user
        FOREIGN KEY (user_id) REFERENCES users (id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 10. ai_feedback_logs (human-in-the-loop AI correction tracking)
-- ----------------------------------------------------------------------------
CREATE TABLE ai_feedback_logs (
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
-- VIEWS
-- ============================================================================

-- Report counts and resolution stats grouped by barangay
CREATE VIEW vw_report_summary_by_barangay AS
SELECT
    b.id                AS barangay_id,
    b.name              AS barangay_name,
    b.district          AS district,
    COUNT(r.id)         AS total_reports,
    SUM(CASE WHEN r.status = 'Pending'     THEN 1 ELSE 0 END) AS pending_count,
    SUM(CASE WHEN r.status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress_count,
    SUM(CASE WHEN r.status = 'Scheduled'   THEN 1 ELSE 0 END) AS scheduled_count,
    SUM(CASE WHEN r.status = 'Resolved'    THEN 1 ELSE 0 END) AS resolved_count,
    SUM(CASE WHEN r.status = 'Rejected'    THEN 1 ELSE 0 END) AS rejected_count,
    SUM(CASE WHEN r.severity = 'High'      THEN 1 ELSE 0 END) AS high_severity_count
FROM barangays b
LEFT JOIN waste_reports r ON r.barangay_id = b.id
GROUP BY b.id, b.name, b.district;

-- Report counts grouped by waste category
CREATE VIEW vw_report_summary_by_category AS
SELECT
    COALESCE(r.waste_category, 'Unclassified') AS waste_category,
    COUNT(r.id)        AS total_reports,
    SUM(CASE WHEN r.severity = 'High'     THEN 1 ELSE 0 END) AS high_count,
    SUM(CASE WHEN r.severity = 'Moderate' THEN 1 ELSE 0 END) AS moderate_count,
    SUM(CASE WHEN r.severity = 'Low'      THEN 1 ELSE 0 END) AS low_count
FROM waste_reports r
GROUP BY COALESCE(r.waste_category, 'Unclassified');

-- Monthly report trend (last 12 months are typically filtered in app layer)
CREATE VIEW vw_monthly_report_trends AS
SELECT
    DATE_FORMAT(r.date_submitted, '%Y-%m')      AS report_month,
    COUNT(r.id)                                 AS total_reports,
    SUM(CASE WHEN r.status = 'Resolved' THEN 1 ELSE 0 END) AS resolved_reports
FROM waste_reports r
GROUP BY DATE_FORMAT(r.date_submitted, '%Y-%m')
ORDER BY report_month;

-- ============================================================================
-- End of 01_schema.sql
-- ============================================================================
