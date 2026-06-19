-- ============================================================================
-- EcoWatch AI : Seed Data
-- File: 02_seed_data.sql
-- Run AFTER 01_schema.sql
--
-- NOTE ON USERS:
--   Demo user accounts (with proper Werkzeug password hashes) are created by
--   running:  python scripts/seed_users.py
--   That script also inserts the sample waste_reports, notifications, status
--   history and feedback that depend on real user IDs.
--
--   This file seeds the data that does NOT depend on hashed users:
--   barangays, waste_categories, and a set of collection_schedules.
-- ============================================================================

USE ecowatch_ai;

-- ----------------------------------------------------------------------------
-- Barangays of Paranaque City (16 official barangays)
-- Approximate centroids used for map demo (Leaflet / OpenStreetMap).
-- ----------------------------------------------------------------------------
INSERT INTO barangays (name, district, latitude, longitude) VALUES
('Baclaran',             'District 1', 14.5333000, 120.9939000),
('BF Homes',             'District 2', 14.4724000, 121.0190000),
('Don Bosco',            'District 2', 14.4884000, 121.0290000),
('Don Galo',             'District 1', 14.5040000, 120.9920000),
('La Huerta',            'District 1', 14.5118000, 120.9978000),
('Marcelo Green',        'District 2', 14.4930000, 121.0240000),
('Merville',             'District 2', 14.4990000, 121.0360000),
('Moonwalk',             'District 2', 14.4760000, 121.0320000),
('San Antonio',          'District 1', 14.4970000, 120.9990000),
('San Dionisio',         'District 1', 14.4870000, 121.0010000),
('San Isidro',           'District 1', 14.5060000, 121.0040000),
('San Martin de Porres', 'District 1', 14.5090000, 120.9960000),
('Santo Nino',           'District 1', 14.5000000, 121.0080000),
('Sun Valley',           'District 2', 14.4810000, 121.0260000),
('Tambo',                'District 1', 14.5230000, 120.9930000),
('Vitalez',              'District 1', 14.5050000, 121.0000000);

-- ----------------------------------------------------------------------------
-- Waste categories (used for legends, icons and dashboard color coding)
-- ----------------------------------------------------------------------------
INSERT INTO waste_categories (name, description, icon, color) VALUES
('Biodegradable', 'Food scraps, leaves, garden and other organic waste',          'leaf',     '#6B8E23'),
('Recyclable',    'Plastic, paper, cardboard, glass, cans and metals',            'recycle',  '#4F8A8B'),
('Hazardous',     'Batteries, chemicals, paint, medical and other toxic waste',   'alert',    '#B5532A'),
('Residual',      'Mixed, soiled or non-recyclable waste such as sachets/diapers','trash',    '#7A7A52');

-- ----------------------------------------------------------------------------
-- Collection schedules (created_by left NULL; admins can edit later)
-- barangay_id values map to the INSERT order above
--   3 = Don Bosco, 2 = BF Homes, 6 = Marcelo Green, 14 = Sun Valley
-- ----------------------------------------------------------------------------
INSERT INTO collection_schedules
    (barangay_id, schedule_date, time_slot, vehicle_no, crew_notes, status, created_by)
VALUES
(3,  CURDATE() + INTERVAL 1 DAY, '06:00 - 10:00 AM', 'PQ-DUMP-04', 'Priority route along main road, watch for canal overflow.', 'Planned',  NULL),
(3,  CURDATE() + INTERVAL 4 DAY, '06:00 - 10:00 AM', 'PQ-DUMP-04', 'Regular weekly collection.',                              'Planned',  NULL),
(2,  CURDATE() + INTERVAL 2 DAY, '07:00 - 11:00 AM', 'PQ-DUMP-09', 'Subdivision inner streets, segregation reminder.',        'Planned',  NULL),
(6,  CURDATE(),                  '05:30 - 09:00 AM', 'PQ-DUMP-02', 'Market area, expect higher residual volume.',             'Ongoing',  NULL),
(14, CURDATE() - INTERVAL 1 DAY, '06:00 - 09:00 AM', 'PQ-DUMP-07', 'Completed without issues.',                               'Completed',NULL);

-- ============================================================================
-- End of 02_seed_data.sql
-- Next step:  python scripts/seed_users.py
-- ============================================================================
