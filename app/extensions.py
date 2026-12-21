"""Flask extension instances, initialised in create_app()."""

from authlib.integrations.flask_client import OAuth
from flask import current_app
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect
from sqlalchemy import MetaData

# Stable constraint names so migrations are deterministic on SQLite and Postgres.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

db = SQLAlchemy(metadata=MetaData(naming_convention=NAMING_CONVENTION))
migrate = Migrate()
csrf = CSRFProtect()

GOOGLE_DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"
GOOGLE_CLIENT_KEY = "google_oauth_client"


def init_oauth(app) -> None:
    """Register the Google OIDC client for this app (research R2).

    A fresh OAuth registry per app avoids Authlib caching a client across app instances.
    """
    oauth = OAuth(app)
    app.extensions[GOOGLE_CLIENT_KEY] = oauth.register(
        name="google",
        client_id=app.config["GOOGLE_CLIENT_ID"],
        client_secret=app.config["GOOGLE_CLIENT_SECRET"],
        server_metadata_url=GOOGLE_DISCOVERY_URL,
        client_kwargs={"scope": "openid email profile"},
    )


def google_client():
    """The Google OAuth client registered for the current app."""
    return current_app.extensions[GOOGLE_CLIENT_KEY]
