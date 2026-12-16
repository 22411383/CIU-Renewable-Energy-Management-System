
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort
)
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

from app import db
from app.decorators import roles_required
from app.models import Asset, EnergySystem, Maintenance


assets = Blueprint("assets", __name__)


VALID_ASSET_TYPES = [
    "Solar Panel",
    "Inverter",
    "Battery",
    "Energy Meter",
    "Controller"
]

VALID_ASSET_STATUSES = [
    "operational",
    "maintenance",
    "faulty",
    "retired"
]


def render_asset_form(asset=None, form_data=None):
    systems = (
        EnergySystem.query
        .order_by(EnergySystem.system_name)
        .all()
    )

    return render_template(
        "asset_form.html",
        asset=asset,
        systems=systems,
        asset_types=VALID_ASSET_TYPES,
        asset_statuses=VALID_ASSET_STATUSES,
        form_data=form_data or {}
    )


@assets.route("/assets")
@roles_required("Admin", "Technician", "University Management")
def index():

    query = Asset.query.join(EnergySystem)

    search = request.args.get("search", "").strip()
    asset_type = request.args.get("asset_type", "").strip()
    asset_status = request.args.get("asset_status", "").strip()
    system_id = request.args.get("system_id", "").strip()

    if search:
        query = query.filter(
            db.or_(
                Asset.asset_name.ilike(f"%{search}%"),
                Asset.serial_number.ilike(f"%{search}%"),
                Asset.manufacturer.ilike(f"%{search}%"),
                Asset.model.ilike(f"%{search}%")
            )
        )

    if asset_type in VALID_ASSET_TYPES:
        query = query.filter(
            Asset.asset_type == asset_type
        )

    if asset_status in VALID_ASSET_STATUSES:
        query = query.filter(
            Asset.asset_status == asset_status
        )

    if system_id:
        try:
            system_id = int(system_id)
            query = query.filter(
                Asset.system_id == system_id
            )
        except ValueError:
            abort(400)

    all_assets = query.order_by(
        Asset.asset_id
    ).all()

    systems = (
        EnergySystem.query
        .order_by(EnergySystem.system_name)
        .all()
    )

    return render_template(
        "assets.html",
        assets=all_assets,
        systems=systems,
        asset_types=VALID_ASSET_TYPES,
        asset_statuses=VALID_ASSET_STATUSES,
        search=search,
        selected_type=asset_type,
        selected_status=asset_status,
        selected_system_id=str(system_id) if system_id else "",
        role=current_user.role.role_name,
        asset_statistics={
            "total": Asset.query.count(),
            "operational": Asset.query.filter_by(
                asset_status="operational"
            ).count(),
            "maintenance": Asset.query.filter_by(
                asset_status="maintenance"
            ).count(),
            "faulty": Asset.query.filter_by(
                asset_status="faulty"
            ).count(),
        }
    )


@assets.route("/assets/create", methods=["GET", "POST"])
@roles_required("Admin")
def create():

    if request.method == "POST":

        asset_name = request.form.get(
            "asset_name", ""
        ).strip()

        system_id_value = request.form.get(
            "system_id", ""
        ).strip()

        asset_type = request.form.get(
            "asset_type", ""
        ).strip()

        manufacturer = request.form.get(
            "manufacturer", ""
        ).strip()

        model = request.form.get(
            "model", ""
        ).strip()

        serial_number = request.form.get(
            "serial_number", ""
        ).strip() or None

        installation_date_value = request.form.get(
            "installation_date", ""
        ).strip()

        asset_status = request.form.get(
            "asset_status", "operational"
        ).strip()

        form_data = request.form

        if not asset_name or not system_id_value or not asset_type:
            flash(
                "Please fill in all required fields.",
                "danger"
            )
            return render_asset_form(form_data=form_data)

        if asset_type not in VALID_ASSET_TYPES:
            flash("Invalid asset type.", "danger")
            return render_asset_form(form_data=form_data)

        if asset_status not in VALID_ASSET_STATUSES:
            flash("Invalid asset status.", "danger")
            return render_asset_form(form_data=form_data)

        try:
            system_id = int(system_id_value)
        except ValueError:
            flash("Please select a valid energy system.", "danger")
            return render_asset_form(form_data=form_data)

        system = db.session.get(EnergySystem, system_id)

        if system is None:
            flash(
                "The selected energy system does not exist.",
                "danger"
            )
            return render_asset_form(form_data=form_data)

        installation_date = None

        if installation_date_value:
            try:
                installation_date = datetime.strptime(
                    installation_date_value,
                    "%Y-%m-%d"
                ).date()
            except ValueError:
                flash("Invalid installation date.", "danger")
                return render_asset_form(form_data=form_data)

        if serial_number:
            existing_serial = Asset.query.filter_by(
                serial_number=serial_number
            ).first()

            if existing_serial:
                flash(
                    "This serial number is already registered.",
                    "danger"
                )
                return render_asset_form(form_data=form_data)

        asset = Asset(
            system_id=system_id,
            asset_name=asset_name,
            asset_type=asset_type,
            manufacturer=manufacturer or None,
            model=model or None,
            serial_number=serial_number,
            installation_date=installation_date,
            asset_status=asset_status
        )

        try:
            db.session.add(asset)
            db.session.commit()

            flash(
                "Asset created successfully.",
                "success"
            )

            return redirect(url_for("assets.index"))

        except IntegrityError:
            db.session.rollback()
            flash(
                "Could not create the asset. Check the serial number and entered data.",
                "danger"
            )

        except Exception:
            db.session.rollback()
            flash(
                "An unexpected error occurred while creating the asset.",
                "danger"
            )

        return render_asset_form(form_data=form_data)

    return render_asset_form()


@assets.route(
    "/assets/<int:asset_id>/edit",
    methods=["GET", "POST"]
)
@roles_required("Admin")
def edit(asset_id):

    asset = db.get_or_404(Asset, asset_id)

    if request.method == "POST":

        asset_name = request.form.get(
            "asset_name", ""
        ).strip()

        system_id_value = request.form.get(
            "system_id", ""
        ).strip()

        asset_type = request.form.get(
            "asset_type", ""
        ).strip()

        manufacturer = request.form.get(
            "manufacturer", ""
        ).strip()

        model = request.form.get(
            "model", ""
        ).strip()

        serial_number = request.form.get(
            "serial_number", ""
        ).strip() or None

        installation_date_value = request.form.get(
            "installation_date", ""
        ).strip()

        form_data = request.form

        if not asset_name or not system_id_value or not asset_type:
            flash(
                "Please fill in all required fields.",
                "danger"
            )
            return render_asset_form(
                asset=asset,
                form_data=form_data
            )

        if asset_type not in VALID_ASSET_TYPES:
            flash("Invalid asset type.", "danger")
            return render_asset_form(
                asset=asset,
                form_data=form_data
            )

        try:
            system_id = int(system_id_value)
        except ValueError:
            flash("Please select a valid energy system.", "danger")
            return render_asset_form(
                asset=asset,
                form_data=form_data
            )

        if db.session.get(EnergySystem, system_id) is None:
            flash(
                "The selected energy system does not exist.",
                "danger"
            )
            return render_asset_form(
                asset=asset,
                form_data=form_data
            )

        installation_date = None

        if installation_date_value:
            try:
                installation_date = datetime.strptime(
                    installation_date_value,
                    "%Y-%m-%d"
                ).date()
            except ValueError:
                flash("Invalid installation date.", "danger")
                return render_asset_form(
                    asset=asset,
                    form_data=form_data
                )

        if serial_number:
            existing_serial = Asset.query.filter(
                Asset.serial_number == serial_number,
                Asset.asset_id != asset_id
            ).first()

            if existing_serial:
                flash(
                    "This serial number is already registered.",
                    "danger"
                )
                return render_asset_form(
                    asset=asset,
                    form_data=form_data
                )

        asset.asset_name = asset_name
        asset.system_id = system_id
        asset.asset_type = asset_type
        asset.manufacturer = manufacturer or None
        asset.model = model or None
        asset.serial_number = serial_number
        asset.installation_date = installation_date

        try:
            db.session.commit()

            flash(
                "Asset updated successfully.",
                "success"
            )

            return redirect(url_for("assets.index"))

        except IntegrityError:
            db.session.rollback()
            flash(
                "Could not update the asset. Check the serial number and entered data.",
                "danger"
            )

        except Exception:
            db.session.rollback()
            flash(
                "An unexpected error occurred while updating the asset.",
                "danger"
            )

        return render_asset_form(
            asset=asset,
            form_data=form_data
        )

    return render_asset_form(asset=asset)


@assets.route(
    "/assets/<int:asset_id>/status",
    methods=["POST"]
)
@roles_required("Admin", "Technician")
def update_status(asset_id):

    asset = db.get_or_404(Asset, asset_id)

    new_status = request.form.get(
        "asset_status", ""
    ).strip()

    if new_status not in VALID_ASSET_STATUSES:
        abort(400)

    asset.asset_status = new_status

    try:
        db.session.commit()

        flash(
            "Asset status updated successfully.",
            "success"
        )

    except Exception:
        db.session.rollback()

        flash(
            "Could not update the asset status.",
            "danger"
        )

    return redirect(url_for("assets.index"))


@assets.route(
    "/assets/<int:asset_id>/delete",
    methods=["POST"]
)
@roles_required("Admin")
def delete(asset_id):

    asset = db.get_or_404(Asset, asset_id)

    maintenance_count = Maintenance.query.filter_by(
        asset_id=asset_id
    ).count()

    if maintenance_count > 0:
        flash(
            "This asset cannot be deleted because it has related maintenance records.",
            "danger"
        )
        return redirect(url_for("assets.index"))

    try:
        db.session.delete(asset)
        db.session.commit()

        flash(
            "Asset deleted successfully.",
            "success"
        )

    except Exception:
        db.session.rollback()

        flash(
            "Could not delete the asset.",
            "danger"
        )

    return redirect(url_for("assets.index"))
