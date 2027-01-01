"""
PAGE 10 : ADMIN: MOVIES
=======================
Address      : /admin/movies, /admin/movies/new, /admin/movies/<id>
What it does : Adds, edits and deletes movies.
Logic used   : AdminService.save_movie(), delete_movie()

OOP concepts on this page
-------------------------
Encapsulation      : the form sends text, and save_movie() checks everything
Exception handling : "This movie has upcoming shows" is a ValidationError
"""
from typing import Any

from flask import g

from cinema_management_system import CERTIFICATES, GENRES

from .admin_layout import edit, find, try_action
from .layout import admin_pages, show_page

# -----------------------------------------------------------------------------
# THE HTML: the table of movies
# -----------------------------------------------------------------------------
ADMIN_MOVIES_HTML = """
{% extends "admin/layout.html" %}{% from "macros.html" import token with context %}{% block title %}Admin movies{% endblock %}
{% block admin %}
<div class="head"><h1>Movies</h1><a class="button" href="{{ url_for('admin.edit_movie') }}">Add movie</a></div>
<div class="table"><table><thead><tr><th>Title</th><th>Genre</th><th>Duration</th><th>Age rating</th><th>Rating</th><th><span class="hidden">Actions</span></th></tr></thead>
<tbody>{% for m in movies %}<tr><td><strong>{{ m.title }}</strong></td><td>{{ m.genre }}</td><td>{{ m.duration_text }}</td><td>{{ m.certificate }}</td><td>{{ m.score }}</td>
<td class="buttons"><a class="button plain small" href="{{ url_for('admin.edit_movie', movie_id=m.id) }}">Edit</a> <form method="post" action="{{ url_for('admin.delete_movie', movie_id=m.id) }}" data-confirm="Delete {{ m.title }}? Old bookings keep their details.">{{ token() }}<button class="button danger small">Delete</button></form></td></tr>{% else %}<tr><td colspan="6">No movies yet. Add the first one.</td></tr>{% endfor %}</tbody></table></div>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: one for each address
# -----------------------------------------------------------------------------
@admin_pages.get("/movies")
def movies() -> str:
    return show_page(ADMIN_MOVIES_HTML, movies=g.services.catalog.movies())


@admin_pages.route("/movies/new", methods=["GET", "POST"], defaults={"movie_id": None})
@admin_pages.route("/movies/<int:movie_id>", methods=["GET", "POST"])
def edit_movie(movie_id: int | None) -> Any:
    catalog = g.services.catalog
    movie = find(catalog.movies(), movie_id, "This movie no longer exists.")
    posters = (("", "No poster"), *((name, name) for name in catalog.poster_files()))
    fields = (("title", "Title", "text", None), ("description", "Description", "textarea", None),
              ("genre", "Genre", "select", [(genre, genre) for genre in GENRES]),
              ("duration", "Duration in minutes", "number", None),
              ("certificate", "Age rating", "select", [(name, name) for name in CERTIFICATES]),
              ("score", "Rating out of 10", "text", None),
              ("release_date", "Release date, only if the movie is not out yet", "date", None),
              ("poster", "Poster", "select", posters))
    values = {field[0]: getattr(movie, field[0]) for field in fields} if movie else {}
    return edit("Edit movie" if movie else "Add movie", fields, values, "admin.movies",
                 lambda form: g.admin.save_movie(form, movie_id))


@admin_pages.post("/movies/<int:movie_id>/delete")
def delete_movie(movie_id: int) -> Any:
    def action() -> str:
        g.admin.delete_movie(movie_id)
        return "Movie deleted."
    return try_action(action, "admin.movies")
