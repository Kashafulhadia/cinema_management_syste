"""
PAGE 4 : CHOOSE SEATS
=====================
Address      : /shows/<id>/seats
What it does : Shows the hall in 3D, or as a simple map. Green is free, red is booked, grey is
               closed, and pink is VIP on the simple map. A chair is chosen with a click.
Logic used   : Hall.seats, Hall.is_vip(), Show.seat_price(), SeatView, HallScene

OOP concepts on this page
-------------------------
Aggregation        : the map is drawn from show.hall, the Hall inside the Show
Class / Object     : every chair is one SeatInfo object, and its view is one SeatView object
Composition        : HallScene (hall_scene.py) creates its own HallSize for the 3D hall
Exception handling : raise BookingError when a show is over or too many seats are chosen
"""
from dataclasses import dataclass

from flask import g, request

from cinema_management_system import MAX_SEATS_PER_BOOKING, BookingError, CatalogService, SeatView, Show

from .hall_scene import HallScene
from .layout import customer_pages, show_page

# -----------------------------------------------------------------------------
# THE HTML: the seat map
# -----------------------------------------------------------------------------
SEATS_HTML = """
{% extends "base.html" %}{% from "macros.html" import legend %}
{% block title %}Choose seats{% endblock %}
{% block content %}
<div class="head"><h1>{{ show.movie.title }}</h1><button id="switch" class="button plain small" type="button" hidden>Simple map</button></div>
<p class="muted">{{ show.starts_at|day }}, {{ show.starts_at|clock }}, {{ show.hall.name }} hall. Choose up to {{ MAX_SEATS }} seats.</p>
<form class="seating" action="{{ url_for('customer.payment', show_id=show.id) }}" data-max="{{ MAX_SEATS }}">
  <div class="hall3d" data-hall="{{ scene|tojson|forceescape }}" data-poster="{{ url_for('poster', name=show.movie.poster) if show.movie.poster }}" hidden>
    <div class="hall3d-frame"><canvas class="hall3d-picture" tabindex="0" role="img" aria-label="The hall in 3D. Arrow keys turn it. To choose seats with the keyboard, use the simple map."></canvas></div>
    <div class="hall3d-buttons">
      {% for name, label in (('back','Back row'),('side','Side'),('screen','Screen'),('top','Top')) %}<button class="button plain small" type="button" data-look="{{ name }}">{{ label }}</button>{% endfor %}
      <span class="hall3d-gap"></span>
      {% for name, sign, label in (('left','⟲','Turn left'),('right','⟳','Turn right'),('out','−','Zoom out'),('in','+','Zoom in')) %}<button class="button plain small" type="button" data-do="{{ name }}" aria-label="{{ label }}">{{ sign }}</button>{% endfor %}
    </div>
    <p class="hall3d-hint muted" role="status">Drag to turn, scroll or pinch to zoom, click a chair to choose it.</p>
    {{ legend(['Available', 'Selected', 'Booked', 'Closed']) }}
  </div>
  <div class="hall">
    <div class="screen">Screen</div>
    <div class="rows cols-{{ show.hall.cols }}">
    {% for row in rows %}<div class="row"><span class="letter">{{ row[0].name[0] }}</span>{% for seat in row %}<label class="seat {{ seat.status }}{{ ' vip' if seat.is_vip }}{{ ' after-aisle' if seat.after_aisle }}"><input type="checkbox" name="seats" value="{{ seat.name }}" data-price="{{ seat.price }}" data-view="{{ seat.view }}" aria-label="Seat {{ seat.name }}{{ ', VIP' if seat.is_vip }}, {{ seat.price|money }}, {{ seat.status }}"{% if seat.status != 'available' %} disabled{% elif seat.name in chosen %} checked{% endif %}><span>{{ seat.name[1:] }}</span></label>{% endfor %}</div>
    {% endfor %}
    </div>
    {{ legend(['Available', 'VIP', 'Selected', 'Booked', 'Closed']) }}
  </div>
  <aside class="panel choice">
    <h2>Your seats</h2>
    <p id="chosen" class="chosen" aria-live="polite">Tap a seat to choose it.</p>
    <figure class="only-3d" hidden><div hidden><figcaption>Your view from this seat</figcaption><canvas id="preview"></canvas></div></figure>
    <p id="view" class="muted"></p>
    <p class="muted">Standard {{ show.price|money }}{% if show.hall.vip_rows %}, VIP {{ rows[-1][0].price|money }}{% endif %}</p>
    <p id="total" class="total"></p>
    <button id="sit" class="button plain wide only-3d" type="button" hidden disabled>View from your seat</button>
    <button class="button wide" data-next>Continue to payment</button>
  </aside>
</form>
<script type="module" src="{{ url_for('static', filename='hall3d.js') }}"></script>
{% endblock %}
"""


# -----------------------------------------------------------------------------
# THE FUNCTIONS: prepare the chairs
# -----------------------------------------------------------------------------
AISLE_FROM = 8              # halls with this many seats in a row get a middle aisle


# [OOP: CLASS AND OBJECT] One object is one chair on the map.
@dataclass(frozen=True)
class SeatInfo:
    name: str
    status: str             # available, booked or closed
    is_vip: bool
    price: int
    view: str
    after_aisle: bool


def seat_rows(catalog: CatalogService, show: Show) -> list[list[SeatInfo]]:
    """The rows of the hall. The first row is the nearest to the screen."""
    booked, closed = catalog.booked_seats(show.id), catalog.closed_seats(show.id)
    hall = show.hall

    def info(seat: str, column: int) -> SeatInfo:
        status = "booked" if seat in booked else "closed" if seat in closed else "available"
        view = SeatView(hall, seat)
        return SeatInfo(seat, status, hall.is_vip(seat), show.seat_price(seat),
                        f"{view.position} row, {view.side.lower()}, about {view.distance:.0f} m from the screen",
                        hall.cols >= AISLE_FROM and column == hall.cols // 2)

    return [[info(seat, column) for column, seat in enumerate(hall.seats[start:start + hall.cols])]
            for start in range(0, len(hall.seats), hall.cols)]


# -----------------------------------------------------------------------------
# THE FUNCTIONS: checks, then the page
# -----------------------------------------------------------------------------
def open_show(show_id: int) -> Show:
    """Find the show, or raise an error when it can no longer be booked."""
    show = g.services.catalog.show(show_id)
    if show.cancelled:
        raise BookingError("This show was cancelled.")
    if show.starts_at <= g.services.clock():
        raise BookingError("This show has already started.")
    return show


def check_seats(show: Show, chosen: list[str]) -> None:
    if not chosen:
        raise BookingError("Choose at least one seat.")
    if len(chosen) > MAX_SEATS_PER_BOOKING:
        raise BookingError(f"You can book up to {MAX_SEATS_PER_BOOKING} seats at once.")
    if any(seat not in show.hall.seats for seat in chosen):
        raise BookingError("One of these seats is not in this hall.")


@customer_pages.get("/shows/<int:show_id>/seats")
def seats(show_id: int) -> str:
    show = open_show(show_id)
    return show_page(SEATS_HTML, show=show, rows=seat_rows(g.services.catalog, show),
                     chosen=request.args.getlist("seats"), scene=HallScene(show).to_dict())
