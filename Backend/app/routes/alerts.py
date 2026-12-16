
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
from sqlalchemy import and_, or_, text
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import Alert, Asset, EnergySystem
from app.decorators import roles_required


alerts = Blueprint("alerts", __name__)

logger = logging.getLogger(__name__)


@alerts.errorhandler(SQLAlchemyError)
def handle_database_error(error):
    """Handle unhandled database errors in alert routes."""

    db.session.rollback()

    logger.exception(
        "Unhandled database error in alerts routes."
    )

    return (
        "A database error occurred. Please try again later.",
        500,
    )


# --------------------------------------------------
# Constants
# --------------------------------------------------

ALERT_STATUSES = (
    "open",
    "acknowledged",
    "resolved",
)

ALERT_SEVERITIES = (
    "low",
    "medium",
    "high",
    "critical",
)


# --------------------------------------------------
# Display Alerts
# GET /alerts
# --------------------------------------------------

@alerts.route("/alerts")
@roles_required(
    "Admin",
    "Technician",
    "University Management",
)
def index():

    status_filter = request.args.get(
        "status", ""
    ).strip()

    severity_filter = request.args.get(
        "severity", ""
    ).strip()

    type_filter = request.args.get(
        "type", ""
    ).strip()

    system_filter = request.args.get(
        "system_id", ""
    ).strip()

    search = request.args.get(
        "search", ""
    ).strip()

    # Validate status filter
    if (
        status_filter
        and status_filter not in ALERT_STATUSES
    ):
        abort(400)

    # Validate severity filter
    if (
        severity_filter
        and severity_filter not in ALERT_SEVERITIES
    ):
        abort(400)

    # Get available alert types
    alert_types = [
        row[0]
        for row in (
            db.session.query(Alert.alert_type)
            .distinct()
            .order_by(Alert.alert_type)
            .all()
        )
    ]

    # Validate alert type filter
    if type_filter and type_filter not in alert_types:
        abort(400)

    # Validate system filter
    system_id = None

    if system_filter:

        try:
            system_id = int(system_filter)

        except ValueError:
            abort(400)

        if db.session.get(EnergySystem, system_id) is None:
            abort(400)

    # Build alerts query
    query = (
        db.session.query(
            Alert,
            Asset.asset_name,
            EnergySystem.system_name,
        )
        .join(
            EnergySystem,
            Alert.system_id == EnergySystem.system_id,
        )
        .outerjoin(
            Asset,
            and_(
                Alert.asset_id == Asset.asset_id,
                Alert.system_id == Asset.system_id,
            ),
        )
    )

    # Apply filters
    if status_filter:
        query = query.filter(
            Alert.alert_status == status_filter
        )

    if severity_filter:
        query = query.filter(
            Alert.severity == severity_filter
        )

    if type_filter:
        query = query.filter(
            Alert.alert_type == type_filter
        )

    if system_id is not None:
        query = query.filter(
            Alert.system_id == system_id
        )

    # Apply search
    if search:

        search_pattern = f"%{search}%"

        query = query.filter(
            or_(
                Alert.alert_type.ilike(search_pattern),
                Alert.alert_message.ilike(search_pattern),
                EnergySystem.system_name.ilike(search_pattern),
                Asset.asset_name.ilike(search_pattern),
            )
        )

    # Retrieve records
    records = (
        query
        .order_by(
            Alert.created_at.desc(),
            Alert.alert_id.desc(),
        )
        .all()
    )

    # Retrieve systems for the filter
    systems = EnergySystem.query.order_by(
        EnergySystem.system_name
    ).all()

    return render_template(
        "alerts.html",
        records=records,
        statuses=ALERT_STATUSES,
        severities=ALERT_SEVERITIES,
        types=alert_types,
        systems=systems,
        role=current_user.role.role_name,
        filters={
            "status": status_filter,
            "severity": severity_filter,
            "type": type_filter,
            "system_id": system_filter,
            "search": search,
        },
    )


# --------------------------------------------------
# Update Alert Status
# POST /alerts/<alert_id>/status
# --------------------------------------------------

@alerts.route(
    "/alerts/<int:alert_id>/status",
    methods=["POST"],
)
@roles_required("Admin", "Technician")
def update_status(alert_id):

    alert = db.session.get(
        Alert,
        alert_id,
    )

    if alert is None:
        abort(404)

    new_status = request.form.get(
        "alert_status",
        "",
    ).strip()

    # Validate new status
    if new_status not in ALERT_STATUSES:
        abort(400)

    try:

        db.session.execute(
            text("""
                CALL update_alert_status(
                    :alert_id,
                    :new_status
                )
            """),
            {
                "alert_id": alert_id,
                "new_status": new_status,
            },
        )

        db.session.commit()

        flash(
            "Alert status updated successfully.",
            "success",
        )

    except SQLAlchemyError:

        db.session.rollback()

        logger.exception(
            "Database error while updating alert status."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )

    return redirect(
        url_for("alerts.index")
    )
