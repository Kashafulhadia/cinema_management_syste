"""
PAGE 3 : SHOW TIMES
===================
Address      : /showtimes
What it does : Lists every coming show, day by day.
Logic used   : CatalogService.upcoming_shows()

OOP concepts on this page
-------------------------
Aggregation : each line is one Show. The title comes from show.movie
              and the hall name from show.hall.
"""
from itertools import groupby
from typing import Any

from flask import g

from cinema_management_system import Show

from .layout import customer_pages, show_page

# -----------------------------------------------------------------------------
# THE HTML: the list
# -----------------------------------------------------------------------------
SHOWTIMES_HTML = """
{% extends "base.html" %}{% from "macros.html" import poster with context %}
{% block title %}Showtimes{% endblock %}
{% block content %}
<h1>Showtimes</h1>
{% if days %}<nav class="days" aria-label="Days">{% for day, _ in days %}<a href="#d{{ day }}">{{ day.strftime('%a') }} {{ day.day }} {{ day.strftime('%b') }}</a>{% endfor %}</nav>{% endif %}
{% for day, shows in days %}
<section id="d{{ day }}">
  <h2>{{ day|day }}</h2>
  <ul class="schedule">{% for show in shows %}
    <li><a href="{{ url_for('customer.seats', show_id=show.id) }}">{{ poster(show.movie) }}
      <span class="hour">{{ show.starts_at|clock }}</span>
      <span class="what"><strong>{{ show.movie.title }}</strong><span class="muted">{{ show.hall.name }} hall, {{ show.movie.duration_text }}, {{ show.movie.certificate }}</span></span>
      <span class="price">{{ show.price|money }}</span></a></li>{% endfor %}
  </ul>
</section>
{% else %}<p class="muted">There are no upcoming shows. Please check again soon.</p>{% endfor %}
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: group by day, then show the page
# -----------------------------------------------------------------------------
def by_day(shows: list[Show]) -> list[tuple[Any, list[Show]]]:
    """Put the shows of one day together."""
    return [(day, list(group)) for day, group in groupby(shows, key=lambda show: show.starts_at.date())]


@customer_pages.get("/showtimes")
def showtimes() -> str:
    return show_page(SHOWTIMES_HTML, days=by_day(g.services.catalog.upcoming_shows()))
