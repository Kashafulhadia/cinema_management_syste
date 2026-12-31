"""The panel "YOUR VIEW FROM THIS SEAT".

How the picture is drawn:
  1. The eye is placed in the chair: how far from the screen, how far to the side and how high.
  2. For every column of the picture we look along one line into the hall. The line meets the front
     wall or a side wall, and we know how far away that is.
  3. Something twice as far away is drawn half as tall. That one rule makes the whole perspective.
When another seat is chosen, the eye moves there in small steps, so the view glides.
"""
import math
import tkinter as tk
from dataclasses import astuple, dataclass
from functools import lru_cache
from typing import Any

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter, ImageTk

from ..models import Hall, Movie, Show
from ..seat_view import AISLE, FIRST_ROW, ROW_DEPTH, SCREEN_BOTTOM, SCREEN_SHAPE, SEAT_WIDTH, STEP, HallSize, SeatView
from . import artwork, motion, theme
from .components import clear_frame, text

LENS = .46                  # a larger number shows a smaller part of the hall
HEAD_TURN = .7              # how much people turn towards the screen: 0 is not at all, 1 is completely
LOOK_UP = .75
MOVE_SECONDS = .35
SMALLEST_ROUND = 8          # Pillow cannot round the corners of smaller boxes, in pixels
NEON = (2.2, 5.2, 8.2, 11.2, 14.2, 17.2)       # the lamps on the side walls, in metres from the screen


@dataclass(frozen=True)
class Eye:
    """Where the customer's eyes are, in metres, and how far the head is turned (in radians)."""
    sideways: float
    distance: float
    height: float
    turn: float

    @classmethod
    def in_seat(cls, view: SeatView) -> "Eye":
        # From the center you look straight ahead. From the sides you turn towards the screen.
        turn = 0.0 if view.side == "Center" else math.atan2(-view.sideways, view.distance) * HEAD_TURN
        return cls(view.sideways, view.distance, view.eye_height, turn)

    def towards(self, goal: "Eye", part: float) -> "Eye":
        return Eye(*(now + (end - now) * part for now, end in zip(astuple(self), astuple(goal))))


@lru_cache(maxsize=4)
def movie_frame(movie: Movie) -> Image.Image:
    """The part of the poster that fills the wide screen."""
    poster = artwork.screen_picture(movie)
    height = min(int(poster.width / SCREEN_SHAPE), poster.height)
    top = int((poster.height - height) * .35)
    return poster.crop((0, top, poster.width, top + height)).resize((600, int(600 / SCREEN_SHAPE)), artwork.SMOOTH)


def mix(color: str, other: str, part: float) -> tuple[int, ...]:
    """A colour between two colours."""
    pairs = ((int(color[i:i + 2], 16), int(other[i:i + 2], 16)) for i in (1, 3, 5))
    return tuple(int(a + (b - a) * min(max(part, 0), 1)) for a, b in pairs)


class ViewPainter:
    """Draws one picture of the hall, seen by one eye."""

    def __init__(self, hall: Hall, movie: Movie, eye: Eye, width: int, height: int) -> None:
        self._hall, self._size, self._eye = hall, HallSize(hall), eye
        self._width, self._height = width, height
        self._zoom = width * LENS
        rise = ((SCREEN_BOTTOM + self._size.screen_top) / 2 - eye.height) * LOOK_UP
        self._eye_level = height * .47 + rise / eye.distance * self._zoom
        self._movie = movie_frame(movie)
        self._image = Image.new("RGB", (width, height), "#07000F")
        self._draw = ImageDraw.Draw(self._image)

    def paint(self) -> Image.Image:
        for column in range(self._width):
            self._paint_column(column)
        self._add_light()
        self._paint_chairs()
        return self._image

    def _y(self, height: float, away: float) -> float:
        """The picture row of something at this height. The further away, the closer to eye level."""
        return self._eye_level - (height - self._eye.height) * self._zoom / away

    def _paint_column(self, column: int) -> None:
        eye, half = self._eye, self._size.half_width
        angle = math.atan((column - self._width / 2) / self._zoom)
        direction = angle + eye.turn
        meets_front = eye.sideways + eye.distance * math.tan(direction)     # where the line meets the front wall
        if abs(meets_front) <= half:
            line = eye.distance / math.cos(direction)
            color = mix(theme.RAISED, "#12001F", .45)
        else:
            wall = math.copysign(half, meets_front)
            line = (wall - eye.sideways) / math.sin(direction)
            from_screen = eye.distance - line * math.cos(direction)
            color = mix(theme.RAISED, "#0B0016", .35 + from_screen / 22)    # the light of the screen fades
            if any(abs(from_screen - lamp) < .07 for lamp in NEON):
                self._paint_wall(column, line * math.cos(angle), color)
                away = line * math.cos(angle)
                self._draw.line((column, self._y(self._size.height * .8, away), column,
                                 self._y(self._size.height * .3, away)), fill=theme.PRIMARY if wall < 0 else theme.PINK)
                return
        away = line * math.cos(angle)
        self._paint_wall(column, away, color)
        if abs(meets_front) <= self._size.screen_half:
            self._paint_screen(column, away, meets_front)

    def _paint_wall(self, column: int, away: float, color: tuple[int, ...]) -> None:
        top, bottom = self._y(self._size.height, away), self._y(0, away)
        self._draw.line((column, top, column, bottom), fill=color)
        self._draw.line((column, bottom, column, self._height), fill="#160229")

    def _paint_screen(self, column: int, away: float, place: float) -> None:
        """Copy one thin strip of the movie, as tall as the screen looks from here."""
        top, bottom = round(self._y(self._size.screen_top, away)), round(self._y(SCREEN_BOTTOM, away))
        part = (place + self._size.screen_half) / (self._size.screen_half * 2)
        source = min(int(part * self._movie.width), self._movie.width - 1)
        strip = self._movie.resize((1, max(bottom - top, 1)), Image.Resampling.BILINEAR,
                                   box=(source, 0, source + 1, self._movie.height))
        self._image.paste(strip, (column, top))

    def _add_light(self) -> None:
        """The bright screen shines softly on everything around it."""
        small = self._image.resize((self._width // 6, self._height // 6)).filter(ImageFilter.GaussianBlur(7))
        glow = small.resize(self._image.size, Image.Resampling.BICUBIC)
        self._image = Image.blend(self._image, Image.composite(self._image, glow, self._image.convert("L")), .35)
        self._draw = ImageDraw.Draw(self._image)

    def _paint_chairs(self) -> None:
        """The backs of the chairs in front of the customer, the furthest row first."""
        for row in range(self._hall.rows):
            ahead = self._eye.distance - (FIRST_ROW + row * ROW_DEPTH)
            if ahead < .6:
                return                          # this row is beside or behind the eye
            for col in range(self._hall.cols):
                gap = AISLE / 2 if col >= self._hall.cols // 2 else -AISLE / 2
                side = (col - (self._hall.cols - 1) / 2) * SEAT_WIDTH + gap - self._eye.sideways
                self._paint_chair(side, ahead, row * STEP)

    def _paint_chair(self, side: float, ahead: float, floor: float) -> None:
        turn = self._eye.turn
        away = side * math.sin(turn) + ahead * math.cos(turn)
        if away < .6:
            return
        middle = self._width / 2 + (side * math.cos(turn) - ahead * math.sin(turn)) / away * self._zoom
        scale = self._zoom / away
        shade = 1 - away / 14                   # nearer chairs are darker, because the light comes from the front
        body, rim = mix("#43207A", "#1A0838", shade), mix("#7A45B8", "#9A5BE0", shade)
        for half, top, bottom, radius in ((.37, 1.02, -.5, .1), (.31, 1.22, .92, .1)):
            box = (middle - half * scale, self._y(floor + top, away), middle + half * scale, self._y(floor + bottom, away))
            if box[2] > 0 and box[0] < self._width:
                is_tiny = min(box[2] - box[0], box[3] - box[1]) < SMALLEST_ROUND
                self._draw.rounded_rectangle(box, 0 if is_tiny else radius * scale, fill=body, outline=rim)


class SeatViewPreview(ctk.CTkFrame):
    """Shows the view from one seat with its details. Call show(seat), or show(None) when no seat is chosen."""

    DETAILS = ("Seat", "Row", "Distance", "Position", "Angle")

    def __init__(self, parent: Any, show: Show) -> None:
        super().__init__(parent, fg_color="transparent")
        self._show = show
        self.seat: str | None = None
        self._eye: Eye | None = None
        self._photo: ImageTk.PhotoImage | None = None
        self._animation: motion.Animation | None = None
        text(self, "YOUR VIEW FROM THIS SEAT", theme.STRONG, theme.PRIMARY).pack(fill="x", pady=(0, 4))
        self._build_details()
        self._picture = tk.Canvas(self, bg="#07000F", highlightthickness=1, highlightbackground=theme.LINE,
                                 width=100, height=100)
        self._picture.pack(fill="both", expand=True)
        self._picture.bind("<Configure>", lambda _event: self._draw_view(self._eye))

    def _build_details(self) -> None:
        box = clear_frame(self)
        box.pack(side="bottom", fill="x", pady=(5, 0))
        self.details: dict[str, ctk.CTkLabel] = {}
        for index, name in enumerate(self.DETAILS):
            row, column = divmod(index, 3)
            cell = clear_frame(box)
            cell.grid(row=row, column=column, sticky="ew", columnspan=2 if name == "Angle" else 1)
            box.grid_columnconfigure(column, weight=1, uniform="details")
            text(cell, name, (theme.BODY, 11), theme.MUTED, height=14).pack(fill="x")
            self.details[name] = text(cell, "–", theme.STRONG, height=18)
            self.details[name].pack(fill="x")

    def show(self, seat: str | None) -> None:
        """Move the view to another seat."""
        if seat == self.seat:
            return
        self.seat = seat
        self._stop()
        if seat is None:
            self._eye = None
            self._fill_details(None)
            self._draw_view(None)
            return
        view = SeatView(self._show.hall, seat)
        self._fill_details(view)
        goal = Eye.in_seat(view)
        start, self._eye = self._eye or Eye(0, goal.distance + 3, goal.height + 1, 0), goal
        self._animation = motion.Animation(
            self, MOVE_SECONDS, lambda part: self._draw_view(start.towards(goal, motion.smooth(part)), part < 1))

    def _fill_details(self, view: SeatView | None) -> None:
        values = ("–",) * len(self.DETAILS) if view is None else (
            view.seat, view.row_letter, f"about {view.distance:.0f} m", view.position,
            f"{view.side}, {view.angle}°" if view.side != "Center" else "Center, straight")
        for name, value in zip(self.DETAILS, values):
            self.details[name].configure(text=value)

    def _draw_view(self, eye: Eye | None, is_moving: bool = False) -> None:
        width, height = self._picture.winfo_width(), self._picture.winfo_height()
        if width < 60 or height < 40:
            return
        self._picture.delete("all")
        unit = ctk.ScalingTracker.get_widget_scaling(self)
        if eye is None:
            self._picture.create_text(width / 2, height / 2, text="Choose a seat to see the screen from it.",
                                     fill=theme.MUTED, width=width * .8, justify="center",
                                     font=(theme.BODY, -int(13 * unit)))
            return
        sharp = 1 if is_moving else 2           # the last picture is drawn twice as large, for smooth edges
        picture = ViewPainter(self._show.hall, self._show.movie, eye, width * sharp, height * sharp).paint()
        if sharp > 1:
            picture = picture.resize((width, height), artwork.SMOOTH)
        self._photo = ImageTk.PhotoImage(picture, master=self)
        self._picture.create_image(0, 0, image=self._photo, anchor="nw")
        self._draw_label(unit)

    def _draw_label(self, unit: float) -> None:
        """The number of the seat in the corner."""
        left, top = 8 * unit, 8 * unit
        self._picture.create_rectangle(left, top, left + 58 * unit, top + 20 * unit, fill=theme.STAR, width=0)
        self._picture.create_text(left + 29 * unit, top + 10 * unit, text=f"Seat {self.seat}", fill=theme.BACKGROUND,
                                 font=(theme.BODY, -int(12 * unit), "bold"))

    def _stop(self) -> None:
        if self._animation:
            self._animation.stop()
            self._animation = None

    def destroy(self) -> None:
        self._stop()
        super().destroy()
