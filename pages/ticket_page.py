"""
PAGE 6 : TICKET
===============
Address      : /bookings/<id>
What it does : Shows one ticket, which can be printed.
Logic used   : BookingService.find()

OOP concepts on this page
-------------------------
Encapsulation : the ticket has only "Card ending 4242". The full number is never kept.
Aggregation   : one Booking gives the customer, the show, the movie and the hall:
                booking.user.full_name, booking.show.movie.title
Property      : booking.code shows "CN-00012"
"""
from flask import g

from .layout import customer_pages, show_page
from .security import login_required

# -----------------------------------------------------------------------------
# THE HTML: the ticket
# -----------------------------------------------------------------------------
TICKET_HTML = """
{% extends "base.html" %}{% from "macros.html" import poster, status with context %}
{% block title %}Ticket {{ booking.code }}{% endblock %}
{% block content %}
<h1>Your ticket</h1>
<p>{% if booking.is_active %}Show this ticket at the entrance.{% else %}This booking is cancelled and no longer valid. Refund: {{ booking.refund|money }}.{% endif %}</p>
<article class="ticket{{ ' void' if not booking.is_active }}">
  {{ poster(booking.show.movie) }}
  <div class="body">
    <h2>{{ booking.show.movie.title }}</h2>
    <dl>
      <div><dt>Date</dt><dd>{{ booking.show.starts_at|day }}</dd></div><div><dt>Time</dt><dd>{{ booking.show.starts_at|clock }}</dd></div>
      <div><dt>Hall</dt><dd>{{ booking.show.hall.name }}</dd></div><div><dt>Seats</dt><dd>{{ booking.seats_text }}</dd></div>
      <div><dt>Name</dt><dd>{{ booking.user.full_name }}</dd></div><div><dt>Payment</dt><dd>{{ booking.payment or 'Not recorded' }}</dd></div>
    </dl>
  </div>
  <div class="stub"><span class="code">{{ booking.code }}</span><span class="total">{{ booking.total|money }}</span>{{ status(booking) }}</div>
</article>
<p class="actions no-print">
  <button class="button" type="button" data-print>Print or save as PDF</button>
  <a class="button plain" href="{{ url_for('customer.bookings') }}">My bookings</a>
  {% if can_cancel %}<a class="button danger" href="{{ url_for('customer.cancel', booking_id=booking.id) }}">Cancel booking</a>{% endif %}
</p>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTION
# -----------------------------------------------------------------------------
@customer_pages.get("/bookings/<int:booking_id>")
@login_required
def ticket(booking_id: int) -> str:
    service = g.services.bookings
    booking = service.find(g.user, str(booking_id))
    return show_page(TICKET_HTML, booking=booking, can_cancel=service.can_cancel(booking))
