"""The loading screen that opens first. It prepares the slow parts, so the app feels quick later."""
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

from ..config import APP_NAME
from . import artwork, theme
from .backdrop import MIDDLE, Backdrop

if TYPE_CHECKING:
    from .app import CinemaApp

CHECK_MS = 60
LAST_PAUSE = 350            # milliseconds the full bar stays visible
BAR = (224, 560, 624, 568)  # place of the loading bar


class WelcomeScreen(Backdrop):
    def __init__(self, app: "CinemaApp", on_done: Callable[[], object]) -> None:
        super().__init__(app)
        self._on_done = on_done
        self._message, self._progress = "", 0.0
        # The posters are opened by helper threads, so the scene keeps moving. Tkinter itself is never
        # used there: the threads only fill the picture memory in artwork.py.
        self._helpers = ThreadPoolExecutor(max_workers=3)
        self._jobs = [self._helpers.submit(artwork.poster, movie, *artwork.CARD_SIZE)
                      for movie in app.services.catalog.movies()]
        self._intro_done = False
        self._step_timer: str | None = self.after(CHECK_MS, self._check)

    def draw_content(self) -> None:
        self.create_text(*self.at(MIDDLE, 500), text=f"Welcome to {APP_NAME}", fill=theme.TEXT,
                         font=(theme.BODY, -int(28 * self.zoom), "bold"))
        self.create_rectangle(0, 0, 0, 0, fill="#2A0B55", width=0, tags="track")
        self.create_rectangle(0, 0, 0, 0, fill=theme.PRIMARY, width=0, tags="bar")
        self.create_text(*self.at(MIDDLE, 598), fill=theme.MUTED, font=(theme.BODY, -int(20 * self.zoom)),
                         tags="message")
        self._draw_progress()
        if not self._intro_done:
            self._intro_done = True
            self.reveal((150, 70, 700, 630), .8)

    def _draw_progress(self) -> None:
        left, top, right, bottom = BAR
        self.coords("track", *self.at(left, top), *self.at(right, bottom))
        self.coords("bar", *self.at(left, top), *self.at(left + (right - left) * self._progress, bottom))
        self.itemconfigure("message", text=self._message)

    def _check(self) -> None:
        """Look how far the helpers are. The 3D part comes last because it must run here."""
        ready = sum(job.done() for job in self._jobs)
        self._progress = ready / (len(self._jobs) + 1)
        self._message = "Loading posters" if ready < len(self._jobs) else "Opening the cinema hall"
        if ready == len(self._jobs):
            if self._size[0]:
                self._draw_progress()
                self.update_idletasks()
            load_hall_3d()
            self._message, self._progress = "Ready", 1.0
            self._step_timer = self.after(LAST_PAUSE, self._finish)
        else:
            self._step_timer = self.after(CHECK_MS, self._check)
        if self._size[0]:
            self._draw_progress()

    def _finish(self) -> None:
        self._step_timer = None
        self._on_done()

    def destroy(self) -> None:
        if self._step_timer:
            self.after_cancel(self._step_timer)
            self._step_timer = None
        self._helpers.shutdown(wait=False, cancel_futures=True)
        super().destroy()


def load_hall_3d() -> type | None:
    """Return the Hall3D class, or None when Panda3D is not installed. Then the simple map is used."""
    try:
        from .hall_3d import Hall3D, engine
        engine()
        return Hall3D
    except Exception:           # a missing library or a computer without 3D must not stop the app
        logging.warning("The 3D hall is not available", exc_info=True)
        return None
