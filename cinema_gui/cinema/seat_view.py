"""Works out what a customer sees from a seat. There are no graphics here, only simple rules.

The distances are approximate. They belong to the hall that the app draws, not to a real building.
"""
import math

from .models import Hall

# The hall in metres. The 3D hall and the seat preview both use these numbers.
SEAT_WIDTH, ROW_DEPTH, STEP = 1.05, 1.45, .36       # chair to chair, row to row, and how much a row is raised
AISLE = 1.1                                         # the path in the middle
FIRST_ROW = 5.3 + ROW_DEPTH / 2                     # from the screen to the first row
SCREEN_SHAPE = 2.1                                  # the width of the cinema screen divided by its height
SCREEN_BOTTOM = 1.0
EYE_HEIGHT = 1.35
CENTER_PART = .34                                   # the middle third of a row counts as the center


class HallSize:
    """The size of the room and its screen. A hall with more seats gets a larger screen."""

    def __init__(self, hall: Hall) -> None:
        self.half_width = (hall.cols * SEAT_WIDTH + AISLE) / 2 + 1.2
        self.screen_half = self.half_width * .88
        self.screen_top = SCREEN_BOTTOM + self.screen_half * 2 / SCREEN_SHAPE
        self.height = max(hall.rows * STEP + 3.2, self.screen_top + .5)


class SeatView:
    """The view from one seat, calculated from its row and column."""

    def __init__(self, hall: Hall, seat: str) -> None:
        self.seat = seat
        self._hall = hall
        self._row, self._col = divmod(hall.seats.index(seat), hall.cols)

    @property
    def row_letter(self) -> str:
        return self.seat[0]

    @property
    def distance(self) -> float:
        """Metres from the screen. Every row further back adds the depth of one row."""
        return FIRST_ROW + self._row * ROW_DEPTH

    @property
    def sideways(self) -> float:
        """Metres from the middle of the hall: below 0 is left, above 0 is right."""
        half_aisle = AISLE / 2 if self._col >= self._hall.cols // 2 else -AISLE / 2
        return (self._col - (self._hall.cols - 1) / 2) * SEAT_WIDTH + half_aisle

    @property
    def eye_height(self) -> float:
        return self._row * STEP + EYE_HEIGHT

    @property
    def position(self) -> str:
        """The rows are divided into three equal parts."""
        return ("Front", "Middle", "Back")[self._row * 3 // self._hall.rows]

    @property
    def side(self) -> str:
        """Left, Center or Right."""
        offset = (self._col - (self._hall.cols - 1) / 2) / (self._hall.cols / 2)      # from -1 to 1
        if abs(offset) <= CENTER_PART:
            return "Center"
        return "Left" if offset < 0 else "Right"

    @property
    def angle(self) -> int:
        """How many degrees you turn your head to face the middle of the screen."""
        return round(math.degrees(math.atan2(abs(self.sideways), self.distance)))
