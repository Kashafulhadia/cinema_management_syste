"""Reusable widgets shared by the screens."""
import tkinter as tk
from collections.abc import Callable, Iterable, Sequence
from typing import TYPE_CHECKING, Any

import customtkinter as ctk
from PIL import Image, ImageTk

from ..models import Movie
from . import artwork, theme

if TYPE_CHECKING:
    from .app import CinemaApp

Command = Callable[[], object]


# ---------- text and buttons ----------
def text(parent: Any, value: str, font: tuple = theme.NORMAL, color: str = theme.TEXT,
         **options: Any) -> ctk.CTkLabel:
    return ctk.CTkLabel(parent, text=value, font=font, text_color=color,
                        **{"anchor": "w", "justify": "left", **options})


class Paragraph(ctk.CTkLabel):
    """Text that wraps to the width it is given."""

    def __init__(self, parent: Any, value: str, color: str = theme.MUTED, font: tuple = theme.NORMAL,
                 **options: Any) -> None:
        super().__init__(parent, text=value, font=font, text_color=color,
                         **{"anchor": "w", "justify": "left", **options})
        # CTkLabel.bind would also report the inner label, whose width differs, and wrap forever.
        tk.Frame.bind(self, "<Configure>", self._wrap, add="+")

    def _wrap(self, event: tk.Event) -> None:
        width = int(event.width / ctk.ScalingTracker.get_widget_scaling(self)) - 8
        if abs(width - self.cget("wraplength")) > 4:
            self.configure(wraplength=max(width, 40))


def _button(parent: Any, label: str, command: Command, fill: str, hover: str, color: str,
            **options: Any) -> ctk.CTkButton:
    return ctk.CTkButton(parent, text=label, command=command, fg_color=fill, hover_color=hover,
                         text_color=color, **{"height": 40, "corner_radius": 20, "font": theme.STRONG,
                                              "text_color_disabled": theme.MUTED, **options})


def primary_button(parent: Any, label: str, command: Command, **options: Any) -> ctk.CTkButton:
    """The main action on a screen."""
    return _button(parent, label, command, theme.PRIMARY, theme.PRIMARY_HOVER, theme.BACKGROUND, **options)


def secondary_button(parent: Any, label: str, command: Command, **options: Any) -> ctk.CTkButton:
    return _button(parent, label, command, theme.RAISED, theme.ACCENT, theme.TEXT, **options)


def danger_button(parent: Any, label: str, command: Command, **options: Any) -> ctk.CTkButton:
    """Cancelling or deleting something."""
    return _button(parent, label, command, theme.DANGER, theme.DANGER_HOVER, "#FFFFFF", **options)


def entry(parent: Any, placeholder: str = "", **options: Any) -> ctk.CTkEntry:
    return ctk.CTkEntry(parent, placeholder_text=placeholder,
                        **{"height": 40, "corner_radius": 10, "border_width": 1, "font": theme.NORMAL,
                           "fg_color": "#2A0B55", "border_color": theme.ACCENT,
                           "text_color": theme.TEXT, "placeholder_text_color": theme.MUTED, **options})


def dropdown(parent: Any, values: Sequence[str], **options: Any) -> ctk.CTkOptionMenu:
    return ctk.CTkOptionMenu(parent, values=list(values),
                             **{"height": 40, "corner_radius": 10, "font": theme.NORMAL,
                                "fg_color": "#2A0B55", "button_color": theme.RAISED,
                                "button_hover_color": theme.ACCENT, "dropdown_fg_color": theme.RAISED,
                                "dropdown_hover_color": theme.ACCENT, "dropdown_font": theme.NORMAL,
                                "dynamic_resizing": False, **options})


def panel(parent: Any, **options: Any) -> ctk.CTkFrame:
    return ctk.CTkFrame(parent, **{"fg_color": theme.SURFACE, "corner_radius": 14, **options})


def clear_frame(parent: Any, **options: Any) -> ctk.CTkFrame:
    return ctk.CTkFrame(parent, fg_color="transparent", **options)


def scroll_area(parent: Any) -> ctk.CTkScrollableFrame:
    return ctk.CTkScrollableFrame(parent, fg_color="transparent", scrollbar_button_color=theme.LINE,
                                  scrollbar_button_hover_color=theme.ACCENT)


def picture(parent: Any, image: Image.Image, width: int, height: int) -> ctk.CTkLabel:
    return ctk.CTkLabel(parent, text="", image=ctk.CTkImage(image, size=(width, height)))


class Banner(tk.Canvas):
    """A photo with a title drawn on it. The photo is cropped to fit, never stretched."""

    def __init__(self, parent: Any, title: str, subtitle: str = "", picture: str = "hall",
                 height: int = 104, fade: tuple[float, float] = (.15, .75)) -> None:
        self._scale = ctk.ScalingTracker.get_widget_scaling(parent)
        super().__init__(parent, bg=theme.BACKGROUND, highlightthickness=0, width=200,
                         height=int(height * self._scale))
        self._title, self._subtitle, self._picture, self._fade = title, subtitle, picture, fade
        self._image: ImageTk.PhotoImage | None = None
        self.bind("<Configure>", self._draw)

    def _draw(self, event: tk.Event) -> None:
        if event.width < 50 or event.height < 20:
            return
        self.delete("all")
        self._image = ImageTk.PhotoImage(
            artwork.background(self._picture, event.width, event.height, *self._fade), master=self)
        self.create_image(0, 0, image=self._image, anchor="nw")
        y, room = event.height * (.38 if self._subtitle else .5), int(event.width * .62)
        self.create_text(2, y, text=self._title, anchor="w", fill=theme.TEXT, width=room,
                         font=(theme.DISPLAY, -int(38 * self._scale)))
        self.create_text(2, event.height * .77, text=self._subtitle, anchor="w", fill="#DCCEF5", width=room,
                         font=(theme.BODY, -int(14 * self._scale)))


# ---------- movies ----------
class MovieCard(ctk.CTkFrame):
    WIDTH = 196

    def __init__(self, parent: Any, movie: Movie, on_open: Callable[[Movie], object], note: str = "") -> None:
        super().__init__(parent, fg_color=theme.SURFACE, corner_radius=12, border_width=2,
                         border_color=theme.SURFACE)
        art = picture(self, artwork.poster(movie, *artwork.CARD_SIZE), 180, 270)
        art.configure(cursor="hand2")
        art.bind("<Button-1>", lambda _event: on_open(movie))
        art.pack(padx=8, pady=(8, 6))
        title = text(self, movie.title, theme.SUBHEADING, wraplength=170)
        title.pack(fill="x", padx=12)
        text(self, f"{movie.genre}, {movie.duration_text}", theme.SMALL, theme.MUTED).pack(fill="x", padx=12)
        rating = clear_frame(self)
        rating.pack(fill="x", padx=12)
        text(rating, f"★ {movie.score}", theme.STRONG, theme.STAR).pack(side="left")
        text(rating, movie.certificate, theme.SMALL, theme.MUTED).pack(side="right")
        text(self, note, theme.SMALL, theme.PRIMARY, height=20).pack(fill="x", padx=12)
        secondary_button(self, "View details", lambda: on_open(movie), height=34).pack(fill="x", padx=12,
                                                                                       pady=(6, 12))
        # The frame lights up while the mouse is anywhere on the card.
        tk.Frame.bind(self, "<Enter>", lambda _event: self.configure(border_color=theme.PRIMARY), add="+")
        tk.Frame.bind(self, "<Leave>", lambda _event: self.configure(border_color=theme.SURFACE), add="+")


class CardGrid(ctk.CTkFrame):
    """Places its cards in as many columns as fit, and again when the width changes."""

    def __init__(self, parent: Any, card_width: int, gap: int = 14) -> None:
        super().__init__(parent, fg_color="transparent")
        self._step = card_width + gap
        self._gap = gap
        self._cards: list[tk.Widget] = []
        self._columns = 0
        self.bind("<Configure>", self._on_resize)

    def show(self, cards: Iterable[tk.Widget]) -> None:
        for card in self._cards:
            card.destroy()
        self._cards = list(cards)
        self._place(self._columns or 4)

    def _on_resize(self, event: tk.Event) -> None:
        width = event.width / ctk.ScalingTracker.get_widget_scaling(self)
        columns = max(1, int((width + self._gap) // self._step))
        if columns != self._columns:
            self._place(columns)

    def _place(self, columns: int) -> None:
        self._columns = columns
        for index, card in enumerate(self._cards):
            card.grid(row=index // columns, column=index % columns, sticky="nw",
                      padx=(0, self._gap), pady=(0, self._gap))


# ---------- tables ----------
TableRow = tuple[Sequence[str], Sequence[tuple[str, str, Command]]]


class Table(ctk.CTkFrame):
    """Rows of text with buttons at the end of each row, a page at a time."""

    PAGE_SIZE = 10

    def __init__(self, parent: Any, columns: Sequence[str], empty: str) -> None:
        super().__init__(parent, fg_color="transparent")
        self._columns = columns
        self._empty = empty
        self._rows: list[TableRow] = []
        self._page = 0
        self._scale = ctk.ScalingTracker.get_widget_scaling(self)
        for index in range(len(columns)):
            self.grid_columnconfigure(index, weight=1)

    def show(self, rows: Iterable[TableRow]) -> None:
        """Each row is (cells, buttons) and each button is (label, 'plain' or 'danger', command)."""
        self._rows = list(rows)
        self._open_page(self._page)

    def _open_page(self, page: int) -> None:
        last_page = max(len(self._rows) - 1, 0) // self.PAGE_SIZE
        self._page = min(max(page, 0), last_page)
        for child in self.winfo_children():
            child.destroy()
        if not self._rows:
            Paragraph(self, self._empty).grid(row=0, column=0, columnspan=len(self._columns), sticky="ew",
                                              pady=20)
            return
        for index, name in enumerate(self._columns):
            self._cell(name, theme.SMALL, theme.MUTED).grid(row=0, column=index, sticky="w", padx=(0, 14))
        start = self._page * self.PAGE_SIZE
        for number, row in enumerate(self._rows[start:start + self.PAGE_SIZE]):
            self._draw_row(number * 2 + 1, *row)
        if last_page:
            self._draw_page_buttons(last_page)

    def _cell(self, value: str, font: tuple, color: str) -> tk.Label:
        """A plain Tk label: a table has many cells and CTkLabel is much slower to create."""
        return tk.Label(self, text=value, font=(font[0], -int(font[1] * self._scale), *font[2:]), fg=color,
                        bg=theme.BACKGROUND, justify="left", wraplength=int(120 * self._scale))

    def _draw_row(self, line: int, cells: Sequence[str], buttons: Sequence[tuple[str, str, Command]]) -> None:
        tk.Frame(self, height=1, bg=theme.LINE).grid(row=line, column=0, columnspan=len(self._columns) + 1,
                                                     sticky="ew")
        for index, value in enumerate(cells):
            self._cell(value, theme.STRONG if index == 0 else theme.NORMAL, theme.TEXT).grid(
                row=line + 1, column=index, sticky="w", padx=(0, 14), pady=9)
        if not buttons:
            return                          # an empty frame would still take up space
        box = clear_frame(self)
        box.grid(row=line + 1, column=len(self._columns), sticky="e")
        for label, kind, command in buttons:
            make = danger_button if kind == "danger" else secondary_button
            make(box, label, command, width=70, height=30).pack(side="left", padx=(6, 0))

    def _draw_page_buttons(self, last_page: int) -> None:
        bar = clear_frame(self)
        bar.grid(row=self.PAGE_SIZE * 2 + 2, column=0, columnspan=len(self._columns) + 1, pady=12)
        for label, step in (("Previous", -1), ("Next", 1)):
            target = self._page + step
            secondary_button(bar, label, lambda page=target: self._open_page(page), height=32, width=100,
                         state="normal" if 0 <= target <= last_page else "disabled").pack(
                side="left" if step < 0 else "right")
        text(bar, f"Page {self._page + 1} of {last_page + 1}", color=theme.MUTED).pack(padx=16)


# ---------- popups ----------
class Popup(ctk.CTkToplevel):
    """A window that must be answered before going back to the app."""

    def __init__(self, app: "CinemaApp", title: str) -> None:
        super().__init__(app, fg_color=theme.SURFACE)
        self.withdraw()
        self.app = app
        self.title(title)
        self.resizable(False, False)
        self.transient(app)
        self.bind("<Escape>", lambda _event: self.destroy())
        self.body = clear_frame(self)
        self.body.pack(fill="both", expand=True, padx=26, pady=22)

    def open(self) -> None:
        self.update_idletasks()
        x = self.app.winfo_rootx() + (self.app.winfo_width() - self.winfo_reqwidth()) // 2
        y = self.app.winfo_rooty() + (self.app.winfo_height() - self.winfo_reqheight()) // 2
        self.wm_geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        self.focus_set()


class ConfirmPopup(Popup):
    def __init__(self, app: "CinemaApp", title: str, message: str, yes: str, no: str,
                 on_yes: Command) -> None:
        super().__init__(app, title)
        self._on_yes = on_yes
        text(self.body, title, theme.HEADING).pack(fill="x")
        text(self.body, message, color=theme.MUTED, wraplength=380).pack(fill="x", pady=(6, 20))
        danger_button(self.body, yes, self.accept).pack(side="right")
        secondary_button(self.body, no, self.destroy).pack(side="right", padx=10)
        self.open()

    def accept(self) -> None:
        self.destroy()
        self.app.attempt(self._on_yes)


class FormPopup(Popup):
    """Builds a form from a list of (key, label, options). Options is None for typed text."""

    def __init__(self, app: "CinemaApp", title: str, save_label: str,
                 fields: Sequence[tuple[str, str, Sequence[str] | None]],
                 values: dict[str, str], on_save: Callable[[dict[str, str]], object]) -> None:
        super().__init__(app, title)
        self._on_save = on_save
        self.inputs: dict[str, ctk.CTkEntry | ctk.CTkOptionMenu] = {}
        text(self.body, title, theme.HEADING).pack(fill="x", pady=(0, 6))
        columns = 2 if len(fields) > 6 else 1           # a long form would not fit on a small screen
        width = 320 if columns == 2 else 440
        grid = clear_frame(self.body)
        grid.pack(fill="x")
        for index, (key, label, options) in enumerate(fields):
            cell = clear_frame(grid)
            cell.grid(row=index // columns, column=index % columns, padx=(0 if index % columns == 0 else 18, 0))
            text(cell, label, theme.SMALL, theme.MUTED).pack(fill="x", pady=(5, 0))
            if options is None:
                box: Any = entry(cell, width=width, height=36)
                box.insert(0, values.get(key, ""))
            else:
                box = dropdown(cell, options, width=width, height=36, dynamic_resizing=False)
                box.set(values.get(key) or options[0])
            box.pack(fill="x")
            self.inputs[key] = box
        self.error = text(self.body, "", theme.NORMAL, theme.ERROR, wraplength=430)
        self.error.pack(fill="x", pady=6)
        primary_button(self.body, save_label, self.save).pack(side="right")
        secondary_button(self.body, "Close", self.destroy).pack(side="right", padx=10)
        self.bind("<Return>", lambda _event: self.save())
        self.open()

    def save(self) -> None:
        values = {key: box.get() for key, box in self.inputs.items()}
        if self.app.attempt(lambda: self._on_save(values),
                            on_error=lambda message: self.error.configure(text=message)):
            self.destroy()
