"""
PAGE 5 : PAYMENT
================
Address      : /shows/<id>/payment
What it does : Shows Card, Wallet and Cash, checks the form and books the seats.
Logic used   : PaymentMethod and its children, BookingService.book()

OOP concepts on this page
-------------------------
Abstraction        : the page knows only PaymentMethod, the plan of every payment
Inheritance        : METHODS below lists its children: CardPayment, WalletPayment, CashPayment
Polymorphism       : book() gets any of them and calls payment.pay(total)
Exception handling : PaymentError and BookingError become a red message
"""
from typing import Any

from flask import flash, g, redirect, request, session, url_for

from cinema_management_system import (BookingError, CardPayment, CashPayment, PaymentError, PaymentMethod, Show,
                                      ValidationError, WalletPayment)

from .layout import customer_pages, show_page
from .seats_page import check_seats, open_show
from .security import login_required

# [OOP: INHERITANCE] The three children of PaymentMethod. Each one becomes one button on the page.
# name -> (class, the form boxes, in the same order as the class needs them)
METHODS: dict[str, tuple[type[PaymentMethod], tuple[str, ...]]] = {
    "Card": (CardPayment, ("card_number", "card_holder")),
    "Wallet": (WalletPayment, ("phone",)),
    "Cash": (CashPayment, ()),
}


# -----------------------------------------------------------------------------
# THE HTML: the three ways to pay
# -----------------------------------------------------------------------------
PAYMENT_HTML = """
{% extends "base.html" %}{% from "macros.html" import token, poster with context %}
{% block title %}Payment{% endblock %}
{% block content %}
<h1>Payment</h1>
<div class="two">
  <form class="panel pay" method="post" action="{{ url_for('customer.pay', show_id=show.id) }}">
    {{ token() }}{% for seat in seats %}<input type="hidden" name="seats" value="{{ seat }}">{% endfor %}
    {% set current = form.method if form.method in methods else 'Card' %}
    <fieldset class="methods"><legend>How do you want to pay?</legend>
      {% for name in methods %}<label><input type="radio" name="method" value="{{ name }}"{{ ' checked' if name == current }}><span>{{ name }}</span></label>{% endfor %}
    </fieldset>
    <div data-method="Card">
      <label for="card_number">Card number (16 digits)</label>
      <input id="card_number" name="card_number" inputmode="numeric" autocomplete="off" maxlength="23">
      <p class="hint">Do not use a real card. For practice, use 4242 4242 4242 4242.</p>
      <label for="card_holder">Name on card</label>
      <input id="card_holder" name="card_holder" autocomplete="off" maxlength="40" value="{{ form.card_holder }}">
    </div>
    <div data-method="Wallet">
      <label for="phone">Mobile number</label>
      <input id="phone" name="phone" inputmode="tel" autocomplete="off" maxlength="15" placeholder="0300-1234567" value="{{ form.phone }}">
    </div>
    <p data-method="Cash">Pay at the counter before the show starts.</p>
    <button class="button wide">Confirm booking</button>
    <p class="hint">This is a practice payment. No money is taken and the card number is not saved.</p>
  </form>
  <aside class="panel summary">
    {{ poster(show.movie) }}
    <h2>{{ show.movie.title }}</h2>
    <p>{{ show.starts_at|day }}, {{ show.starts_at|clock }}<br>{{ show.hall.name }} hall</p>
    <p>Seats <strong>{{ seats|join(', ') }}</strong></p>
    <p class="total">{{ total|money }}</p>
    <a href="{{ url_for('customer.seats', show_id=show.id, seats=seats) }}">Change seats</a>
  </aside>
</div>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: show the form, then pay
# -----------------------------------------------------------------------------
def _payment_page(show: Show, chosen: list[str], form: dict[str, str]) -> str:
    return show_page(PAYMENT_HTML, show=show, seats=chosen, form=form, methods=METHODS,
                     total=sum(show.seat_price(seat) for seat in chosen))


@customer_pages.get("/shows/<int:show_id>/payment")
def payment(show_id: int) -> Any:
    show, chosen = open_show(show_id), request.args.getlist("seats")
    try:
        check_seats(show, chosen)
    except BookingError as error:
        flash(str(error), "error")
        return redirect(url_for(".seats", show_id=show_id))
    if g.user is None:
        session["resume"] = {"show_id": show_id, "seats": chosen}
        flash("Sign in or create an account to finish your booking.", "info")
        return redirect(url_for("auth.login"))
    return _payment_page(show, chosen, {})


@customer_pages.post("/shows/<int:show_id>/payment")
@login_required
def pay(show_id: int) -> Any:
    show, chosen = open_show(show_id), request.form.getlist("seats")
    payment_class, boxes = METHODS.get(request.form.get("method", ""), METHODS["Card"])
    try:
        check_seats(show, chosen)
        # [OOP: POLYMORPHISM] method can be a card, a wallet or cash. book() treats them all the same.
        method = payment_class(*[request.form.get(box, "") for box in boxes])
        booking = g.services.bookings.book(g.user, show_id, chosen, method)
    except (PaymentError, ValidationError) as error:
        flash(str(error), "error")
        kept = {key: request.form.get(key, "") for key in ("method", "card_holder", "phone")}
        return _payment_page(show, chosen, kept)
    except BookingError as error:               # for example, someone else took a seat
        flash(str(error), "error")
        return redirect(url_for(".seats", show_id=show_id))
    flash("Booking confirmed. Enjoy the movie!", "success")
    return redirect(url_for(".ticket", booking_id=booking.id))
