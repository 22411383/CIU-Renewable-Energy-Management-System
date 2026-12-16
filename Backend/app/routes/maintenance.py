
from datetime import date
import logging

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
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app import db
from app.models import Maintenance, Asset, User
from app.decorators import roles_required


maintenance = Blueprint("maintenance", __name__)

logger = logging.getLogger(__name__)


@maintenance.errorhandler(SQLAlchemyError)
def handle_database_error(error):
    """Handle unhandled database errors in maintenance routes."""
    db.session.rollback()
    logger.exception(
        "Unhandled database error in maintenance routes."
    )
    return (
        "A database error occurred. Please try again later.",
        500,
    )


MAINTENANCE_TYPES = (
    "preventive",
    "corrective",
    "inspection",
)

MAINTENANCE_STATUSES = (
    "planned",
    "in_progress",
    "completed",
    "cancelled",
)

ASSET_STATUSES = (
    "operational",
    "maintenance",
    "faulty",
    "retired",
)

ALLOWED_STATUS_TRANSITIONS = {
    "planned": {
        "in_progress",
        "cancelled",
    },
    "in_progress": {
        "completed",
        "cancelled",
    },
    "completed": set(),
    "cancelled": set(),
}


# --------------------------------------------------
# Helper Functions
# --------------------------------------------------

def get_active_technicians():
    """Return all active users whose role is Technician."""

    return (
        User.query
        .join(User.role)
        .filter(
            User.account_status == "active",
            User.role.has(role_name="Technician"),
        )
        .order_by(User.full_name)
        .all()
    )


def parse_positive_integer(value):
    """Convert a value to a positive integer or return None."""

    if value is None:
        return None

    value = str(value).strip()

    if not value:
        return None

    try:
        parsed_value = int(value)
    except (ValueError, TypeError):
        return None

    if parsed_value <= 0:
        return None

    return parsed_value


def get_form_data():
    """Read maintenance form data."""

    raw_asset_id = request.form.get("asset_id", "").strip()
    raw_technician_id = request.form.get(
        "technician_id",
        ""
    ).strip()

    return {
        "asset_id": parse_positive_integer(raw_asset_id),
        "technician_id": parse_positive_integer(
            raw_technician_id
        ),
        "maintenance_type": request.form.get(
            "maintenance_type",
            ""
        ).strip(),
        "description": request.form.get(
            "description",
            ""
        ).strip(),
        "maintenance_date": request.form.get(
            "maintenance_date",
            ""
        ).strip(),
        "maintenance_status": request.form.get(
            "maintenance_status",
            "planned"
        ).strip(),
    }


def validate_status_transition(current_status, new_status):
    """
    Validate a maintenance status transition.

    Repeating the current status is allowed.
    Changing a terminal status is not allowed.
    """

    if new_status not in MAINTENANCE_STATUSES:
        return "Invalid maintenance status."

    if current_status == new_status:
        return None

    allowed = ALLOWED_STATUS_TRANSITIONS.get(
        current_status,
        set()
    )

    if new_status not in allowed:
        return (
            f"Cannot change maintenance status from "
            f"'{current_status}' to '{new_status}'."
        )

    return None


def validate_form_data(data, creating=True, record=None):
    """Validate maintenance form fields."""

    errors = []

    # --------------------------------------------------
    # Validate Asset
    # --------------------------------------------------

    asset = (
        db.session.get(Asset, data["asset_id"])
        if data["asset_id"] is not None
        else None
    )

    if asset is None:
        errors.append("Please select a valid asset.")

    else:
        # A retired asset cannot receive a new maintenance
        # record or be selected as a replacement asset.
        #
        # Existing historical records may remain linked
        # to an asset that later becomes retired.

        asset_is_being_changed = (
            record is None
            or asset.asset_id != record.asset_id
        )

        if (
            asset.asset_status == "retired"
            and asset_is_being_changed
        ):
            errors.append(
                "Maintenance cannot be assigned to a retired asset."
            )

    # --------------------------------------------------
    # Validate Technician
    # --------------------------------------------------

    technician = (
        db.session.get(User, data["technician_id"])
        if data["technician_id"] is not None
        else None
    )

    if (
        technician is None
        or technician.role is None
        or technician.role.role_name != "Technician"
        or technician.account_status != "active"
    ):
        errors.append(
            "Please select an active technician."
        )

    # --------------------------------------------------
    # Validate Maintenance Type
    # --------------------------------------------------

    if data["maintenance_type"] not in MAINTENANCE_TYPES:
        errors.append("Invalid maintenance type.")

    # --------------------------------------------------
    # Validate Maintenance Status
    # --------------------------------------------------

    if data["maintenance_status"] not in MAINTENANCE_STATUSES:
        errors.append("Invalid maintenance status.")

    # New records must start as planned.
    if (
        creating
        and data["maintenance_status"] != "planned"
    ):
        errors.append(
            "New maintenance records must start with planned status."
        )

    # Validate status transition when editing.
    if not creating and record is not None:

        transition_error = validate_status_transition(
            record.maintenance_status,
            data["maintenance_status"],
        )

        if transition_error:
            errors.append(transition_error)

    # --------------------------------------------------
    # Validate Maintenance Date
    # --------------------------------------------------

    try:
        maintenance_date = date.fromisoformat(
            data["maintenance_date"]
        )

    except (ValueError, TypeError):
        maintenance_date = None
        errors.append(
            "Please enter a valid maintenance date."
        )

    # A completed maintenance record cannot have a future date.
    if (
        data["maintenance_status"] == "completed"
        and maintenance_date is not None
        and maintenance_date > date.today()
    ):
        errors.append(
            "A completed maintenance record cannot have a future maintenance date."
        )

    # Do not allow the maintenance date to exceed
    # an already recorded completion date.
    if (
        record is not None
        and record.completion_date is not None
        and maintenance_date is not None
        and maintenance_date > record.completion_date
    ):
        errors.append(
            "Maintenance date cannot be later than its completion date."
        )

    # --------------------------------------------------
    # Validate Description
    # --------------------------------------------------

    if len(data["description"]) > 5000:
        errors.append("Description is too long.")

    return errors, maintenance_date


def get_maintenance_form_context(record=None, form_data=None):
    """Build the common context for maintenance forms."""

    return {
        "record": record,
        "assets": Asset.query.order_by(
            Asset.asset_name
        ).all(),
        "technicians": get_active_technicians(),
        "statuses": MAINTENANCE_STATUSES,
        "types": MAINTENANCE_TYPES,
        "form_data": form_data,
        "role": current_user.role.role_name,
        "current_technician": current_user,
    }


def technician_can_update(record):
    """A Technician may update only their assigned records."""

    return (
        current_user.role.role_name == "Technician"
        and record.technician_id == current_user.user_id
    )


# --------------------------------------------------
# Maintenance List
# GET /maintenance
# --------------------------------------------------

@maintenance.route("/maintenance", methods=["GET"])
@roles_required(
    "Admin",
    "Technician",
    "University Management",
)
def index():

    search = request.args.get(
        "search",
        ""
    ).strip()

    status_filter = request.args.get(
        "status",
        ""
    ).strip()

    type_filter = request.args.get(
        "type",
        ""
    ).strip()

    # Read the raw value first so invalid input
    # cannot silently disable the filter.
    raw_asset_filter = request.args.get(
        "asset_id",
        ""
    ).strip()

    asset_filter = None

    if raw_asset_filter:

        asset_filter = parse_positive_integer(
            raw_asset_filter
        )

        if asset_filter is None:
            abort(400)

        if db.session.get(Asset, asset_filter) is None:
            abort(400)

    # Scope summary statistics and visible records to the current role.
    base_query = Maintenance.query

    # Technicians see only records assigned to them.
    if current_user.role.role_name == "Technician":
        base_query = base_query.filter(
            Maintenance.technician_id == current_user.user_id
        )

    maintenance_statistics = {
        "total": base_query.count(),
        "planned": base_query.filter(
            Maintenance.maintenance_status == "planned"
        ).count(),
        "in_progress": base_query.filter(
            Maintenance.maintenance_status == "in_progress"
        ).count(),
        "completed": base_query.filter(
            Maintenance.maintenance_status == "completed"
        ).count(),
    }

    query = base_query.join(Asset).join(User)

    if search:
        query = query.filter(
            Maintenance.description.ilike(f"%{search}%")
            | Asset.asset_name.ilike(f"%{search}%")
            | User.full_name.ilike(f"%{search}%")
        )

    if status_filter:

        if status_filter not in MAINTENANCE_STATUSES:
            abort(400)

        query = query.filter(
            Maintenance.maintenance_status == status_filter
        )

    if type_filter:

        if type_filter not in MAINTENANCE_TYPES:
            abort(400)

        query = query.filter(
            Maintenance.maintenance_type == type_filter
        )

    if asset_filter is not None:
        query = query.filter(
            Maintenance.asset_id == asset_filter
        )

    records = (
        query
        .order_by(
            Maintenance.maintenance_date.desc(),
            Maintenance.maintenance_id.desc(),
        )
        .all()
    )

    return render_template(
        "maintenance.html",
        records=records,
        assets=Asset.query.order_by(
            Asset.asset_name
        ).all(),
        statuses=MAINTENANCE_STATUSES,
        types=MAINTENANCE_TYPES,
        role=current_user.role.role_name,
        maintenance_statistics=maintenance_statistics,
        allowed_statuses={
            record.maintenance_id: [
                status
                for status in ALLOWED_STATUS_TRANSITIONS.get(
                    record.maintenance_status,
                    set()
                )
                if not (
                    status == "completed"
                    and record.maintenance_date > date.today()
                )
            ]
            for record in records
        },
    )


# --------------------------------------------------
# Create Maintenance
# GET /maintenance/create
# POST /maintenance/create
# --------------------------------------------------

@maintenance.route(
    "/maintenance/create",
    methods=["GET", "POST"],
)
@roles_required("Admin", "Technician")
def create():

    if request.method == "GET":

        return render_template(
            "maintenance_form.html",
            **get_maintenance_form_context(),
        )

    data = get_form_data()

    # Technicians can create records only for themselves.
    if current_user.role.role_name == "Technician":
        data["technician_id"] = current_user.user_id

    errors, maintenance_date = validate_form_data(
        data,
        creating=True,
    )

    if errors:

        for error in errors:
            flash(error, "danger")

        return render_template(
            "maintenance_form.html",
            **get_maintenance_form_context(
                form_data=data
            ),
        ), 400

    try:

        db.session.execute(
            text("""
                CALL add_maintenance(
                    :asset_id,
                    :technician_id,
                    :maintenance_type,
                    :description,
                    :maintenance_date,
                    :maintenance_status
                )
            """),
            {
                "asset_id": data["asset_id"],
                "technician_id": data["technician_id"],
                "maintenance_type": data["maintenance_type"],
                "description": data["description"] or None,
                "maintenance_date": maintenance_date,
                "maintenance_status": data["maintenance_status"],
            },
        )

        db.session.commit()

        flash(
            "Maintenance record created successfully.",
            "success",
        )

        return redirect(url_for("maintenance.index"))

    except IntegrityError:

        db.session.rollback()

        flash(
            "The maintenance record violates a database constraint.",
            "danger",
        )

        return render_template(
            "maintenance_form.html",
            **get_maintenance_form_context(
                form_data=data
            ),
        ), 400

    except SQLAlchemyError:

        db.session.rollback()
        logger.exception(
            "Database error while creating maintenance record."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )


# --------------------------------------------------
# Edit Maintenance
# GET /maintenance/<maintenance_id>/edit
# POST /maintenance/<maintenance_id>/edit
# --------------------------------------------------

@maintenance.route(
    "/maintenance/<int:maintenance_id>/edit",
    methods=["GET", "POST"],
)
@roles_required("Admin")
def edit(maintenance_id):

    record = db.session.get(
        Maintenance,
        maintenance_id,
    )

    if record is None:
        abort(404)

    if request.method == "GET":

        return render_template(
            "maintenance_form.html",
            **get_maintenance_form_context(
                record=record
            ),
        )

    data = get_form_data()

    errors, maintenance_date = validate_form_data(
        data,
        creating=False,
        record=record,
    )

    if errors:

        for error in errors:
            flash(error, "danger")

        return render_template(
            "maintenance_form.html",
            **get_maintenance_form_context(
                record=record,
                form_data=data,
            ),
        ), 400

    try:

        record.asset_id = data["asset_id"]
        record.technician_id = data["technician_id"]
        record.maintenance_type = data["maintenance_type"]
        record.description = data["description"] or None
        record.maintenance_date = maintenance_date
        record.maintenance_status = data["maintenance_status"]

        db.session.commit()

        flash(
            "Maintenance record updated successfully.",
            "success",
        )

        return redirect(url_for("maintenance.index"))

    except IntegrityError:

        db.session.rollback()

        flash(
            "The maintenance record violates a database constraint.",
            "danger",
        )

        return render_template(
            "maintenance_form.html",
            **get_maintenance_form_context(
                record=record,
                form_data=data,
            ),
        ), 400

    except SQLAlchemyError:

        db.session.rollback()
        logger.exception(
            "Database error while updating maintenance record."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )


# --------------------------------------------------
# Update Maintenance Status
# POST /maintenance/<maintenance_id>/status
# --------------------------------------------------

@maintenance.route(
    "/maintenance/<int:maintenance_id>/status",
    methods=["POST"],
)
@roles_required("Admin", "Technician")
def update_status(maintenance_id):

    record = db.session.get(
        Maintenance,
        maintenance_id,
    )

    if record is None:
        abort(404)

    # Technicians can update only their assigned records.
    if (
        current_user.role.role_name == "Technician"
        and not technician_can_update(record)
    ):
        abort(403)

    new_status = request.form.get(
        "maintenance_status",
        ""
    ).strip()

    transition_error = validate_status_transition(
        record.maintenance_status,
        new_status,
    )

    if transition_error:
        flash(transition_error, "danger")
        return redirect(url_for("maintenance.index"))

    # Do not mark a future maintenance task as completed.
    if (
        new_status == "completed"
        and record.maintenance_date > date.today()
    ):
        flash(
            "A future maintenance task cannot be marked as completed.",
            "danger",
        )

        return redirect(url_for("maintenance.index"))

    try:

        record.maintenance_status = new_status

        db.session.commit()

        flash(
            "Maintenance status updated successfully.",
            "success",
        )

    except IntegrityError:

        db.session.rollback()

        flash(
            "The maintenance status violates a database constraint.",
            "danger",
        )

    except SQLAlchemyError:

        db.session.rollback()
        logger.exception(
            "Database error while updating maintenance status."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )

    return redirect(url_for("maintenance.index"))


# --------------------------------------------------
# Delete Maintenance
# POST /maintenance/<maintenance_id>/delete
# --------------------------------------------------

@maintenance.route(
    "/maintenance/<int:maintenance_id>/delete",
    methods=["POST"],
)
@roles_required("Admin")
def delete(maintenance_id):

    record = db.session.get(
        Maintenance,
        maintenance_id,
    )

    if record is None:
        abort(404)

    try:

        db.session.delete(record)
        db.session.commit()

        flash(
            "Maintenance record deleted successfully.",
            "success",
        )

    except IntegrityError:

        db.session.rollback()

        flash(
            "The maintenance record cannot be deleted because "
            "other database records depend on it.",
            "danger",
        )

    except SQLAlchemyError:

        db.session.rollback()
        logger.exception(
            "Database error while deleting maintenance record."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )

    return redirect(url_for("maintenance.index"))
