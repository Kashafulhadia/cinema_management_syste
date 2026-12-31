"""The cinema hall: chairs in perspective, drawn on a normal Tkinter canvas.

The 3D look needs no 3D engine. Rows near the screen are drawn smaller and higher, rows near
the viewer are drawn larger and lower, and each row is painted over the one behind it.
"""
import tkinter as tk
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

import customtkinter as ctk
from PIL import ImageTk

from ..models import Show
from . import artwork, theme
from .components import clear_frame, text

FAR_SCALE = .64             # size of the back row compared with the front row
ROW_STEP = .88              # distance between rows, compared with the size of a chair
AISLE = .8                  # width of the middle aisle in chairs
AISLE_FROM = 8              # halls with this many seats in a row get an aisle


@dataclass(frozen=True)
class Place:
    """Position and size of one chair on the canvas."""
    x: int
    y: int
    size: int


class SeatMap(tk.Canvas):
    """Works with the mouse, or with arrow keys and the space bar."""

    def __init__(self, parent: Any, show: Show, on_seat: Callable[[str], object]) -> None:
        super().__init__(parent, bg=theme.BACKGROUND, highlightthickness=0, takefocus=True, width=200,
                         height=200)
        self._show = show
        self._on_seat = on_seat
        self._status: dict[str, str] = {}
        self._places: dict[str, Place] = {}
        self._cursor: str | None = None
        self._size = (0, 0)
        self._hall_image: ImageTk.PhotoImage | None = None
        self._chairs: dict[tuple[str, int], ImageTk.PhotoImage] = {}
        self.bind("<Configure>", self._on_resize)
        for key, move in {"Up": (-1, 0), "Down": (1, 0), "Left": (0, -1), "Right": (0, 1)}.items():
            self.bind(f"<{key}>", lambda _event, step=move: self._move_cursor(*step))
        self.bind("<space>", lambda _event: self._cursor and self._on_seat(self._cursor))
        self.bind("<Return>", lambda _event: self._cursor and self._on_seat(self._cursor))

    # ---------- seat colours ----------
    def update_seats(self, booked: Iterable[str], closed: Iterable[str],
                     selected: Iterable[str] = ()) -> None:
        """Change the colour of the chairs without drawing the hall again."""
        self._status = {seat: "available" for seat in self._show.hall.seats}
        for seats, status in ((booked, "booked"), (closed, "closed"), (selected, "selected")):
            self._status.update({seat: status for seat in seats})
        for seat in self._places:
            self._paint(seat)

    def _paint(self, seat: str) -> None:
        status = self._status.get(seat, "available")
        self.itemconfigure(f"chair-{seat}", image=self._chair_image(status, self._places[seat].size))
        blocked = status in ("booked", "closed")
        self.itemconfigure(f"number-{seat}", text="×" if blocked else seat[1:],
                           fill="#FFFFFF" if blocked else theme.BACKGROUND)

    def _chair_image(self, status: str, size: int) -> ImageTk.PhotoImage:
        key = (status, size)
        if key not in self._chairs:
            self._chairs[key] = ImageTk.PhotoImage(artwork.chair(status, size), master=self)
        return self._chairs[key]

    # ---------- drawing the hall ----------
    def _on_resize(self, event: tk.Event) -> None:
        if (event.width, event.height) == self._size or event.width < 80 or event.height < 80:
            return
        self._size = (event.width, event.height)
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        self._chairs.clear()
        floors = self._arrange(*self._size)
        self._hall_image = ImageTk.PhotoImage(artwork.hall(self._show.movie, *self._size, floors), master=self)
        self.create_image(0, 0, image=self._hall_image, anchor="nw")
        for seat in self._show.hall.seats:          # back row first, so nearer chairs are on top
            self._draw_chair(seat)
        self._draw_row_letters()
        self._draw_cursor()

    def _arrange(self, width: int, height: int) -> tuple[artwork.RowFloor, ...]:
        """Work out the place of every chair and return the floor of every row."""
        hall = self._show.hall
        aisle = AISLE if hall.cols >= AISLE_FROM else 0
        scales = [1 - (1 - FAR_SCALE) * (hall.rows - 1 - row) / max(hall.rows - 1, 1) for row in range(hall.rows)]
        top = height * .29                          # the screen is above this line
        chair = min(width * .97 / (hall.cols + aisle + 2.2),
                    (height - top) * .97 / (sum(scales) * ROW_STEP + .2), height * .16)
        used = chair * (sum(scales) * ROW_STEP + .2)
        y = top + max(height - top - used, 0) * .45
        floors = []
        self._places = {}
        for row, scale in enumerate(scales):
            size = chair * scale
            for col in range(hall.cols):
                offset = col - (hall.cols - 1) / 2
                if aisle:
                    offset += aisle / 2 if col >= hall.cols // 2 else -aisle / 2
                curve = size * .22 * (2 * offset / hall.cols) ** 2      # row ends bend to the screen
                seat = hall.seats[row * hall.cols + col]
                self._places[seat] = Place(int(width / 2 + offset * size), int(y + size / 2 - curve), int(size))
            floors.append(artwork.RowFloor(int(y + size * .2), int(y + size * 1.04),
                                           int((hall.cols + aisle + 1.7) / 2 * size),
                                           hall.is_vip(hall.seats[row * hall.cols])))
            y += size * ROW_STEP
        return tuple(floors)

    def _draw_chair(self, seat: str) -> None:
        place = self._places[seat]
        self.create_image(place.x, place.y, tags=("seat", seat, f"chair-{seat}"))
        self.create_text(place.x, place.y + int(place.size * .02), tags=("seat", seat, f"number-{seat}"),
                         font=(theme.BODY, -max(int(place.size * .29), 7), "bold"))
        self._paint(seat)
        self.tag_bind(seat, "<Button-1>", lambda _event: self._on_seat(seat))
        self.tag_bind(seat, "<Enter>", lambda _event: self.configure(cursor="hand2"))
        self.tag_bind(seat, "<Leave>", lambda _event: self.configure(cursor=""))

    def _draw_row_letters(self) -> None:
        hall = self._show.hall
        for row in range(hall.rows):
            first, last = hall.seats[row * hall.cols], hall.seats[(row + 1) * hall.cols - 1]
            left, right = self._places[first], self._places[last]
            font = (theme.BODY, -max(int(left.size * .32), 9), "bold")
            color = theme.PINK if hall.is_vip(first) else theme.TEXT
            self.create_text(left.x - left.size * .72, left.y + left.size * .1, text=first[0], font=font,
                             fill=color)
            self.create_text(right.x + right.size * .74, right.y + right.size * .1, font=font, fill=color,
                             text="VIP" if hall.is_vip(first) else first[0])

    # ---------- keyboard ----------
    def _move_cursor(self, down: int, right: int) -> None:
        hall = self._show.hall
        index = hall.seats.index(self._cursor) if self._cursor else 0
        row, col = divmod(index, hall.cols)
        if self._cursor:
            row, col = (row + down) % hall.rows, (col + right) % hall.cols
        self._cursor = hall.seats[row * hall.cols + col]
        self._draw_cursor()

    def _draw_cursor(self) -> None:
        self.delete("cursor")
        if self._cursor and self._cursor in self._places:
            place = self._places[self._cursor]
            half = place.size // 2
            self.create_rectangle(place.x - half, place.y - half, place.x + half, place.y + half,
                                  outline="#FFFFFF", width=2, tags="cursor")


def seat_legend(parent: Any, statuses: Iterable[str] = ("available", "selected", "booked", "closed")
                ) -> ctk.CTkFrame:
    row = clear_frame(parent)
    for status in statuses:
        image = ctk.CTkImage(artwork.chair(status, 64), size=(24, 24))
        ctk.CTkLabel(row, text="", image=image).pack(side="left", padx=(0, 5))
        text(row, status.capitalize(), theme.SMALL, theme.MUTED).pack(side="left", padx=(0, 12))
    return row
