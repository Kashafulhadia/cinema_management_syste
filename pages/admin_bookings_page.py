"""
PAGE 14 : ADMIN: ALL BOOKINGS
=============================
Address      : /admin/bookings
What it does : Lists the bookings of every customer.
Logic used   : AdminService.all_bookings()

OOP concepts on this page
-------------------------
Aggregation : b.user.full_name and b.show.movie.title come from the objects
              inside each Booking
"""
from flask import g

from .layout import admin_pages, show_page

# -----------------------------------------------------------------------------
# THE HTML: the table of bookings
# -----------------------------------------------------------------------------
ADMIN_BOOKINGS_HTML = """
{% extends "admin/layout.html" %}{% from "macros.html" import status with context %}{% block title %}Admin bookings{% endblock %}
{% block admin %}
<h1>Bookings</h1>
<div class="table"><table><thead><tr><th>Booking ID</th><th>Customer</th><th>Movie</th><th>Date and time</th><th>Seats</th><th>Total</th><th>Status</th><th><span class="hidden">Actions</span></th></tr></thead>
<tbody>{% for b in bookings %}<tr><td><a href="{{ url_for('customer.ticket', booking_id=b.id) }}">{{ b.code }}</a></td><td>{{ b.user.full_name }}</td><td><strong>{{ b.show.movie.title }}</strong></td><td>{{ b.show.starts_at|day }}<br>{{ b.show.starts_at|clock }}</td><td>{{ b.seats_text }}</td><td>{{ b.total|money }}</td><td>{{ status(b) }}</td>
<td>{% if can_cancel(b) %}<a class="button danger small" href="{{ url_for('customer.cancel', booking_id=b.id) }}">Cancel</a>{% endif %}</td></tr>{% else %}<tr><td colspan="8">No bookings yet.</td></tr>{% endfor %}</tbody></table></div>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTION
# -----------------------------------------------------------------------------
@admin_pages.get("/bookings")
def bookings() -> str:
    return show_page(ADMIN_BOOKINGS_HTML, bookings=g.admin.all_bookings(),
                     can_cancel=g.services.bookings.can_cancel)
