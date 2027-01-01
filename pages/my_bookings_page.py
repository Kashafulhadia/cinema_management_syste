"""
PAGE 7 : MY BOOKINGS AND CANCEL
===============================
Address      : /bookings               my bookings, and find by booking ID
               /bookings/<id>/cancel   cancel one booking
What it does : Lists your bookings, shows the refund and cancels.
Logic used   : BookingService.bookings_of(), find(), refund_for(), cancel()

OOP concepts on this page
-------------------------
Encapsulation      : the page asks refund_for(). It does not know the refund rules.
Exception handling : a wrong booking ID gives a message, not a crash
Inheritance        : "except CinemaError" catches all the child errors at once
"""
from typing import Any

from flask import flash, g, redirect, request, url_for

from cinema_management_system import BookingError, CinemaError

from .layout import customer_pages, show_page
from .security import login_required

# -----------------------------------------------------------------------------
# THE HTML: my bookings
# -----------------------------------------------------------------------------
BOOKINGS_HTML = """
{% extends "base.html" %}{% from "macros.html" import status with context %}
{% block title %}My bookings{% endblock %}
{% block content %}
<h1>My bookings</h1>
<form class="search"><label for="code">Find by booking ID</label><input id="code" name="code" placeholder="CN-00012" maxlength="12" value="{{ code }}"><button class="button">Find booking</button></form>
{% if bookings %}
<div class="table"><table>
  <thead><tr><th>Booking ID</th><th>Movie</th><th>Date and time</th><th>Seats</th><th>Total</th><th>Status</th><th><span class="hidden">Actions</span></th></tr></thead>
  <tbody>{% for b in bookings %}<tr>
    <td>{{ b.code }}</td><td><strong>{{ b.show.movie.title }}</strong></td><td>{{ b.show.starts_at|day }}<br>{{ b.show.starts_at|clock }}</td><td>{{ b.seats_text }}</td><td>{{ b.total|money }}</td><td>{{ status(b) }}</td>
    <td class="buttons"><a class="button plain small" href="{{ url_for('customer.ticket', booking_id=b.id) }}">Ticket</a>{% if can_cancel(b) %} <a class="button danger small" href="{{ url_for('customer.cancel', booking_id=b.id) }}">Cancel</a>{% endif %}</td>
  </tr>{% endfor %}</tbody>
</table></div>
{% else %}<p>You have no bookings yet. <a href="{{ url_for('customer.showtimes') }}">Choose a show</a> to book your first seats.</p>{% endif %}
<p class="hint">Refunds: everything a day or more before the show, 75% up to 3 hours before and 50% up to 1 hour before.</p>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE HTML: cancel a booking
# -----------------------------------------------------------------------------
CANCEL_HTML = """
{% extends "base.html" %}{% from "macros.html" import token with context %}
{% block title %}Cancel booking{% endblock %}
{% block content %}
<section class="panel narrow">
  <h1>Cancel booking {{ booking.code }}?</h1>
  <p>{{ booking.show.movie.title }}, seats {{ booking.seats_text }}.</p>
  <p>Refund: <strong>{{ refund|money }}</strong> of the {{ booking.total|money }} paid.</p>
  <form method="post" class="actions">{{ token() }}<input type="hidden" name="refund" value="{{ refund }}">
    <button class="button danger">Cancel booking</button><a class="button plain" href="{{ url_for('customer.ticket', booking_id=booking.id) }}">Keep booking</a></form>
</section>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: one for each address
# -----------------------------------------------------------------------------
@customer_pages.get("/bookings")
@login_required
def bookings() -> Any:
    service = g.services.bookings
    code = request.args.get("code", "").strip()
    if code:
        try:
            return redirect(url_for(".ticket", booking_id=service.find(g.user, code).id))
        except CinemaError as error:
            flash(str(error), "error")
    return show_page(BOOKINGS_HTML, bookings=service.bookings_of(g.user), can_cancel=service.can_cancel,
                     code=code)


@customer_pages.route("/bookings/<int:booking_id>/cancel", methods=["GET", "POST"])
@login_required
def cancel(booking_id: int) -> Any:
    service = g.services.bookings
    booking = service.find(g.user, str(booking_id))
    try:
        if request.method == "POST":
            shown = request.form.get("refund", "")
            done = service.cancel(g.user, booking.id, int(shown) if shown.isdecimal() and len(shown) < 10 else -1)
            flash(f"Booking {done.code} cancelled. Refund: Rs. {done.refund:,}.", "success")
            return redirect(url_for(".ticket", booking_id=booking.id))
        if not service.can_cancel(booking):
            raise BookingError("This booking can no longer be cancelled.")
    except BookingError as error:
        flash(str(error), "error")
        return redirect(url_for(".ticket", booking_id=booking.id))
    return show_page(CANCEL_HTML, booking=booking, refund=service.refund_for(booking))
