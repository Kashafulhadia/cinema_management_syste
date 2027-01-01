"""
SHARED BY ALL PAGES : THE LAYOUT
================================
What it does : The top menu, the footer, the message box, and small pieces of HTML that
               many pages need (poster, movie card, booking status).
Logic used   : User.is_admin decides if the Admin link is shown

OOP concepts on this page
-------------------------
Encapsulation : the page reads g.user.is_admin. It cannot change the role, because User is read-only.
"""
from typing import Any

from flask import Blueprint, render_template_string

# Every page file adds its addresses to one of these three groups.
customer_pages = Blueprint("customer", __name__)
login_pages = Blueprint("auth", __name__)
admin_pages = Blueprint("admin", __name__, url_prefix="/admin")

# -----------------------------------------------------------------------------
# THE HTML: the frame around every page
# -----------------------------------------------------------------------------
BASE_HTML = """
{% from "macros.html" import token with context %}
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{% block title %}Book your seats{% endblock %} | CINEORA</title>
  <meta name="description" content="CINEORA: choose a movie, pick your seats and get your ticket.">
  <meta name="theme-color" content="#10002B">
  <link rel="icon" href="{{ url_for('static', filename='img/logo.webp') }}">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Barlow:wght@400;500;600&display=swap">
  <link rel="stylesheet" href="{{ url_for('static', filename='style.css') }}">
  <script src="{{ url_for('static', filename='app.js') }}" defer></script>
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header class="top">
    <a class="brand" href="{{ url_for('customer.home') }}"><img src="{{ url_for('static', filename='img/wordmark.webp') }}" alt="CINEORA home" width="145" height="34"></a>
    <nav aria-label="Main">
      {% macro link(endpoint, label) %}<a href="{{ url_for(endpoint) }}"{% if request.endpoint == endpoint %} aria-current="page"{% endif %}>{{ label }}</a>{% endmacro %}
      {{ link('customer.movies', 'Movies') }}
      {{ link('customer.showtimes', 'Showtimes') }}
      {% if g.user %}{{ link('customer.bookings', 'My bookings') }}{% endif %}
      {% if g.user and g.user.is_admin %}{{ link('admin.overview', 'Admin') }}{% endif %}
    </nav>
    <div class="account">
      {% if g.user %}
      <span class="who">{{ g.user.full_name }}</span>
      <form method="post" action="{{ url_for('auth.logout') }}">{{ token() }}<button class="button plain small">Sign out</button></form>
      {% else %}
      <a class="button plain small" href="{{ url_for('auth.login') }}">Sign in</a>
      {% endif %}
    </div>
  </header>
  {% block hero %}{% endblock %}
  <main id="main">
    {% with messages = get_flashed_messages(with_categories=true) %}{% for kind, message in messages %}
    <p class="message {{ kind }}" role="{{ 'alert' if kind == 'error' else 'status' }}">{{ message }}</p>
    {% endfor %}{% endwith %}
    {% block content %}{% endblock %}
  </main>
  <footer><p>CINEORA is a student project. No real money moves and no real tickets are sold.</p></footer>
</body>
</html>
"""


# -----------------------------------------------------------------------------
# THE HTML: small pieces used again and again
# -----------------------------------------------------------------------------
PIECES_HTML = """
{% macro token() %}<input type="hidden" name="form_token" value="{{ form_token() }}">{% endmacro %}

{% macro poster(movie) %}{% if movie.poster %}<img class="poster" src="{{ url_for('poster', name=movie.poster) }}" alt="" loading="lazy">{% else %}<span class="poster empty">{{ movie.title }}</span>{% endif %}{% endmacro %}

{% macro movie_card(movie, text) %}
<li><a class="card" href="{{ url_for('customer.movie', movie_id=movie.id) }}">
  {{ poster(movie) }}
  <strong>{{ movie.title }}</strong>
  <span class="muted">{{ movie.genre }}, {{ movie.duration_text }}</span>
  <span class="when">{{ text }}</span>
</a></li>
{% endmacro %}

{% macro status(booking) %}<span class="status {{ 'on' if booking.is_active else 'off' }}">{{ booking.status }}</span>{% endmacro %}

{% macro legend(names) %}<ul class="legend">{% for name in names %}<li><i class="seat {{ name|lower }}"></i>{{ name }}</li>{% endfor %}</ul>{% endmacro %}
"""


# -----------------------------------------------------------------------------
# THE HTML: the error page
# -----------------------------------------------------------------------------
ERROR_HTML = """
{% extends "base.html" %}{% block title %}{{ title }}{% endblock %}
{% block content %}<section class="panel narrow"><h1>{{ title }}</h1><p>{{ message }}</p><a class="button" href="{{ url_for('customer.home') }}">Go to the home page</a></section>{% endblock %}
"""


def show_page(html: str, **values: Any) -> str:
    """Put the values into the HTML of a page and return the finished page."""
    return render_template_string(html, **values)
