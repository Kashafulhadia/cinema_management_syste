"""
PAGE 2 : MOVIES AND ONE MOVIE
=============================
Address      : /movies        all movies, with search
               /movies/<id>   one movie with its show times
What it does : Lists and searches the movies, and shows the details of one movie.
Logic used   : CatalogService.movies(), movie(), upcoming_shows()

OOP concepts on this page
-------------------------
Class / Object : one Movie object fills the whole details page
Property       : movie.duration_text shows "2h 06m"
Aggregation    : each time button is a Show, and it names its own Hall: show.hall.name
"""
from flask import g, request

from .layout import customer_pages, show_page
from .showtimes_page import by_day

# -----------------------------------------------------------------------------
# THE HTML: all movies
# -----------------------------------------------------------------------------
MOVIES_HTML = """
{% extends "base.html" %}{% from "macros.html" import movie_card with context %}
{% block title %}Movies{% endblock %}
{% block content %}
<h1>Movies</h1>
<form class="search" role="search">
  <label for="search">Title or genre</label>
  <input id="search" name="search" type="search" value="{{ search }}" maxlength="60"><button class="button">Search</button>
</form>
<ul class="cards">{% for movie in movies %}{{ movie_card(movie, texts[movie.id]) }}{% else %}
<li class="muted">Nothing matches "{{ search }}". <a href="{{ url_for('customer.movies') }}">Show all movies</a></li>{% endfor %}</ul>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE HTML: one movie
# -----------------------------------------------------------------------------
MOVIE_HTML = """
{% extends "base.html" %}{% from "macros.html" import poster with context %}
{% block title %}{{ movie.title }}{% endblock %}
{% block content %}
<article class="movie">
  {{ poster(movie) }}
  <div>
    <h1>{{ movie.title }}</h1>
    <p class="facts"><span class="score">{{ movie.score }}</span><span>{{ movie.genre }}</span><span>{{ movie.duration_text }}</span><span class="rating">{{ movie.certificate }}</span></p>
    <p class="lead">{{ movie.description }}</p>
    <h2>Choose a time</h2>
    {% for day, shows in days %}
    <h3>{{ day|day }}</h3>
    <ul class="times">{% for show in shows %}<li><a href="{{ url_for('customer.seats', show_id=show.id) }}"><strong>{{ show.starts_at|clock }}</strong><span>{{ show.hall.name }}</span><span>{{ show.price|money }}</span></a></li>{% endfor %}</ul>
    {% else %}<p class="muted">{{ text }}.</p>{% endfor %}
  </div>
</article>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: one for each address
# -----------------------------------------------------------------------------
@customer_pages.get("/movies")
def movies() -> str:
    search = request.args.get("search", "")[:60]
    catalog = g.services.catalog
    return show_page(MOVIES_HTML, movies=catalog.movies(search), texts=catalog.availability(), search=search)


@customer_pages.get("/movies/<int:movie_id>")
def movie(movie_id: int) -> str:
    catalog = g.services.catalog
    found = catalog.movie(movie_id)
    return show_page(MOVIE_HTML, movie=found, days=by_day(catalog.upcoming_shows(movie_id)),
                     text=catalog.availability()[movie_id])
