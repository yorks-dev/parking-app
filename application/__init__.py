from flask import Flask
from .config import LocalDevelopmentConfig
from .extensions import db, login_manager

import os


def create_app():
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    if os.getenv("ENV", "development") == "production":
        raise Exception("Prod Not Setup")
    else:
        print("Starting local development")
        app.config.from_object(LocalDevelopmentConfig)
        db.init_app(app)  # Setup db
        login_manager.init_app(app)  # setup login manager
        login_manager.login_view = "login"  # type: ignore

        app.app_context().push()  # push context

        from application import controllers  # Import inside context

        return app
