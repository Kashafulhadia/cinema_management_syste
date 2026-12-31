# One hall and its seats.
# OOP concept : CLASS and OBJECT
# Where       : class Hall
# Why         : keeps the rows, seats and VIP rows of one hall together
# UI path     : Main Menu > Admin section > Manage halls > Add a hall

from errors import InvalidSeatError
from helpers import split_seat


# [R1: CLASSES AND OBJECTS] Each hall is one Hall object that knows its rows and VIP seats.
# UI: Main Menu > Admin section > Manage halls > Add a hall
class Hall:
    def __init__(self, hall_no, rows, cols, vip_rows=0, name=""):
        self.hall_no = hall_no
        self.rows = rows
        self.cols = cols
        self.vip_rows = vip_rows          # the last rows are VIP rows
        self.name = name

    def all_seats(self):
        seats = []
        for r in range(self.rows):
            for c in range(1, self.cols + 1):
                seats.append(chr(65 + r) + str(c))      # A1, A2, B1 ...
        return seats

    def total_seats(self):
        return self.rows * self.cols

    def seat_exists(self, label):
        try:
            row, col = split_seat(label)
        except InvalidSeatError:
            return False
        return row < self.rows and 1 <= col <= self.cols

    def is_vip_seat(self, label):
        row, _ = split_seat(label)
        return self.vip_rows > 0 and row >= self.rows - self.vip_rows

    def vip_seats(self):
        return [s for s in self.all_seats() if self.is_vip_seat(s)]

    def regular_seats(self):
        return [s for s in self.all_seats() if not self.is_vip_seat(s)]

    def title(self):
        if self.name:
            return f"Hall {self.hall_no} - {self.name}"
        return f"Hall {self.hall_no}"

    def draw_map(self, booked):
        """Draw the seats as text. [ ] is free and [X] is booked."""
        lines = ["SCREEN".center(4 + self.cols * 4)]
        lines.append("    " + "".join(str(c).center(4) for c in range(1, self.cols + 1)))
        for r in range(self.rows):
            letter = chr(65 + r)
            cells = ""
            for c in range(1, self.cols + 1):
                cells += "[X] " if f"{letter}{c}" in booked else "[ ] "
            tag = "VIP" if self.is_vip_seat(f"{letter}1") else ""
            lines.append(f" {letter}  {cells}{tag}")
        return "\n".join(lines)

    def to_dict(self):
        return {"hall_no": self.hall_no, "rows": self.rows, "cols": self.cols,
                "vip_rows": self.vip_rows, "name": self.name}

    @classmethod
    def from_dict(cls, data):
        return cls(data["hall_no"], data["rows"], data["cols"],
                   data.get("vip_rows", 0), data.get("name", ""))
