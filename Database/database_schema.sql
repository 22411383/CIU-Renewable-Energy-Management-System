BEGIN;

-- ROLES جدول ال
CREATE TABLE roles (
    role_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    role_name VARCHAR(50) NOT NULL UNIQUE,
    description TEXT
);

-- USERS جدول ال
CREATE TABLE users (
    user_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role_id INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    account_status VARCHAR(20) NOT NULL DEFAULT 'active',

    FOREIGN KEY (role_id) REFERENCES roles(role_id),

    CHECK (account_status IN ('active', 'inactive', 'locked'))
);

-- ENERGY SITES جدول ال
CREATE TABLE energy_sites (
    site_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_name VARCHAR(100) NOT NULL UNIQUE,
    site_location VARCHAR(255),
    description TEXT,
    installation_date DATE,
    site_status VARCHAR(20) NOT NULL DEFAULT 'active',

    CHECK (site_status IN ('active', 'inactive', 'maintenance'))
);

-- ENERGY SYSTEMS جدول ال
CREATE TABLE energy_systems (
    system_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_id INTEGER NOT NULL,
    system_name VARCHAR(100) NOT NULL,
    system_capacity NUMERIC(12,2) NOT NULL,
    installation_date DATE,
    system_status VARCHAR(20) NOT NULL DEFAULT 'active',

    FOREIGN KEY (site_id) REFERENCES energy_sites(site_id),

    CHECK (system_capacity > 0),
    CHECK (system_status IN ('active', 'inactive', 'maintenance'))
);

-- ASSETS جدول ال
CREATE TABLE assets (
    asset_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    system_id INTEGER NOT NULL,
    asset_name VARCHAR(100) NOT NULL,
    asset_type VARCHAR(50) NOT NULL,
    manufacturer VARCHAR(100),
    model VARCHAR(100),
    serial_number VARCHAR(100) UNIQUE,
    installation_date DATE,
    asset_status VARCHAR(20) NOT NULL DEFAULT 'operational',

    FOREIGN KEY (system_id) REFERENCES energy_systems(system_id),

    CONSTRAINT uq_assets_asset_system
        UNIQUE (asset_id, system_id),

    CHECK (asset_type IN (
        'Solar Panel',
        'Inverter',
        'Battery',
        'Energy Meter',
        'Controller'
    )),

    CHECK (asset_status IN (
        'operational',
        'maintenance',
        'faulty',
        'retired'
    ))
);

-- ENERGY READINGS جدول ال
CREATE TABLE energy_readings (
    reading_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    system_id INTEGER NOT NULL,
    reading_type VARCHAR(30) NOT NULL,
    energy_value NUMERIC(12,3) NOT NULL,
    measurement_unit VARCHAR(10) NOT NULL DEFAULT 'kWh',
    reading_timestamp TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    recorded_by INTEGER,

    FOREIGN KEY (system_id) REFERENCES energy_systems(system_id),
    FOREIGN KEY (recorded_by) REFERENCES users(user_id),

    CHECK (reading_type IN (
        'Energy Production',
        'Energy Consumption'
    )),

    CHECK (energy_value >= 0),
    CHECK (measurement_unit IN ('kWh', 'Wh', 'MWh'))
);

-- MAINTENANCE جدول ال
CREATE TABLE maintenance (
    maintenance_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    asset_id INTEGER NOT NULL,
    technician_id INTEGER NOT NULL,
    maintenance_type VARCHAR(30) NOT NULL,
    description TEXT,
    maintenance_date DATE NOT NULL,
    maintenance_status VARCHAR(20) NOT NULL DEFAULT 'planned',
    completion_date DATE,

    FOREIGN KEY (asset_id) REFERENCES assets(asset_id),
    FOREIGN KEY (technician_id) REFERENCES users(user_id),

    CHECK (maintenance_type IN (
        'preventive',
        'corrective',
        'inspection'
    )),

    CHECK (maintenance_status IN (
        'planned',
        'in_progress',
        'completed',
        'cancelled'
    )),

    CHECK (
        completion_date IS NULL
        OR completion_date >= maintenance_date
    )
);

-- ALERTS جدول ال
CREATE TABLE alerts (
    alert_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    system_id INTEGER NOT NULL,
    asset_id INTEGER,
    alert_type VARCHAR(50) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    alert_message TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    alert_status VARCHAR(20) NOT NULL DEFAULT 'open',

    FOREIGN KEY (system_id) REFERENCES energy_systems(system_id),

    CONSTRAINT fk_alerts_asset_system
        FOREIGN KEY (asset_id, system_id)
        REFERENCES assets (asset_id, system_id),

    CHECK (severity IN (
        'low',
        'medium',
        'high',
        'critical'
    )),

    CHECK (alert_status IN (
        'open',
        'acknowledged',
        'resolved'
    ))
);

-- ENERGY TARGETS جدول ال
CREATE TABLE energy_targets (
    target_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_id INTEGER,
    system_id INTEGER,
    target_period VARCHAR(20) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    target_energy NUMERIC(12,3) NOT NULL,
    measurement_unit VARCHAR(10) NOT NULL DEFAULT 'kWh',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (site_id) REFERENCES energy_sites(site_id),
    FOREIGN KEY (system_id) REFERENCES energy_systems(system_id),

    CHECK (
        (site_id IS NOT NULL AND system_id IS NULL)
        OR
        (site_id IS NULL AND system_id IS NOT NULL)
    ),

    CHECK (target_period IN (
        'daily',
        'weekly',
        'monthly',
        'yearly',
        'custom'
    )),

    CHECK (period_end >= period_start),
    CHECK (target_energy > 0),
    CHECK (measurement_unit IN ('kWh', 'Wh', 'MWh'))
);

-- INDEXES لكل مفتاح اساسي عشان سهولة وسرعة التنفيذ
CREATE INDEX idx_users_role
    ON users(role_id);

CREATE INDEX idx_systems_site
    ON energy_systems(site_id);

CREATE INDEX idx_assets_system
    ON assets(system_id);

CREATE INDEX idx_readings_system_time
    ON energy_readings(system_id, reading_timestamp);

CREATE INDEX idx_readings_recorded_by
    ON energy_readings(recorded_by);

CREATE INDEX idx_maintenance_asset
    ON maintenance(asset_id);

CREATE INDEX idx_maintenance_technician
    ON maintenance(technician_id);

CREATE INDEX idx_alerts_system_status
    ON alerts(system_id, alert_status);

CREATE INDEX idx_targets_site
    ON energy_targets(site_id);

CREATE INDEX idx_targets_system
    ON energy_targets(system_id);

-- Prevent duplicate Site-Level Energy Targets
CREATE UNIQUE INDEX uq_energy_targets_site_duplicate
ON energy_targets (
    site_id,
    target_period,
    period_start,
    period_end,
    target_energy,
    measurement_unit
)
WHERE site_id IS NOT NULL;

-- Prevent duplicate System-Level Energy Targets
CREATE UNIQUE INDEX uq_energy_targets_system_duplicate
ON energy_targets (
    system_id,
    target_period,
    period_start,
    period_end,
    target_energy,
    measurement_unit
)
WHERE system_id IS NOT NULL;

COMMIT;
