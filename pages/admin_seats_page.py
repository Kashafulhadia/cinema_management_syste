"""
PAGE 13 : ADMIN: CLOSE OR OPEN A SEAT
=====================================
Address      : /admin/shows/<id>/seats
What it does : A click closes a seat, for example a broken chair. Another click opens it.
Logic used   : AdminService.toggle_seat()

OOP concepts on this page
-------------------------
Class / Object     : the same SeatInfo objects as on the customer's seat map
Exception handling : a booked seat cannot be closed
"""
from typing import Any

from flask import g, request

from .admin_layout import find, try_action
from .layout import admin_pages, show_page
from .seats_page import seat_rows

# -----------------------------------------------------------------------------
# THE HTML: the seat map for the admin
# -----------------------------------------------------------------------------
ADMIN_SEATS_HTML = """
{% extends "admin/layout.html" %}{% from "macros.html" import token, legend with context %}{% block title %}Seats{% endblock %}
{% block admin %}
<h1>Seats</h1><p class="muted">{{ show.label }}. Click a green seat to close it, or a grey seat to open it again.</p>
<form method="post" class="hall">{{ token() }}
  <div class="screen">Screen</div>
  <div class="rows cols-{{ show.hall.cols }}">{% for row in rows %}<div class="row"><span class="letter">{{ row[0].name[0] }}</span>{% for seat in row %}<button name="seat" value="{{ seat.name }}" class="seat {{ seat.status }}{{ ' after-aisle' if seat.after_aisle }}" aria-label="Seat {{ seat.name }}, {{ seat.status }}"{{ ' disabled' if seat.status == 'booked' }}><span>{{ seat.name[1:] }}</span></button>{% endfor %}</div>{% endfor %}</div>
  {{ legend(['Available', 'Booked', 'Closed']) }}
</form>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: one for each address
# -----------------------------------------------------------------------------
@admin_pages.get("/shows/<int:show_id>/seats")
def seats(show_id: int) -> str:
    show = find(g.services.catalog.upcoming_shows(), show_id, "This show is over or was cancelled.")
    return show_page(ADMIN_SEATS_HTML, show=show, rows=seat_rows(g.services.catalog, show))


@admin_pages.post("/shows/<int:show_id>/seats")
def toggle_seat(show_id: int) -> Any:
    seat = request.form.get("seat", "")
    return try_action(lambda: f"Seat {seat} is now {'closed' if g.admin.toggle_seat(show_id, seat) else 'open'}.",
                "admin.seats", show_id=show_id)
