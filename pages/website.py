"""
THE WEBSITE : JOINS ALL PAGES
=============================
What it does : Starts the website. For each request it opens the database, makes one
               Services object and gives it to the page as g.services.
Logic used   : Services, Database, prepare_sample_data()

OOP concepts on this page
-------------------------
Composition : one Services object brings its own auth, catalog and bookings parts
Inheritance : the error pages catch NotFoundError and PermissionDenied first, and then
              the parent CinemaError for all the others
"""
import os
import secrets
import threading
from datetime import date, datetime, timedelta, timezone

from flask import Flask, Response, flash, g, redirect, request, send_from_directory, url_for
from jinja2 import DictLoader
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

import cinema_management_system as cinema
from cinema_management_system import (MAX_SEATS_PER_BOOKING, POSTER_DIR, CinemaError, Database, NotFoundError,
                                      PermissionDenied, Services, format_date, format_time, money)

from . import security
# Loading a page file adds its addresses to the website.
from . import (admin_bookings_page, admin_halls_page, admin_movies_page, admin_overview_page,  # noqa: F401
               admin_seats_page, admin_shows_page, home_page, login_page, movies_page, my_bookings_page,
               payment_page, seats_page, showtimes_page, ticket_page)
from .admin_layout import ADMIN_BASE_HTML
from .layout import BASE_HTML, ERROR_HTML, PIECES_HTML, admin_pages, customer_pages, login_pages, show_page

# ---------- settings ----------
PAKISTAN = timezone(timedelta(hours=5))     # a server usually runs on UTC
LOCAL_ADMIN_PASSWORD = "admin123"           # only for running on your own computer


def pakistan_now() -> datetime:
    """The local time of the cinema, in the plain form that the services use."""
    return datetime.now(PAKISTAN).replace(tzinfo=None)


def load_settings() -> dict:
    """Read the settings. On a Render server both secrets must be set, or the app refuses to start."""
    online = bool(os.environ.get("RENDER"))
    secret_key, admin_password = os.environ.get("SECRET_KEY"), os.environ.get("ADMIN_PASSWORD")
    if online and not (secret_key and admin_password):
        raise RuntimeError("Set SECRET_KEY and ADMIN_PASSWORD in the Render environment settings.")
    return {
        "SECRET_KEY": secret_key or secrets.token_hex(32),
        "ADMIN_PASSWORD": admin_password or LOCAL_ADMIN_PASSWORD,
        "DATABASE": os.environ.get("CINEMA_DB", str(cinema.DATABASE_PATH)),
        "CLOCK": pakistan_now,
        "BEHIND_CLOUDFLARE": online,        # only then can its header be trusted
        "SESSION_COOKIE_SECURE": online,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "MAX_CONTENT_LENGTH": 64 * 1024,
    }


# ---------- the website ----------
YEAR_OF_SECONDS = 31_536_000


class SampleData:
    """Fills a new database, and adds new sample shows once all the old ones have passed."""

    def __init__(self, admin_password: str) -> None:
        cinema.ADMIN_LOGIN = (cinema.ADMIN_LOGIN[0], admin_password)
        self._checked_on: date | None = None
        self._lock = threading.Lock()

    def check(self, db: Database, services: Services) -> None:
        """Runs once a day, because a server may stay on for weeks."""
        with self._lock:
            today = services.clock().date()
            if self._checked_on != today:
                cinema.prepare_sample_data(db, services)
                self._checked_on = today


def create_app(changes: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update({**load_settings(), **(changes or {})})
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    app.extensions["login_limiter"] = security.LoginLimiter()
    app.jinja_env.filters.update(money=money, day=format_date, clock=format_time)
    app.jinja_env.globals["MAX_SEATS"] = MAX_SEATS_PER_BOOKING
    # These pieces can be used inside the HTML of every page.
    app.jinja_loader = DictLoader({"base.html": BASE_HTML, "macros.html": PIECES_HTML, "admin/layout.html": ADMIN_BASE_HTML})
    security.protect(app)
    _connect_database(app)
    _add_common_routes(app)
    _add_error_pages(app)
    for group in (customer_pages, login_pages, admin_pages):
        app.register_blueprint(group)
    return app


def _connect_database(app: Flask) -> None:
    sample_data = SampleData(app.config["ADMIN_PASSWORD"])

    def open_services() -> tuple[Database, Services]:
        db = Database(app.config["DATABASE"])
        return db, Services(db, app.config["CLOCK"])

    db, services = open_services()          # fill the database before the first visitor comes
    try:
        sample_data.check(db, services)
    finally:
        db.close()

    @app.before_request
    def open_database() -> None:
        g.user = None
        if request.endpoint in ("static", "poster", "health"):
            return
        g.db, g.services = open_services()
        sample_data.check(g.db, g.services)
        g.user = security.signed_in_user(g.db)

    @app.teardown_appcontext
    def close_database(_error: BaseException | None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()


def _add_common_routes(app: Flask) -> None:
    @app.get("/healthz")
    def health() -> str:
        return "ok"

    @app.get("/posters/<path:name>")
    def poster(name: str) -> Response:
        return send_from_directory(POSTER_DIR, name, max_age=YEAR_OF_SECONDS)


def _add_error_pages(app: Flask) -> None:
    def page(title: str, message: str, code: int) -> tuple[str, int]:
        return show_page(ERROR_HTML, title=title, message=message), code

    @app.errorhandler(NotFoundError)
    def not_found(error: NotFoundError) -> tuple[str, int]:
        return page("Not found", str(error), 404)

    @app.errorhandler(PermissionDenied)
    def denied(error: PermissionDenied) -> tuple[str, int]:
        return page("Not allowed", str(error), 403)

    @app.errorhandler(CinemaError)
    def expected(error: CinemaError) -> Response:
        flash(str(error), "error")
        return redirect(url_for("customer.home"))

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException) -> tuple[str, int]:
        message = "This page does not exist." if error.code == 404 else error.description
        return page(error.name, message, error.code)

    @app.errorhandler(Exception)
    def unexpected(error: Exception) -> tuple[str, int]:
        app.logger.exception("Unexpected error on %s", request.path, exc_info=error)
        return page("Something went wrong", "Please try again in a moment.", 500)


def start_website() -> None:
    print("Open http://127.0.0.1:8000 in the browser. Press Ctrl + C here to stop.")
    create_app().run(port=8000)
