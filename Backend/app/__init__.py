from flask import Flask, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect

from config.config import Config, TestConfig

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


@login_manager.user_loader
def load_user(user_id):
    from app.models import User

    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return None

    user = db.session.get(User, user_id)

    # Reject inactive or locked accounts.
    if user is None or not user.is_active:
        return None

    return user


def create_app(config_class=Config):
    app = Flask(__name__)

    app.config.from_object(config_class)

    # Initialize database
    db.init_app(app)

    # Initialize Flask-Login
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"

    # Enable CSRF protection globally
    csrf.init_app(app)

    # Root Route
    @app.route("/")
    def home():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard.index"))

        return redirect(url_for("auth.login"))

    # Import blueprints and Rate Limiter
    from app.routes.auth import auth, limiter
    from app.routes.dashboard import dashboard
    from app.routes.admin import admin
    from app.routes.energy_systems import energy_systems
    from app.routes.energy_sites import energy_sites
    from app.routes.assets import assets
    from app.routes.maintenance import maintenance
    from app.routes.alerts import alerts
    from app.routes.energy_readings import energy_readings
    from app.routes.energy_targets import energy_targets
    from app.routes.reports import reports

    # Initialize Flask-Limiter
    limiter.init_app(app)

    # Register blueprints
    app.register_blueprint(auth)
    app.register_blueprint(dashboard)
    app.register_blueprint(admin)
    app.register_blueprint(energy_systems)
    app.register_blueprint(energy_sites)
    app.register_blueprint(assets)
    app.register_blueprint(maintenance)
    app.register_blueprint(alerts)
    app.register_blueprint(energy_readings)
    app.register_blueprint(energy_targets)
    app.register_blueprint(reports)

    return app