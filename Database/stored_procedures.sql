
CREATE OR REPLACE PROCEDURE add_energy_reading(
    p_system_id INTEGER,
    p_reading_type VARCHAR(30),
    p_energy_value NUMERIC(12,3),
    p_measurement_unit VARCHAR(10),
    p_recorded_by INTEGER
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO energy_readings (
        system_id,
        reading_type,
        energy_value,
        measurement_unit,
        recorded_by
    )
    VALUES (
        p_system_id,
        p_reading_type,
        p_energy_value,
        p_measurement_unit,
        p_recorded_by
    );
END;
$$;


CREATE OR REPLACE PROCEDURE add_maintenance(
    p_asset_id INTEGER,
    p_technician_id INTEGER,
    p_maintenance_type VARCHAR(30),
    p_description TEXT,
    p_maintenance_date DATE,
    p_maintenance_status VARCHAR(20)
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO maintenance (
        asset_id,
        technician_id,
        maintenance_type,
        description,
        maintenance_date,
        maintenance_status
    )
    VALUES (
        p_asset_id,
        p_technician_id,
        p_maintenance_type,
        p_description,
        p_maintenance_date,
        p_maintenance_status
    );
END;
$$;



CREATE OR REPLACE PROCEDURE update_alert_status(
    p_alert_id INTEGER,
    p_new_status VARCHAR(20)
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE alerts
    SET alert_status = p_new_status
    WHERE alert_id = p_alert_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Alert ID % does not exist', p_alert_id;
    END IF;
END;
$$;


CREATE OR REPLACE PROCEDURE add_energy_target(
    p_site_id INTEGER,
    p_system_id INTEGER,
    p_target_period VARCHAR(20),
    p_period_start DATE,
    p_period_end DATE,
    p_target_energy NUMERIC(12,3),
    p_measurement_unit VARCHAR(10)
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO energy_targets (
        site_id,
        system_id,
        target_period,
        period_start,
        period_end,
        target_energy,
        measurement_unit
    )
    VALUES (
        p_site_id,
        p_system_id,
        p_target_period,
        p_period_start,
        p_period_end,
        p_target_energy,
        p_measurement_unit
    );
END;
$$;


CREATE OR REPLACE PROCEDURE update_asset_status(
    p_asset_id INTEGER,
    p_new_status VARCHAR(20)
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE assets
    SET asset_status = p_new_status
    WHERE asset_id = p_asset_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Asset ID % does not exist', p_asset_id;
    END IF;
END;
$$;
