
-- =========================================================
-- CIU Renewable Energy Management System
-- Database Views
-- =========================================================


-- =========================================================
-- 1. ENERGY READINGS DETAILS
-- =========================================================

CREATE OR REPLACE VIEW v_energy_readings_details AS
SELECT
    er.reading_id,
    er.reading_type,
    er.energy_value,
    er.measurement_unit,
    er.reading_timestamp,
    es.system_id,
    es.system_name,
    s.site_id,
    s.site_name,
    u.full_name AS recorded_by_name
FROM energy_readings er
JOIN energy_systems es
    ON er.system_id = es.system_id
JOIN energy_sites s
    ON es.site_id = s.site_id
LEFT JOIN users u
    ON er.recorded_by = u.user_id;


-- =========================================================
-- 2. ASSET DETAILS
-- =========================================================

CREATE OR REPLACE VIEW v_asset_details AS
SELECT
    a.asset_id,
    a.asset_name,
    a.asset_type,
    a.manufacturer,
    a.model,
    a.serial_number,
    a.installation_date,
    a.asset_status,
    es.system_id,
    es.system_name,
    s.site_id,
    s.site_name
FROM assets a
JOIN energy_systems es
    ON a.system_id = es.system_id
JOIN energy_sites s
    ON es.site_id = s.site_id;


-- =========================================================
-- 3. MAINTENANCE DETAILS
-- =========================================================

CREATE OR REPLACE VIEW v_maintenance_details AS
SELECT
    m.maintenance_id,
    m.maintenance_type,
    m.description,
    m.maintenance_date,
    m.maintenance_status,
    m.completion_date,
    a.asset_id,
    a.asset_name,
    u.user_id AS technician_id,
    u.full_name AS technician_name
FROM maintenance m
JOIN assets a
    ON m.asset_id = a.asset_id
JOIN users u
    ON m.technician_id = u.user_id;


-- =========================================================
-- 4. ALERT DETAILS
-- =========================================================

CREATE OR REPLACE VIEW v_alert_details AS
SELECT
    al.alert_id,
    al.alert_type,
    al.severity,
    al.alert_message,
    al.created_at,
    al.alert_status,
    es.system_id,
    es.system_name,
    a.asset_id,
    a.asset_name,
    s.site_name
FROM alerts al
JOIN energy_systems es
    ON al.system_id = es.system_id
JOIN energy_sites s
    ON es.site_id = s.site_id
LEFT JOIN assets a
    ON al.asset_id = a.asset_id
   AND al.system_id = a.system_id;


-- =========================================================
-- 5. ENERGY TARGETS DETAILS
-- =========================================================
-- Supports both:
-- Site-level targets
-- System-level targets
--
-- LEFT JOIN is required because only one of site_id
-- and system_id is populated for each target.
--
-- target_scope and target_name are added at the end
-- to preserve the existing view column order.
-- =========================================================

CREATE OR REPLACE VIEW v_energy_targets_details AS
SELECT
    et.target_id,
    et.target_period,
    et.period_start,
    et.period_end,
    et.target_energy,
    et.measurement_unit,
    s.site_id,
    s.site_name,
    es.system_id,
    es.system_name,

    CASE
        WHEN et.site_id IS NOT NULL THEN 'Site'
        WHEN et.system_id IS NOT NULL THEN 'System'
    END AS target_scope,

    COALESCE(
        s.site_name,
        es.system_name
    ) AS target_name

FROM energy_targets et
LEFT JOIN energy_sites s
    ON et.site_id = s.site_id
LEFT JOIN energy_systems es
    ON et.system_id = es.system_id;


-- =========================================================
-- 6. SITE ENERGY SUMMARY
-- =========================================================
-- All energy values are normalized to kWh:
--
-- Wh  -> kWh / 1000
-- kWh -> unchanged
-- MWh -> kWh * 1000
--
-- This prevents incorrect aggregation of different units.
-- =========================================================

CREATE OR REPLACE VIEW v_site_energy_summary AS
SELECT
    s.site_id,
    s.site_name,

    COUNT(DISTINCT es.system_id) AS total_systems,

    COUNT(er.reading_id) AS total_readings,

    COALESCE(
        SUM(
            CASE
                WHEN er.reading_type = 'Energy Production'
                THEN
                    er.energy_value *
                    CASE er.measurement_unit
                        WHEN 'Wh' THEN 0.001::NUMERIC
                        WHEN 'kWh' THEN 1::NUMERIC
                        WHEN 'MWh' THEN 1000::NUMERIC
                        ELSE 0::NUMERIC
                    END
                ELSE 0::NUMERIC
            END
        ),
        0::NUMERIC
    ) AS total_energy_production,

    COALESCE(
        SUM(
            CASE
                WHEN er.reading_type = 'Energy Consumption'
                THEN
                    er.energy_value *
                    CASE er.measurement_unit
                        WHEN 'Wh' THEN 0.001::NUMERIC
                        WHEN 'kWh' THEN 1::NUMERIC
                        WHEN 'MWh' THEN 1000::NUMERIC
                        ELSE 0::NUMERIC
                    END
                ELSE 0::NUMERIC
            END
        ),
        0::NUMERIC
    ) AS total_energy_consumption

FROM energy_sites s

LEFT JOIN energy_systems es
    ON s.site_id = es.site_id

LEFT JOIN energy_readings er
    ON es.system_id = er.system_id

GROUP BY
    s.site_id,
    s.site_name;