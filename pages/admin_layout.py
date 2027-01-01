"""
SHARED BY THE ADMIN PAGES
=========================
What it does : The admin menu, one form that all Add and Edit pages use, and the check
               that only an admin gets in.
Logic used   : Services.admin_for()

OOP concepts on this page
-------------------------
Encapsulation      : admin_for() raises PermissionDenied for a customer, so a customer
                     can never get an AdminService object
Exception handling : edit() and try_action() turn a ValidationError into a message
"""
from collections.abc import Callable
from typing import Any

from flask import flash, g, redirect, request, url_for

from cinema_management_system import NotFoundError, ValidationError

from .layout import admin_pages, show_page
from .security import login_required

# -----------------------------------------------------------------------------
# THE HTML: the admin menu
# -----------------------------------------------------------------------------
ADMIN_BASE_HTML = """
{% extends "base.html" %}{% from "macros.html" import token with context %}
{% block content %}
<nav class="days" aria-label="Admin">{% for name, label in (('overview','Overview'),('movies','Movies'),('halls','Halls'),('shows','Shows and seats'),('bookings','Bookings')) %}<a href="{{ url_for('admin.' ~ name) }}"{% if request.endpoint == 'admin.' ~ name %} aria-current="page"{% endif %}>{{ label }}</a>{% endfor %}</nav>
{% block admin %}{% endblock %}
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE HTML: the Add and Edit form
# -----------------------------------------------------------------------------
FORM_HTML = """
{% extends "admin/layout.html" %}{% from "macros.html" import token with context %}{% block title %}{{ title }}{% endblock %}
{% block admin %}
<section class="panel narrow"><h1>{{ title }}</h1>
<form method="post">{{ token() }}
{% for name, label, kind, options in fields %}
  <label for="{{ name }}">{{ label }}</label>
  {% if kind == 'select' %}<select id="{{ name }}" name="{{ name }}">{% for value, text in options %}<option value="{{ value }}"{{ ' selected' if value == values[name] }}>{{ text }}</option>{% endfor %}</select>
  {% elif kind == 'textarea' %}<textarea id="{{ name }}" name="{{ name }}" rows="4" maxlength="500">{{ values[name] }}</textarea>
  {% else %}<input id="{{ name }}" name="{{ name }}" type="{{ kind }}" value="{{ values[name] }}">{% endif %}
{% endfor %}
  <p class="actions"><button class="button">Save</button><a class="button plain" href="{{ back }}">Go back</a></p>
</form></section>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: used by all admin pages
# -----------------------------------------------------------------------------
@admin_pages.before_request
@login_required
def only_for_admins() -> None:
    g.admin = g.services.admin_for(g.user)      # raises PermissionDenied for a customer


def find(items: list, item_id: int | None, message: str) -> Any:
    if item_id is None:
        return None
    for item in items:
        if item.id == item_id:
            return item
    raise NotFoundError(message)


def read_form(fields: tuple) -> dict[str, str]:
    return {field[0]: request.form.get(field[0], "") for field in fields}


def edit(title: str, fields: tuple, values: dict, back: str, save: Callable[[dict], object]) -> Any:
    """Show a form, or save it. Each field is (name, label, input type, options)."""
    if request.method == "POST":
        values = read_form(fields)
        try:
            save(values)
        except ValidationError as error:
            flash(str(error), "error")
        else:
            flash("Saved.", "success")
            return redirect(url_for(back))
    return show_page(FORM_HTML, title=title, fields=fields, values=values, back=url_for(back))


def try_action(action: Callable[[], str], back: str, **values: Any) -> Any:
    """Run an action and show its message, or the reason why it is not allowed."""
    try:
        flash(action(), "success")
    except ValidationError as error:
        flash(str(error), "error")
    return redirect(url_for(back, **values))
