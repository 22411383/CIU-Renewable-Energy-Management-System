
import logging

from datetime import date, timedelta
from calendar import monthrange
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
from app.models import EnergySite, EnergySystem, EnergyTarget
from app.decorators import roles_required


energy_targets = Blueprint("energy_targets", __name__)

logger = logging.getLogger(__name__)


@energy_targets.errorhandler(SQLAlchemyError)
def handle_database_error(error):
    """Handle unhandled database errors in energy target routes."""

    db.session.rollback()

    logger.exception(
        "Unhandled database error in energy targets routes."
    )

    return (
        "A database error occurred. Please try again later.",
        500,
    )


# --------------------------------------------------
# Constants
# --------------------------------------------------

TARGET_PERIODS = (
    "daily",
    "weekly",
    "monthly",
    "yearly",
    "custom",
)

MEASUREMENT_UNITS = (
    "kWh",
    "Wh",
    "MWh",
)

# Database column: NUMERIC(12,3)
MAX_TARGET_ENERGY = Decimal("999999999.999")
TARGET_DECIMAL_PLACES = Decimal("0.001")


class TargetValidationError(ValueError):
    """Raised when submitted target data is invalid."""


# --------------------------------------------------
# Validate target period dates
# --------------------------------------------------

def validate_period_dates(
    target_period,
    period_start,
    period_end,
):

    if period_end < period_start:
        raise TargetValidationError(
            "End Date cannot be earlier than Start Date."
        )

    if target_period == "daily":

        if period_start != period_end:
            raise TargetValidationError(
                "For a Daily target, Start Date and End Date must be the same day."
            )

    elif target_period == "weekly":

        if period_start.weekday() != 0:
            raise TargetValidationError(
                "For a Weekly target, Start Date must be Monday."
            )

        if period_end.weekday() != 6:
            raise TargetValidationError(
                "For a Weekly target, End Date must be Sunday."
            )

        if period_end - period_start != timedelta(days=6):
            raise TargetValidationError(
                "A Weekly target must cover exactly seven days, from Monday to Sunday."
            )

    elif target_period == "monthly":

        last_day = monthrange(
            period_start.year,
            period_start.month,
        )[1]

        expected_end = date(
            period_start.year,
            period_start.month,
            last_day,
        )

        if (
            period_start.day != 1
            or period_end != expected_end
        ):
            raise TargetValidationError(
                "For a Monthly target, Start Date must be the first day "
                "and End Date must be the last day of the same month."
            )

    elif target_period == "yearly":

        expected_start = date(
            period_start.year,
            1,
            1,
        )

        expected_end = date(
            period_start.year,
            12,
            31,
        )

        if (
            period_start != expected_start
            or period_end != expected_end
        ):
            raise TargetValidationError(
                "For a Yearly target, the period must start on January 1 "
                "and end on December 31 of the same year."
            )

    elif target_period == "custom":
        # Any valid date range is allowed.
        pass

    else:
        raise TargetValidationError(
            "Invalid target period."
        )


# --------------------------------------------------
# Validate target form data
# --------------------------------------------------

def validate_target_data(form):

    site_id_raw = form.get(
        "site_id", ""
    ).strip()

    system_id_raw = form.get(
        "system_id", ""
    ).strip()

    target_period = form.get(
        "target_period", ""
    ).strip()

    period_start_raw = form.get(
        "period_start", ""
    ).strip()

    period_end_raw = form.get(
        "period_end", ""
    ).strip()

    target_energy_raw = form.get(
        "target_energy", ""
    ).strip()

    measurement_unit = form.get(
        "measurement_unit", ""
    ).strip()

    # Exactly one scope must be selected.
    if bool(site_id_raw) == bool(system_id_raw):
        raise TargetValidationError(
            "Select either an Energy Site or an Energy System, not both."
        )

    site_id = None
    system_id = None

    # Validate Energy Site
    if site_id_raw:

        try:
            site_id = int(site_id_raw)

        except (TypeError, ValueError):
            raise TargetValidationError(
                "Invalid Energy Site selection."
            )

        if (
            site_id <= 0
            or db.session.get(EnergySite, site_id) is None
        ):
            raise TargetValidationError(
                "The selected Energy Site does not exist."
            )

    # Validate Energy System
    if system_id_raw:

        try:
            system_id = int(system_id_raw)

        except (TypeError, ValueError):
            raise TargetValidationError(
                "Invalid Energy System selection."
            )

        if (
            system_id <= 0
            or db.session.get(EnergySystem, system_id) is None
        ):
            raise TargetValidationError(
                "The selected Energy System does not exist."
            )

    # Validate target period
    if target_period not in TARGET_PERIODS:
        raise TargetValidationError(
            "Select a valid Target Period."
        )

    # Validate dates
    if not period_start_raw or not period_end_raw:
        raise TargetValidationError(
            "Start Date and End Date are required."
        )

    try:
        period_start = date.fromisoformat(
            period_start_raw
        )

        period_end = date.fromisoformat(
            period_end_raw
        )

    except ValueError:
        raise TargetValidationError(
            "Enter valid Start Date and End Date values."
        )

    # Validate dates according to the selected period.
    validate_period_dates(
        target_period,
        period_start,
        period_end,
    )

    # Validate target energy
    try:
        target_energy = Decimal(
            target_energy_raw
        )

    except (InvalidOperation, TypeError, ValueError):
        raise TargetValidationError(
            "Enter a valid Target Energy value."
        )

    if not target_energy.is_finite() or target_energy <= 0:
        raise TargetValidationError(
            "Target Energy must be a number greater than zero."
        )

    if target_energy > MAX_TARGET_ENERGY:
        raise TargetValidationError(
            "Target Energy exceeds the maximum allowed value."
        )

    # Check precision against NUMERIC(12,3)
    try:
        rounded_energy = target_energy.quantize(
            TARGET_DECIMAL_PLACES
        )

    except InvalidOperation:
        raise TargetValidationError(
            "Enter a valid Target Energy value."
        )

    if target_energy != rounded_energy:
        raise TargetValidationError(
            "Target Energy can have a maximum of 3 decimal places."
        )

    # Validate measurement unit
    if measurement_unit not in MEASUREMENT_UNITS:
        raise TargetValidationError(
            "Select a valid Measurement Unit."
        )

    return {
        "site_id": site_id,
        "system_id": system_id,
        "target_period": target_period,
        "period_start": period_start,
        "period_end": period_end,
        "target_energy": target_energy,
        "measurement_unit": measurement_unit,
    }


# --------------------------------------------------
# Form data for templates
# --------------------------------------------------

def get_form_options():

    sites = EnergySite.query.order_by(
        EnergySite.site_name
    ).all()

    systems = EnergySystem.query.order_by(
        EnergySystem.system_name
    ).all()

    return {
        "sites": sites,
        "systems": systems,
        "target_periods": TARGET_PERIODS,
        "measurement_units": MEASUREMENT_UNITS,
    }


def render_target_form(
    target=None,
    form_data=None,
    page_title="Add New Energy Target",
    submit_label="Save Target",
    form_action=None,
    status_code=200,
):

    return render_template(
        "energy_target_form.html",
        **get_form_options(),
        target=target,
        form_data=form_data,
        form_action=form_action,
        page_title=page_title,
        submit_label=submit_label,
    ), status_code


# --------------------------------------------------
# Display Energy Targets
# GET /energy-targets
# --------------------------------------------------

@energy_targets.route(
    "/energy-targets",
    methods=["GET"],
)
@roles_required(
    "Admin",
    "Technician",
    "University Management",
)
def index():

    target_period_filter = request.args.get(
        "target_period", ""
    ).strip()

    target_scope_filter = request.args.get(
        "target_scope", ""
    ).strip()

    search = request.args.get(
        "search", ""
    ).strip()

    # Validate filters
    if (
        target_period_filter
        and target_period_filter not in TARGET_PERIODS
    ):
        abort(400)

    if target_scope_filter not in (
        "",
        "site",
        "system",
    ):
        abort(400)

    query = """
        SELECT
            et.target_id,
            et.target_period,
            et.period_start,
            et.period_end,
            et.target_energy,
            et.measurement_unit,
            et.created_at,
            s.site_id,
            s.site_name,
            es.system_id,
            es.system_name,
            CASE
                WHEN et.site_id IS NOT NULL THEN 'Site'
                ELSE 'Energy System'
            END AS target_scope,
            COALESCE(
                s.site_name,
                es.system_name
            ) AS target_name
        FROM energy_targets et
        LEFT JOIN energy_sites s
            ON et.site_id = s.site_id
        LEFT JOIN energy_systems es
            ON et.system_id = es.system_id
        WHERE 1 = 1
    """

    parameters = {}

    if target_period_filter:
        query += """
            AND et.target_period = :target_period
        """

        parameters["target_period"] = target_period_filter

    if target_scope_filter == "site":
        query += """
            AND et.site_id IS NOT NULL
        """

    elif target_scope_filter == "system":
        query += """
            AND et.system_id IS NOT NULL
        """

    if search:
        query += """
            AND (
                CAST(et.target_id AS TEXT) ILIKE :search
                OR COALESCE(s.site_name, '') ILIKE :search
                OR COALESCE(es.system_name, '') ILIKE :search
            )
        """

        parameters["search"] = f"%{search}%"

    query += """
        ORDER BY et.created_at DESC, et.target_id DESC
    """

    records = db.session.execute(
        text(query),
        parameters,
    ).mappings().all()

    return render_template(
        "energy_targets.html",
        records=records,
        target_periods=TARGET_PERIODS,
        role=current_user.role.role_name,
        filters={
            "target_period": target_period_filter,
            "target_scope": target_scope_filter,
            "search": search,
        },
    )


# --------------------------------------------------
# Prevent duplicate Energy Targets
# --------------------------------------------------

def find_duplicate_target(data, exclude_target_id=None):
    """
    Find an existing target with exactly the same scope and values.

    Site-level targets match only other site-level targets.
    System-level targets match only other system-level targets.
    """
    query = EnergyTarget.query.filter(
        EnergyTarget.site_id == data["site_id"],
        EnergyTarget.system_id == data["system_id"],
        EnergyTarget.target_period == data["target_period"],
        EnergyTarget.period_start == data["period_start"],
        EnergyTarget.period_end == data["period_end"],
        EnergyTarget.target_energy == data["target_energy"],
        EnergyTarget.measurement_unit == data["measurement_unit"],
    )

    if exclude_target_id is not None:
        query = query.filter(
            EnergyTarget.target_id != exclude_target_id
        )

    return query.first()


# --------------------------------------------------
# Create Energy Target
# GET /energy-targets/create
# POST /energy-targets/create
# --------------------------------------------------

@energy_targets.route(
    "/energy-targets/create",
    methods=["GET", "POST"],
)
@roles_required("Admin")
def create():

    form_action = url_for(
        "energy_targets.create"
    )

    if request.method == "GET":

        return render_target_form(
            form_action=form_action,
            page_title="Add New Energy Target",
            submit_label="Save Target",
        )

    form_data = request.form.to_dict()

    try:
        data = validate_target_data(
            request.form
        )

    except TargetValidationError as error:

        flash(
            str(error),
            "danger",
        )

        return render_target_form(
            form_data=form_data,
            form_action=form_action,
            page_title="Add New Energy Target",
            submit_label="Save Target",
            status_code=400,
        )

    # Reject an exact duplicate before calling the stored procedure.
    try:
        duplicate = find_duplicate_target(data)

    except SQLAlchemyError:
        db.session.rollback()
        logger.exception(
            "Database error while checking for duplicate energy target."
        )
        return (
            "A database error occurred. Please try again later.",
            500,
        )

    if duplicate is not None:
        flash(
            "An identical energy target already exists for the selected "
            "site or system and period.",
            "danger",
        )

        return render_target_form(
            form_data=form_data,
            form_action=form_action,
            page_title="Add New Energy Target",
            submit_label="Save Target",
            status_code=400,
        )

    try:

        db.session.execute(
            text("""
                CALL add_energy_target(
                    :site_id,
                    :system_id,
                    :target_period,
                    :period_start,
                    :period_end,
                    :target_energy,
                    :measurement_unit
                )
            """),
            data,
        )

        db.session.commit()

        flash(
            "Energy target added successfully.",
            "success",
        )

        return redirect(
            url_for("energy_targets.index")
        )

    except SQLAlchemyError:

        db.session.rollback()

        logger.exception(
            "Database error while creating energy target."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )


# --------------------------------------------------
# Edit Energy Target
# GET /energy-targets/<target_id>/edit
# POST /energy-targets/<target_id>/edit
# --------------------------------------------------

@energy_targets.route(
    "/energy-targets/<int:target_id>/edit",
    methods=["GET", "POST"],
)
@roles_required("Admin")
def edit(target_id):

    target = db.session.get(
        EnergyTarget,
        target_id,
    )

    if target is None:
        abort(404)

    form_action = url_for(
        "energy_targets.edit",
        target_id=target_id,
    )

    if request.method == "GET":

        return render_target_form(
            target=target,
            form_action=form_action,
            page_title="Edit Energy Target",
            submit_label="Save Changes",
        )

    form_data = request.form.to_dict()

    try:
        data = validate_target_data(
            request.form
        )

    except TargetValidationError as error:

        flash(
            str(error),
            "danger",
        )

        return render_target_form(
            target=target,
            form_data=form_data,
            form_action=form_action,
            page_title="Edit Energy Target",
            submit_label="Save Changes",
            status_code=400,
        )

    # Reject duplicates while excluding the record being edited.
    try:
        duplicate = find_duplicate_target(
            data,
            exclude_target_id=target_id,
        )

    except SQLAlchemyError:
        db.session.rollback()
        logger.exception(
            "Database error while checking for duplicate energy target."
        )
        return (
            "A database error occurred. Please try again later.",
            500,
        )

    if duplicate is not None:
        flash(
            "An identical energy target already exists for the selected "
            "site or system and period.",
            "danger",
        )

        return render_target_form(
            target=target,
            form_data=form_data,
            form_action=form_action,
            page_title="Edit Energy Target",
            submit_label="Save Changes",
            status_code=400,
        )

    try:

        target.site_id = data["site_id"]
        target.system_id = data["system_id"]
        target.target_period = data["target_period"]
        target.period_start = data["period_start"]
        target.period_end = data["period_end"]
        target.target_energy = data["target_energy"]
        target.measurement_unit = data["measurement_unit"]

        db.session.commit()

        flash(
            "Energy target updated successfully.",
            "success",
        )

        return redirect(
            url_for("energy_targets.index")
        )

    except SQLAlchemyError:

        db.session.rollback()

        logger.exception(
            "Database error while updating energy target."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )


# --------------------------------------------------
# Delete Energy Target
# POST /energy-targets/<target_id>/delete
# --------------------------------------------------

@energy_targets.route(
    "/energy-targets/<int:target_id>/delete",
    methods=["POST"],
)
@roles_required("Admin")
def delete(target_id):

    target = db.session.get(
        EnergyTarget,
        target_id,
    )

    if target is None:
        abort(404)

    try:

        db.session.delete(target)
        db.session.commit()

        flash(
            "Energy target deleted successfully.",
            "success",
        )

    except SQLAlchemyError:

        db.session.rollback()

        logger.exception(
            "Database error while deleting energy target."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )

    return redirect(
        url_for("energy_targets.index")
    )
