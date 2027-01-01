"""
PAGE 8 : SIGN IN, CREATE ACCOUNT, SIGN OUT
==========================================
Address      : /login, /signup, /logout
What it does : Opens and closes an account session.
Logic used   : AuthService.log_in(), sign_up()

OOP concepts on this page
-------------------------
Encapsulation      : only AuthService checks a password. The page never sees the saved one.
Class / Object     : log_in() returns one User object
Exception handling : "The username or password is wrong" is a ValidationError
"""
import sqlite3
from typing import Any

from flask import current_app, flash, g, redirect, request, session, url_for

from cinema_management_system import ValidationError

from .layout import login_pages, show_page
from .security import sign_in

# -----------------------------------------------------------------------------
# THE HTML: sign in
# -----------------------------------------------------------------------------
LOGIN_HTML = """
{% extends "base.html" %}{% from "macros.html" import token with context %}
{% block title %}Sign in{% endblock %}
{% block content %}
<section class="panel narrow">
  <h1>Sign in</h1>
  <form method="post">{{ token() }}
    <label for="username">Username</label><input id="username" name="username" value="{{ username }}" autocomplete="username" maxlength="40" required>
    <label for="password">Password</label><input id="password" name="password" type="password" autocomplete="current-password" maxlength="200" required>
    <button class="button wide">Sign in</button>
  </form>
  <p>New here? <a href="{{ url_for('auth.signup') }}">Create an account</a></p>
  <p class="hint">To look around, use the demo customer: ali, password cinema123.</p>
</section>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE HTML: create account
# -----------------------------------------------------------------------------
SIGNUP_HTML = """
{% extends "base.html" %}{% from "macros.html" import token with context %}
{% block title %}Create account{% endblock %}
{% block content %}
<section class="panel narrow">
  <h1>Create account</h1>
  <form method="post">{{ token() }}
    <label for="full_name">Full name</label><input id="full_name" name="full_name" value="{{ form.full_name }}" autocomplete="name" maxlength="40" required>
    <label for="username">Username</label><input id="username" name="username" value="{{ form.username }}" autocomplete="username" maxlength="20" required>
    <label for="password">Password, at least 8 characters</label><input id="password" name="password" type="password" autocomplete="new-password" minlength="8" maxlength="200" required>
    <button class="button wide">Create account</button>
  </form>
  <p>Already have an account? <a href="{{ url_for('auth.login') }}">Sign in</a></p>
</section>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: one for each address
# -----------------------------------------------------------------------------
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


@login_pages.route("/login", methods=["GET", "POST"])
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
    return show_page(LOGIN_HTML, username=username)


@login_pages.route("/signup", methods=["GET", "POST"])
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
    return show_page(SIGNUP_HTML, form=form)


@login_pages.post("/logout")
def logout() -> Any:
    session.clear()
    return redirect(url_for("customer.home"))
