import time

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from config import DEFAULT_ADMIN_PASSWORD
from extensions import db
from forms import LoginForm, PasswordForm, RegisterForm
from models import Parent, User
from routes.helpers import check_post, done

bp = Blueprint("auth", __name__)
ROLES = ("admin", "teacher", "student", "parent")

# Simple brute-force protection (kept in memory; resets when the server restarts).
failed_logins = {}
MAX_ATTEMPTS, LOCK_SECONDS = 5, 300


@bp.route("/login")
def choose():
    return render_template("auth/choose.html", roles=ROLES)


@bp.route("/login/<role>", methods=["GET", "POST"])
def login(role):
    if role not in ROLES:
        abort(404)
    if current_user.is_authenticated:
        return redirect(url_for(f"{current_user.role}.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data.strip().lower()
        key = (request.remote_addr, username)
        recent = [t for t in failed_logins.get(key, []) if time.time() - t < LOCK_SECONDS]
        if len(recent) >= MAX_ATTEMPTS:
            flash("Too many failed attempts. Try again in 5 minutes.", "danger")
        else:
            user = User.query.filter_by(username=username, role=role).first()
            if user and user.active and user.check_password(form.password.data):
                failed_logins.pop(key, None)
                session.clear()
                session.permanent = True
                login_user(user)
                if form.password.data == DEFAULT_ADMIN_PASSWORD:
                    session["must_change_password"] = True
                # Always go to the role's own dashboard (no open redirects).
                return redirect(url_for(f"{role}.dashboard"))
            failed_logins[key] = recent + [time.time()]
            flash("Invalid username or password, or the account is not yet active.", "danger")
    return render_template("auth/form.html", title=f"{role.title()} login", form=form, role=role)


@bp.route("/register", methods=["GET", "POST"])
def register():
    """Parents may request an account. It stays inactive until the admin approves it."""
    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data.strip().lower()
        if User.query.filter_by(username=username).first():
            flash("That username is taken.", "danger")
        else:
            user = User(username=username, full_name=form.full_name.data.strip(),
                        email=form.email.data.strip(), phone=form.phone.data.strip(),
                        role="parent", active=False)
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.flush()
            db.session.add(Parent(user_id=user.id))
            db.session.commit()
            return done("Request received. You can sign in after the school approves your account.",
                        "auth.choose")
    return render_template("auth/form.html", title="Parent registration", form=form)


@bp.route("/password", methods=["GET", "POST"])
@login_required
def password():
    form = PasswordForm()
    if form.validate_on_submit():
        if form.password.data == DEFAULT_ADMIN_PASSWORD:
            flash("Choose a password other than the default one.", "danger")
        elif current_user.check_password(form.current.data):
            current_user.set_password(form.password.data)
            db.session.commit()
            session.pop("must_change_password", None)
            return done("Password changed.", f"{current_user.role}.dashboard")
        else:
            flash("Your current password is wrong.", "danger")
    return render_template("auth/form.html", title="Change password", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    check_post()
    logout_user()
    session.clear()
    return done("You have signed out.", "public.home", "info")
