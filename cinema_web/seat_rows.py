"""Prepares the seats of a show for the page."""
from dataclasses import dataclass

from cinema.models import Show
from cinema.seat_view import SeatView
from cinema.services import CatalogService

AISLE_FROM = 8              # halls with this many seats in a row get a middle aisle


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
