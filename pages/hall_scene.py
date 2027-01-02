"""The 3D hall of the seat page: where everything stands, in metres.

Python works out every position here, with the same numbers as the desktop app.
pages/static/hall3d.js draws the scene in the browser and turns it with the mouse.

[OOP: CLASS AND OBJECT] One HallScene object is the 3D scene of one show.
[OOP: AGGREGATION]      It is made from the Show, and the Show has the Hall and the Movie.
[OOP: COMPOSITION]      It creates its own HallSize, and a SeatView for every chair.
UI: the 360 degree hall on the "Choose seats" page.
"""
from typing import Any

from cinema_management_system import (EYE_HEIGHT, ROW_DEPTH, SCREEN_BOTTOM, SCREEN_SHAPE, STEP, HallSize, SeatView,
                                      Show)

FRONT_WALL = 5.5            # x goes right, y goes forward to the screen and z goes up
SPACE_BEHIND = .5           # between the last row and the back wall


class HallScene:
    """Measures the hall of one show for the 3D picture."""

    def __init__(self, show: Show) -> None:
        self._show = show
        self._size = HallSize(show.hall)

    def _rows(self) -> list[dict[str, Any]]:
        """Every row stands one step higher than the row in front of it."""
        hall = self._show.hall
        return [{"y": -(row + .5) * ROW_DEPTH, "floor": row * STEP, "vip": hall.is_vip(hall.seats[row * hall.cols])}
                for row in range(hall.rows)]

    def _chairs(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        hall = self._show.hall
        return [{"seat": seat, "x": SeatView(hall, seat).sideways, "y": rows[index // hall.cols]["y"],
                 "z": rows[index // hall.cols]["floor"]} for index, seat in enumerate(hall.seats)]

    def to_dict(self) -> dict[str, Any]:
        """The whole scene as plain numbers, ready to be sent to the browser."""
        rows = self._rows()
        return {
            "title": self._show.movie.title,
            "halfWidth": self._size.half_width, "height": self._size.height,
            "back": -self._show.hall.rows * ROW_DEPTH - SPACE_BEHIND, "front": FRONT_WALL,
            "screen": {"half": self._size.screen_half, "low": SCREEN_BOTTOM, "high": self._size.screen_top,
                       "shape": SCREEN_SHAPE},
            "rowDepth": ROW_DEPTH, "eyeHeight": EYE_HEIGHT,
            "rows": rows, "chairs": self._chairs(rows),
        }
