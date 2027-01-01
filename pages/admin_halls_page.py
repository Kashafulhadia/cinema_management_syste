"""
PAGE 11 : ADMIN: HALLS
======================
Address      : /admin/halls, /admin/halls/new, /admin/halls/<id>
What it does : Adds, edits and deletes halls.
Logic used   : AdminService.save_hall(), delete_hall(), Hall.seats

OOP concepts on this page
-------------------------
Class / Object     : every line is one Hall object. hall.seats makes its own seat names.
Exception handling : a hall with upcoming shows cannot be deleted
"""
from typing import Any

from flask import g

from .admin_layout import edit, find, try_action
from .layout import admin_pages, show_page

# -----------------------------------------------------------------------------
# THE HTML: the table of halls
# -----------------------------------------------------------------------------
ADMIN_HALLS_HTML = """
{% extends "admin/layout.html" %}{% from "macros.html" import token with context %}{% block title %}Admin halls{% endblock %}
{% block admin %}
<div class="head"><h1>Halls</h1><a class="button" href="{{ url_for('admin.edit_hall') }}">Add hall</a></div>
<p class="muted">The seats of a hall can be changed only when it has no upcoming shows.</p>
<div class="table"><table><thead><tr><th>Hall</th><th>Rows</th><th>Seats per row</th><th>VIP rows</th><th>Total seats</th><th><span class="hidden">Actions</span></th></tr></thead>
<tbody>{% for h in halls %}<tr><td><strong>{{ h.name }}</strong></td><td>{{ h.rows }}</td><td>{{ h.cols }}</td><td>{{ h.vip_rows }}</td><td>{{ h.seats|length }}</td>
<td class="buttons"><a class="button plain small" href="{{ url_for('admin.edit_hall', hall_id=h.id) }}">Edit</a> <form method="post" action="{{ url_for('admin.delete_hall', hall_id=h.id) }}" data-confirm="Delete {{ h.name }}?">{{ token() }}<button class="button danger small">Delete</button></form></td></tr>{% else %}<tr><td colspan="6">No halls yet. Add the first one.</td></tr>{% endfor %}</tbody></table></div>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: one for each address
# -----------------------------------------------------------------------------
@admin_pages.get("/halls")
def halls() -> str:
    return show_page(ADMIN_HALLS_HTML, halls=g.services.catalog.halls())


@admin_pages.route("/halls/new", methods=["GET", "POST"], defaults={"hall_id": None})
@admin_pages.route("/halls/<int:hall_id>", methods=["GET", "POST"])
def edit_hall(hall_id: int | None) -> Any:
    hall = find(g.services.catalog.halls(), hall_id, "This hall no longer exists.")
    fields = (("name", "Hall name", "text", None), ("rows", "Rows (1 to 26)", "number", None),
              ("cols", "Seats per row (1 to 20)", "number", None),
              ("vip_rows", "VIP rows at the back", "number", None))
    values = {field[0]: getattr(hall, field[0]) for field in fields} if hall else {}
    return edit("Edit hall" if hall else "Add hall", fields, values, "admin.halls",
                 lambda form: g.admin.save_hall(form, hall_id))


@admin_pages.post("/halls/<int:hall_id>/delete")
def delete_hall(hall_id: int) -> Any:
    def action() -> str:
        g.admin.delete_hall(hall_id)
        return "Hall deleted."
    return try_action(action, "admin.halls")
