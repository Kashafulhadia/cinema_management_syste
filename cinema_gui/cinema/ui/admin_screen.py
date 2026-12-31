"""The admin dashboard: movies, halls, shows, bookings and seats."""
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import customtkinter as ctk

from ..config import CERTIFICATES, GENRES
from ..models import Booking, Hall, Movie, Show, format_date, format_time, money
from . import artwork, theme
from .booking_screens import ask_to_cancel
from .components import (Banner, ConfirmPopup, FormPopup, Paragraph, Table, clear_frame, dropdown, panel,
                         primary_button, scroll_area, text)
from .seat_map import SeatMap, seat_legend

if TYPE_CHECKING:
    from .app import CinemaApp


class AdminScreen(ctk.CTkFrame):
    def __init__(self, parent: Any, app: "CinemaApp", tab: str = "Overview") -> None:
        super().__init__(parent, fg_color="transparent")
        self.app = app
        self.admin = app.services.admin_for(app.user)
        Banner(self, "Admin dashboard", picture="lobby", height=70).pack(fill="x", padx=(0, 16), pady=(0, 10))
        self._tabs: dict[str, type[AdminTab]] = {"Overview": OverviewTab, "Movies": MoviesTab, "Halls": HallsTab,
                                                 "Shows": ShowsTab,
                                                 "Bookings": AllBookingsTab, "Seats": SeatsTab}
        self.switch = ctk.CTkSegmentedButton(
            self, values=list(self._tabs), command=self.open_tab, font=theme.STRONG, height=38,
            fg_color=theme.SURFACE, unselected_color=theme.SURFACE, unselected_hover_color=theme.RAISED,
            selected_color=theme.ACCENT, selected_hover_color=theme.ACCENT, text_color=theme.TEXT)
        self.switch.pack(anchor="w")
        self.tab: AdminTab | None = None
        self.open_tab(tab)

    def open_tab(self, name: str) -> None:
        self.switch.set(name)
        if self.tab:
            self.tab.destroy()
        self.tab = self._tabs[name](self)
        self.tab.pack(fill="both", expand=True, pady=(14, 0))


class AdminTab(ctk.CTkFrame):
    """What every tab shares: a short description, an optional add button and a table."""

    def __init__(self, screen: AdminScreen) -> None:
        super().__init__(screen, fg_color="transparent")
        self.app = screen.app
        self.admin = screen.admin
        self.catalog = screen.app.services.catalog

    def _header(self, message: str, button: str = "", command: Callable[[], object] | None = None) -> None:
        row = clear_frame(self)
        row.pack(fill="x", pady=(0, 10))
        if command:
            primary_button(row, button, command, height=36).pack(side="right", padx=(10, 16))
        Paragraph(row, message).pack(side="left", fill="x", expand=True)

    def _table(self, columns: tuple[str, ...], empty: str) -> Table:
        page = scroll_area(self)
        page.pack(fill="both", expand=True)
        table = Table(page, columns, empty)
        table.pack(fill="x", padx=(0, 10))
        return table

    def _done(self, message: str) -> None:
        self.refresh()
        self.app.toast(message)

    def refresh(self) -> None:
        raise NotImplementedError


class OverviewTab(AdminTab):
    TILES = (("upcoming_shows", "Upcoming shows", "showtimes"), ("tickets_sold", "Seats booked", "seat"),
             ("income", "Income after refunds", "money"), ("refunds", "Refunded", "cancel"))

    def __init__(self, screen: AdminScreen) -> None:
        super().__init__(screen)
        numbers = self.admin.summary()
        tiles = clear_frame(self)
        tiles.pack(fill="x", padx=(0, 16))
        for column, (key, label, icon) in enumerate(self.TILES):
            tiles.grid_columnconfigure(column, weight=1, uniform="tile")
            tile = panel(tiles)
            tile.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 6, 6 if column < 3 else 0))
            ctk.CTkLabel(tile, text="", image=artwork.icon(icon, 34)).pack(anchor="w", padx=16, pady=(14, 4))
            value = money(numbers[key]) if key in ("income", "refunds") else str(numbers[key])
            text(tile, value, theme.TITLE).pack(fill="x", padx=16)
            text(tile, label, theme.SMALL, theme.MUTED).pack(fill="x", padx=16, pady=(0, 14))
        text(self, "Next shows", theme.HEADING).pack(fill="x", pady=(18, 8))
        self.table = self._table(("Movie", "Date", "Time", "Hall", "Booked"), "No upcoming shows. Add one in Shows.")
        self.refresh()

    def refresh(self) -> None:
        self.table.show(((s.movie.title, format_date(s.starts_at), format_time(s.starts_at), s.hall.name,
                          f"{len(self.catalog.booked_seats(s.id))}/{len(s.hall.seats)}"), ())
                        for s in self.catalog.upcoming_shows()[:5])


class MoviesTab(AdminTab):
    NO_POSTER = "No poster"
    FIELDS = (("title", "Title", None), ("description", "Description", None), ("genre", "Genre", GENRES),
              ("duration", "Duration in minutes", None), ("certificate", "Age rating", CERTIFICATES),
              ("score", "Rating out of 10", None),
              ("release_date", "Release date if not out yet, like 2027-01-15", None))

    def __init__(self, screen: AdminScreen) -> None:
        super().__init__(screen)
        self._header("Movies with a show are in Now showing. Movies with a later release date are in Coming soon.", "Add movie",
                     lambda: self.edit(None))
        self.table = self._table(("Title", "Genre", "Duration", "Age rating", "Rating"),
                                 "No movies yet. Add the first one.")
        self.refresh()

    def refresh(self) -> None:
        self.table.show(((m.title, m.genre, m.duration_text, m.certificate, str(m.score)),
                         (("Edit", "plain", lambda m=m: self.edit(m)),
                          ("Delete", "danger", lambda m=m: self.delete(m)))) for m in self.catalog.movies())

    def edit(self, movie: Movie | None) -> FormPopup:
        values = {key: str(getattr(movie, key)) for key, _label, _options in self.FIELDS} if movie else {}
        fields = (*self.FIELDS, ("poster", "Poster (a picture in assets/posters)",
                                 (self.NO_POSTER, *self.catalog.poster_files())))
        values["poster"] = movie.poster if movie else ""

        def save(form: dict[str, str]) -> None:
            poster = "" if form["poster"] == self.NO_POSTER else form["poster"]
            self.admin.save_movie({**form, "poster": poster}, movie.id if movie else None)
            self._done("Movie saved.")

        return FormPopup(self.app, "Edit movie" if movie else "Add movie", "Save movie", fields, values, save)

    def delete(self, movie: Movie) -> ConfirmPopup:
        def remove() -> None:
            self.admin.delete_movie(movie.id)
            self._done(f"{movie.title} deleted.")

        return ConfirmPopup(self.app, f"Delete {movie.title}?",
                            "It will disappear from the movie list. Old bookings keep their details.",
                            "Delete movie", "Keep movie", remove)


class HallsTab(AdminTab):
    FIELDS = (("name", "Hall name", None), ("rows", "Rows (1 to 26)", None),
              ("cols", "Seats per row (1 to 20)", None), ("vip_rows", "VIP rows at the back", None))

    def __init__(self, screen: AdminScreen) -> None:
        super().__init__(screen)
        self._header("The seats of a hall can be changed only when it has no upcoming shows.", "Add hall",
                     lambda: self.edit(None))
        self.table = self._table(("Hall", "Rows", "Seats per row", "VIP rows", "Total seats"),
                                 "No halls yet. Add the first one.")
        self.refresh()

    def refresh(self) -> None:
        self.table.show(((h.name, str(h.rows), str(h.cols), str(h.vip_rows), str(len(h.seats))),
                         (("Edit", "plain", lambda h=h: self.edit(h)),
                          ("Delete", "danger", lambda h=h: self.delete(h)))) for h in self.catalog.halls())

    def edit(self, hall: Hall | None) -> FormPopup:
        values = {key: str(getattr(hall, key)) for key, _label, _options in self.FIELDS} if hall else {}

        def save(form: dict[str, str]) -> None:
            self.admin.save_hall(form, hall.id if hall else None)
            self._done("Hall saved.")

        return FormPopup(self.app, "Edit hall" if hall else "Add hall", "Save hall", self.FIELDS, values, save)

    def delete(self, hall: Hall) -> ConfirmPopup:
        def remove() -> None:
            self.admin.delete_hall(hall.id)
            self._done(f"{hall.name} deleted.")

        return ConfirmPopup(self.app, f"Delete {hall.name}?", "No new shows can be added to this hall.",
                            "Delete hall", "Keep hall", remove)


class ShowsTab(AdminTab):
    def __init__(self, screen: AdminScreen) -> None:
        super().__init__(screen)
        self._header("Upcoming shows. A show that was ever booked cannot be edited, only cancelled.", "Add show",
                     lambda: self.edit(None))
        self.table = self._table(("Movie", "Date", "Time", "Hall", "Price", "Booked"),
                                 "No upcoming shows. Add one so customers can book.")
        self.refresh()

    def refresh(self) -> None:
        self.table.show(((s.movie.title, format_date(s.starts_at), format_time(s.starts_at), s.hall.name,
                          money(s.price), f"{len(self.catalog.booked_seats(s.id))}/{len(s.hall.seats)}"),
                         (("Edit", "plain", lambda s=s: self.edit(s)),
                          ("Cancel show", "danger", lambda s=s: self.cancel(s))))
                        for s in self.catalog.upcoming_shows())

    def edit(self, show: Show | None) -> FormPopup | None:
        movies = {movie.title: movie.id for movie in self.catalog.movies()}
        halls = {hall.name: hall.id for hall in self.catalog.halls()}
        if not movies or not halls:
            self.app.show_error("Add a movie and a hall before adding a show.")
            return None
        fields = (("movie", "Movie", tuple(movies)), ("hall", "Hall", tuple(halls)),
                  ("date", "Date, like 2026-12-31", None), ("time", "Start time, like 6:00 PM", None),
                  ("price", "Ticket price in rupees", None))
        values = {"movie": show.movie.title, "hall": show.hall.name, "date": f"{show.starts_at:%Y-%m-%d}",
                  "time": format_time(show.starts_at), "price": str(show.price)} if show else {}

        def save(form: dict[str, str]) -> None:
            self.admin.save_show({**form, "movie_id": movies[form["movie"]], "hall_id": halls[form["hall"]]},
                                 show.id if show else None)
            self._done("Show saved.")

        return FormPopup(self.app, "Edit show" if show else "Add show", "Save show", fields, values, save)

    def cancel(self, show: Show) -> ConfirmPopup:
        def cancel() -> None:
            count = self.admin.cancel_show(show.id)
            self._done(f"Show cancelled. Bookings refunded: {count}.")

        return ConfirmPopup(self.app, "Cancel this show?",
                            f"{show.label}. Everyone who booked gets a full refund.",
                            "Cancel show", "Keep show", cancel)


class AllBookingsTab(AdminTab):
    def __init__(self, screen: AdminScreen) -> None:
        super().__init__(screen)
        self._header("Every customer booking, newest first.")
        self.table = self._table(("Booking ID", "Customer", "Movie", "Date and time", "Seats", "Total", "Status"),
                                 "No bookings yet.")
        self.refresh()

    def refresh(self) -> None:
        self.table.show(self._row(booking) for booking in self.admin.all_bookings())

    def _row(self, booking: Booking) -> tuple:
        start = booking.show.starts_at
        cells = (booking.code, booking.user.full_name, booking.show.movie.title,
                 f"{format_date(start)}\n{format_time(start)}", booking.seats_text, money(booking.total),
                 booking.status)
        buttons = [("Cancel", "danger", lambda: ask_to_cancel(self.app, booking, lambda _b: self.refresh()))]
        return cells, buttons if self.app.services.bookings.can_cancel(booking) else []


class SeatsTab(AdminTab):
    def __init__(self, screen: AdminScreen) -> None:
        super().__init__(screen)
        self._header("Click a green seat to close it, or a grey seat to open it again.")
        self.map: SeatMap | None = None
        self.shows = {f"{show.label} (show {show.id})": show for show in self.catalog.upcoming_shows()}
        if not self.shows:
            Paragraph(self, "There are no upcoming shows.").pack(fill="x")
            return
        dropdown(self, tuple(self.shows), command=self.open_show, width=520).pack(anchor="w", pady=(0, 8))
        seat_legend(self, ("available", "booked", "closed")).pack(side="bottom", pady=6)
        self.open_show(next(iter(self.shows)))

    def open_show(self, label: str) -> None:
        self.show = self.shows[label]
        if self.map:
            self.map.destroy()
        self.map = SeatMap(self, self.show, self.toggle)
        self.map.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self) -> None:
        self.map.update_seats(self.catalog.booked_seats(self.show.id), self.catalog.closed_seats(self.show.id))

    def toggle(self, seat: str) -> None:
        self.app.attempt(lambda: self.admin.toggle_seat(self.show.id, seat))
        self.refresh()
