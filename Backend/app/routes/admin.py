
import logging
import re

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
)
from flask_login import current_user
from werkzeug.security import generate_password_hash
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app import db
from app.models import User, Role, EnergyReading, Maintenance
from app.decorators import roles_required


admin = Blueprint("admin", __name__)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# Constants
# --------------------------------------------------

ACCOUNT_STATUSES = ("active", "inactive", "locked")

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


# --------------------------------------------------
# Helper Functions
# --------------------------------------------------

def redirect_to_users():
    return redirect(url_for("admin.users"))


def is_valid_email(email):
    """Perform basic server-side email format validation."""

    if not email or len(email) > 255:
        return False

    return re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        email,
    ) is not None


def get_active_admins(lock=False):
    """
    Return active Admin users.

    When lock=True, lock the active Admin rows until
    the current transaction is committed or rolled back.
    """

    query = (
        User.query
        .join(Role, User.role_id == Role.role_id)
        .filter(
            Role.role_name == "Admin",
            User.account_status == "active",
        )
        .order_by(User.user_id)
    )

    if lock:
        query = query.with_for_update()

    return query.all()


def validate_user_fields(full_name, email):
    """Validate common user fields."""

    if not full_name or not email:
        return "Full name and email are required."

    if len(full_name) > 100:
        return "Full name cannot exceed 100 characters."

    if not is_valid_email(email):
        return "Please enter a valid email address."

    return None


def email_already_exists(email, exclude_user_id=None):
    """Check for an existing email without case sensitivity."""

    query = User.query.filter(
        func.lower(User.email) == email.lower()
    )

    if exclude_user_id is not None:
        query = query.filter(
            User.user_id != exclude_user_id
        )

    return query.first() is not None


def validate_password(password, required=False):
    """Validate password length."""

    if not password and not required:
        return None

    if len(password) < MIN_PASSWORD_LENGTH:
        return "Password must contain at least 8 characters."

    if len(password) > MAX_PASSWORD_LENGTH:
        return "Password cannot exceed 128 characters."

    return None


def is_last_active_admin(user):
    """Check whether the user is the only active Admin."""

    if user.role.role_name != "Admin":
        return False

    active_admins = get_active_admins(lock=True)

    return len(active_admins) <= 1


# --------------------------------------------------
# Display Users
# GET /users
# --------------------------------------------------

@admin.route("/users", methods=["GET"])
@roles_required("Admin")
def users():

    all_users = (
        User.query
        .order_by(User.user_id)
        .all()
    )

    all_roles = (
        Role.query
        .order_by(Role.role_id)
        .all()
    )

    return render_template(
        "users.html",
        users=all_users,
        roles=all_roles,
    )


# --------------------------------------------------
# Create User
# POST /users/create
# --------------------------------------------------

@admin.route("/users/create", methods=["POST"])
@roles_required("Admin")
def create_user():

    full_name = request.form.get(
        "full_name",
        "",
    ).strip()

    email = request.form.get(
        "email",
        "",
    ).strip().lower()

    password = request.form.get(
        "password",
        "",
    )

    role_id_raw = request.form.get(
        "role_id",
        "",
    ).strip()

    error = validate_user_fields(full_name, email)

    if error:
        flash(error, "danger")
        return redirect_to_users()

    password_error = validate_password(
        password,
        required=True,
    )

    if password_error:
        flash(password_error, "danger")
        return redirect_to_users()

    if not role_id_raw:
        flash("Please select a role.", "danger")
        return redirect_to_users()

    try:
        role_id = int(role_id_raw)

    except (ValueError, TypeError):
        flash("Invalid role selected.", "danger")
        return redirect_to_users()

    role = db.session.get(Role, role_id)

    if role is None:
        flash("Selected role does not exist.", "danger")
        return redirect_to_users()

    if email_already_exists(email):
        flash(
            "This email address is already registered.",
            "danger",
        )
        return redirect_to_users()

    new_user = User(
        full_name=full_name,
        email=email,
        password_hash=generate_password_hash(password),
        role_id=role.role_id,
        account_status="active",
    )

    try:
        db.session.add(new_user)
        db.session.commit()

        flash(
            "User created successfully.",
            "success",
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "Could not create user. The email may already exist.",
            "danger",
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while creating user."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )

    return redirect_to_users()


# --------------------------------------------------
# Edit User
# POST /users/<user_id>/edit
# --------------------------------------------------

@admin.route(
    "/users/<int:user_id>/edit",
    methods=["POST"],
)
@roles_required("Admin")
def edit_user(user_id):

    user = db.session.get(User, user_id)

    if user is None:
        flash("User not found.", "danger")
        return redirect_to_users()

    full_name = request.form.get(
        "full_name",
        "",
    ).strip()

    email = request.form.get(
        "email",
        "",
    ).strip().lower()

    password = request.form.get(
        "password",
        "",
    )

    role_id_raw = request.form.get(
        "role_id",
        "",
    ).strip()

    error = validate_user_fields(full_name, email)

    if error:
        flash(error, "danger")
        return redirect_to_users()

    if not role_id_raw:
        flash("Please select a role.", "danger")
        return redirect_to_users()

    try:
        role_id = int(role_id_raw)

    except (ValueError, TypeError):
        flash("Invalid role selected.", "danger")
        return redirect_to_users()

    selected_role = db.session.get(Role, role_id)

    if selected_role is None:
        flash("Selected role does not exist.", "danger")
        return redirect_to_users()

    password_error = validate_password(password)

    if password_error:
        flash(password_error, "danger")
        return redirect_to_users()

    if email_already_exists(
        email,
        exclude_user_id=user_id,
    ):
        flash(
            "Another user already uses this email address.",
            "danger",
        )
        return redirect_to_users()

    # Prevent an Admin from changing their own role.
    if (
        user.user_id == current_user.user_id
        and selected_role.role_id != user.role_id
    ):
        flash(
            "You cannot change your own role.",
            "danger",
        )
        return redirect_to_users()

    # Prevent removing the last active Admin.
    if (
        user.account_status == "active"
        and user.role.role_name == "Admin"
        and selected_role.role_name != "Admin"
    ):
        active_admins = get_active_admins(lock=True)

        if len(active_admins) <= 1:
            db.session.rollback()

            flash(
                "You cannot change the role of the last active Admin.",
                "danger",
            )
            return redirect_to_users()

    user.full_name = full_name
    user.email = email
    user.role_id = selected_role.role_id

    if password:
        user.password_hash = generate_password_hash(password)

    try:
        db.session.commit()

        flash(
            "User information updated successfully.",
            "success",
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "Could not update user because of a database constraint.",
            "danger",
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while updating user."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )

    return redirect_to_users()


# --------------------------------------------------
# Activate / Deactivate / Lock User
# POST /users/<user_id>/status
# --------------------------------------------------

@admin.route(
    "/users/<int:user_id>/status",
    methods=["POST"],
)
@roles_required("Admin")
def update_user_status(user_id):

    user = db.session.get(User, user_id)

    if user is None:
        flash("User not found.", "danger")
        return redirect_to_users()

    new_status = request.form.get(
        "account_status",
        "",
    ).strip().lower()

    if new_status not in ACCOUNT_STATUSES:
        flash("Invalid account status.", "danger")
        return redirect_to_users()

    if user.user_id == current_user.user_id:
        flash(
            "You cannot change your own account status.",
            "danger",
        )
        return redirect_to_users()

    # Prevent deactivating or locking the last active Admin.
    if (
        user.account_status == "active"
        and new_status != "active"
        and user.role.role_name == "Admin"
    ):
        active_admins = get_active_admins(lock=True)

        if len(active_admins) <= 1:
            db.session.rollback()

            flash(
                "You cannot deactivate or lock the last active Admin.",
                "danger",
            )
            return redirect_to_users()

    user.account_status = new_status

    try:
        db.session.commit()

        flash(
            "Account status updated successfully.",
            "success",
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "The account status violates a database constraint.",
            "danger",
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while updating account status."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )

    return redirect_to_users()


# --------------------------------------------------
# Delete User
# POST /users/<user_id>/delete
# --------------------------------------------------

@admin.route(
    "/users/<int:user_id>/delete",
    methods=["POST"],
)
@roles_required("Admin")
def delete_user(user_id):

    user = db.session.get(User, user_id)

    if user is None:
        flash("User not found.", "danger")
        return redirect_to_users()

    if user.user_id == current_user.user_id:
        flash(
            "You cannot delete your own account.",
            "danger",
        )
        return redirect_to_users()

    # Prevent deleting the last active Admin.
    if (
        user.account_status == "active"
        and user.role.role_name == "Admin"
    ):
        if is_last_active_admin(user):
            db.session.rollback()

            flash(
                "You cannot delete the last active Admin.",
                "danger",
            )
            return redirect_to_users()

    has_readings = (
        EnergyReading.query
        .filter_by(recorded_by=user.user_id)
        .first()
    )

    has_maintenance = (
        Maintenance.query
        .filter_by(technician_id=user.user_id)
        .first()
    )

    if has_readings or has_maintenance:
        db.session.rollback()

        flash(
            "This user has energy or maintenance records. "
            "Deactivate the account instead of deleting it.",
            "warning",
        )
        return redirect_to_users()

    try:
        db.session.delete(user)
        db.session.commit()

        flash(
            "User deleted successfully.",
            "success",
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "This user is referenced by other records and cannot be deleted.",
            "warning",
        )

    except SQLAlchemyError:
        db.session.rollback()

        logger.exception(
            "Database error while deleting user."
        )

        return (
            "A database error occurred. Please try again later.",
            500,
        )

    return redirect_to_users()
