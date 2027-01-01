"""
PAGE 12 : ADMIN: SHOWS
======================
Address      : /admin/shows, /admin/shows/new, /admin/shows/<id>
What it does : Adds, edits and cancels shows. A cancelled show gives everyone a full refund.
Logic used   : AdminService.save_show(), cancel_show()

OOP concepts on this page
-------------------------
Aggregation        : a new Show is made by choosing a Movie and a Hall that already exist
Exception handling : "Gold is busy with ..." when two shows overlap
"""
from typing import Any

from flask import g

from .admin_layout import edit, find, try_action
from .layout import admin_pages, show_page

# -----------------------------------------------------------------------------
# THE HTML: the table of shows
# -----------------------------------------------------------------------------
ADMIN_SHOWS_HTML = """
{% extends "admin/layout.html" %}{% from "macros.html" import token with context %}{% block title %}Admin shows{% endblock %}
{% block admin %}
<div class="head"><h1>Shows</h1><a class="button" href="{{ url_for('admin.edit_show') }}">Add show</a></div>
<p class="muted">A show that was ever booked cannot be edited, only cancelled.</p>
<div class="table"><table><thead><tr><th>Movie</th><th>Date and time</th><th>Hall</th><th>Price</th><th>Booked</th><th><span class="hidden">Actions</span></th></tr></thead>
<tbody>{% for s in shows %}<tr><td><strong>{{ s.movie.title }}</strong></td><td>{{ s.starts_at|day }}<br>{{ s.starts_at|clock }}</td><td>{{ s.hall.name }}</td><td>{{ s.price|money }}</td><td>{{ booked[s.id] }}/{{ s.hall.seats|length }}</td>
<td class="buttons"><a class="button plain small" href="{{ url_for('admin.seats', show_id=s.id) }}">Seats</a> <a class="button plain small" href="{{ url_for('admin.edit_show', show_id=s.id) }}">Edit</a> <form method="post" action="{{ url_for('admin.cancel_show', show_id=s.id) }}" data-confirm="Cancel this show? Everyone who booked gets a full refund.">{{ token() }}<button class="button danger small">Cancel show</button></form></td></tr>{% else %}<tr><td colspan="6">No upcoming shows. Add one so customers can book.</td></tr>{% endfor %}</tbody></table></div>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: one for each address
# -----------------------------------------------------------------------------
@admin_pages.get("/shows")
def shows() -> str:
    catalog = g.services.catalog
    upcoming = catalog.upcoming_shows()
    return show_page(ADMIN_SHOWS_HTML, shows=upcoming,
                     booked={show.id: len(catalog.booked_seats(show.id)) for show in upcoming})


@admin_pages.route("/shows/new", methods=["GET", "POST"], defaults={"show_id": None})
@admin_pages.route("/shows/<int:show_id>", methods=["GET", "POST"])
def edit_show(show_id: int | None) -> Any:
    catalog = g.services.catalog
    show = find(catalog.upcoming_shows(), show_id, "This show is over or was cancelled.")
    fields = (("movie_id", "Movie", "select", [(str(m.id), m.title) for m in catalog.movies()]),
              ("hall_id", "Hall", "select", [(str(h.id), h.name) for h in catalog.halls()]),
              ("date", "Date", "date", None), ("time", "Start time", "time", None),
              ("price", "Ticket price in rupees", "number", None))
    values = {"movie_id": str(show.movie.id), "hall_id": str(show.hall.id), "date": f"{show.starts_at:%Y-%m-%d}",
              "time": f"{show.starts_at:%H:%M}", "price": show.price} if show else {}

    def save(form: dict[str, str]) -> None:
        ids = {key: int(form[key]) if form[key].isdecimal() else 0 for key in ("movie_id", "hall_id")}
        g.admin.save_show({**form, **ids}, show_id)

    return edit("Edit show" if show else "Add show", fields, values, "admin.shows", save)


@admin_pages.post("/shows/<int:show_id>/cancel")
def cancel_show(show_id: int) -> Any:
    return try_action(lambda: f"Show cancelled. Bookings refunded: {g.admin.cancel_show(show_id)}.", "admin.shows")
