"""Choosing seats for a show, in the 360 degree hall or on the simple map."""
from typing import TYPE_CHECKING, Any

import customtkinter as ctk

from ..config import MAX_SEATS_PER_BOOKING
from ..models import format_date, format_time, money
from . import theme
from .components import clear_frame, panel, primary_button, secondary_button, text
from .seat_map import SeatMap, seat_legend
from .seat_preview import SeatViewPreview
from .welcome_screen import load_hall_3d

if TYPE_CHECKING:
    from .app import CinemaApp

HELP_3D = "Drag to turn, M for map"
HELP_MAP = "Arrows and space work, M for 3D"


class SeatScreen(ctk.CTkFrame):
    def __init__(self, parent: Any, app: "CinemaApp", show_id: int,
                 selected: tuple[str, ...] = ()) -> None:
        super().__init__(parent, fg_color="transparent")
        self.app = app
        self.show = show = app.services.catalog.show(show_id)
        self.selected = selected
        self.map: Any = None
        self._last_seat: str | None = selected[-1] if selected else None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = clear_frame(self)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        text(header, "Choose your seats", theme.TITLE).pack(side="left")
        secondary_button(header, "Back to movie", lambda: app.go("details", movie_id=show.movie.id), height=34,
                         width=130).pack(side="right", padx=(0, 10))
        self.switch_button = secondary_button(header, "", self.switch_view, height=34, width=130)
        self.switch_button.pack(side="right", padx=(0, 10))
        self._controls = clear_frame(self)
        self._controls.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self._build_controls()
        footer = clear_frame(self)
        footer.grid(row=3, column=0, sticky="ew", pady=(6, 2))
        seat_legend(footer).pack(side="left")
        self.hint = text(footer, "", theme.SMALL, theme.MUTED)
        self.hint.pack(side="right")
        self._build_side()
        self.open_hall()

    # ---------- the two views ----------
    def open_hall(self) -> None:
        """Open the 3D hall, or the simple map when 3D does not work on this computer."""
        hall_class = load_hall_3d()
        if hall_class is None:
            self.open_map()
            self.switch_button.pack_forget()
            return
        self._show_view(hall_class(self, self.show, self.toggle, self._on_hover, self._on_3d_failed))
        self._controls.grid()
        self.switch_button.configure(text="Simple map")
        self.hint.configure(text=HELP_3D)

    def open_map(self) -> None:
        self._show_view(SeatMap(self, self.show, self.toggle))
        self._controls.grid_remove()
        self.switch_button.configure(text="360° hall")
        self.hint.configure(text=HELP_MAP)

    def switch_view(self) -> None:
        if not self.switch_button.winfo_manager():      # there is no 3D on this computer
            return
        if isinstance(self.map, SeatMap):
            self.open_hall()
        else:
            self.open_map()

    def _show_view(self, view: Any) -> None:
        """Both views have update_seats(), so the rest of the screen works the same with either."""
        if self.map is not None:
            self.map.destroy()
        self.map = view
        self.map.grid(row=1, column=0, sticky="nsew")
        for key in ("m", "M"):                  # so the keyboard is enough to book, also with Caps Lock on
            self.map.bind(f"<{key}>", lambda _event: self.switch_view())
        self.refresh()
        self.map.focus_set()

    def _on_3d_failed(self) -> None:
        if not self.winfo_exists():         # the user already left this screen
            return
        self.open_map()
        self.switch_button.pack_forget()
        self.app.show_error("The 3D hall could not be opened, so the simple map is shown.")

    def _on_hover(self, seat: str | None) -> None:
        if seat is None:
            self.hint.configure(text=HELP_3D)
            return
        kind = "VIP" if self.show.hall.is_vip(seat) else "Regular"
        state = "booked" if seat in self.booked else "closed" if seat in self.closed else \
            money(self.show.seat_price(seat))
        self.hint.configure(text=f"Seat {seat}, {kind}, {state}")

    # ---------- building the screen ----------
    def _build_controls(self) -> None:
        """Buttons for the 3D hall. The names are the same as in VIEWS in hall_3d.py."""
        for name in ("Back row", "Side", "Screen", "Top"):
            secondary_button(self._controls, name, lambda view=name: self._show_from(view), width=66,
                             height=32, corner_radius=10).pack(side="left", padx=(0, 5))
        for label, action in (("+", lambda: self.map.zoom(.85)), ("−", lambda: self.map.zoom(1.18)),
                              ("⟳", lambda: self.map.rotate(-30, 0)), ("⟲", lambda: self.map.rotate(30, 0))):
            secondary_button(self._controls, label, action, width=36, height=32, corner_radius=10).pack(side="right", padx=(5, 0))

    def _build_side(self) -> None:
        show = self.show
        side = panel(self, width=300)
        side.grid(row=1, column=1, rowspan=3, sticky="ns", padx=(16, 10))
        side.pack_propagate(False)
        text(side, show.movie.title, theme.HEADING, wraplength=264).pack(fill="x", padx=18, pady=(12, 0))
        prices = f"Regular {money(show.price)}"
        if show.hall.vip_rows:
            prices += f", VIP {money(show.seat_price(show.hall.seats[-1]))}"
        for value in (f"{format_date(show.starts_at)}, {format_time(show.starts_at)}, {show.hall.name}", prices):
            text(side, value, theme.SMALL, theme.MUTED, height=18).pack(fill="x", padx=18)
        self.confirm_button = primary_button(side, "Confirm seats", self.confirm)
        self.confirm_button.pack(side="bottom", fill="x", padx=18, pady=(8, 14))
        self.sit_button = secondary_button(side, "", self.sit_down, height=34)
        self.sit_button.pack(side="bottom", fill="x", padx=18, pady=(6, 0))
        totals = clear_frame(side)
        totals.pack(side="bottom", fill="x", padx=18, pady=(6, 0))
        self.total = text(totals, "", theme.HEADING, theme.PRIMARY)
        self.total.pack(side="right", anchor="s")
        text(totals, "Selected seats", (theme.BODY, 11), theme.MUTED, height=14).pack(fill="x")
        self.seats_label = text(totals, "", theme.STRONG, wraplength=165, height=20)
        self.seats_label.pack(fill="x")
        self.preview = SeatViewPreview(side, show)
        self.preview.pack(fill="both", expand=True, padx=18, pady=(8, 0))

    def sit_down(self) -> None:
        """Look at the screen from the seat that was chosen last, or go back to the whole hall."""
        if self.map.seat_view:
            self.map.look("Back row")
        elif self._last_seat:
            self.map.sit_in(self._last_seat)
        self._update_sit_button()

    def _show_from(self, view: str) -> None:
        self.map.look(view)
        self._update_sit_button()

    def _update_sit_button(self) -> None:
        """The button works only in the 3D hall and when a seat is chosen."""
        if self._last_seat not in self.selected:
            self._last_seat = self.selected[-1] if self.selected else None
        is_sitting = getattr(self.map, "seat_view", None) is not None
        can_sit = not isinstance(self.map, SeatMap) and (self._last_seat is not None or is_sitting)
        label = "Back to the hall" if is_sitting else f"View from {self._last_seat}" if can_sit else "View from your seat"
        self.sit_button.configure(text=label, state="normal" if can_sit else "disabled")

    # ---------- choosing ----------
    def refresh(self) -> None:
        """Read the taken seats again and redraw everything that depends on them."""
        catalog = self.app.services.catalog
        self.booked, self.closed = catalog.booked_seats(self.show.id), catalog.closed_seats(self.show.id)
        self.selected = tuple(s for s in self.selected if s not in self.booked | self.closed)
        self.map.update_seats(self.booked, self.closed, self.selected)
        self.seats_label.configure(text=", ".join(self.selected) or "None yet")
        self.total.configure(text=money(sum(self.show.seat_price(seat) for seat in self.selected)))
        self.confirm_button.configure(state="normal" if self.selected else "disabled",
                                      fg_color=theme.PRIMARY if self.selected else theme.RAISED)
        self._update_sit_button()
        self.preview.show(self._last_seat)

    def toggle(self, seat: str) -> None:
        if seat in self.booked or seat in self.closed:
            self.app.show_error(f"Seat {seat} is not available. Choose a green seat.")
            return
        if seat in self.selected:
            self.selected = tuple(s for s in self.selected if s != seat)
        elif len(self.selected) == MAX_SEATS_PER_BOOKING:
            self.app.show_error(f"You can book up to {MAX_SEATS_PER_BOOKING} seats at once.")
            return
        else:
            order = self.show.hall.seats.index
            self.selected = tuple(sorted((*self.selected, seat), key=order))
            self._last_seat = seat
        self.refresh()

    def confirm(self) -> None:
        """Go to payment. The seats are booked when the payment is made."""
        self.app.go("payment", show_id=self.show.id, seats=self.selected)
