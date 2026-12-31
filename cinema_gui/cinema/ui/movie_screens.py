"""The movie list, the page of one movie and the show times."""
from itertools import groupby
from typing import TYPE_CHECKING, Any

import customtkinter as ctk

from ..config import GENRES
from ..models import Movie, Show, format_date, format_time, money
from . import artwork, theme
from .components import (Banner, CardGrid, MovieCard, Paragraph, clear_frame, dropdown, entry, panel,
                         picture, primary_button, secondary_button, scroll_area, text)

if TYPE_CHECKING:
    from .app import CinemaApp


ALL_GENRES = "All genres"


class MoviesScreen(ctk.CTkFrame):
    """Four sections, a genre filter and a search box."""

    SECTIONS = ("Now showing", "Featured", "Coming soon", "All movies")

    def __init__(self, parent: Any, app: "CinemaApp", section: str = "Now showing") -> None:
        super().__init__(parent, fg_color="transparent")
        self.app = app
        Banner(self, "Movies", "Pick a movie to see its times and book seats.", picture="lounge").pack(
            fill="x", padx=(0, 16))
        bar = clear_frame(self)
        bar.pack(fill="x", padx=(0, 16), pady=12)
        self.section = ctk.CTkSegmentedButton(
            bar, values=list(self.SECTIONS), command=lambda _name: self.refresh(), height=38, font=theme.STRONG,
            fg_color=theme.SURFACE, unselected_color=theme.SURFACE, unselected_hover_color=theme.RAISED,
            selected_color=theme.ACCENT, selected_hover_color=theme.ACCENT, text_color=theme.TEXT)
        self.section.set(section)
        self.section.pack(side="left")
        self.search = entry(bar, "Search movies", width=200)
        self.search.pack(side="right")
        self.search.bind("<KeyRelease>", lambda _event: self.refresh())
        self.genre = dropdown(bar, (ALL_GENRES, *GENRES), command=lambda _name: self.refresh(), width=140)
        self.genre.pack(side="right", padx=10)
        page = scroll_area(self)
        page.pack(fill="both", expand=True)
        self._empty = Paragraph(page, "No movie matches. Try another section, genre or word.")
        self.grid_view = CardGrid(page, MovieCard.WIDTH)
        self.grid_view.pack(fill="x")
        self._notes = app.services.catalog.availability()
        self._shown: list[int] | None = None
        self.refresh()

    def _section_movies(self) -> list[Movie]:
        catalog = self.app.services.catalog
        return {"Now showing": catalog.now_showing, "Featured": catalog.featured,
                "Coming soon": catalog.coming_soon, "All movies": catalog.movies}[self.section.get()]()

    def refresh(self) -> None:
        found = {movie.id for movie in self.app.services.catalog.movies(self.search.get())}
        genre = self.genre.get()
        movies = [m for m in self._section_movies() if m.id in found and genre in (ALL_GENRES, m.genre)]
        if self._shown == [movie.id for movie in movies]:
            return
        self._shown = [movie.id for movie in movies]
        self.grid_view.show(MovieCard(self.grid_view, movie, self.app.open_movie, self._notes[movie.id])
                            for movie in movies)
        if movies:
            self._empty.pack_forget()
        else:
            self._empty.pack(fill="x", before=self.grid_view)


class MovieDetailsScreen(ctk.CTkFrame):
    def __init__(self, parent: Any, app: "CinemaApp", movie_id: int) -> None:
        super().__init__(parent, fg_color="transparent")
        self.app = app
        self.selected: Show | None = None
        self._buttons: dict[int, ctk.CTkButton] = {}
        movie = app.services.catalog.movie(movie_id)
        shows = app.services.catalog.upcoming_shows(movie_id)

        secondary_button(self, "Back to movies", lambda: app.go("movies"), height=34, width=130).pack(anchor="w")
        body = clear_frame(self)
        body.pack(fill="both", expand=True, pady=(14, 0))
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        picture(body, artwork.poster(movie, 540, 810), 270, 405).grid(row=0, column=0, sticky="nw", padx=(0, 28))
        info = scroll_area(body)
        info.grid(row=0, column=1, sticky="nsew")

        text(info, movie.title, theme.HERO).pack(fill="x")
        text(info, f"★ {movie.score}   {movie.genre}, {movie.duration_text}, rated {movie.certificate}",
             theme.STRONG, theme.STAR).pack(fill="x", pady=(0, 8))
        Paragraph(info, movie.description).pack(fill="x", padx=(0, 12))
        text(info, "Dates and times", theme.HEADING).pack(fill="x", pady=(16, 0))
        if not shows:
            note = app.services.catalog.availability()[movie.id]
            Paragraph(info, f"{note}. Tickets are not on sale yet.").pack(fill="x")
        for day, group in groupby(shows, key=lambda show: format_date(show.starts_at)):
            text(info, day, theme.STRONG).pack(fill="x", pady=(8, 4))
            row = CardGrid(info, 150, gap=10)
            row.pack(fill="x")
            row.show([self._time_button(row, show) for show in group])

        bar = clear_frame(body)
        bar.grid(row=1, column=1, sticky="ew", pady=(10, 4))
        self._choice = text(bar, "", theme.STRONG)
        self._choice.pack(side="left")
        self.book_button = primary_button(bar, "Book now", self.book, width=160)
        self.book_button.pack(side="right", padx=(0, 16))
        if shows:
            self.choose(shows[0])
        else:
            self.book_button.configure(state="disabled", fg_color=theme.RAISED)

    def _time_button(self, parent: Any, show: Show) -> ctk.CTkButton:
        button = secondary_button(parent, f"{format_time(show.starts_at)}\n{show.hall.name}, {money(show.price)}",
                              lambda: self.choose(show), width=150, height=54, corner_radius=10)
        self._buttons[show.id] = button
        return button

    def choose(self, show: Show) -> None:
        self.selected = show
        for show_id, button in self._buttons.items():
            chosen = show_id == show.id
            button.configure(fg_color=theme.ACCENT if chosen else theme.RAISED,
                             hover_color=theme.ACCENT if chosen else theme.RAISED,
                             border_width=2 if chosen else 0, border_color=theme.PRIMARY)
        self._choice.configure(text=f"{format_date(show.starts_at)}, {format_time(show.starts_at)}")

    def book(self) -> None:
        if self.selected:
            self.app.go("seats", show_id=self.selected.id)


class ShowTimesScreen(ctk.CTkFrame):
    """Every show of one day, movie by movie."""

    def __init__(self, parent: Any, app: "CinemaApp") -> None:
        super().__init__(parent, fg_color="transparent")
        self.app = app
        Banner(self, "Show times", "Choose a day, then a time.", picture="tunnel").pack(fill="x", padx=(0, 16))
        self._days: dict[str, list[Show]] = {}
        for show in app.services.catalog.upcoming_shows():
            self._days.setdefault(f"{show.starts_at:%a} {show.starts_at.day} {show.starts_at:%b}", []).append(show)
        if not self._days:
            Paragraph(self, "No shows are scheduled yet. Check again soon.").pack(fill="x", pady=20)
            return
        self.day = dropdown(self, tuple(self._days), command=self.open_day, width=200)
        self.day.pack(anchor="w", pady=12)
        self._page = scroll_area(self)
        self._page.pack(fill="both", expand=True)
        self.open_day(next(iter(self._days)))

    def open_day(self, day: str) -> None:
        for child in self._page.winfo_children():
            child.destroy()
        shows = sorted(self._days[day], key=lambda show: (show.movie.title, show.starts_at))
        for movie, group in groupby(shows, key=lambda show: show.movie):
            row = panel(self._page)
            row.pack(fill="x", padx=(0, 10), pady=(0, 10))
            picture(row, artwork.poster(movie, 120, 180), 60, 90).pack(side="left", padx=12, pady=10)
            info = clear_frame(row)
            info.pack(side="left", padx=(4, 20))
            text(info, movie.title, theme.HEADING, width=190).pack(fill="x")
            text(info, f"{movie.genre}, {movie.duration_text}, {movie.certificate}", theme.SMALL,
                 theme.MUTED).pack(fill="x")
            for show in group:
                secondary_button(row, f"{format_time(show.starts_at)}\n{show.hall.name}, {money(show.price)}",
                                 lambda show_id=show.id: self.app.go("seats", show_id=show_id), width=150,
                                 height=54, corner_radius=10).pack(side="left", padx=(0, 10))
