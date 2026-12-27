import getpass
import os
import sqlite3

import click
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_login import current_user
from flask_wtf.csrf import CSRFError
from sqlalchemy import event
from sqlalchemy.engine import Engine

from config import DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME, Config
from extensions import csrf, db, login_manager
from models import SchoolClass, SiteSetting, User
from routes import register_blueprints


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(connection, record):
    if isinstance(connection, sqlite3.Connection):
        connection.execute("PRAGMA foreign_keys=ON")


@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id))
    return user if user and user.active else None


def create_default_admin(app):
    """On a new installation only (never in production), add the first administrator."""
    if os.environ.get("APP_ENV") == "production":
        return
    with app.app_context():
        if User.query.filter_by(role="admin").first() or User.query.filter_by(username=DEFAULT_ADMIN_USERNAME).first():
            return
        user = User(username=DEFAULT_ADMIN_USERNAME, full_name="Administrator",
                    email="admin@example.com", role="admin")
        user.set_password(DEFAULT_ADMIN_PASSWORD)
        db.session.add(user)
        db.session.commit()
        print(f"Default admin created: {DEFAULT_ADMIN_USERNAME} / {DEFAULT_ADMIN_PASSWORD}")


def create_app(config=Config):
    app = Flask(__name__)
    app.config.from_object(config)
    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.choose"
    login_manager.login_message_category = "warning"
    register_blueprints(app)

    with app.app_context():
        db.create_all()
        SchoolClass.create_defaults()

    @app.before_request
    def require_new_password():
        allowed = ("auth.password", "auth.logout", "static")
        if session.get("must_change_password") and request.endpoint not in allowed:
            flash("Change the default password to continue.", "warning")
            return redirect(url_for("auth.password"))

    @app.context_processor
    def inject_school():
        return {"school": SiteSetting.all_values()}

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        if current_user.is_authenticated:
            response.headers["Cache-Control"] = "no-store"
        return response

    def error_page(code, message):
        return render_template("error.html", code=code, message=message), code

    app.register_error_handler(403, lambda e: error_page(403, "You do not have permission to view this page."))
    app.register_error_handler(404, lambda e: error_page(404, "That page was not found."))
    app.register_error_handler(413, lambda e: error_page(413, "The file is too large (maximum 3 MB)."))
    app.register_error_handler(CSRFError, lambda e: error_page(400, "Your form expired. Go back, reload and try again."))

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    @click.option("--name", prompt="Full name")
    @click.option("--email", prompt=True)
    def create_admin(username, name, email):
        """Create an administrator account."""
        password = getpass.getpass("Password (min 8 characters): ")
        if len(password) < 8 or password != getpass.getpass("Repeat password: "):
            raise click.ClickException("Passwords must match and have at least 8 characters.")
        username = username.strip().lower()
        if User.query.filter_by(username=username).first():
            raise click.ClickException("That username already exists.")
        user = User(username=username, full_name=name, email=email, role="admin")
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo("Administrator created.")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Add demo accounts for trying the site. Never use on a live server."""
        from seed import seed
        seed()

    return app

# Create Flask application instance for Vercel
app = create_app()

if __name__ == "__main__":
    create_default_admin(app)
    app.run(debug=False)

