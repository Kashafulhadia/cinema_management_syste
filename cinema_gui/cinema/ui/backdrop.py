"""The projector scene behind the welcome and sign in screens, with its moving light, dust and logo.

All positions are pixels of the original picture (1706 x 922). at() changes them to window pixels,
so everything stays in its place when the window gets another size.
"""
import random
import sys
import time
import tkinter as tk
from collections.abc import Callable
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps, ImageTk

from ..config import ASSETS_DIR
from . import artwork, motion, theme

PICTURE_SIZE = (1706, 922)
MIDDLE = 424                            # the logo and the form are centred on this line
SCREEN = ((962, 286), (1690, 80), (1700, 566), (940, 592))      # corners of the cinema screen
LAMPS = ((1307, 34), (1094, 57), (1019, 161))
GLOW_STEPS = 10
DUST = 26
DARK = "#05000C"


class Backdrop(tk.Canvas):
    LOGO_TOP, LOGO_SIZE = 78, 1.0       # place and size of the logo

    def __init__(self, parent: Any) -> None:
        super().__init__(parent, bg=DARK, highlightthickness=0, width=200, height=200)
        self.view = Image.new("RGB", (8, 8), DARK)          # the background as it is in the window now
        self._images: dict[str, ImageTk.PhotoImage] = {}
        self._glow: list[ImageTk.PhotoImage] = []
        self._dust = [(random.uniform(985, 1670), random.uniform(170, 560), random.uniform(5, 14),
                       random.uniform(.8, 2.2), random.random()) for _ in range(DUST)]
        self._start = time.perf_counter()
        self._size = (0, 0)
        self._timer: str | None = None
        self._animations: list[motion.Animation] = []
        self.bind("<Configure>", self._on_resize)

    # ---------- positions ----------
    def at(self, x: float, y: float) -> tuple[float, float]:
        """A point of the form: the form always fits in the window."""
        return x * self.zoom, self._size[1] / 2 + (y - PICTURE_SIZE[1] / 2) * self.zoom

    def _photo_at(self, x: float, y: float) -> tuple[float, float]:
        """A point of the photo: the photo always fills the window."""
        return x * self._fill, self._size[1] / 2 + (y - PICTURE_SIZE[1] / 2) * self._fill

    # ---------- drawing ----------
    def _on_resize(self, event: tk.Event) -> None:
        if (event.width, event.height) == self._size or event.width < 200 or event.height < 150:
            return
        self.stop_animations()
        self._size = width, height = event.width, event.height
        self.zoom = min(width / PICTURE_SIZE[0], height / PICTURE_SIZE[1])
        self._fill = max(width / PICTURE_SIZE[0], height / PICTURE_SIZE[1])
        photo = artwork.load(ASSETS_DIR / "backgrounds" / "sign_in.png")
        self.view = (ImageOps.fit(photo.convert("RGB"), (width, height), artwork.SMOOTH, centering=(0, .5))
                     if photo else Image.new("RGB", (width, height), DARK))
        self.delete("all")
        self.show_image("photo", self.view, 0, 0)
        self._build_glow()
        for number in range(DUST):
            self.create_oval(0, 0, 0, 0, fill="#D9F7A0" if number % 3 else "#C79BFF", width=0, tags=f"dust{number}")
        self.draw_logo()
        self.draw_content()
        self._move()

    def draw_content(self) -> None:
        """Each screen draws its own part here."""

    def show_image(self, name: str, picture: Image.Image, x: float, y: float, anchor: str = "nw",
                   tags: tuple[str, ...] = ()) -> None:
        self._images[name] = ImageTk.PhotoImage(picture, master=self)
        self.delete(name)
        self.create_image(x, y, image=self._images[name], anchor=anchor, tags=(name, *tags))

    def draw_logo(self) -> None:
        logo = artwork.load(ASSETS_DIR / "lockup.png")
        if logo:
            size = self.zoom * self.LOGO_SIZE
            picture = logo.resize((int(logo.width * size), int(logo.height * size)), artwork.SMOOTH)
            self.show_image("logo", picture, *self.at(MIDDLE + 6, self.LOGO_TOP), anchor="n")

    def _build_glow(self) -> None:
        """The cinema screen in several strengths of light. Showing them in turn makes it flicker softly."""
        corners = [self._photo_at(*corner) for corner in SCREEN]
        left, top = (int(min(c[i] for c in corners)) for i in (0, 1))
        right, bottom = (int(max(c[i] for c in corners)) + 1 for i in (0, 1))
        self._glow = []
        box = (max(left, 0), max(top, 0), min(right, self._size[0]), min(bottom, self._size[1]))
        if box[2] - box[0] < 10 or box[3] - box[1] < 10:
            return
        part = self.view.crop(box)
        mask = Image.new("L", part.size)
        ImageDraw.Draw(mask).polygon([(x - box[0], y - box[1]) for x, y in corners], fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(3))
        for step in range(GLOW_STEPS):
            light = ImageEnhance.Brightness(part).enhance(.84 + .34 * step / (GLOW_STEPS - 1))
            self._glow.append(ImageTk.PhotoImage(Image.composite(light, part, mask), master=self))
        self.create_image(box[0], box[1], image=self._glow[4], anchor="nw", tags="glow")

    # ---------- movement ----------
    def _move(self) -> None:
        """Runs about 25 times a second: the light swings, the dust floats through it."""
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = None
        now = time.perf_counter() - self._start
        if self._glow:
            strength = .65 * motion.wave(now, 5.2) + .35 * motion.wave(now, 1.7)
            self.itemconfigure("glow", image=self._glow[int(strength * (GLOW_STEPS - 1) + .5)])
        for number, (x, y, speed, size, phase) in enumerate(self._dust):
            x, y = 985 + (x - 985 + now * speed) % 685, y + 9 * motion.wave(now + phase * 9, 7)
            x, y = self._photo_at(x, y)
            size *= self._fill * (.4 + motion.wave(now + phase * 5, 4))
            self.coords(f"dust{number}", x - size, y - size, x + size, y + size)
        if motion.enabled:
            self._timer = self.after(40, self._move)

    def animate(self, seconds: float, draw: Callable[[float], object],
                done: Callable[[], object] | None = None) -> None:
        """Start an animation that ends by itself when the scene is redrawn or closed."""
        self._animations.append(motion.Animation(self, seconds, draw, done))

    def stop_animations(self) -> None:
        for animation in self._animations:
            animation.stop()
        self._animations = []

    def reveal(self, box: tuple[float, float, float, float], seconds: float,
               done: Callable[[], object] | None = None) -> None:
        """Uncover what is drawn inside this box, from top to bottom."""
        (left, top), (right, bottom) = self.at(*box[:2]), self.at(*box[2:])
        cover = self.view.crop((int(left), int(top), int(right), int(bottom))).convert("RGBA")
        slope = Image.linear_gradient("L").resize(cover.size)

        def draw(part: float) -> None:
            if part >= 1:
                self.delete("cover")
                return
            edge = part * 510
            cover.putalpha(slope.point(lambda v: int(max(0, min(255, 255 + v - edge)))))
            self.show_image("cover", cover, int(left), int(top))

        self.animate(seconds, draw, done)

    def fly_into_screen(self, done: Callable[[], object]) -> None:
        """After signing in: the camera moves into the cinema screen while the lights go down."""
        width, height = self._size
        x, y = self._photo_at(1330, 345)
        goal_width = width * .2
        goal_height = goal_width * height / width
        # Moving a quarter of the pixels is much faster, and nobody sees the difference while it moves.
        size = (width // 2 + 1, height // 2 + 1)
        dark, photo = Image.new("RGB", size, theme.BACKGROUND), self.view
        if self._timer:                         # the picture covers the light and the dust, so they can rest
            self.after_cancel(self._timer)
            self._timer = None
        paint = self._fast_painter()

        def draw(part: float) -> None:
            move = part * part * (3 - 2 * part)
            left, top = (x - goal_width / 2) * move, (y - goal_height / 2) * move
            right = width + (x + goal_width / 2 - width) * move
            bottom = height + (y + goal_height / 2 - height) * move
            frame = photo.resize(size, Image.Resampling.BILINEAR, box=(left, top, right, bottom))
            fade = max(0, (part - .55) / .45)
            paint(Image.blend(frame, dark, fade) if fade else frame)

        self.animate(.75, draw, done)

    def _fast_painter(self) -> Callable[[Image.Image], object]:
        """Returns a function that fills the whole window with a picture."""
        if sys.platform == "win32":             # Windows itself enlarges the picture, three times as fast
            from PIL import ImageWin
            sheet = tk.Frame(self, bg="")
            sheet.place(relwidth=1, relheight=1)
            self.update_idletasks()
            window = ImageWin.HWND(sheet.winfo_id())
            return lambda picture: ImageWin.Dib(picture).draw(window, (0, 0, *self._size))
        return lambda picture: self.show_image("flight", picture.resize(self._size), 0, 0)

    def destroy(self) -> None:
        self.stop_animations()
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = None
        super().destroy()
