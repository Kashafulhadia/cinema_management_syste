"""The pages for visitors and customers: movies, seats, payment and tickets."""
from itertools import groupby
from typing import Any

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from cinema.config import MAX_SEATS_PER_BOOKING
from cinema.logic import (BookingError, CardPayment, CashPayment, CinemaError, PaymentError, PaymentMethod,
                          Show, ValidationError, WalletPayment)
from .hall_scene import HallScene
from .seat_rows import seat_rows
from .security import login_required

pages = Blueprint("customer", __name__)
# name -> (class, the form boxes, in the same order as the class needs them)
METHODS: dict[str, tuple[type[PaymentMethod], tuple[str, ...]]] = {
    "Card": (CardPayment, ("card_number", "card_holder")),
    "Wallet": (WalletPayment, ("phone",)),
    "Cash": (CashPayment, ()),
}


def _by_day(shows: list[Show]) -> list[tuple[Any, list[Show]]]:
    return [(day, list(group)) for day, group in groupby(shows, key=lambda show: show.starts_at.date())]


@pages.get("/")
def home() -> str:
    catalog = g.services.catalog
    next_booking = g.services.bookings.next_booking(g.user) if g.user else None
    return render_template("home.html", featured=catalog.featured(), movies=catalog.now_showing(),
                           coming=catalog.coming_soon(), texts=catalog.availability(), next_booking=next_booking)


@pages.get("/movies")
def movies() -> str:
    search = request.args.get("search", "")[:60]
    catalog = g.services.catalog
    return render_template("movies.html", movies=catalog.movies(search), texts=catalog.availability(), search=search)


@pages.get("/movies/<int:movie_id>")
def movie(movie_id: int) -> str:
    catalog = g.services.catalog
    found = catalog.movie(movie_id)
    return render_template("movie.html", movie=found, days=_by_day(catalog.upcoming_shows(movie_id)),
                           text=catalog.availability()[movie_id])


@pages.get("/showtimes")
def showtimes() -> str:
    return render_template("showtimes.html", days=_by_day(g.services.catalog.upcoming_shows()))


def _open_show(show_id: int) -> Show:
    show = g.services.catalog.show(show_id)
    if show.cancelled:
        raise BookingError("This show was cancelled.")
    if show.starts_at <= g.services.clock():
        raise BookingError("This show has already started.")
    return show


@pages.get("/shows/<int:show_id>/seats")
def seats(show_id: int) -> str:
    show = _open_show(show_id)
    return render_template("seats.html", show=show, rows=seat_rows(g.services.catalog, show),
                           chosen=request.args.getlist("seats"), scene=HallScene(show).to_dict())


def _check_seats(show: Show, chosen: list[str]) -> None:
    if not chosen:
        raise BookingError("Choose at least one seat.")
    if len(chosen) > MAX_SEATS_PER_BOOKING:
        raise BookingError(f"You can book up to {MAX_SEATS_PER_BOOKING} seats at once.")
    if any(seat not in show.hall.seats for seat in chosen):
        raise BookingError("One of these seats is not in this hall.")


@pages.get("/shows/<int:show_id>/payment")
def payment(show_id: int) -> Any:
    show, chosen = _open_show(show_id), request.args.getlist("seats")
    try:
        _check_seats(show, chosen)
    except BookingError as error:
        flash(str(error), "error")
        return redirect(url_for(".seats", show_id=show_id))
    if g.user is None:
        session["resume"] = {"show_id": show_id, "seats": chosen}
        flash("Sign in or create an account to finish your booking.", "info")
        return redirect(url_for("auth.login"))
    return _payment_page(show, chosen, {})


def _payment_page(show: Show, chosen: list[str], form: dict[str, str]) -> str:
    return render_template("payment.html", show=show, seats=chosen, form=form, methods=METHODS,
                           total=sum(show.seat_price(seat) for seat in chosen))


@pages.post("/shows/<int:show_id>/payment")
@login_required
def pay(show_id: int) -> Any:
    show, chosen = _open_show(show_id), request.form.getlist("seats")
    payment_class, boxes = METHODS.get(request.form.get("method", ""), METHODS["Card"])
    try:
        _check_seats(show, chosen)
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


@pages.get("/bookings")
@login_required
def bookings() -> Any:
    service = g.services.bookings
    code = request.args.get("code", "").strip()
    if code:
        try:
            return redirect(url_for(".ticket", booking_id=service.find(g.user, code).id))
        except CinemaError as error:
            flash(str(error), "error")
    return render_template("bookings.html", bookings=service.bookings_of(g.user), can_cancel=service.can_cancel,
                           code=code)


@pages.get("/bookings/<int:booking_id>")
@login_required
def ticket(booking_id: int) -> str:
    service = g.services.bookings
    booking = service.find(g.user, str(booking_id))
    return render_template("ticket.html", booking=booking, can_cancel=service.can_cancel(booking))


@pages.route("/bookings/<int:booking_id>/cancel", methods=["GET", "POST"])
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
    return render_template("cancel.html", booking=booking, refund=service.refund_for(booking))
