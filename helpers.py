# Small functions for validation, dates, seats, tables and keyboard input.
# OOP concept : ENCAPSULATION, only in IdGenerator (private __next)
# Where       : the other parts are normal functions, not classes
# Why         : every class can use the same checks
# UI path     : Main Menu > Customer section (type 12345 as the phone number)

import hashlib
import re
from datetime import datetime

from config import CURRENCY, LINE_WIDTH
from errors import InvalidSeatError, ValidationError


def money(amount):
    """Write an amount like 'Rs. 1,200'."""
    return f"{CURRENCY} {round(amount):,}"


def line(char="-", width=LINE_WIDTH):
    return char * width


def banner(text):
    return "\n".join([line("="), text.center(LINE_WIDTH), line("=")])


def percent(part, whole):
    """Return part/whole as a percentage (0 when whole is 0)."""
    if whole == 0:
        return 0.0
    return part * 100.0 / whole


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# ---------- time and date ----------
# [R9: INPUT VALIDATION] Checks the time and refuses text like 25:00.
# UI: Main Menu > Admin section > Manage shows > Schedule a show
def parse_time(text):
    """Turn '6:00 PM', '06:00 pm' or '18:00' into minutes after midnight."""
    cleaned = (text or "").strip().upper().replace(".", "")
    match = re.fullmatch(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", cleaned)
    if not match:
        raise ValidationError("Time must look like 6:00 PM or 18:00.")
    hour, minute, suffix = int(match.group(1)), int(match.group(2)), match.group(3)
    if minute > 59:
        raise ValidationError("Minutes must be between 00 and 59.")
    if suffix:
        if hour < 1 or hour > 12:
            raise ValidationError("Hour must be between 1 and 12 when AM/PM is used.")
        if suffix == "PM" and hour != 12:
            hour += 12
        if suffix == "AM" and hour == 12:
            hour = 0
    elif hour > 23:
        raise ValidationError("Hour must be between 0 and 23.")
    return hour * 60 + minute


def format_time(minutes):
    """Turn minutes after midnight into text like '6:00 PM'."""
    hour, minute = divmod(minutes % 1440, 60)
    suffix = "AM" if hour < 12 else "PM"
    return f"{hour % 12 or 12}:{minute:02d} {suffix}"


def normalize_time(text):
    return format_time(parse_time(text))


# [R9: INPUT VALIDATION] Checks the date and refuses text like 05/12/2026.
# UI: Main Menu > Customer section > See shows
def parse_date(text):
    """Turn '2026-12-05' into a date object."""
    try:
        return datetime.strptime((text or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError("Date must look like 2026-12-05.")


# ---------- seats ----------
SEAT_PATTERN = re.compile(r"^([A-Za-z])(\d{1,2})$")


def split_seat(label):
    """'B4' -> (1, 4). Row letters start from A."""
    match = SEAT_PATTERN.match((label or "").strip())
    if not match:
        raise InvalidSeatError(f"'{label}' is not a seat like A1 or C12.")
    return ord(match.group(1).upper()) - 65, int(match.group(2))


def seat_label(row, col):
    return chr(65 + row) + str(col)


def seat_sort_key(label):
    row, col = split_seat(label)
    return row, col


# ---------- checking what the user typed ----------
# [R9: INPUT VALIDATION] A name has only letters, spaces, dots, apostrophes and dashes.
# UI: Main Menu > Customer section
def validate_name(name, label="Name"):
    name = " ".join((name or "").split())
    if len(name) < 2 or len(name) > 40:
        raise ValidationError(f"{label} must have 2 to 40 characters.")
    if not re.fullmatch(r"[A-Za-z][A-Za-z .'\-]*", name):
        raise ValidationError(f"{label} can only have letters, spaces, dots, apostrophes and dashes.")
    return name


# [R9: INPUT VALIDATION] A movie title has 1 to 60 characters.
# UI: Main Menu > Admin section > Manage movies > Add a movie
def validate_title(title):
    title = " ".join((title or "").split())
    if len(title) < 1 or len(title) > 60:
        raise ValidationError("Movie title must have 1 to 60 characters.")
    return title


# [R9: INPUT VALIDATION] A phone number has 11 digits and starts with 03.
# UI: Main Menu > Customer section
def validate_phone(phone):
    """Accept 03001234567 or 0300-1234567 and return 0300-1234567."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) != 11 or not digits.startswith("03"):
        raise ValidationError("Phone number must have 11 digits and start with 03 (example 0300-1234567).")
    return digits[:4] + "-" + digits[4:]


# [R9: INPUT VALIDATION] Email may be empty, but if typed it must look correct.
# UI: Main Menu > Customer section
def validate_email(email):
    email = (email or "").strip()
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValidationError("Email address is not valid.")
    return email


# [R9: INPUT VALIDATION] A price is more than 0 and not more than 100000.
# UI: Main Menu > Admin section > Manage shows > Schedule a show
def validate_price(value):
    if not isinstance(value, (int, float)) or value <= 0 or value > 100000:
        raise ValidationError("Price must be more than 0 and not more than 100000.")
    return value


# [R9: INPUT VALIDATION] Finds card numbers that were typed wrong.
# UI: Main Menu > Customer section > Book tickets
def luhn_valid(number):
    """Check a card number with the Luhn rule that real banks use."""
    digits = [int(ch) for ch in number if ch.isdigit()]
    if len(digits) != 16:
        return False
    total = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


# ---------- printing ----------
def format_table(headers, rows):
    """Return a neat text table. rows is a list of lists."""
    if not rows:
        return "  (no records)"
    widths = [len(str(h)) for h in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(str(cell)))
    border = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def make_line(cells):
        return "| " + " | ".join(str(c).ljust(w) for c, w in zip(cells, widths)) + " |"

    lines = [border, make_line(headers), border]
    lines.extend(make_line(row) for row in rows)
    lines.append(border)
    return "\n".join(lines)


# ---------- keyboard input (used only by the menu) ----------
def read_input(prompt=""):
    return input(prompt)


def ask_text(prompt, allow_empty=False):
    while True:
        value = read_input(prompt).strip()
        if value or allow_empty:
            return value
        print("  Please type something.")


# [R9: INPUT VALIDATION] Asks again until the user types a number in the allowed range.
# UI: Main Menu
def ask_int(prompt, low=None, high=None):
    while True:
        text = read_input(prompt).strip()
        try:
            number = int(text)
        except ValueError:
            print("  Please enter a whole number.")
            continue
        if low is not None and number < low:
            print(f"  The number must be {low} or more.")
            continue
        if high is not None and number > high:
            print(f"  The number must be {high} or less.")
            continue
        return number


def ask_yes_no(prompt):
    while True:
        answer = read_input(prompt + " (y/n): ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("  Please type y or n.")


# [R2: ENCAPSULATION] __next is private, so outside code cannot change the counter directly.
class IdGenerator:
    """Gives 1, 2, 3 ... one number at a time."""

    def __init__(self, start=1):
        self.__next = start

    def next(self):
        value = self.__next
        self.__next += 1
        return value

    def ensure_above(self, number):
        """Used after loading a file so new ids never repeat old ones."""
        if number >= self.__next:
            self.__next = number + 1



def movies_table(movies):
    rows = [[m.movie_id, m.title, m.genre, m.duration_text(), m.rating, m.language] for m in movies]
    return format_table(["ID", "Title", "Genre", "Length", "Rating", "Language"], rows)


def halls_table(halls):
    rows = [[h.hall_no, h.name or "-", h.rows, h.cols, h.vip_rows, h.total_seats()] for h in halls]
    return format_table(["No.", "Name", "Rows", "Per row", "VIP rows", "Seats"], rows)


def shows_table(shows):
    rows = [[s.show_id, s.movie.title, s.show_date, s.time, s.hall.title(), money(s.price),
             "Cancelled" if s.cancelled else f"{s.free_count()} free"] for s in shows]
    return format_table(["ID", "Movie", "Date", "Time", "Hall", "Price", "Seats"], rows)


def bookings_table(bookings):
    return format_table(["ID", "Customer", "Movie", "Date", "Time", "Seat", "Ticket", "Paid", "Status"],
                        [b.short_row() for b in bookings])


def customers_table(customers):
    rows = [[c.cust_id, c.name, c.phone, c.get_type(), c.get_points(), c.student_id or "-"]
            for c in customers]
    return format_table(["ID", "Name", "Phone", "Type", "Points", "Student ID"], rows)


def coupons_table(coupons):
    rows = [[c.code, f"{c.percent_off}%", f"{c.used}/{c.max_uses}", c.expiry] for c in coupons]
    return format_table(["Code", "Discount", "Used", "Expires"], rows)
