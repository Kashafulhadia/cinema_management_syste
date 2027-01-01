"""
PAGE 9 : ADMIN: OVERVIEW
========================
Address      : /admin/
What it does : Shows coming shows, seats booked, income and refunds.
Logic used   : AdminService.summary()

OOP concepts on this page
-------------------------
Encapsulation : the page shows the numbers. AdminService counts them.
"""
from flask import g

from .layout import admin_pages, show_page

# -----------------------------------------------------------------------------
# THE HTML: the numbers and the next shows
# -----------------------------------------------------------------------------
OVERVIEW_HTML = """
{% extends "admin/layout.html" %}{% block title %}Admin{% endblock %}
{% block admin %}
<h1>Overview</h1>
<dl class="numbers">
  <div><dt>Upcoming shows</dt><dd>{{ numbers.upcoming_shows }}</dd></div><div><dt>Seats booked</dt><dd>{{ numbers.tickets_sold }}</dd></div>
  <div><dt>Income after refunds</dt><dd>{{ numbers.income|money }}</dd></div><div><dt>Refunded</dt><dd>{{ numbers.refunds|money }}</dd></div>
</dl>
<h2>Next shows</h2>
<div class="table"><table><thead><tr><th>Movie</th><th>Date</th><th>Time</th><th>Hall</th><th>Booked</th></tr></thead>
<tbody>{% for s in shows %}<tr><td><strong>{{ s.movie.title }}</strong></td><td>{{ s.starts_at|day }}</td><td>{{ s.starts_at|clock }}</td><td>{{ s.hall.name }}</td><td>{{ booked[s.id] }}/{{ s.hall.seats|length }}</td></tr>{% else %}<tr><td colspan="5">No upcoming shows. Add one in Shows.</td></tr>{% endfor %}</tbody></table></div>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTION
# -----------------------------------------------------------------------------
@admin_pages.get("/")
def overview() -> str:
    catalog = g.services.catalog
    shows = catalog.upcoming_shows()[:8]
    return show_page(OVERVIEW_HTML, numbers=g.admin.summary(), shows=shows,
                     booked={show.id: len(catalog.booked_seats(show.id)) for show in shows})
