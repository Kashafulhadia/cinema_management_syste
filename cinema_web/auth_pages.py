"""Signing in, creating an account and signing out."""
import sqlite3
from typing import Any

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for

from cinema.logic import ValidationError

from .security import sign_in

pages = Blueprint("auth", __name__)


def _visitor_address() -> str:
    """Render's network (Cloudflare) puts the real address of the visitor in this header."""
    header = request.headers.get("CF-Connecting-IP") if current_app.config["BEHIND_CLOUDFLARE"] else None
    return header or request.remote_addr or ""


def _after_sign_in(user: Any) -> Any:
    """Go back to the seats that were chosen before signing in, if there are any."""
    sign_in(g.db, user)
    resume = session.pop("resume", None)
    if resume:
        return redirect(url_for("customer.payment", show_id=resume["show_id"], seats=resume["seats"]))
    return redirect(url_for("admin.overview" if user.is_admin else "customer.home"))


@pages.route("/login", methods=["GET", "POST"])
def login() -> Any:
    username = request.form.get("username", "")
    if request.method == "POST":
        limiter = current_app.extensions["login_limiter"]
        key = (username.strip().lower()[:40], _visitor_address())
        if limiter.is_blocked(key):
            flash("Too many wrong passwords. Try again in 15 minutes.", "error")
        else:
            try:
                user = g.services.auth.log_in(username, request.form.get("password", ""))
            except ValidationError as error:
                limiter.failed(key)
                flash(str(error), "error")
            else:
                limiter.succeeded(key)
                return _after_sign_in(user)
    return render_template("login.html", username=username)


@pages.route("/signup", methods=["GET", "POST"])
def signup() -> Any:
    form = {key: request.form.get(key, "") for key in ("full_name", "username", "password")}
    if request.method == "POST":
        try:
            user = g.services.auth.sign_up(form["full_name"], form["username"], form["password"])
        except ValidationError as error:
            flash(str(error), "error")
        except sqlite3.IntegrityError:          # two sign-ups with the same name at the same moment
            flash("This username is taken. Try another one.", "error")
        else:
            flash(f"Welcome, {user.full_name}. Your account is ready.", "success")
            return _after_sign_in(user)
    return render_template("signup.html", form=form)


@pages.post("/logout")
def logout() -> Any:
    session.clear()
    return redirect(url_for("customer.home"))
