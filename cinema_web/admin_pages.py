"""The admin pages. AdminService checks the user again, so a customer can never use them."""
from collections.abc import Callable
from typing import Any

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from cinema.config import CERTIFICATES, GENRES
from cinema.errors import NotFoundError, ValidationError

from .seat_rows import seat_rows
from .security import login_required

pages = Blueprint("admin", __name__, url_prefix="/admin")


@pages.before_request
@login_required
def only_for_admins() -> None:
    g.admin = g.services.admin_for(g.user)      # raises PermissionDenied for a customer


def _find(items: list, item_id: int | None, message: str) -> Any:
    if item_id is None:
        return None
    for item in items:
        if item.id == item_id:
            return item
    raise NotFoundError(message)


def _read(fields: tuple) -> dict[str, str]:
    return {field[0]: request.form.get(field[0], "") for field in fields}


def _edit(title: str, fields: tuple, values: dict, back: str, save: Callable[[dict], object]) -> Any:
    """Show a form, or save it. Each field is (name, label, input type, options)."""
    if request.method == "POST":
        values = _read(fields)
        try:
            save(values)
        except ValidationError as error:
            flash(str(error), "error")
        else:
            flash("Saved.", "success")
            return redirect(url_for(back))
    return render_template("admin/form.html", title=title, fields=fields, values=values, back=url_for(back))


def _try(action: Callable[[], str], back: str, **values: Any) -> Any:
    """Run an action and show its message, or the reason why it is not allowed."""
    try:
        flash(action(), "success")
    except ValidationError as error:
        flash(str(error), "error")
    return redirect(url_for(back, **values))


@pages.get("/")
def overview() -> str:
    catalog = g.services.catalog
    shows = catalog.upcoming_shows()[:8]
    return render_template("admin/overview.html", numbers=g.admin.summary(), shows=shows,
                           booked={show.id: len(catalog.booked_seats(show.id)) for show in shows})


# ---------- movies ----------
@pages.get("/movies")
def movies() -> str:
    return render_template("admin/movies.html", movies=g.services.catalog.movies())


@pages.route("/movies/new", methods=["GET", "POST"], defaults={"movie_id": None})
@pages.route("/movies/<int:movie_id>", methods=["GET", "POST"])
def edit_movie(movie_id: int | None) -> Any:
    catalog = g.services.catalog
    movie = _find(catalog.movies(), movie_id, "This movie no longer exists.")
    posters = (("", "No poster"), *((name, name) for name in catalog.poster_files()))
    fields = (("title", "Title", "text", None), ("description", "Description", "textarea", None),
              ("genre", "Genre", "select", [(genre, genre) for genre in GENRES]),
              ("duration", "Duration in minutes", "number", None),
              ("certificate", "Age rating", "select", [(name, name) for name in CERTIFICATES]),
              ("score", "Rating out of 10", "text", None),
              ("release_date", "Release date, only if the movie is not out yet", "date", None),
              ("poster", "Poster", "select", posters))
    values = {field[0]: getattr(movie, field[0]) for field in fields} if movie else {}
    return _edit("Edit movie" if movie else "Add movie", fields, values, "admin.movies",
                 lambda form: g.admin.save_movie(form, movie_id))


@pages.post("/movies/<int:movie_id>/delete")
def delete_movie(movie_id: int) -> Any:
    def action() -> str:
        g.admin.delete_movie(movie_id)
        return "Movie deleted."
    return _try(action, "admin.movies")


# ---------- halls ----------
@pages.get("/halls")
def halls() -> str:
    return render_template("admin/halls.html", halls=g.services.catalog.halls())


@pages.route("/halls/new", methods=["GET", "POST"], defaults={"hall_id": None})
@pages.route("/halls/<int:hall_id>", methods=["GET", "POST"])
def edit_hall(hall_id: int | None) -> Any:
    hall = _find(g.services.catalog.halls(), hall_id, "This hall no longer exists.")
    fields = (("name", "Hall name", "text", None), ("rows", "Rows (1 to 26)", "number", None),
              ("cols", "Seats per row (1 to 20)", "number", None),
              ("vip_rows", "VIP rows at the back", "number", None))
    values = {field[0]: getattr(hall, field[0]) for field in fields} if hall else {}
    return _edit("Edit hall" if hall else "Add hall", fields, values, "admin.halls",
                 lambda form: g.admin.save_hall(form, hall_id))


@pages.post("/halls/<int:hall_id>/delete")
def delete_hall(hall_id: int) -> Any:
    def action() -> str:
        g.admin.delete_hall(hall_id)
        return "Hall deleted."
    return _try(action, "admin.halls")


# ---------- shows ----------
@pages.get("/shows")
def shows() -> str:
    catalog = g.services.catalog
    upcoming = catalog.upcoming_shows()
    return render_template("admin/shows.html", shows=upcoming,
                           booked={show.id: len(catalog.booked_seats(show.id)) for show in upcoming})


@pages.route("/shows/new", methods=["GET", "POST"], defaults={"show_id": None})
@pages.route("/shows/<int:show_id>", methods=["GET", "POST"])
def edit_show(show_id: int | None) -> Any:
    catalog = g.services.catalog
    show = _find(catalog.upcoming_shows(), show_id, "This show is over or was cancelled.")
    fields = (("movie_id", "Movie", "select", [(str(m.id), m.title) for m in catalog.movies()]),
              ("hall_id", "Hall", "select", [(str(h.id), h.name) for h in catalog.halls()]),
              ("date", "Date", "date", None), ("time", "Start time", "time", None),
              ("price", "Ticket price in rupees", "number", None))
    values = {"movie_id": str(show.movie.id), "hall_id": str(show.hall.id), "date": f"{show.starts_at:%Y-%m-%d}",
              "time": f"{show.starts_at:%H:%M}", "price": show.price} if show else {}

    def save(form: dict[str, str]) -> None:
        ids = {key: int(form[key]) if form[key].isdecimal() else 0 for key in ("movie_id", "hall_id")}
        g.admin.save_show({**form, **ids}, show_id)

    return _edit("Edit show" if show else "Add show", fields, values, "admin.shows", save)


@pages.post("/shows/<int:show_id>/cancel")
def cancel_show(show_id: int) -> Any:
    return _try(lambda: f"Show cancelled. Bookings refunded: {g.admin.cancel_show(show_id)}.", "admin.shows")


# ---------- bookings and seats ----------
@pages.get("/bookings")
def bookings() -> str:
    return render_template("admin/bookings.html", bookings=g.admin.all_bookings(),
                           can_cancel=g.services.bookings.can_cancel)


@pages.get("/shows/<int:show_id>/seats")
def seats(show_id: int) -> str:
    show = _find(g.services.catalog.upcoming_shows(), show_id, "This show is over or was cancelled.")
    return render_template("admin/seats.html", show=show, rows=seat_rows(g.services.catalog, show))


@pages.post("/shows/<int:show_id>/seats")
def toggle_seat(show_id: int) -> Any:
    seat = request.form.get("seat", "")
    return _try(lambda: f"Seat {seat} is now {'closed' if g.admin.toggle_seat(show_id, seat) else 'open'}.",
                "admin.seats", show_id=show_id)
