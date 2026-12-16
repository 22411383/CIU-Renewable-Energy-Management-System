
from calendar import month_name
from datetime import date, datetime
from io import StringIO
import csv
from zoneinfo import ZoneInfo

from flask import Blueprint, Response, abort, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import text

from app import db
from app.decorators import roles_required


reports = Blueprint("reports", __name__, url_prefix="/reports")
REPORT_TIMEZONE = ZoneInfo("Europe/Nicosia")


def get_report_filters():
    today = datetime.now(REPORT_TIMEZONE).date()
    year_start = date(today.year, 1, 1)
    year_end = date(today.year, 12, 31)

    start_value = request.args.get(
        "start_date", year_start.isoformat()
    )
    end_value = request.args.get(
        "end_date", year_end.isoformat()
    )

    try:
        start_date = date.fromisoformat(start_value)
        end_date = date.fromisoformat(end_value)
    except (TypeError, ValueError):
        abort(400, description="Invalid date format. Use YYYY-MM-DD.")

    if end_date < start_date:
        abort(400, description="End date cannot be earlier than start date.")

    site_value = request.args.get("site_id", "").strip()
    system_value = request.args.get("system_id", "").strip()

    try:
        site_id = int(site_value) if site_value else None
        system_id = int(system_value) if system_value else None
    except ValueError:
        abort(400, description="Invalid site or system selection.")

    if site_id is not None and site_id <= 0:
        abort(400, description="Invalid site selection.")

    if system_id is not None and system_id <= 0:
        abort(400, description="Invalid system selection.")

    if site_id is not None and system_id is not None:
        selected_system_site = db.session.execute(
            text("""
                SELECT site_id
                FROM energy_systems
                WHERE system_id = :system_id
            """),
            {"system_id": system_id},
        ).scalar_one_or_none()

        if selected_system_site is None:
            abort(400, description="Selected energy system does not exist.")

        if selected_system_site != site_id:
            abort(
                400,
                description="Selected system does not belong to selected site."
            )

    return {
        "start_date": start_date,
        "end_date": end_date,
        "site_id": site_id,
        "system_id": system_id,
    }


def _energy_kwh_sql(column="er"):
    return f"""
        CASE {column}.measurement_unit
            WHEN 'Wh' THEN {column}.energy_value / 1000.0
            WHEN 'MWh' THEN {column}.energy_value * 1000.0
            ELSE {column}.energy_value
        END
    """


# --------------------------------------------------
# CSV Formula Injection Protection
# --------------------------------------------------

def safe_csv_text(value):
    """
    Protect text fields from spreadsheet formula injection.

    Text beginning with =, +, - or @ is prefixed
    with a single quote.

    Leading spaces and control characters are also
    considered when checking the first meaningful character.
    """

    if value is None:
        return ""

    value = str(value)

    stripped_value = value.lstrip(" \t\r\n")

    if (
        value.startswith(("\t", "\r", "\n"))
        or (
            stripped_value
            and stripped_value[0] in ("=", "+", "-", "@")
        )
    ):
        return "'" + value

    return value


def get_report_data(filters):
    parameters = {
        "start_date": filters["start_date"],
        "end_date": filters["end_date"],
        "site_id": filters["site_id"],
        "system_id": filters["system_id"],
    }

    local_date_condition = """
        (er.reading_timestamp AT TIME ZONE 'Europe/Nicosia')::date
            BETWEEN :start_date AND :end_date
        AND (:site_id IS NULL OR es.site_id = :site_id)
        AND (:system_id IS NULL OR sys.system_id = :system_id)
    """

    normalized_energy = _energy_kwh_sql("er")

    # 1. Summary
    summary_rows = db.session.execute(
        text(f"""
            SELECT
                er.reading_type,
                COALESCE(SUM({normalized_energy}), 0) AS total_kwh,
                COUNT(*) AS reading_count
            FROM energy_readings er
            JOIN energy_systems sys
                ON sys.system_id = er.system_id
            JOIN energy_sites es
                ON es.site_id = sys.site_id
            WHERE {local_date_condition}
            GROUP BY er.reading_type
        """),
        parameters,
    ).mappings().all()

    # 2. Monthly production and consumption
    monthly_rows = db.session.execute(
        text(f"""
            SELECT
                date_trunc(
                    'month',
                    er.reading_timestamp AT TIME ZONE 'Europe/Nicosia'
                )::date AS month_start,
                er.reading_type,
                COALESCE(SUM({normalized_energy}), 0) AS total_kwh
            FROM energy_readings er
            JOIN energy_systems sys
                ON sys.system_id = er.system_id
            JOIN energy_sites es
                ON es.site_id = sys.site_id
            WHERE {local_date_condition}
            GROUP BY month_start, er.reading_type
            ORDER BY month_start
        """),
        parameters,
    ).mappings().all()

    # 3. Site comparison
    site_rows = db.session.execute(
        text(f"""
            SELECT
                es.site_id,
                es.site_name,
                er.reading_type,
                COALESCE(SUM({normalized_energy}), 0) AS total_kwh
            FROM energy_readings er
            JOIN energy_systems sys
                ON sys.system_id = er.system_id
            JOIN energy_sites es
                ON es.site_id = sys.site_id
            WHERE {local_date_condition}
            GROUP BY es.site_id, es.site_name, er.reading_type
            ORDER BY es.site_name, er.reading_type
        """),
        parameters,
    ).mappings().all()

    # 4. System comparison
    system_rows = db.session.execute(
        text(f"""
            SELECT
                sys.system_id,
                sys.system_name,
                es.site_name,
                er.reading_type,
                COALESCE(SUM({normalized_energy}), 0) AS total_kwh
            FROM energy_readings er
            JOIN energy_systems sys
                ON sys.system_id = er.system_id
            JOIN energy_sites es
                ON es.site_id = sys.site_id
            WHERE {local_date_condition}
            GROUP BY
                sys.system_id,
                sys.system_name,
                es.site_name,
                er.reading_type
            ORDER BY es.site_name, sys.system_name, er.reading_type
        """),
        parameters,
    ).mappings().all()

    summary = {
        "Energy Production": 0.0,
        "Energy Consumption": 0.0,
        "production_count": 0,
        "consumption_count": 0,
    }

    for row in summary_rows:
        if row["reading_type"] == "Energy Production":
            summary["Energy Production"] = float(row["total_kwh"])
            summary["production_count"] = int(row["reading_count"])

        elif row["reading_type"] == "Energy Consumption":
            summary["Energy Consumption"] = float(row["total_kwh"])
            summary["consumption_count"] = int(row["reading_count"])

    monthly_data = {}

    for row in monthly_rows:
        key = row["month_start"].strftime("%Y-%m")

        if key not in monthly_data:
            monthly_data[key] = {
                "label": month_name[row["month_start"].month],
                "production": 0.0,
                "consumption": 0.0,
            }

        if row["reading_type"] == "Energy Production":
            monthly_data[key]["production"] = float(row["total_kwh"])

        elif row["reading_type"] == "Energy Consumption":
            monthly_data[key]["consumption"] = float(row["total_kwh"])

    site_data = {}

    for row in site_rows:
        item = site_data.setdefault(
            row["site_id"],
            {
                "site_name": row["site_name"],
                "production": 0.0,
                "consumption": 0.0,
            },
        )

        if row["reading_type"] == "Energy Production":
            item["production"] = float(row["total_kwh"])

        elif row["reading_type"] == "Energy Consumption":
            item["consumption"] = float(row["total_kwh"])

    system_data = {}

    for row in system_rows:
        item = system_data.setdefault(
            row["system_id"],
            {
                "system_name": row["system_name"],
                "site_name": row["site_name"],
                "production": 0.0,
                "consumption": 0.0,
            },
        )

        if row["reading_type"] == "Energy Production":
            item["production"] = float(row["total_kwh"])

        elif row["reading_type"] == "Energy Consumption":
            item["consumption"] = float(row["total_kwh"])

    # 5. Target vs Actual
    # Only targets fully contained in the selected report period
    # are included. This avoids comparing partial actual data
    # against a full-period target.

    target_rows = db.session.execute(
        text(f"""
            SELECT
                t.target_id,
                t.target_period,
                t.period_start,
                t.period_end,
                t.target_energy,
                t.measurement_unit,

                CASE
                    WHEN t.system_id IS NOT NULL
                    THEN target_sys.system_name
                    ELSE target_site.site_name
                END AS scope_name,

                CASE
                    WHEN t.system_id IS NOT NULL
                    THEN 'System'
                    ELSE 'Site'
                END AS scope_type,

                COALESCE(actual.actual_kwh, 0) AS actual_kwh

            FROM energy_targets t

            LEFT JOIN energy_systems target_sys
                ON target_sys.system_id = t.system_id

            LEFT JOIN energy_sites target_site
                ON target_site.site_id = t.site_id

            LEFT JOIN LATERAL (
                SELECT
                    SUM({normalized_energy}) AS actual_kwh

                FROM energy_readings er

                JOIN energy_systems sys
                    ON sys.system_id = er.system_id

                JOIN energy_sites es
                    ON es.site_id = sys.site_id

                WHERE
                    (er.reading_timestamp AT TIME ZONE 'Europe/Nicosia')::date
                    BETWEEN t.period_start AND t.period_end

                    AND er.reading_type = 'Energy Production'

                    AND (
                        (
                            t.system_id IS NOT NULL
                            AND er.system_id = t.system_id
                        )
                        OR
                        (
                            t.site_id IS NOT NULL
                            AND es.site_id = t.site_id
                        )
                    )

                    AND (
                        :site_id IS NULL
                        OR es.site_id = :site_id
                    )

                    AND (
                        :system_id IS NULL
                        OR sys.system_id = :system_id
                    )

            ) actual ON TRUE

            WHERE
                t.period_start >= :start_date
                AND t.period_end <= :end_date

                AND (
                    :site_id IS NULL
                    OR t.site_id = :site_id
                    OR target_sys.site_id = :site_id
                )

                AND (
                    :system_id IS NULL
                    OR t.system_id = :system_id
                )

            ORDER BY t.period_start, scope_type, scope_name
        """),
        parameters,
    ).mappings().all()

    targets = []

    for row in target_rows:
        target_value = float(row["target_energy"])

        if row["measurement_unit"] == "Wh":
            target_value /= 1000.0

        elif row["measurement_unit"] == "MWh":
            target_value *= 1000.0

        actual_value = float(row["actual_kwh"] or 0)

        achievement = (
            actual_value / target_value * 100.0
            if target_value > 0
            else None
        )

        targets.append({
            "target_id": row["target_id"],
            "scope_type": row["scope_type"],
            "scope_name": row["scope_name"],
            "target_period": row["target_period"],
            "period_start": row["period_start"],
            "period_end": row["period_end"],
            "target_kwh": target_value,
            "actual_kwh": actual_value,
            "achievement": achievement,
            "variance_kwh": actual_value - target_value,
        })

    return {
        "summary": summary,
        "monthly_data": monthly_data,
        "site_data": site_data,
        "system_data": system_data,
        "targets": targets,
    }


def get_filter_options():
    sites = db.session.execute(
        text("""
            SELECT site_id, site_name
            FROM energy_sites
            ORDER BY site_name
        """)
    ).mappings().all()

    systems = db.session.execute(
        text("""
            SELECT
                sys.system_id,
                sys.system_name,
                es.site_id,
                es.site_name
            FROM energy_systems sys
            JOIN energy_sites es
                ON es.site_id = sys.site_id
            ORDER BY es.site_name, sys.system_name
        """)
    ).mappings().all()

    return sites, systems


@reports.route("/")
@login_required
@roles_required("Admin", "Technician", "University Management")
def index():
    filters = get_report_filters()
    data = get_report_data(filters)
    sites, systems = get_filter_options()

    return render_template(
        "reports.html",
        role=current_user.role.role_name,
        filters=filters,
        sites=sites,
        systems=systems,
        summary=data["summary"],

        monthly_labels=[
            item["label"]
            for item in data["monthly_data"].values()
        ],

        monthly_production=[
            item["production"]
            for item in data["monthly_data"].values()
        ],

        monthly_consumption=[
            item["consumption"]
            for item in data["monthly_data"].values()
        ],

        site_data=data["site_data"],
        system_data=data["system_data"],
        targets=data["targets"],
    )


@reports.route("/export/csv")
@login_required
@roles_required("Admin", "Technician", "University Management")
def export_csv():
    filters = get_report_filters()
    data = get_report_data(filters)

    output = StringIO()
    output.write("\ufeff")

    writer = csv.writer(output)

    writer.writerow([
        "Report Section",
        "Scope Type",
        "Site / Scope",
        "System",
        "Period Start",
        "Period End",
        "Production (kWh)",
        "Consumption (kWh)",
        "Target (kWh)",
        "Actual (kWh)",
        "Achievement (%)",
        "Variance (kWh)",
    ])

    for system in data["system_data"].values():
        writer.writerow([
            "System Summary",
            safe_csv_text("System"),
            safe_csv_text(system["site_name"]),
            safe_csv_text(system["system_name"]),
            filters["start_date"].isoformat(),
            filters["end_date"].isoformat(),
            f'{system["production"]:.3f}',
            f'{system["consumption"]:.3f}',
            "",
            "",
            "",
            "",
        ])

    for target in data["targets"]:
        writer.writerow([
            "Target vs Actual",
            safe_csv_text(target["scope_type"]),
            safe_csv_text(target["scope_name"]),
            "",
            target["period_start"].isoformat(),
            target["period_end"].isoformat(),
            "",
            "",
            f'{target["target_kwh"]:.3f}',
            f'{target["actual_kwh"]:.3f}',
            (
                f'{target["achievement"]:.2f}'
                if target["achievement"] is not None
                else ""
            ),
            f'{target["variance_kwh"]:.3f}',
        ])

    if not data["system_data"] and not data["targets"]:
        writer.writerow([
            "No Data",
            "",
            "",
            "",
            filters["start_date"].isoformat(),
            filters["end_date"].isoformat(),
            "0",
            "0",
            "",
            "",
            "",
            "",
        ])

    response = Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=ciu_energy_report.csv"
    )

    return response
