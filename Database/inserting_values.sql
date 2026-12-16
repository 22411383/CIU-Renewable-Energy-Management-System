
BEGIN;

INSERT INTO roles (role_name, description)
VALUES
('Admin', 'Full system administration'),
('Technician', 'Energy monitoring and maintenance'),
('University Management', 'Energy reports and performance monitoring');


INSERT INTO energy_sites
(site_name, site_location, description, site_status)
VALUES
(
    'ST Building',
    'Cyprus International University, Northern Cyprus',
    'Solar energy installation at ST Building',
    'active'
),
(
    'Solar Parking',
    'Cyprus International University, Northern Cyprus',
    'Solar panels installed above parking area',
    'active'
),
(
    'Solar Field',
    'Cyprus International University, Northern Cyprus',
    'Dedicated solar energy generation field',
    'active'
);

INSERT INTO energy_systems
(site_id, system_name, system_capacity, system_status)
VALUES
(1, 'ST Building Solar System A', 100.00, 'active'),
(1, 'ST Building Solar System B', 120.00, 'active'),
(2, 'Solar Parking System A', 250.00, 'active'),
(2, 'Solar Parking System B', 200.00, 'active'),
(3, 'Solar Field System A', 500.00, 'active'),
(3, 'Solar Field System B', 450.00, 'active');


INSERT INTO users
(full_name, email, password_hash, role_id, account_status)
VALUES
(
    'System Administrator',
    'admin@ciu.edu',
    'TEMP_HASH_ADMIN',
    1,
    'active'
),
(
    'Assistant Administrator',
    'admin2@ciu.edu',
    'TEMP_HASH_ADMIN2',
    1,
    'active'
),
(
    'Energy Technician One',
    'technician1@ciu.edu',
    'TEMP_HASH_TECH1',
    2,
    'active'
),
(
    'Energy Technician Two',
    'technician2@ciu.edu',
    'TEMP_HASH_TECH2',
    2,
    'active'
),
(
    'University Manager One',
    'manager1@ciu.edu',
    'TEMP_HASH_MANAGER1',
    3,
    'active'
),
(
    'University Manager Two',
    'manager2@ciu.edu',
    'TEMP_HASH_MANAGER2',
    3,
    'active'
);


INSERT INTO assets
(system_id, asset_name, asset_type, manufacturer,
 model, serial_number, asset_status)
VALUES
(1, 'ST Panel 1', 'Solar Panel', 'JinkoSolar', 'Tiger Neo', 'ST-001', 'operational'),
(1, 'ST Inverter 1', 'Inverter', 'Huawei', 'SUN2000', 'ST-002', 'operational'),

(2, 'ST Panel 2', 'Solar Panel', 'LONGi', 'Hi-MO 6', 'ST-003', 'operational'),
(2, 'ST Battery 1', 'Battery', 'BYD', 'Battery Box', 'ST-004', 'operational'),

(3, 'Parking Panel 1', 'Solar Panel', 'Canadian Solar', 'HiKu', 'PK-001', 'operational'),
(3, 'Parking Inverter 1', 'Inverter', 'SMA', 'Sunny Tripower', 'PK-002', 'operational'),

(4, 'Parking Panel 2', 'Solar Panel', 'JinkoSolar', 'Tiger Neo', 'PK-003', 'operational'),
(4, 'Parking Meter 1', 'Energy Meter', 'Schneider Electric', 'PowerLogic', 'PK-004', 'operational'),

(5, 'Field Panel 1', 'Solar Panel', 'LONGi', 'Hi-MO 6', 'SF-001', 'operational'),
(5, 'Field Inverter 1', 'Inverter', 'Huawei', 'SUN2000', 'SF-002', 'maintenance'),

(6, 'Field Battery 1', 'Battery', 'BYD', 'Battery Box', 'SF-003', 'operational'),
(6, 'Field Controller 1', 'Controller', 'Siemens', 'S7 Controller', 'SF-004', 'operational');


INSERT INTO energy_readings
(system_id, reading_type, energy_value,
 measurement_unit, recorded_by, reading_timestamp)
VALUES
(1, 'Energy Production', 420.500, 'kWh', 3, '2026-11-15 09:00:00+02'),
(1, 'Energy Consumption', 310.200, 'kWh', 3, '2026-11-15 09:05:00+02'),

(2, 'Energy Production', 450.000, 'kWh', 4, '2026-11-16 09:00:00+02'),
(2, 'Energy Consumption', 330.500, 'kWh', 4, '2026-11-16 09:05:00+02'),

(3, 'Energy Production', 850.750, 'kWh', 3, '2026-11-17 09:00:00+02'),
(3, 'Energy Consumption', 620.300, 'kWh', 3, '2026-11-17 09:05:00+02'),

(4, 'Energy Production', 700.000, 'kWh', 4, '2026-11-18 09:00:00+02'),
(4, 'Energy Consumption', 510.250, 'kWh', 4, '2026-11-18 09:05:00+02'),

(5, 'Energy Production', 1750.000, 'kWh', 3, '2026-11-19 09:00:00+02'),
(5, 'Energy Consumption', 980.500, 'kWh', 3, '2026-11-19 09:05:00+02'),

(6, 'Energy Production', 1600.000, 'kWh', 4, '2026-11-20 09:00:00+02'),
(6, 'Energy Consumption', 920.000, 'kWh', 4, '2026-11-20 09:05:00+02');


INSERT INTO maintenance
(asset_id, technician_id, maintenance_type,
 description, maintenance_date, maintenance_status)
VALUES
(1, 3, 'preventive', 'Solar panel cleaning and inspection',
 '2026-11-15', 'completed'),

(2, 3, 'inspection', 'Inverter performance inspection',
 '2026-11-18', 'completed'),

(4, 4, 'preventive', 'Battery condition inspection',
 '2026-11-25', 'planned'),

(6, 3, 'corrective', 'Inverter repair and troubleshooting',
 '2026-11-20', 'in_progress'),

(8, 4, 'inspection', 'Energy meter accuracy inspection',
 '2026-11-22', 'completed'),

(10, 3, 'corrective', 'Field inverter maintenance',
 '2026-11-26', 'planned');


INSERT INTO alerts
(system_id, asset_id, alert_type, severity,
 alert_message, alert_status)
VALUES
(1, 1, 'Performance Warning', 'low',
 'Solar panel performance requires monitoring',
 'open'),

(1, 2, 'Inverter Warning', 'medium',
 'Inverter efficiency is below expected level',
 'acknowledged'),

(2, 4, 'Battery Alert', 'medium',
 'Battery requires performance inspection',
 'open'),

(3, 6, 'Equipment Fault', 'high',
 'Parking inverter requires maintenance',
 'open'),

(4, 8, 'Meter Alert', 'low',
 'Energy meter inspection is recommended',
 'resolved'),

(5, 10, 'Inverter Fault', 'critical',
 'Field inverter requires urgent inspection',
 'open');


INSERT INTO energy_targets
(system_id, target_period, period_start, period_end,
 target_energy, measurement_unit)
VALUES
(1, 'monthly', '2026-11-01', '2026-11-30', 12000.000, 'kWh'),
(2, 'monthly', '2026-11-01', '2026-11-30', 14000.000, 'kWh'),
(3, 'monthly', '2026-11-01', '2026-11-30', 25000.000, 'kWh'),
(4, 'monthly', '2026-11-01', '2026-11-30', 22000.000, 'kWh'),
(5, 'monthly', '2026-11-01', '2026-11-30', 50000.000, 'kWh'),
(6, 'monthly', '2026-11-01', '2026-11-30', 45000.000, 'kWh');

COMMIT;
