from datetime import date
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user
from sqlalchemy import text

from app import db


dashboard = Blueprint("dashboard", __name__)


# --------------------------------------------------
# CIU Haspolat Campus Weather Location
# --------------------------------------------------

CIU_CAMPUS_LATITUDE = 35.22185
CIU_CAMPUS_LONGITUDE = 33.41701
WEATHER_API_URL = "https://api.open-meteo.com/v1/forecast"


# --------------------------------------------------
# UI GreenMetric 2026 Data
# --------------------------------------------------

UI_GREENMETRIC_2026 = {
    "world_rank": 55,
    "total_score": 8925,
    "categories": [
        {"code": "SI", "score": 875},
        {"code": "EC", "score": 1800},
        {"code": "WS", "score": 1425},
        {"code": "WR", "score": 1025},
        {"code": "TR", "score": 1537.5},
        {"code": "ED", "score": 1212.5},
    ],
}


# --------------------------------------------------
# Helper Functions
# --------------------------------------------------

def get_count(query):
    """Return a single count value from the database."""

    return db.session.execute(
        text(query)
    ).scalar_one()


def get_status_counts(query):
    """Return grouped status counts as a dictionary."""

    rows = db.session.execute(
        text(query)
    ).all()

    return {
        row[0]: row[1]
        for row in rows
    }


# --------------------------------------------------
# Campus Weather
# --------------------------------------------------

@dashboard.route("/dashboard/weather", methods=["GET"])
@login_required
def campus_weather():
    """Return current weather conditions for CIU Haspolat Campus."""

    parameters = urlencode({
        "latitude": CIU_CAMPUS_LATITUDE,
        "longitude": CIU_CAMPUS_LONGITUDE,
        "current": (
            "temperature_2m,"
            "apparent_temperature,"
            "weather_code,"
            "is_day"
        ),
        "temperature_unit": "celsius",
        "timezone": "Asia/Nicosia",
    })

    request_url = f"{WEATHER_API_URL}?{parameters}"
    weather_request = Request(
        request_url,
        headers={"User-Agent": "CIU-Renewable-Energy-Management-System/1.0"},
    )

    try:
        with urlopen(weather_request, timeout=8) as response:
            weather_data = json.loads(
                response.read().decode("utf-8")
            )

        current = weather_data.get("current", {})

        required_fields = (
            "temperature_2m",
            "apparent_temperature",
            "weather_code",
            "is_day",
            "time",
        )

        if any(field not in current for field in required_fields):
            return jsonify({
                "error": "Weather provider returned incomplete data."
            }), 502

        return jsonify({
            "temperature": current["temperature_2m"],
            "feels_like": current["apparent_temperature"],
            "weather_code": current["weather_code"],
            "is_day": current["is_day"],
            "observed_at": current["time"],
            "location": "CIU Haspolat Campus",
            "timezone": weather_data.get("timezone", "Asia/Nicosia"),
        })

    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        return jsonify({
            "error": "Current campus weather is temporarily unavailable."
        }), 502


# --------------------------------------------------
# Energy Totals
# --------------------------------------------------

def get_energy_totals():
    """
    Calculate total energy production and consumption.

    All values are normalized to kWh.
    """

    rows = db.session.execute(
        text("""
            SELECT
                reading_type,
                COALESCE(
                    SUM(
                        CASE measurement_unit
                            WHEN 'Wh' THEN energy_value / 1000.0
                            WHEN 'MWh' THEN energy_value * 1000.0
                            ELSE energy_value
                        END
                    ),
                    0
                ) AS total_kwh
            FROM energy_readings
            GROUP BY reading_type
        """)
    ).all()

    totals = {
        "Energy Production": 0.0,
        "Energy Consumption": 0.0,
    }

    for row in rows:
        totals[row.reading_type] = float(
            row.total_kwh or 0
        )

    return totals


# --------------------------------------------------
# Monthly Energy Data
# --------------------------------------------------

def get_monthly_energy_data():
    """
    Calculate monthly energy production and consumption
    for 2026.

    Every reading recorded during a month is included.
    Each reading represents an independent energy amount
    for its recording period, so monthly values are summed.

    All values are normalized to kWh.
    """

    rows = db.session.execute(
        text("""
            SELECT
                EXTRACT(
                    MONTH FROM reading_timestamp
                    AT TIME ZONE 'Europe/Nicosia'
                )::integer AS reading_month,

                reading_type,

                COALESCE(
                    SUM(
                        CASE measurement_unit
                            WHEN 'Wh' THEN energy_value / 1000.0
                            WHEN 'MWh' THEN energy_value * 1000.0
                            ELSE energy_value
                        END
                    ),
                    0
                ) AS total_kwh

            FROM energy_readings

            WHERE reading_timestamp >=
                TIMESTAMPTZ '2026-01-01 00:00:00 Europe/Nicosia'

              AND reading_timestamp <
                TIMESTAMPTZ '2027-01-01 00:00:00 Europe/Nicosia'

            GROUP BY
                reading_month,
                reading_type

            ORDER BY
                reading_month
        """)
    ).all()

    production_by_month = {}
    consumption_by_month = {}

    for row in rows:

        value = float(row.total_kwh or 0)

        if row.reading_type == "Energy Production":

            production_by_month[row.reading_month] = value

        elif row.reading_type == "Energy Consumption":

            consumption_by_month[row.reading_month] = value

    month_names = [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ]

    labels = []
    production = []
    consumption = []

    for month_number in range(1, 13):

        labels.append(
            month_names[month_number - 1]
        )

        production.append(
            production_by_month.get(
                month_number,
                0.0,
            )
        )

        consumption.append(
            consumption_by_month.get(
                month_number,
                0.0,
            )
        )

    return {
        "labels": labels,
        "production": production,
        "consumption": consumption,
    }


# --------------------------------------------------
# Dashboard
# GET /dashboard
# --------------------------------------------------

@dashboard.route("/dashboard")
@login_required
def index():

    role = current_user.role.role_name

    # --------------------------------------------------
    # Main Statistics
    # --------------------------------------------------

    statistics = {

        "sites": get_count(
            "SELECT COUNT(*) FROM energy_sites"
        ),

        "active_sites": get_count(
            """
            SELECT COUNT(*)
            FROM energy_sites
            WHERE site_status = 'active'
            """
        ),

        "systems": get_count(
            "SELECT COUNT(*) FROM energy_systems"
        ),

        "active_systems": get_count(
            """
            SELECT COUNT(*)
            FROM energy_systems
            WHERE system_status = 'active'
            """
        ),

        "assets": get_count(
            "SELECT COUNT(*) FROM assets"
        ),

        "operational_assets": get_count(
            """
            SELECT COUNT(*)
            FROM assets
            WHERE asset_status = 'operational'
            """
        ),

        "users": get_count(
            "SELECT COUNT(*) FROM users"
        ),

        "active_users": get_count(
            """
            SELECT COUNT(*)
            FROM users
            WHERE account_status = 'active'
            """
        ),

        "targets": get_count(
            "SELECT COUNT(*) FROM energy_targets"
        ),

        "open_alerts": get_count(
            """
            SELECT COUNT(*)
            FROM alerts
            WHERE alert_status = 'open'
            """
        ),

        "maintenance_in_progress": get_count(
            """
            SELECT COUNT(*)
            FROM maintenance
            WHERE maintenance_status = 'in_progress'
            """
        ),
    }

    # --------------------------------------------------
    # Energy Totals
    # --------------------------------------------------

    energy_totals = get_energy_totals()

    # --------------------------------------------------
    # Monthly Energy Chart
    # --------------------------------------------------

    monthly_energy = get_monthly_energy_data()

    # --------------------------------------------------
    # Asset Status Chart
    # --------------------------------------------------

    asset_statuses = get_status_counts(
        """
        SELECT
            asset_status,
            COUNT(*)
        FROM assets
        GROUP BY asset_status
        ORDER BY asset_status
        """
    )

    # --------------------------------------------------
    # Maintenance Status Chart
    # --------------------------------------------------

    maintenance_statuses = get_status_counts(
        """
        SELECT
            maintenance_status,
            COUNT(*)
        FROM maintenance
        GROUP BY maintenance_status
        ORDER BY maintenance_status
        """
    )

    # --------------------------------------------------
    # Alert Status Chart
    # --------------------------------------------------

    alert_statuses = get_status_counts(
        """
        SELECT
            alert_status,
            COUNT(*)
        FROM alerts
        GROUP BY alert_status
        ORDER BY alert_status
        """
    )

    # --------------------------------------------------
    # Alert Severity Chart
    # --------------------------------------------------

    alert_severities = get_status_counts(
        """
        SELECT
            severity,
            COUNT(*)
        FROM alerts
        GROUP BY severity
        ORDER BY severity
        """
    )

    # --------------------------------------------------
    # Render Dashboard
    # --------------------------------------------------

    return render_template(
        "dashboard.html",
        user=current_user,
        role=role,
        statistics=statistics,
        energy_totals=energy_totals,
        monthly_energy=monthly_energy,
        asset_statuses=asset_statuses,
        maintenance_statuses=maintenance_statuses,
        alert_statuses=alert_statuses,
        alert_severities=alert_severities,
        ui_greenmetric=UI_GREENMETRIC_2026,
    )
