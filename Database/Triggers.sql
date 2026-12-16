
-- =========================================================
-- CIU Renewable Energy Management System
-- Maintenance and Asset Triggers
-- =========================================================


-- =========================================================
-- 1. SET MAINTENANCE COMPLETION DATE
-- =========================================================

CREATE OR REPLACE FUNCTION set_maintenance_completion_date()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.maintenance_status = 'completed' THEN

        IF NEW.completion_date IS NULL THEN
            NEW.completion_date := CURRENT_DATE;
        END IF;

    ELSE
        NEW.completion_date := NULL;
    END IF;

    RETURN NEW;
END;
$$;


DROP TRIGGER IF EXISTS trg_maintenance_completion_date
ON maintenance;

CREATE TRIGGER trg_maintenance_completion_date
BEFORE INSERT OR UPDATE OF
    maintenance_status,
    completion_date,
    maintenance_date
ON maintenance
FOR EACH ROW
EXECUTE FUNCTION set_maintenance_completion_date();


-- =========================================================
-- 2. REFRESH ASSET MAINTENANCE STATUS
-- =========================================================
-- This function recalculates the asset status based on
-- all maintenance records associated with the asset.
--
-- Rules:
-- 1. faulty and retired statuses are preserved.
-- 2. If at least one maintenance record is in_progress,
--    asset status becomes maintenance.
-- 3. If no in_progress record exists and the current
--    status is maintenance, it becomes operational.
-- 4. Other statuses remain unchanged.
-- =========================================================

CREATE OR REPLACE FUNCTION refresh_asset_maintenance_status(
    p_asset_id INTEGER
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN

    UPDATE assets AS a
    SET asset_status =

        CASE

            WHEN a.asset_status IN ('faulty', 'retired')
                THEN a.asset_status

            WHEN EXISTS (
                SELECT 1
                FROM maintenance AS m
                WHERE m.asset_id = a.asset_id
                  AND m.maintenance_status = 'in_progress'
            )
                THEN 'maintenance'

            WHEN a.asset_status = 'maintenance'
                THEN 'operational'

            ELSE a.asset_status

        END

    WHERE a.asset_id = p_asset_id;

END;
$$;


-- =========================================================
-- 3. SYNCHRONIZE ASSET STATUS WITH MAINTENANCE RECORDS
-- =========================================================

CREATE OR REPLACE FUNCTION sync_asset_maintenance_status()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN

    -- When a maintenance record is deleted,
    -- recalculate the old asset status.

    IF TG_OP = 'DELETE' THEN

        PERFORM refresh_asset_maintenance_status(
            OLD.asset_id
        );

        RETURN OLD;


    -- When an existing maintenance record is updated,
    -- recalculate the old and new assets if necessary.

    ELSIF TG_OP = 'UPDATE' THEN

        PERFORM refresh_asset_maintenance_status(
            OLD.asset_id
        );

        IF NEW.asset_id IS DISTINCT FROM OLD.asset_id THEN

            PERFORM refresh_asset_maintenance_status(
                NEW.asset_id
            );

        END IF;

        RETURN NEW;


    -- When a new maintenance record is inserted,
    -- recalculate the associated asset.

    ELSE

        PERFORM refresh_asset_maintenance_status(
            NEW.asset_id
        );

        RETURN NEW;

    END IF;

END;
$$;


DROP TRIGGER IF EXISTS trg_sync_asset_maintenance_status
ON maintenance;

CREATE TRIGGER trg_sync_asset_maintenance_status
AFTER INSERT OR UPDATE OR DELETE
ON maintenance
FOR EACH ROW
EXECUTE FUNCTION sync_asset_maintenance_status();


-- =========================================================
-- 4. CREATE ALERT WHEN AN ASSET BECOMES FAULTY
-- =========================================================

CREATE OR REPLACE FUNCTION create_asset_fault_alert()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    should_create_alert BOOLEAN := FALSE;
BEGIN

    -- Case 1: A new asset is inserted with faulty status.

    IF TG_OP = 'INSERT' THEN

        should_create_alert :=
            (NEW.asset_status = 'faulty');


    -- Case 2: An existing asset changes to faulty status.

    ELSIF TG_OP = 'UPDATE' THEN

        should_create_alert :=
            (
                NEW.asset_status = 'faulty'
                AND OLD.asset_status IS DISTINCT FROM NEW.asset_status
            );

    END IF;


    IF should_create_alert THEN

        INSERT INTO alerts (
            system_id,
            asset_id,
            alert_type,
            severity,
            alert_message,
            created_at,
            alert_status
        )
        VALUES (
            NEW.system_id,
            NEW.asset_id,
            'Asset Fault',
            'high',
            'Asset ' || NEW.asset_name ||
            ' has been marked as faulty.',
            CURRENT_TIMESTAMP,
            'open'
        );

    END IF;

    RETURN NEW;

END;
$$;


DROP TRIGGER IF EXISTS trg_create_asset_fault_alert
ON assets;

CREATE TRIGGER trg_create_asset_fault_alert
AFTER INSERT OR UPDATE OF asset_status
ON assets
FOR EACH ROW
EXECUTE FUNCTION create_asset_fault_alert();