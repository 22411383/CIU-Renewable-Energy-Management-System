
import logging

from decimal import Decimal, InvalidOperation

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort,
)
from flask_login import current_user
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import EnergySystem
from app.decorators import roles_required


logger = logging.getLogger(__name__)

energy_readings = Blueprint("energy_readings", __name__)


# --------------------------------------------------
# Constants
# --------------------------------------------------

READING_TYPES = (
    "Energy Production",
    "Energy Consumption",
)

MEASUREMENT_UNITS = (
    "kWh",
    "Wh",
    "MWh",
)

# Database column: NUMERIC(12,3)
MAX_ENERGY_VALUE = Decimal("999999999.999")
ENERGY_DECIMAL_PLACES = Decimal("0.001")


# --------------------------------------------------
# Helper Functions
# --------------------------------------------------

def get_reading_form_data():
    """Return submitted form values."""

    return {
        "system_id": request.form.get(
            "system_id", ""
        ).strip(),

        "reading_type": request.form.get(
            "reading_type", ""
        ).strip(),

        "energy_value": request.form.get(
            "energy_value", ""
        ).strip(),

        "measurement_unit": request.form.get(
            "measurement_unit", "kWh"
        ).strip(),
    }


def render_reading_form(
    systems,
    form_data=None,
    status=200,
):
    """Render the reading form while preserving submitted values."""

    response = render_template(
        "energy_reading_form.html",
        systems=systems,
        reading_types=READING_TYPES,
        measurement_units=MEASUREMENT_UNITS,
        form_data=form_data or {},
    )

    return response, status


def validate_reading_data(form_data):
    """Validate energy reading fields."""

    # Validate system ID
    try:
        system_id = int(form_data["system_id"])

    except (TypeError, ValueError):
        return None, "Please select a valid energy system."

    system = db.session.get(
        EnergySystem,
        system_id,
    )

    if system is None:
        return None, "The selected energy system does not exist."

    # Validate reading type
    reading_type = form_data["reading_type"]

    if reading_type not in READING_TYPES:
        return None, "Please select a valid reading type."

    # Validate measurement unit
    measurement_unit = form_data["measurement_unit"]

    if measurement_unit not in MEASUREMENT_UNITS:
        return None, "Please select a valid measurement unit."

    # Validate energy value
    try:
        energy_value = Decimal(
            form_data["energy_value"]
        )

    except (InvalidOperation, TypeError, ValueError):
        return None, "Please enter a valid energy value."

    if not energy_value.is_finite():
        return None, "Energy value must be a finite number."

    if energy_value < 0:
        return None, "Energy value cannot be negative."

    if energy_value > MAX_ENERGY_VALUE:
        return None, "Energy value exceeds the maximum allowed value."

    # Check precision against NUMERIC(12,3)
    try:
        rounded_value = energy_value.quantize(
            ENERGY_DECIMAL_PLACES
        )

    except InvalidOperation:
        return None, "Please enter a valid energy value."

    if energy_value != rounded_value:
        return (
            None,
            "Energy value can have a maximum of 3 decimal places.",
        )

    return {
        "system_id": system_id,
        "reading_type": reading_type,
        "energy_value": energy_value,
        "measurement_unit": measurement_unit,
    }, None


# --------------------------------------------------
# Display Energy Readings
# GET /energy-readings
# --------------------------------------------------

@energy_readings.route("/energy-readings")
@roles_required(
    "Admin",
    "Technician",
    "University Management",
)
def index():

    reading_type_filter = request.args.get(
        "reading_type", ""
    ).strip()

    system_filter = request.args.get(
        "system_id", ""
    ).strip()

    search = request.args.get(
        "search", ""
    ).strip()

    if (
        reading_type_filter
        and reading_type_filter not in READING_TYPES
    ):
        abort(400)

    system_id = None

    if system_filter:

        try:
            system_id = int(system_filter)

        except ValueError:
            abort(400)

        if db.session.get(EnergySystem, system_id) is None:
            abort(400)

    query = """
        SELECT
            reading_id,
            reading_type,
            energy_value,
            measurement_unit,
            reading_timestamp,
            system_id,
            system_name,
            site_id,
            site_name,
            recorded_by_name
        FROM v_energy_readings_details
        WHERE 1 = 1
    """

    parameters = {}

    if reading_type_filter:
        query += " AND reading_type = :reading_type"

        parameters["reading_type"] = reading_type_filter

    if system_id is not None:
        query += " AND system_id = :system_id"

        parameters["system_id"] = system_id

    if search:
        query += """
            AND (
                system_name ILIKE :search
                OR site_name ILIKE :search
                OR COALESCE(recorded_by_name, '') ILIKE :search
                OR CAST(reading_id AS TEXT) ILIKE :search
            )
        """

        parameters["search"] = f"%{search}%"

    query += """
        ORDER BY reading_timestamp DESC, reading_id DESC
    """

    records = db.session.execute(
        text(query),
        parameters,
    ).mappings().all()

    systems = EnergySystem.query.order_by(
        EnergySystem.system_name
    ).all()

    return render_template(
        "energy_readings.html",
        records=records,
        systems=systems,
        reading_types=READING_TYPES,
        role=current_user.role.role_name,
        filters={
            "reading_type": reading_type_filter,
            "system_id": system_filter,
            "search": search,
        },
    )


# --------------------------------------------------
# Create Energy Reading
# GET /energy-readings/create
# POST /energy-readings/create
# --------------------------------------------------

@energy_readings.route(
    "/energy-readings/create",
    methods=["GET", "POST"],
)
@roles_required("Admin", "Technician")
def create():

    systems = EnergySystem.query.order_by(
        EnergySystem.system_name
    ).all()

    if request.method == "GET":
        return render_reading_form(systems)

    form_data = get_reading_form_data()

    cleaned_data, error = validate_reading_data(
        form_data
    )

    if error:
        flash(error, "danger")

        return render_reading_form(
            systems,
            form_data=form_data,
            status=400,
        )

    try:
        db.session.execute(
            text("""
                CALL add_energy_reading(
                    :system_id,
                    :reading_type,
                    :energy_value,
                    :measurement_unit,
                    :recorded_by
                )
            """),
            {
                "system_id": cleaned_data["system_id"],
                "reading_type": cleaned_data["reading_type"],
                "energy_value": cleaned_data["energy_value"],
                "measurement_unit": cleaned_data["measurement_unit"],
                "recorded_by": current_user.user_id,
            },
        )

        db.session.commit()

        flash(
            "Energy reading added successfully.",
            "success",
        )

        return redirect(
            url_for("energy_readings.index")
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while adding energy reading."
        )

        flash(
            "Unable to save the energy reading due to a database error. Please try again later.",
            "danger",
        )

        return render_reading_form(
            systems,
            form_data=form_data,
            status=500,
        )
