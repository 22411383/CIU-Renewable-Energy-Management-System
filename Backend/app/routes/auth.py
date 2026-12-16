
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
)
from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user,
)
from werkzeug.security import check_password_hash
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from app.models import User


auth = Blueprint("auth", __name__)

# Rate limiting extension.
# The extension will be initialized by the application factory.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
    storage_uri="memory://",
)


@auth.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
@limiter.limit("20 per hour", methods=["POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        password = request.form.get(
            "password",
            ""
        )

        user = User.query.filter_by(
            email=email
        ).first()

        if (
            user
            and user.is_active
            and check_password_hash(
                user.password_hash,
                password,
            )
        ):

            login_user(
                user,
                remember=False,
                fresh=True,
            )

            flash(
                "Login successful.",
                "success",
            )

            return redirect(
                url_for("dashboard.index")
            )

        # Keep the same message for invalid credentials
        # and inactive accounts to avoid revealing account status.
        flash(
            "Invalid email or password.",
            "danger",
        )

    return render_template("login.html")


@auth.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_user()

    flash(
        "You have been logged out successfully.",
        "success",
    )

    return redirect(
        url_for("auth.login")
    )
