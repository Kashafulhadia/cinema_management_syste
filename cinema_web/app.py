"""Creates the web app.

On your computer:  python -m cinema_web.app
On Render:         gunicorn "cinema_web.app:create_app()"
"""
import threading
from datetime import date

from flask import Flask, Response, flash, g, redirect, render_template, request, send_from_directory, url_for
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from .settings import load_settings     # first: it makes the cinema package importable

from cinema import seed
from cinema.config import MAX_SEATS_PER_BOOKING, POSTER_DIR
from cinema.database import Database
from cinema.errors import CinemaError, NotFoundError, PermissionDenied
from cinema.models import format_date, format_time, money
from cinema.services import Services

from . import admin_pages, auth_pages, customer_pages, security

YEAR_OF_SECONDS = 31_536_000


class SampleData:
    """Fills a new database, and adds new sample shows once all the old ones have passed."""

    def __init__(self, admin_password: str) -> None:
        seed.ADMIN_LOGIN = (seed.ADMIN_LOGIN[0], admin_password)
        self._checked_on: date | None = None
        self._lock = threading.Lock()

    def check(self, db: Database, services: Services) -> None:
        """Runs once a day, because a server may stay on for weeks."""
        with self._lock:
            today = services.clock().date()
            if self._checked_on != today:
                seed.prepare_sample_data(db, services)
                self._checked_on = today


def create_app(changes: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update({**load_settings(), **(changes or {})})
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    app.extensions["login_limiter"] = security.LoginLimiter()
    app.jinja_env.filters.update(money=money, day=format_date, clock=format_time)
    app.jinja_env.globals["MAX_SEATS"] = MAX_SEATS_PER_BOOKING
    security.protect(app)
    _connect_database(app)
    _add_common_routes(app)
    _add_error_pages(app)
    for module in (customer_pages, auth_pages, admin_pages):
        app.register_blueprint(module.pages)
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
        return render_template("error.html", title=title, message=message), code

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


if __name__ == "__main__":
    create_app().run(port=8000)
