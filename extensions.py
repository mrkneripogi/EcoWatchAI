"""
extensions.py
Holds Flask extension instances so they can be imported anywhere without
creating circular imports. They are bound to the app inside create_app().
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "warning"
