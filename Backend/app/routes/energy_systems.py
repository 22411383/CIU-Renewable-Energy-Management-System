
import logging
from datetime import date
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
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app import db
from app.decorators import roles_required
from app.models import (
    EnergySystem,
    EnergySite,
    Asset,
    EnergyReading,
    Alert,
    EnergyTarget,
)


energy_systems = Blueprint("energy_systems", __name__)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# Constants
# --------------------------------------------------

VALID_STATUSES = ("active", "inactive", "maintenance")
TECHNICIAN_STATUSES = ("active", "maintenance")

MAX_CAPACITY = Decimal("9999999999.99")
MAX_SYSTEM_NAME_LENGTH = 100
CAPACITY_DECIMAL_PLACES = Decimal("0.01")


# --------------------------------------------------
# Blueprint Database Error Handler
# --------------------------------------------------

@energy_systems.errorhandler(SQLAlchemyError)
def handle_database_error(error):
    """Handle unhandled database errors in energy system routes."""

    db.session.rollback()

    logger.exception(
        "Unhandled database error in energy systems routes."
    )

    return (
        "A database error occurred. Please try again later.",
        500,
    )


# --------------------------------------------------
# Helper Functions
# --------------------------------------------------

def get_form_data():
    """Return submitted form values."""

    return {
        "system_name": request.form.get(
            "system_name", ""
        ).strip(),

        "site_id": request.form.get(
            "site_id", ""
        ).strip(),

        "system_capacity": request.form.get(
            "system_capacity", ""
        ).strip(),

        "installation_date": request.form.get(
            "installation_date", ""
        ).strip(),
    }


def render_system_form(
    sites,
    system=None,
    form_data=None,
    status=200,
):
    """Render the create/edit form while preserving submitted values."""

    response = render_template(
        "energy_system_form.html",
        sites=sites,
        system=system,
        form_data=form_data or {},
        today=date.today().isoformat(),
    )

    return response, status


def validate_system_data(form_data, system=None):
    """Validate system fields and return cleaned values or an error."""

    system_name = form_data["system_name"]
    site_id_value = form_data["site_id"]
    capacity_value = form_data["system_capacity"]
    installation_date_value = form_data["installation_date"]

    # Validate system name
    if not system_name:
        return None, "System name is required."

    if len(system_name) > MAX_SYSTEM_NAME_LENGTH:
        return None, "System name cannot exceed 100 characters."

    # Validate site ID
    if not site_id_value:
        return None, "Please select an energy site."

    try:
        site_id = int(site_id_value)

    except (TypeError, ValueError):
        return None, "Please select a valid energy site."

    site = db.session.get(EnergySite, site_id)

    if site is None:
        return None, "The selected energy site does not exist."

    # Validate system capacity
    try:
        capacity = Decimal(capacity_value)

    except (InvalidOperation, TypeError, ValueError):
        return None, "Please enter a valid system capacity."

    if not capacity.is_finite() or capacity <= 0:
        return None, "System capacity must be greater than zero."

    if capacity > MAX_CAPACITY:
        return None, "System capacity exceeds the maximum allowed value."

    # Check actual decimal precision.
    # This allows 1.230 because it is numerically equal to 1.23,
    # but rejects 1.234.
    try:
        rounded_capacity = capacity.quantize(
            CAPACITY_DECIMAL_PLACES
        )

    except InvalidOperation:
        return None, "Please enter a valid system capacity."

    if capacity != rounded_capacity:
        return (
            None,
            "System capacity can have a maximum of 2 decimal places.",
        )

    # Validate installation date
    installation_date = None

    if installation_date_value:

        try:
            installation_date = date.fromisoformat(
                installation_date_value
            )

        except ValueError:
            return None, "Please enter a valid installation date."

        if installation_date > date.today():
            return None, "Installation date cannot be in the future."

    # Prevent moving a system with historical records
    # to another site.
    if system is not None and site_id != system.site_id:

        has_related_records = any(
            (
                Asset.query.filter_by(
                    system_id=system.system_id
                ).first(),

                EnergyReading.query.filter_by(
                    system_id=system.system_id
                ).first(),

                Alert.query.filter_by(
                    system_id=system.system_id
                ).first(),

                EnergyTarget.query.filter_by(
                    system_id=system.system_id
                ).first(),
            )
        )

        if has_related_records:
            return (
                None,
                "This system cannot be moved to another site because it has "
                "related historical records.",
            )

    return {
        "system_name": system_name,
        "site_id": site_id,
        "system_capacity": capacity,
        "installation_date": installation_date,
    }, None


# --------------------------------------------------
# Display Energy Systems
# GET /energy-systems
# --------------------------------------------------

@energy_systems.route("/energy-systems")
@roles_required(
    "Admin",
    "Technician",
    "University Management",
)
def index():

    systems = (
        EnergySystem.query
        .join(EnergySite)
        .order_by(EnergySystem.system_id)
        .all()
    )

    total_capacity_kw = sum(
        (system.system_capacity or Decimal("0") for system in systems),
        Decimal("0"),
    )

    return render_template(
        "energy_systems.html",
        systems=systems,
        role=current_user.role.role_name,
        total_systems=len(systems),
        total_capacity_mw=total_capacity_kw / Decimal("1000"),
        active_systems=sum(
            1 for system in systems
            if system.system_status == "active"
        ),
        energy_sites_count=EnergySite.query.count(),
    )


# --------------------------------------------------
# Create Energy System
# GET /energy-systems/create
# POST /energy-systems/create
# --------------------------------------------------

@energy_systems.route(
    "/energy-systems/create",
    methods=["GET", "POST"],
)
@roles_required("Admin")
def create():

    sites = EnergySite.query.order_by(
        EnergySite.site_name
    ).all()

    if request.method == "GET":
        return render_system_form(sites)

    form_data = get_form_data()

    cleaned_data, error = validate_system_data(
        form_data
    )

    if error:
        flash(error, "danger")

        return render_system_form(
            sites,
            form_data=form_data,
            status=400,
        )

    system = EnergySystem(
        system_name=cleaned_data["system_name"],
        site_id=cleaned_data["site_id"],
        system_capacity=cleaned_data["system_capacity"],
        installation_date=cleaned_data["installation_date"],
        system_status="active",
    )

    try:
        db.session.add(system)
        db.session.commit()

        flash(
            "Energy system created successfully.",
            "success",
        )

        return redirect(
            url_for("energy_systems.index")
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "The energy system could not be created because of a database constraint.",
            "danger",
        )

        return render_system_form(
            sites,
            form_data=form_data,
            status=400,
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while creating energy system."
        )

        abort(500)


# --------------------------------------------------
# Edit Energy System
# GET /energy-systems/<system_id>/edit
# POST /energy-systems/<system_id>/edit
# --------------------------------------------------

@energy_systems.route(
    "/energy-systems/<int:system_id>/edit",
    methods=["GET", "POST"],
)
@roles_required("Admin")
def edit(system_id):

    system = db.get_or_404(
        EnergySystem,
        system_id,
    )

    sites = EnergySite.query.order_by(
        EnergySite.site_name
    ).all()

    if request.method == "GET":
        return render_system_form(
            sites,
            system=system,
        )

    form_data = get_form_data()

    cleaned_data, error = validate_system_data(
        form_data,
        system=system,
    )

    if error:
        flash(error, "danger")

        return render_system_form(
            sites,
            system=system,
            form_data=form_data,
            status=400,
        )

    system.system_name = cleaned_data["system_name"]
    system.site_id = cleaned_data["site_id"]
    system.system_capacity = cleaned_data["system_capacity"]
    system.installation_date = cleaned_data["installation_date"]

    try:
        db.session.commit()

        flash(
            "Energy system updated successfully.",
            "success",
        )

        return redirect(
            url_for("energy_systems.index")
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "The energy system could not be updated because of a database constraint.",
            "danger",
        )

        return render_system_form(
            sites,
            form_data=form_data,
            status=400,
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while updating energy system %s.",
            system_id,
        )

        abort(500)


# --------------------------------------------------
# Update Energy System Status
# POST /energy-systems/<system_id>/status
# --------------------------------------------------

@energy_systems.route(
    "/energy-systems/<int:system_id>/status",
    methods=["POST"],
)
@roles_required("Admin", "Technician")
def update_status(system_id):

    system = db.get_or_404(
        EnergySystem,
        system_id,
    )

    new_status = request.form.get(
        "system_status",
        "",
    ).strip()

    user_role = current_user.role.role_name

    if user_role == "Admin":
        allowed_statuses = VALID_STATUSES

    else:
        allowed_statuses = TECHNICIAN_STATUSES

        # A Technician cannot change an inactive system.
        if system.system_status == "inactive":
            abort(403)

    if new_status not in allowed_statuses:
        abort(400)

    system.system_status = new_status

    try:
        db.session.commit()

        flash(
            "Energy system status updated successfully.",
            "success",
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while updating status of energy system %s.",
            system_id,
        )

        abort(500)

    return redirect(
        url_for("energy_systems.index")
    )


# --------------------------------------------------
# Delete Energy System
# POST /energy-systems/<system_id>/delete
# --------------------------------------------------

@energy_systems.route(
    "/energy-systems/<int:system_id>/delete",
    methods=["POST"],
)
@roles_required("Admin")
def delete(system_id):

    system = db.get_or_404(
        EnergySystem,
        system_id,
    )

    related_records = {
        "assets": Asset.query.filter_by(
            system_id=system_id
        ).count(),

        "energy readings": EnergyReading.query.filter_by(
            system_id=system_id
        ).count(),

        "alerts": Alert.query.filter_by(
            system_id=system_id
        ).count(),

        "energy targets": EnergyTarget.query.filter_by(
            system_id=system_id
        ).count(),
    }

    existing_records = [
        name
        for name, count in related_records.items()
        if count > 0
    ]

    if existing_records:
        flash(
            "This system cannot be deleted because it has related records: "
            + ", ".join(existing_records),
            "danger",
        )

        return redirect(
            url_for("energy_systems.index")
        )

    try:
        db.session.delete(system)
        db.session.commit()

        flash(
            "Energy system deleted successfully.",
            "success",
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "This system cannot be deleted because other records depend on it.",
            "danger",
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while deleting energy system %s.",
            system_id,
        )

        abort(500)

    return redirect(
        url_for("energy_systems.index")
    )
