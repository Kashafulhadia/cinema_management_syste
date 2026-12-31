"""Everything that moves asks here first, so all animations can be switched off in one place."""
import ctypes
import math
import sys
import time
import tkinter as tk
from collections.abc import Callable

FRAME_MS = 16


def _wanted_by_windows() -> bool:
    """False when "Animation effects" is off in the Windows accessibility settings."""
    if sys.platform != "win32":
        return True
    answer = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(answer), 0)
    return bool(answer.value)


enabled = _wanted_by_windows()


def smooth(part: float) -> float:
    """Change steady progress (0 to 1) into a movement that starts fast and ends softly."""
    return 1 - (1 - min(max(part, 0), 1)) ** 3


def wave(seconds: float, period: float) -> float:
    """A number that swings softly between 0 and 1."""
    return .5 - .5 * math.cos(2 * math.pi * seconds / period)


def next_frame(started: float) -> int:
    """How many milliseconds to wait, so that drawing and waiting together take one frame."""
    return max(1, FRAME_MS - int((time.perf_counter() - started) * 1000))


class Animation:
    """Calls draw(part) with part growing from 0 to 1, then done(). It stops when the widget is destroyed."""

    def __init__(self, widget: tk.Misc, seconds: float, draw: Callable[[float], object],
                 done: Callable[[], object] | None = None) -> None:
        self._widget, self._seconds, self._draw, self._done = widget, seconds, draw, done
        self._start = time.perf_counter()
        self._timer: str | None = None
        self._step()

    def _step(self) -> None:
        self._timer = None
        if not self._widget.winfo_exists():
            return
        now = time.perf_counter()
        part = min((now - self._start) / self._seconds, 1) if enabled else 1
        self._draw(part)
        if part < 1:
            self._timer = self._widget.after(next_frame(now), self._step)
        elif self._done:
            self._done()

    def stop(self) -> None:
        if self._timer:
            self._widget.after_cancel(self._timer)
            self._timer = None
