"""
PAGE 1 : HOME
=============
Address      : /
What it does : Shows the movies of today and the coming movies, and your next booking.
Logic used   : CatalogService.now_showing(), coming_soon(), BookingService.next_booking()

OOP concepts on this page
-------------------------
Class / Object : every movie card is one Movie object
Property       : movie.duration_text shows "2h 06m"
"""
from flask import g

from .layout import customer_pages, show_page

# -----------------------------------------------------------------------------
# THE HTML
# -----------------------------------------------------------------------------
HOME_HTML = """
{% extends "base.html" %}{% from "macros.html" import movie_card with context %}
{% block hero %}
<section class="hero">
  <div>
    <h1>Pick the seat,<br>not just the movie.</h1>
    <p>See where every chair is, choose yours and get the ticket on your phone.</p>
    <p class="actions"><a class="button" href="{{ url_for('customer.showtimes') }}">See showtimes</a>
    <a class="button plain" href="{{ url_for('customer.movies') }}">All movies</a></p>
  </div>
</section>
{% endblock %}
{% block content %}
{% if next_booking %}
<a class="next" href="{{ url_for('customer.ticket', booking_id=next_booking.id) }}">
  <span>Your next movie</span><strong>{{ next_booking.show.movie.title }}</strong>
  <span>{{ next_booking.show.starts_at|day }}, {{ next_booking.show.starts_at|clock }}. Seats {{ next_booking.seats_text }}</span>
</a>
{% endif %}
<h2>Now showing</h2>
<ul class="cards">{% for movie in movies %}{{ movie_card(movie, texts[movie.id]) }}{% else %}<li class="muted">No shows yet. Please check again soon.</li>{% endfor %}</ul>
{% if coming %}
<h2>Coming soon</h2>
<ul class="cards">{% for movie in coming %}{{ movie_card(movie, texts[movie.id]) }}{% endfor %}</ul>
{% endif %}
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTION
# -----------------------------------------------------------------------------
@customer_pages.get("/")
def home() -> str:
    catalog = g.services.catalog
    next_booking = g.services.bookings.next_booking(g.user) if g.user else None
    return show_page(HOME_HTML, movies=catalog.now_showing(),
                     coming=catalog.coming_soon(), texts=catalog.availability(), next_booking=next_booking)
