"""
SHARED BY ALL PAGES : SAFETY
============================
What it does : Remembers who is signed in, protects the forms from other websites and
               stops someone who tries many passwords.

OOP concepts on this page
-------------------------
Encapsulation  : LoginLimiter keeps its counts in self._failures. Other code can only use
                 is_blocked(), failed() and succeeded().
Class / Object : the website makes one LoginLimiter object
"""
import hashlib
import hmac
import secrets
import threading
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import Flask, Response, abort, flash, g, redirect, request, session, url_for

from cinema_management_system import Database, User

MAX_FAILED_LOGINS = 8
FAILED_LOGIN_WINDOW = 15 * 60       # seconds
CONTENT_POLICY = ("default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
                  "font-src https://fonts.gstatic.com; frame-ancestors 'none'; "
                  "base-uri 'none'; form-action 'self'; object-src 'none'")


def _login_key(stored_password: str) -> str:
    """Ties a session to one account row, so an old cookie is useless after the database is reset."""
    return hashlib.sha256(stored_password.encode()).hexdigest()


def sign_in(db: Database, user: User) -> None:
    resume = session.get("resume")
    session.clear()
    session["username"] = user.username
    session["login_key"] = _login_key(db.find_login(user.username)[1])
    if resume:
        session["resume"] = resume


def signed_in_user(db: Database) -> User | None:
    found = db.find_login(session.get("username", ""))
    if found and hmac.compare_digest(session.get("login_key", ""), _login_key(found[1])):
        return found[0]
    return None


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(view)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if g.user is None:
            flash("Sign in to continue.", "info")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapper


def form_token() -> str:
    """The hidden value in every form. Another website cannot know it."""
    if "form_token" not in session:
        session["form_token"] = secrets.token_urlsafe(24)
    return session["form_token"]


def _check_form_token() -> None:
    if request.method == "POST":
        expected, sent = session.get("form_token", ""), request.form.get("form_token", "")
        if not expected or not hmac.compare_digest(expected.encode(), sent.encode()):
            abort(400, "This form has expired. Go back, reload the page and try again.")


def _add_headers(response: Response) -> Response:
    response.headers["Content-Security-Policy"] = CONTENT_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


def protect(app: Flask) -> None:
    app.before_request(_check_form_token)
    app.after_request(_add_headers)
    app.jinja_env.globals["form_token"] = form_token


class LoginLimiter:
    """Counts wrong passwords in memory. Too many in a short time block that name for a while."""

    def __init__(self) -> None:
        self._failures: dict[tuple[str, str], list[float]] = {}
        self._lock = threading.Lock()

    def is_blocked(self, key: tuple[str, str]) -> bool:
        with self._lock:
            self._forget_old()
            return len(self._failures.get(key, [])) >= MAX_FAILED_LOGINS

    def failed(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures.setdefault(key, []).append(time.monotonic())

    def succeeded(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def _forget_old(self) -> None:
        oldest = time.monotonic() - FAILED_LOGIN_WINDOW
        recent = {key: [t for t in times if t > oldest] for key, times in self._failures.items()}
        self._failures = {key: times for key, times in recent.items() if times}
