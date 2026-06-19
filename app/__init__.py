"""
app/__init__.py
Application factory for EcoWatch AI.
"""
import os
from flask import Flask, render_template
from flask_login import current_user

from config import Config
from extensions import db, login_manager


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Ensure the upload folder exists
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Bind extensions
    db.init_app(app)
    login_manager.init_app(app)

    # Import models so SQLAlchemy is aware of them
    from app import models  # noqa: F401

    # Register blueprints
    from app.routes import register_blueprints
    register_blueprints(app)

    # Make unread notification count available to every template
    @app.context_processor
    def inject_notifications():
        count = 0
        if current_user.is_authenticated:
            from app.services.notifications import unread_count
            try:
                count = unread_count(current_user.id)
            except Exception:
                count = 0
        return {"unread_notifications": count}

    # Error handlers
    @app.errorhandler(403)
    def forbidden(e):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    # CLI helper: create tables from the ORM (handy when not using the .sql files)
    @app.cli.command("init-db")
    def init_db():
        """Create all tables from SQLAlchemy models."""
        db.create_all()
        print("Database tables created.")
        
    @app.route("/")
    def home():
        return "EcoWatch AI is running successfully."

    return app
