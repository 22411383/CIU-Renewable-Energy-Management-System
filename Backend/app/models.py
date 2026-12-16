
from app import db
from flask_login import UserMixin
from sqlalchemy import (
    ForeignKeyConstraint,
    UniqueConstraint,
    CheckConstraint,
    Identity,
    Numeric,
    text
)


class Role(db.Model):
    __tablename__ = "roles"

    role_id = db.Column(
        db.Integer,
        Identity(always=True),
        primary_key=True
    )
    role_name = db.Column(db.String(50), nullable=False, unique=True)
    description = db.Column(db.Text)

    users = db.relationship("User", back_populates="role")


class User(UserMixin, db.Model):
    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "account_status IN ('active', 'inactive', 'locked')",
            name="ck_users_account_status"
        ),
    )

    user_id = db.Column(
        db.Integer,
        Identity(always=True),
        primary_key=True
    )
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)

    role_id = db.Column(
        db.Integer,
        db.ForeignKey("roles.role_id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP")
    )

    account_status = db.Column(
        db.String(20),
        nullable=False,
        server_default=text("'active'")
    )

    role = db.relationship("Role", back_populates="users")

    energy_readings = db.relationship(
        "EnergyReading",
        back_populates="recorded_user"
    )

    maintenance_records = db.relationship(
        "Maintenance",
        back_populates="technician"
    )

    def get_id(self):
        return str(self.user_id)

    @property
    def is_active(self):
        return self.account_status == "active"


class EnergySite(db.Model):
    __tablename__ = "energy_sites"

    __table_args__ = (
        CheckConstraint(
            "site_status IN ('active', 'inactive', 'maintenance')",
            name="ck_energy_sites_status"
        ),
    )

    site_id = db.Column(
        db.Integer,
        Identity(always=True),
        primary_key=True
    )

    site_name = db.Column(
        db.String(100),
        nullable=False,
        unique=True
    )

    site_location = db.Column(db.String(255))
    description = db.Column(db.Text)
    installation_date = db.Column(db.Date)

    site_status = db.Column(
        db.String(20),
        nullable=False,
        server_default=text("'active'")
    )

    systems = db.relationship(
        "EnergySystem",
        back_populates="site"
    )

    energy_targets = db.relationship(
        "EnergyTarget",
        back_populates="site"
    )


class EnergySystem(db.Model):
    __tablename__ = "energy_systems"

    __table_args__ = (
        CheckConstraint(
            "system_capacity > 0",
            name="ck_energy_systems_capacity"
        ),
        CheckConstraint(
            "system_status IN ('active', 'inactive', 'maintenance')",
            name="ck_energy_systems_status"
        ),
    )

    system_id = db.Column(
        db.Integer,
        Identity(always=True),
        primary_key=True
    )

    site_id = db.Column(
        db.Integer,
        db.ForeignKey("energy_sites.site_id"),
        nullable=False
    )

    system_name = db.Column(db.String(100), nullable=False)

    system_capacity = db.Column(
        Numeric(12, 2),
        nullable=False
    )

    installation_date = db.Column(db.Date)

    system_status = db.Column(
        db.String(20),
        nullable=False,
        server_default=text("'active'")
    )

    site = db.relationship(
        "EnergySite",
        back_populates="systems"
    )

    assets = db.relationship(
        "Asset",
        back_populates="system"
    )

    energy_readings = db.relationship(
        "EnergyReading",
        back_populates="system"
    )

    alerts = db.relationship(
        "Alert",
        back_populates="system",
        foreign_keys="Alert.system_id"
    )

    energy_targets = db.relationship(
        "EnergyTarget",
        back_populates="system"
    )


class Asset(db.Model):
    __tablename__ = "assets"

    __table_args__ = (
        UniqueConstraint(
            "asset_id",
            "system_id",
            name="uq_assets_asset_system"
        ),

        CheckConstraint(
            """
            asset_type IN (
                'Solar Panel',
                'Inverter',
                'Battery',
                'Energy Meter',
                'Controller'
            )
            """,
            name="ck_assets_type"
        ),

        CheckConstraint(
            """
            asset_status IN (
                'operational',
                'maintenance',
                'faulty',
                'retired'
            )
            """,
            name="ck_assets_status"
        ),
    )

    asset_id = db.Column(
        db.Integer,
        Identity(always=True),
        primary_key=True
    )

    system_id = db.Column(
        db.Integer,
        db.ForeignKey("energy_systems.system_id"),
        nullable=False
    )

    asset_name = db.Column(db.String(100), nullable=False)
    asset_type = db.Column(db.String(50), nullable=False)
    manufacturer = db.Column(db.String(100))
    model = db.Column(db.String(100))
    serial_number = db.Column(db.String(100), unique=True)
    installation_date = db.Column(db.Date)

    asset_status = db.Column(
        db.String(20),
        nullable=False,
        server_default=text("'operational'")
    )

    system = db.relationship(
        "EnergySystem",
        back_populates="assets"
    )

    maintenance_records = db.relationship(
        "Maintenance",
        back_populates="asset"
    )


class EnergyReading(db.Model):
    __tablename__ = "energy_readings"

    __table_args__ = (
        CheckConstraint(
            """
            reading_type IN (
                'Energy Production',
                'Energy Consumption'
            )
            """,
            name="ck_energy_readings_type"
        ),

        CheckConstraint(
            "energy_value >= 0",
            name="ck_energy_readings_value"
        ),

        CheckConstraint(
            "measurement_unit IN ('kWh', 'Wh', 'MWh')",
            name="ck_energy_readings_unit"
        ),
    )

    reading_id = db.Column(
        db.Integer,
        Identity(always=True),
        primary_key=True
    )

    system_id = db.Column(
        db.Integer,
        db.ForeignKey("energy_systems.system_id"),
        nullable=False
    )

    reading_type = db.Column(
        db.String(30),
        nullable=False
    )

    energy_value = db.Column(
        Numeric(12, 3),
        nullable=False
    )

    measurement_unit = db.Column(
        db.String(10),
        nullable=False,
        server_default=text("'kWh'")
    )

    reading_timestamp = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP")
    )

    recorded_by = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id")
    )

    system = db.relationship(
        "EnergySystem",
        back_populates="energy_readings"
    )

    recorded_user = db.relationship(
        "User",
        back_populates="energy_readings"
    )


class Maintenance(db.Model):
    __tablename__ = "maintenance"

    __table_args__ = (
        CheckConstraint(
            """
            maintenance_type IN (
                'preventive',
                'corrective',
                'inspection'
            )
            """,
            name="ck_maintenance_type"
        ),

        CheckConstraint(
            """
            maintenance_status IN (
                'planned',
                'in_progress',
                'completed',
                'cancelled'
            )
            """,
            name="ck_maintenance_status"
        ),

        CheckConstraint(
            """
            completion_date IS NULL
            OR completion_date >= maintenance_date
            """,
            name="ck_maintenance_completion_date"
        ),
    )

    maintenance_id = db.Column(
        db.Integer,
        Identity(always=True),
        primary_key=True
    )

    asset_id = db.Column(
        db.Integer,
        db.ForeignKey("assets.asset_id"),
        nullable=False
    )

    technician_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id"),
        nullable=False
    )

    maintenance_type = db.Column(
        db.String(30),
        nullable=False
    )

    description = db.Column(db.Text)

    maintenance_date = db.Column(
        db.Date,
        nullable=False
    )

    maintenance_status = db.Column(
        db.String(20),
        nullable=False,
        server_default=text("'planned'")
    )

    completion_date = db.Column(db.Date)

    asset = db.relationship(
        "Asset",
        back_populates="maintenance_records"
    )

    technician = db.relationship(
        "User",
        back_populates="maintenance_records"
    )


class Alert(db.Model):
    __tablename__ = "alerts"

    __table_args__ = (
        ForeignKeyConstraint(
            ["asset_id", "system_id"],
            ["assets.asset_id", "assets.system_id"],
            name="fk_alerts_asset_system"
        ),

        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_alerts_severity"
        ),

        CheckConstraint(
            "alert_status IN ('open', 'acknowledged', 'resolved')",
            name="ck_alerts_status"
        ),
    )

    alert_id = db.Column(
        db.Integer,
        Identity(always=True),
        primary_key=True
    )

    system_id = db.Column(
        db.Integer,
        db.ForeignKey("energy_systems.system_id"),
        nullable=False
    )

    asset_id = db.Column(db.Integer)

    alert_type = db.Column(
        db.String(50),
        nullable=False
    )

    severity = db.Column(
        db.String(20),
        nullable=False
    )

    alert_message = db.Column(
        db.Text,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP")
    )

    alert_status = db.Column(
        db.String(20),
        nullable=False,
        server_default=text("'open'")
    )

    system = db.relationship(
        "EnergySystem",
        back_populates="alerts",
        foreign_keys=[system_id]
    )


class EnergyTarget(db.Model):
    __tablename__ = "energy_targets"

    __table_args__ = (
        CheckConstraint(
            """
            (
                site_id IS NOT NULL
                AND system_id IS NULL
            )
            OR
            (
                site_id IS NULL
                AND system_id IS NOT NULL
            )
            """,
            name="ck_energy_targets_scope"
        ),

        CheckConstraint(
            """
            target_period IN (
                'daily',
                'weekly',
                'monthly',
                'yearly',
                'custom'
            )
            """,
            name="ck_energy_targets_period"
        ),

        CheckConstraint(
            "period_end >= period_start",
            name="ck_energy_targets_dates"
        ),

        CheckConstraint(
            "target_energy > 0",
            name="ck_energy_targets_value"
        ),

        CheckConstraint(
            "measurement_unit IN ('kWh', 'Wh', 'MWh')",
            name="ck_energy_targets_unit"
        ),
    )

    target_id = db.Column(
        db.Integer,
        Identity(always=True),
        primary_key=True
    )

    site_id = db.Column(
        db.Integer,
        db.ForeignKey("energy_sites.site_id")
    )

    system_id = db.Column(
        db.Integer,
        db.ForeignKey("energy_systems.system_id")
    )

    target_period = db.Column(
        db.String(20),
        nullable=False
    )

    period_start = db.Column(
        db.Date,
        nullable=False
    )

    period_end = db.Column(
        db.Date,
        nullable=False
    )

    target_energy = db.Column(
        Numeric(12, 3),
        nullable=False
    )

    measurement_unit = db.Column(
        db.String(10),
        nullable=False,
        server_default=text("'kWh'")
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP")
    )

    site = db.relationship(
        "EnergySite",
        back_populates="energy_targets"
    )

    system = db.relationship(
        "EnergySystem",
        back_populates="energy_targets"
    )
