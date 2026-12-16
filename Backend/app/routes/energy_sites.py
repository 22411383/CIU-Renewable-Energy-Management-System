
import logging
from datetime import date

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
from app.models import EnergySite, EnergySystem, EnergyTarget


energy_sites = Blueprint("energy_sites", __name__)

logger = logging.getLogger(__name__)

VALID_STATUSES = ("active", "inactive", "maintenance")

TECHNICIAN_STATUSES = ("active", "maintenance")

MAX_SITE_NAME_LENGTH = 100
MAX_SITE_LOCATION_LENGTH = 255


# --------------------------------------------------
# Site List
# --------------------------------------------------

@energy_sites.route("/energy-sites")
@roles_required("Admin", "Technician", "University Management")
def index():

    sites = (
        EnergySite.query
        .order_by(EnergySite.site_id)
        .all()
    )

    return render_template(
        "energy_sites.html",
        sites=sites,
        role=current_user.role.role_name
    )


# --------------------------------------------------
# Create Site
# --------------------------------------------------

@energy_sites.route(
    "/energy-sites/create",
    methods=["GET", "POST"]
)
@roles_required("Admin")
def create():

    if request.method == "GET":
        return render_template(
            "energy_site_form.html",
            site=None
        )

    site_name = request.form.get(
        "site_name", ""
    ).strip()

    site_location = request.form.get(
        "site_location", ""
    ).strip()

    description = request.form.get(
        "description", ""
    ).strip()

    installation_date_value = request.form.get(
        "installation_date", ""
    ).strip()

    site_status = request.form.get(
        "site_status", "active"
    ).strip()

    if not site_name:
        flash("Site name is required.", "danger")
        return render_template(
            "energy_site_form.html",
            site=None
        ), 400

    if len(site_name) > MAX_SITE_NAME_LENGTH:
        flash(
            "Site name cannot exceed 100 characters.",
            "danger"
        )
        return render_template(
            "energy_site_form.html",
            site=None
        ), 400

    if len(site_location) > MAX_SITE_LOCATION_LENGTH:
        flash(
            "Site location cannot exceed 255 characters.",
            "danger"
        )
        return render_template(
            "energy_site_form.html",
            site=None
        ), 400

    if site_status not in VALID_STATUSES:
        flash("Invalid site status.", "danger")
        return render_template(
            "energy_site_form.html",
            site=None
        ), 400

    installation_date = None

    if installation_date_value:
        try:
            installation_date = date.fromisoformat(
                installation_date_value
            )

        except ValueError:
            flash(
                "Invalid installation date.",
                "danger"
            )
            return render_template(
                "energy_site_form.html",
                site=None
            ), 400

        if installation_date > date.today():
            flash(
                "Installation date cannot be in the future.",
                "danger"
            )
            return render_template(
                "energy_site_form.html",
                site=None
            ), 400

    existing_site = EnergySite.query.filter(
        db.func.lower(EnergySite.site_name)
        == site_name.lower()
    ).first()

    if existing_site:
        flash(
            "A site with this name already exists.",
            "danger"
        )
        return render_template(
            "energy_site_form.html",
            site=None
        ), 400

    site = EnergySite(
        site_name=site_name,
        site_location=site_location or None,
        description=description or None,
        installation_date=installation_date,
        site_status=site_status
    )

    try:
        db.session.add(site)
        db.session.commit()

        flash(
            "Energy site created successfully.",
            "success"
        )

        return redirect(
            url_for("energy_sites.index")
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "A site with this name already exists or "
            "the submitted data violates a database constraint.",
            "danger"
        )

        return render_template(
            "energy_site_form.html",
            site=None
        ), 400

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while creating an energy site."
        )

        abort(500)


# --------------------------------------------------
# Edit Site
# --------------------------------------------------

@energy_sites.route(
    "/energy-sites/<int:site_id>/edit",
    methods=["GET", "POST"]
)
@roles_required("Admin")
def edit(site_id):

    site = db.get_or_404(
        EnergySite,
        site_id
    )

    if request.method == "GET":
        return render_template(
            "energy_site_form.html",
            site=site
        )

    site_name = request.form.get(
        "site_name", ""
    ).strip()

    site_location = request.form.get(
        "site_location", ""
    ).strip()

    description = request.form.get(
        "description", ""
    ).strip()

    installation_date_value = request.form.get(
        "installation_date", ""
    ).strip()

    if not site_name:
        flash(
            "Site name is required.",
            "danger"
        )
        return render_template(
            "energy_site_form.html",
            site=site
        ), 400

    if len(site_name) > MAX_SITE_NAME_LENGTH:
        flash(
            "Site name cannot exceed 100 characters.",
            "danger"
        )
        return render_template(
            "energy_site_form.html",
            site=site
        ), 400

    if len(site_location) > MAX_SITE_LOCATION_LENGTH:
        flash(
            "Site location cannot exceed 255 characters.",
            "danger"
        )
        return render_template(
            "energy_site_form.html",
            site=site
        ), 400

    installation_date = None

    if installation_date_value:
        try:
            installation_date = date.fromisoformat(
                installation_date_value
            )

        except ValueError:
            flash(
                "Invalid installation date.",
                "danger"
            )
            return render_template(
                "energy_site_form.html",
                site=site
            ), 400

        if installation_date > date.today():
            flash(
                "Installation date cannot be in the future.",
                "danger"
            )
            return render_template(
                "energy_site_form.html",
                site=site
            ), 400

    existing_site = EnergySite.query.filter(
        db.func.lower(EnergySite.site_name) == site_name.lower(),
        EnergySite.site_id != site_id
    ).first()

    if existing_site:
        flash(
            "A site with this name already exists.",
            "danger"
        )
        return render_template(
            "energy_site_form.html",
            site=site
        ), 400

    site.site_name = site_name
    site.site_location = site_location or None
    site.description = description or None
    site.installation_date = installation_date

    try:
        db.session.commit()

        flash(
            "Energy site updated successfully.",
            "success"
        )

        return redirect(
            url_for("energy_sites.index")
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "A site with this name already exists or "
            "the submitted data violates a database constraint.",
            "danger"
        )

        return render_template(
            "energy_site_form.html",
            site=site
        ), 400

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while updating energy site %s.",
            site_id
        )

        abort(500)


# --------------------------------------------------
# Update Site Status
# --------------------------------------------------

@energy_sites.route(
    "/energy-sites/<int:site_id>/status",
    methods=["POST"]
)
@roles_required("Admin", "Technician")
def update_status(site_id):

    site = db.get_or_404(
        EnergySite,
        site_id
    )

    new_status = request.form.get(
        "site_status", ""
    ).strip()

    user_role = current_user.role.role_name

    if new_status not in VALID_STATUSES:
        abort(400)

    if user_role == "Technician":

        # A Technician cannot modify an inactive site.
        if site.site_status == "inactive":
            abort(403)

        # A Technician cannot deactivate a site.
        if new_status not in TECHNICIAN_STATUSES:
            abort(403)

    site.site_status = new_status

    try:
        db.session.commit()

        flash(
            "Energy site status updated successfully.",
            "success"
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while updating status of energy site %s.",
            site_id
        )

        abort(500)

    return redirect(
        url_for("energy_sites.index")
    )


# --------------------------------------------------
# Delete Site
# --------------------------------------------------

@energy_sites.route(
    "/energy-sites/<int:site_id>/delete",
    methods=["POST"]
)
@roles_required("Admin")
def delete(site_id):

    site = db.get_or_404(
        EnergySite,
        site_id
    )

    related_records = {
        "energy systems": EnergySystem.query.filter_by(
            site_id=site_id
        ).count(),

        "energy targets": EnergyTarget.query.filter_by(
            site_id=site_id
        ).count()
    }

    existing_records = [
        name
        for name, count in related_records.items()
        if count > 0
    ]

    if existing_records:
        flash(
            "This site cannot be deleted because it has related records: "
            + ", ".join(existing_records),
            "danger"
        )

        return redirect(
            url_for("energy_sites.index")
        )

    try:
        db.session.delete(site)
        db.session.commit()

        flash(
            "Energy site deleted successfully.",
            "success"
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "This site cannot be deleted because other records depend on it.",
            "danger"
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while deleting energy site %s.",
            site_id
        )

        abort(500)

    return redirect(
        url_for("energy_sites.index")
    )
