"""The first screen after logging in."""
import tkinter as tk
from typing import TYPE_CHECKING, Any

import customtkinter as ctk
from PIL import ImageTk

from ..models import Movie, format_date, format_time
from . import artwork, theme
from .components import (Banner, CardGrid, MovieCard, Paragraph, clear_frame, danger_button, panel, primary_button,
                         scroll_area, secondary_button, text)

if TYPE_CHECKING:
    from .app import CinemaApp

CARDS_IN_SECTION = 4


class FeaturedMovie(tk.Canvas):
    """A wide banner. The text is drawn on the picture, so it stays sharp at any size."""

    def __init__(self, parent: Any, movie: Movie, on_book: Any) -> None:
        self._scale = ctk.ScalingTracker.get_widget_scaling(parent)
        super().__init__(parent, bg=theme.BACKGROUND, highlightthickness=0, width=200, height=int(270 * self._scale))
        self._movie = movie
        self._image: ImageTk.PhotoImage | None = None
        self._button = primary_button(self, "Book now", on_book, width=130, bg_color=theme.BACKGROUND)
        self.bind("<Configure>", self._draw)

    def _draw(self, event: tk.Event) -> None:
        if event.width < 50:
            return
        self.delete("all")
        movie, s = self._movie, self._scale
        self._image = ImageTk.PhotoImage(artwork.featured(movie, event.width, event.height), master=self)
        self.create_image(0, 0, image=self._image, anchor="nw")

        def write(y: float, value: str, font: tuple, size: int, color: str) -> float:
            item = self.create_text(0, y, text=value, font=(font[0], -int(size * s), *font[2:]), fill=color,
                                    anchor="nw", width=event.width * .47)
            return self.bbox(item)[3]

        y = write(4 * s, f"★ {movie.score}  {movie.genre}, {movie.duration_text}", theme.STRONG, 14,
                  theme.STAR)
        y = write(y + 2 * s, movie.title, theme.HERO, 50 if event.width > 560 * s else 36, theme.TEXT)
        y = write(y + 4 * s, movie.description, theme.NORMAL, 14, "#DCCEF5")
        self.create_window(0, min(y + 14 * s, event.height - 42 * s), window=self._button, anchor="nw")


class DashboardScreen(ctk.CTkFrame):
    def __init__(self, parent: Any, app: "CinemaApp") -> None:
        super().__init__(parent, fg_color="transparent")
        self.app = app
        movies = app.services.catalog.now_showing()
        page = scroll_area(self)
        page.pack(fill="both", expand=True)
        page.grid_columnconfigure(0, weight=1)

        Banner(page, f"{self._greeting()}, {app.user.full_name.split()[0]}", "What would you like to watch?",
               picture="hall").grid(row=0, column=0, columnspan=2, sticky="ew", padx=(0, 10), pady=(0, 14))
        if movies:
            FeaturedMovie(page, movies[0], lambda: app.open_movie(movies[0])).grid(
                row=1, column=0, sticky="nsew", padx=(0, 16))
        else:
            Paragraph(page, "No shows are scheduled yet. Check again soon.").grid(row=1, column=0, sticky="ew")
        self._build_next_show(page).grid(row=1, column=1, sticky="nsew", padx=(0, 10))

        self._notes = app.services.catalog.availability()
        self._add_section(page, 2, "Now showing", movies[:CARDS_IN_SECTION])
        self._add_section(page, 4, "Coming soon", app.services.catalog.coming_soon()[:CARDS_IN_SECTION])

    def _add_section(self, page: Any, row: int, title: str, movies: list[Movie]) -> None:
        if not movies:
            return
        header = clear_frame(page)
        header.grid(row=row, column=0, columnspan=2, sticky="ew", padx=(0, 10), pady=(22, 10))
        text(header, title, theme.HEADING).pack(side="left")
        secondary_button(header, "See all", lambda: self.app.go("movies", section=title), height=32,
                         width=90).pack(side="right")
        grid = CardGrid(page, MovieCard.WIDTH)
        grid.grid(row=row + 1, column=0, columnspan=2, sticky="ew")
        grid.show(MovieCard(grid, movie, self.app.open_movie, self._notes[movie.id]) for movie in movies)

    def _greeting(self) -> str:
        hour = self.app.services.clock().hour
        return "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"

    def _build_next_show(self, parent: Any) -> ctk.CTkFrame:
        """The user's next ticket, with the two quick actions below it."""
        box = panel(parent, width=250)
        box.pack_propagate(False)
        booking = self.app.services.bookings.next_booking(self.app.user)
        text(box, "Your next show", theme.SMALL, theme.MUTED).pack(fill="x", padx=18, pady=(12, 0))
        if booking:
            show = booking.show
            text(box, show.movie.title, theme.HEADING, wraplength=210).pack(fill="x", padx=18)
            for value in (format_date(show.starts_at), f"{format_time(show.starts_at)}, {show.hall.name} hall",
                          f"Seats {booking.seats_text}"):
                text(box, value, wraplength=210, height=22).pack(fill="x", padx=18)
            secondary_button(box, "View ticket", lambda: self.app.go("confirmation", booking_id=booking.id),
                         height=34).pack(fill="x", padx=18, pady=(6, 0))
        else:
            text(box, "Nothing booked yet. Pick a movie and choose your seats.", wraplength=210).pack(
                fill="x", padx=18, pady=4)
        danger_button(box, "Cancel a booking", lambda: self.app.go("cancel"),
                      image=artwork.icon("cancel")).pack(
            side="bottom", fill="x", padx=18, pady=(6, 14))
        primary_button(box, "Book tickets", lambda: self.app.go("movies")).pack(
            side="bottom", fill="x", padx=18)
        return box
