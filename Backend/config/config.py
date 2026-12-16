
import os
from dotenv import load_dotenv
from sqlalchemy.engine import URL
load_dotenv()


def get_required_env(name):
    value = os.getenv(name)

    if not value:
        raise RuntimeError(
            f"Missing required environment variable: {name}"
        )

    return value


def build_database_uri(database_name):
    db_user = get_required_env("DB_USER")
    db_password = get_required_env("DB_PASSWORD")
    db_host = get_required_env("DB_HOST")
    db_port = get_required_env("DB_PORT")

    if not database_name:
        raise RuntimeError("Database name is not configured.")

    try:
        db_port = int(db_port)
    except ValueError:
        raise RuntimeError("DB_PORT must be a valid number.")

    return URL.create(
        drivername="postgresql+psycopg2",
        username=db_user,
        password=db_password,
        host=db_host,
        port=db_port,
        database=database_name
    )

class Config:
    SECRET_KEY = get_required_env("SECRET_KEY")

    DEBUG = False
    TESTING = False

    SQLALCHEMY_DATABASE_URI = build_database_uri(
        get_required_env("DB_NAME")
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False


class TestConfig(Config):
    TESTING = True

    SQLALCHEMY_DATABASE_URI = build_database_uri(
        "ciu_renewable_energy_test"
    )