"""ALL THE LOGIC OF CINEORA IN ONE FILE. The desktop app and the web app are both built on it.

The screens only show things. Every rule (prices, seats, payments, refunds, accounts) is here.
    Desktop screens:  cinema_gui/cinema/ui/        Web pages:  cinema_web/
    Settings:         config.py                    Sample data:  seed.py and sample_movies.py

HOW TO READ THE COMMENTS
    [OOP: ...]  the concept that is used at this place, and how
    UI:         what the user sees because of this code

OOP CONCEPT             WHERE IN THIS FILE                              WHAT IT MAKES IN THE UI
Class and object        Movie, Hall, Show, Booking, User                movie cards, halls, show times, tickets
Encapsulation           CardPayment.__last_four, WalletPayment.__phone  the ticket shows only the last 4 digits
                        self._db in every service, Database._db         screens cannot change data directly
Inheritance             CardPayment, WalletPayment, CashPayment         the Card, Wallet and Cash buttons
                        ValidationError, BookingError, ...              the red error messages
Abstraction             PaymentMethod (ABC) with abstract pay()         every way to pay follows one plan
Polymorphism            payment.pay(total) in BookingService.book()     one Confirm button for all ways to pay
Aggregation             Show has a Movie and a Hall,                    a show time names its movie and hall,
                        Booking has a User and a Show                   a ticket names its customer and show
Composition             Services creates its own Auth, Catalog and      every screen works through one
                        Booking services                                Services object
Properties              Movie.duration_text, Booking.code, ...          "2h 06m", "CN-00012"
Static methods          CardPayment._passes_luhn, ...                   "This card number is not valid"
Exception handling      raise in the rules, try/except in the screens   a message instead of a crash

PARTS
    1 Errors   2 Checks for typed text   3 Models   4 Payments   5 Database   6 Services   7 View from a seat
"""
import hashlib
import hmac
import math
import os
import re
import sqlite3
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from .config import (BOOKING_PREFIX, CERTIFICATES, CLEANING_MINUTES, CURRENCY, FEATURED_MOVIES, GENRES, LONGEST_MOVIE,
                     MAX_SEATS_PER_BOOKING, MIN_PASSWORD_LENGTH, PICTURE_TYPES, POSTER_DIR, REFUND_RULES,
                     SHORTEST_MOVIE, VIP_MULTIPLIER)


# ====================================================================================================
# PART 1: ERRORS
# [OOP: INHERITANCE] CinemaError is the parent. Every other error is its child.
# [OOP: EXCEPTION HANDLING] The rules below raise these errors and the screens catch them.
# UI: the text of the error is shown to the user, for example "Seat A1 was just taken. Choose another one."
# ====================================================================================================
class CinemaError(Exception):
    """Base class for every expected error."""


# [OOP: INHERITANCE] ValidationError IS A CinemaError.
# UI: wrong text in a form, for example a short password.
class ValidationError(CinemaError):
    """The user typed something that cannot be accepted."""


# UI: a booking ID that does not exist, in "Cancel booking" and "My bookings".
class NotFoundError(CinemaError):
    """The requested record does not exist."""


# UI: the seat map, when a seat was taken or too many seats were chosen.
class BookingError(CinemaError):
    """A booking or cancellation is not allowed."""


# UI: the Payment screen, when the card or mobile number is wrong.
class PaymentError(CinemaError):
    """The payment details cannot be used."""


# UI: a customer who tries to open the Admin pages.
class PermissionDenied(CinemaError):
    """The user may not do this."""


# ====================================================================================================
# PART 2: CHECKS FOR TYPED TEXT
# Plain functions, not classes, because they keep no data.
# UI: every form uses them: sign up, payment, and Admin: movies, halls and shows.
# ====================================================================================================
LAST_YEAR = 2100


def clean_text(value: str, label: str, low: int, high: int) -> str:
    text = " ".join((value or "").split())
    if not low <= len(text) <= high:
        raise ValidationError(f"{label} must have {low} to {high} characters.")
    return text


def clean_int(value: str | int, label: str, low: int, high: int) -> int:
    try:
        number = int(str(value).strip())
    except ValueError:
        raise ValidationError(f"{label} must be a whole number.") from None
    if not low <= number <= high:
        raise ValidationError(f"{label} must be between {low:,} and {high:,}.")
    return number


def clean_score(value: str | float) -> float:
    try:
        score = round(float(str(value).strip()), 1)
    except ValueError:
        raise ValidationError("Rating must be a number such as 7.5.") from None
    if not 0 <= score <= 10:
        raise ValidationError("Rating must be between 0 and 10.")
    return score


def clean_choice(value: str, label: str, options: tuple[str, ...]) -> str:
    if value not in options:
        raise ValidationError(f"{label} must be one of: {', '.join(options)}.")
    return value


def clean_username(value: str) -> str:
    username = (value or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", username):
        raise ValidationError("Username must have 3 to 20 letters, digits or underscores.")
    return username


def clean_date(value: str) -> date:
    try:
        day = datetime.strptime((value or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError("Date must look like 2026-12-31.") from None
    if day.year > LAST_YEAR:
        raise ValidationError(f"The year cannot be after {LAST_YEAR}.")
    return day


def clean_moment(date_text: str, time_text: str) -> datetime:
    day = clean_date(date_text)
    text = (time_text or "").strip().upper()
    for pattern in ("%I:%M %p", "%I:%M%p", "%H:%M"):
        try:
            return datetime.combine(day, datetime.strptime(text, pattern).time())
        except ValueError:
            continue
    raise ValidationError("Time must look like 6:00 PM or 18:00.")


# ====================================================================================================
# PART 3: MODELS
# [OOP: CLASS AND OBJECT] One class for each real thing in a cinema.
# [OOP: ENCAPSULATION] frozen=True makes an object read-only, so a screen cannot change a price or a seat by mistake.
# ====================================================================================================
CONFIRMED = "Confirmed"
CANCELLED = "Cancelled"
SHOW_CANCELLED = "Show cancelled"


# UI: every price, for example "Rs. 1,275".
def money(amount: int) -> str:
    return f"{CURRENCY} {amount:,}"


def format_time(moment: datetime) -> str:
    return moment.strftime("%I:%M %p").lstrip("0")


def format_date(moment: date) -> str:
    return f"{moment:%a} {moment.day} {moment:%b %Y}"


# [OOP: CLASS AND OBJECT] One object is one person who signed in.
# UI: the name at the top of the screen, and the name on the ticket.
@dataclass(frozen=True)
class User:
    id: int
    username: str
    full_name: str
    role: str = "customer"

    # [OOP: PROPERTY] A method that is read like a value: user.is_admin
    # UI: the Admin menu is shown only when this is True.
    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


# [OOP: CLASS AND OBJECT] One object is one movie.
# UI: one movie card in Movies, and the movie details screen.
@dataclass(frozen=True)
class Movie:
    id: int
    title: str
    description: str
    genre: str
    duration: int
    certificate: str
    score: float
    archived: bool = False
    poster: str = ""            # file name inside assets/posters
    release_date: str = ""      # like 2027-01-15, or empty when the movie is already out

    # UI: decides between "Now showing" and "Coming soon".
    def is_coming(self, today: date) -> bool:
        """True while the release date is still in the future."""
        return bool(self.release_date) and date.fromisoformat(self.release_date) > today

    # [OOP: PROPERTY]
    # UI: "2h 06m" on the movie card.
    @property
    def duration_text(self) -> str:
        hours, minutes = divmod(self.duration, 60)
        return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


# [OOP: CLASS AND OBJECT] One object is one hall. It knows its own rows, seats and VIP rows.
# UI: the seat map, and Admin: Halls.
@dataclass(frozen=True)
class Hall:
    id: int
    name: str
    rows: int
    cols: int
    vip_rows: int
    archived: bool = False

    # UI: the chairs A1, A2, ... of the seat map.
    @property
    def seats(self) -> tuple[str, ...]:
        return tuple(f"{chr(65 + row)}{col}"
                     for row in range(self.rows) for col in range(1, self.cols + 1))

    # UI: which chairs are VIP.
    def is_vip(self, seat: str) -> bool:
        """The VIP rows are the last rows of the hall."""
        return ord(seat[0]) - 65 >= self.rows - self.vip_rows


# [OOP: AGGREGATION] A Show HAS A Movie and HAS A Hall. They exist without the show too.
# UI: one line in Show times, and one time button on the movie details.
@dataclass(frozen=True)
class Show:
    id: int
    movie: Movie
    hall: Hall
    starts_at: datetime
    price: int
    cancelled: bool = False

    # UI: Admin: Shows. Two shows cannot overlap in one hall ("Gold is busy with ...").
    @property
    def busy_until(self) -> datetime:
        return self.starts_at + timedelta(minutes=self.movie.duration + CLEANING_MINUTES)

    # UI: the total while seats are chosen. A VIP seat costs 1.5 times the normal price.
    def seat_price(self, seat: str) -> int:
        return round(self.price * VIP_MULTIPLIER) if self.hall.is_vip(seat) else self.price

    @property
    def label(self) -> str:
        return (f"{self.movie.title}, {format_date(self.starts_at)}, "
                f"{format_time(self.starts_at)}, {self.hall.name}")


# [OOP: AGGREGATION] A Booking HAS A User and HAS A Show.
# UI: one ticket, and one line in My bookings.
@dataclass(frozen=True)
class Booking:
    id: int
    user: User
    show: Show
    seats: tuple[str, ...]
    total: int
    status: str
    refund: int
    created_at: datetime
    payment: str = ""

    # [OOP: PROPERTY]
    # UI: "CN-00012" on the ticket.
    @property
    def code(self) -> str:
        return f"{BOOKING_PREFIX}-{self.id:05d}"

    @property
    def is_active(self) -> bool:
        return self.status == CONFIRMED

    @property
    def seats_text(self) -> str:
        return ", ".join(self.seats)


# ====================================================================================================
# PART 4: PAYMENTS
# Ways to pay. Every class has the same pay() method, so the booking code can use any of them.
# This is a practice project: no real money moves and card numbers are never saved.
# UI: the Payment screen (web: /shows/<id>/payment).
# ====================================================================================================
# [OOP: ABSTRACTION] It says WHAT every payment must do, pay(), but not HOW.
# PaymentMethod() itself gives an error, only its children can be created.
class PaymentMethod(ABC):
    """The parent of every way to pay."""

    @abstractmethod
    def pay(self, amount: int) -> str:
        """Pay the amount and return a short text for the ticket."""


# [OOP: INHERITANCE] CashPayment IS A PaymentMethod.
# UI: the Cash button on the Payment screen.
class CashPayment(PaymentMethod):
    def pay(self, amount: int) -> str:
        return "Cash at the counter"


# [OOP: INHERITANCE] CardPayment IS A PaymentMethod.
# UI: the Card button, with the boxes for card number and name.
class CardPayment(PaymentMethod):
    def __init__(self, number: str, holder: str) -> None:
        digits = re.sub(r"[\s-]", "", number)
        if not re.fullmatch(r"[0-9]{16}", digits) or not self._passes_luhn(digits):
            raise PaymentError("This card number is not valid. Check the 16 digits.")
        self.holder = clean_text(holder, "Name on card", 2, 40)
        # [OOP: ENCAPSULATION] Two underscores make it private. Other code cannot read card.__last_four.
        self.__last_four = digits[-4:]          # the full number is not kept

    # [OOP: STATIC METHOD] It needs only the digits, no object, so it has no self.
    @staticmethod
    def _passes_luhn(digits: str) -> bool:
        """The check-digit rule used by real card numbers."""
        total = 0
        for index, digit in enumerate(reversed(digits)):
            value = int(digit) * (2 if index % 2 else 1)
            total += value - 9 if value > 9 else value
        return total % 10 == 0

    def pay(self, amount: int) -> str:
        # [OOP: POLYMORPHISM] The same method name as in the parent, with a different result.
        # UI: "Card ending 4242" on the ticket.
        return f"Card ending {self.__last_four}"


# [OOP: INHERITANCE] WalletPayment IS A PaymentMethod.
# UI: the Wallet button, with the box for the mobile number.
class WalletPayment(PaymentMethod):
    def __init__(self, phone: str) -> None:
        digits = re.sub(r"[\s-]", "", phone)
        if not re.fullmatch(r"03[0-9]{9}", digits):
            raise PaymentError("Mobile number must have 11 digits and start with 03.")
        # [OOP: ENCAPSULATION] Private: the full number stays inside this object.
        self.__phone = digits

    def pay(self, amount: int) -> str:
        return f"Wallet ending {self.__phone[-4:]}"


# ====================================================================================================
# PART 5: DATABASE
# All SQL lives in this part.
# ====================================================================================================
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    full_name TEXT NOT NULL,
    password TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('customer', 'admin'))
);
CREATE TABLE IF NOT EXISTS movies (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL COLLATE NOCASE,
    description TEXT NOT NULL,
    genre TEXT NOT NULL,
    duration INTEGER NOT NULL,
    certificate TEXT NOT NULL,
    score REAL NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0,
    poster TEXT NOT NULL DEFAULT '',
    release_date TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS movie_title ON movies(title) WHERE archived = 0;
CREATE TABLE IF NOT EXISTS halls (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE,
    rows INTEGER NOT NULL,
    cols INTEGER NOT NULL,
    vip_rows INTEGER NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS hall_name ON halls(name) WHERE archived = 0;
CREATE TABLE IF NOT EXISTS shows (
    id INTEGER PRIMARY KEY,
    movie_id INTEGER NOT NULL REFERENCES movies(id),
    hall_id INTEGER NOT NULL REFERENCES halls(id),
    starts_at TEXT NOT NULL,
    price INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    show_id INTEGER NOT NULL REFERENCES shows(id),
    seats TEXT NOT NULL,
    total INTEGER NOT NULL,
    status TEXT NOT NULL,
    refund INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    payment TEXT NOT NULL DEFAULT ''
);
-- One row for every seat that cannot be booked. The primary key makes it
-- impossible to sell a seat twice. booking_id is NULL when an admin closed it.
CREATE TABLE IF NOT EXISTS taken_seats (
    show_id INTEGER NOT NULL REFERENCES shows(id),
    seat TEXT NOT NULL,
    booking_id INTEGER REFERENCES bookings(id),
    PRIMARY KEY (show_id, seat)
);
"""


# [OOP: ABSTRACTION] The other classes ask for movies() or shows() and never see any SQL.
# [OOP: ENCAPSULATION] The connection self._db is private to this class.
# UI: everything that is still there after the app is closed.
class Database:
    """Runs queries and turns rows into model objects."""

    def __init__(self, path: Path | str) -> None:
        self._db = sqlite3.connect(path, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)
        self._add_missing_column("movies", "poster")
        self._add_missing_column("movies", "release_date")
        self._add_missing_column("bookings", "payment")

    def _add_missing_column(self, table: str, column: str) -> None:
        """Update a database made by an older version of the app."""
        names = [row["name"] for row in self._db.execute(f"PRAGMA table_info({table})")]
        if column not in names:
            self._db.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")

    @property
    def version(self) -> int:
        """A number kept inside the database file. It tells which sample data was already added."""
        return self._db.execute("PRAGMA user_version").fetchone()[0]

    @version.setter
    def version(self, number: int) -> None:
        self._db.execute(f"PRAGMA user_version = {int(number)}")

    def close(self) -> None:
        self._db.close()

    # UI: a booking is saved completely or not at all, so a seat is never sold twice.
    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Save every change made inside the block, or none of them."""
        self._db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    # ---------- users ----------
    def add_user(self, username: str, full_name: str, password: str, role: str) -> User:
        cursor = self._db.execute(
            "INSERT INTO users (username, full_name, password, role) VALUES (?, ?, ?, ?)",
            (username, full_name, password, role))
        return User(cursor.lastrowid, username, full_name, role)

    def find_login(self, username: str) -> tuple[User, str] | None:
        """Return the user together with the stored password hash."""
        row = self._db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return (self._user(row), row["password"]) if row else None

    def has_users(self) -> bool:
        return self._db.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None

    @staticmethod
    def _user(row: sqlite3.Row) -> User:
        return User(row["id"], row["username"], row["full_name"], row["role"])

    # ---------- movies ----------
    def movies(self, include_archived: bool = False) -> list[Movie]:
        rows = self._db.execute("SELECT * FROM movies WHERE archived <= ? ORDER BY title",
                                (int(include_archived),))
        return [Movie(**{**dict(row), "archived": bool(row["archived"])}) for row in rows]

    def save_movie(self, movie_id: int | None, title: str, description: str, genre: str,
                   duration: int, certificate: str, score: float, poster: str = "",
                   release_date: str = "") -> int:
        values = (title, description, genre, duration, certificate, score, poster, release_date)
        if movie_id is None:
            return self._db.execute(
                "INSERT INTO movies (title, description, genre, duration, certificate, score, poster, "
                "release_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", values).lastrowid
        self._db.execute(
            "UPDATE movies SET title = ?, description = ?, genre = ?, duration = ?, "
            "certificate = ?, score = ?, poster = ?, release_date = ? WHERE id = ?", (*values, movie_id))
        return movie_id

    def archive_movie(self, movie_id: int) -> None:
        self._db.execute("UPDATE movies SET archived = 1 WHERE id = ?", (movie_id,))

    # ---------- halls ----------
    def halls(self, include_archived: bool = False) -> list[Hall]:
        rows = self._db.execute("SELECT * FROM halls WHERE archived <= ? ORDER BY name",
                                (int(include_archived),))
        return [Hall(**{**dict(row), "archived": bool(row["archived"])}) for row in rows]

    def save_hall(self, hall_id: int | None, name: str, rows: int, cols: int, vip_rows: int) -> int:
        values = (name, rows, cols, vip_rows)
        if hall_id is None:
            return self._db.execute(
                "INSERT INTO halls (name, rows, cols, vip_rows) VALUES (?, ?, ?, ?)", values).lastrowid
        self._db.execute("UPDATE halls SET name = ?, rows = ?, cols = ?, vip_rows = ? WHERE id = ?",
                         (*values, hall_id))
        return hall_id

    def archive_hall(self, hall_id: int) -> None:
        self._db.execute("UPDATE halls SET archived = 1 WHERE id = ?", (hall_id,))

    # ---------- shows ----------
    def shows(self, include_cancelled: bool = False) -> list[Show]:
        movies = {movie.id: movie for movie in self.movies(include_archived=True)}
        halls = {hall.id: hall for hall in self.halls(include_archived=True)}
        rows = self._db.execute("SELECT * FROM shows WHERE cancelled <= ? ORDER BY starts_at, id",
                                (int(include_cancelled),))
        return [Show(row["id"], movies[row["movie_id"]], halls[row["hall_id"]],
                     datetime.fromisoformat(row["starts_at"]), row["price"], bool(row["cancelled"]))
                for row in rows]

    def show(self, show_id: int) -> Show:
        for show in self.shows(include_cancelled=True):
            if show.id == show_id:
                return show
        raise NotFoundError("This show no longer exists.")

    def save_show(self, show_id: int | None, movie_id: int, hall_id: int,
                  starts_at: datetime, price: int) -> int:
        values = (movie_id, hall_id, starts_at.isoformat(), price)
        if show_id is None:
            return self._db.execute(
                "INSERT INTO shows (movie_id, hall_id, starts_at, price) VALUES (?, ?, ?, ?)",
                values).lastrowid
        self._db.execute("UPDATE shows SET movie_id = ?, hall_id = ?, starts_at = ?, price = ? "
                         "WHERE id = ?", (*values, show_id))
        return show_id

    def mark_show_cancelled(self, show_id: int) -> None:
        self._db.execute("UPDATE shows SET cancelled = 1 WHERE id = ?", (show_id,))

    # ---------- seats ----------
    def taken_seats(self, show_id: int) -> dict[str, int | None]:
        """Seat -> booking id, or None when an admin closed the seat."""
        rows = self._db.execute("SELECT seat, booking_id FROM taken_seats WHERE show_id = ?", (show_id,))
        return {row["seat"]: row["booking_id"] for row in rows}

    def take_seats(self, show_id: int, seats: tuple[str, ...], booking_id: int | None) -> None:
        self._db.executemany("INSERT INTO taken_seats VALUES (?, ?, ?)",
                             [(show_id, seat, booking_id) for seat in seats])

    def release_closed_seat(self, show_id: int, seat: str) -> None:
        self._db.execute("DELETE FROM taken_seats WHERE show_id = ? AND seat = ? "
                         "AND booking_id IS NULL", (show_id, seat))

    def release_closed_seats(self, show_id: int) -> None:
        self._db.execute("DELETE FROM taken_seats WHERE show_id = ? AND booking_id IS NULL", (show_id,))

    # ---------- bookings ----------
    def add_booking(self, user_id: int, show_id: int, seats: tuple[str, ...],
                    total: int, created_at: datetime, payment: str = "") -> int:
        booking_id = self._db.execute(
            "INSERT INTO bookings (user_id, show_id, seats, total, status, created_at, payment) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, show_id, ",".join(seats), total, CONFIRMED, created_at.isoformat(),
             payment)).lastrowid
        self.take_seats(show_id, seats, booking_id)
        return booking_id

    def close_booking(self, booking_id: int, status: str, refund: int) -> None:
        self._db.execute("UPDATE bookings SET status = ?, refund = ? WHERE id = ?",
                         (status, refund, booking_id))
        self._db.execute("DELETE FROM taken_seats WHERE booking_id = ?", (booking_id,))

    def bookings(self, user_id: int | None = None) -> list[Booking]:
        """Newest first. Leave user_id out to get everyone's bookings."""
        users = {row["id"]: self._user(row) for row in self._db.execute("SELECT * FROM users")}
        shows = {show.id: show for show in self.shows(include_cancelled=True)}
        rows = self._db.execute(
            "SELECT * FROM bookings WHERE ? IS NULL OR user_id = ? ORDER BY id DESC", (user_id, user_id))
        return [Booking(row["id"], users[row["user_id"]], shows[row["show_id"]],
                        tuple(row["seats"].split(",")), row["total"], row["status"], row["refund"],
                        datetime.fromisoformat(row["created_at"]), row["payment"]) for row in rows]

    def booking(self, booking_id: int) -> Booking:
        for booking in self.bookings():
            if booking.id == booking_id:
                return booking
        raise NotFoundError("No booking has this ID. Check the number on your ticket.")


# ====================================================================================================
# PART 6: SERVICES (the rules)
# The screens call these classes and never touch the database.
# ====================================================================================================
Clock = Callable[[], datetime]


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def password_matches(password: str, stored: str) -> bool:
    salt = bytes.fromhex(stored.split("$")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)


# [OOP: ENCAPSULATION] Only this class checks passwords. The database keeps a hash, never the password.
# UI: the Sign in and Create account screens.
class AuthService:
    def __init__(self, db: Database) -> None:
        self._db = db

    def sign_up(self, full_name: str, username: str, password: str, role: str = "customer") -> User:
        full_name = clean_text(full_name, "Full name", 2, 40)
        username = clean_username(username)
        if len(password) < MIN_PASSWORD_LENGTH:
            raise ValidationError(f"Password must have at least {MIN_PASSWORD_LENGTH} characters.")
        if self._db.find_login(username):
            raise ValidationError("This username is taken. Try another one.")
        return self._db.add_user(username, full_name, hash_password(password), role)

    def log_in(self, username: str, password: str) -> User:
        found = self._db.find_login(username.strip())
        if found is None or not password_matches(password, found[1]):
            raise ValidationError("The username or password is wrong.")
        return found[0]


# UI: Dashboard, Movies, movie details, Show times, and the colours of the seat map.
class CatalogService:
    """Looking up movies, shows and seats."""

    def __init__(self, db: Database, clock: Clock) -> None:
        self._db = db
        self._clock = clock

    def movies(self, search: str = "") -> list[Movie]:
        word = search.strip().lower()
        return [m for m in self._db.movies() if word in f"{m.title} {m.genre}".lower()]

    def featured(self) -> list[Movie]:
        """The best rated movies that can be booked now."""
        return self.now_showing()[:FEATURED_MOVIES]

    # UI: the "Coming soon" movies.
    def coming_soon(self) -> list[Movie]:
        """Movies that are not released yet, the nearest release first."""
        today = self._clock().date()
        return sorted((m for m in self._db.movies() if m.is_coming(today)), key=lambda m: m.release_date)

    def availability(self) -> dict[int, str]:
        """Movie id -> a short text such as 'Next show Mon 28 Dec 2026'."""
        first_shows: dict[int, Show] = {}
        for show in self.upcoming_shows():
            first_shows.setdefault(show.movie.id, show)
        texts = {movie_id: f"Next show {format_date(show.starts_at)}" for movie_id, show in first_shows.items()}
        coming = {m.id: f"Coming {format_date(date.fromisoformat(m.release_date))}" for m in self.coming_soon()}
        return {**{m.id: "No shows yet" for m in self._db.movies()}, **texts, **coming}

    def movie(self, movie_id: int) -> Movie:
        for movie in self._db.movies():
            if movie.id == movie_id:
                return movie
        raise NotFoundError("This movie is no longer showing.")

    def poster_files(self) -> tuple[str, ...]:
        """The pictures an admin can choose from."""
        if not POSTER_DIR.is_dir():
            return ()
        return tuple(sorted(p.name for p in POSTER_DIR.iterdir() if p.suffix.lower() in PICTURE_TYPES))

    def halls(self) -> list[Hall]:
        return self._db.halls()

    def upcoming_shows(self, movie_id: int | None = None) -> list[Show]:
        return [show for show in self._db.shows()
                if show.starts_at > self._clock() and movie_id in (None, show.movie.id)]

    # UI: the "Now showing" movies.
    def now_showing(self) -> list[Movie]:
        """Released movies that can be booked, best rated first. Movies without a poster come last."""
        today = self._clock().date()
        movies = {show.movie.id: show.movie for show in self.upcoming_shows() if not show.movie.is_coming(today)}
        return sorted(movies.values(), key=lambda movie: (not movie.poster, -movie.score, movie.title))

    def show(self, show_id: int) -> Show:
        return self._db.show(show_id)

    # UI: the red chairs.
    def booked_seats(self, show_id: int) -> frozenset[str]:
        return frozenset(s for s, booking in self._db.taken_seats(show_id).items() if booking is not None)

    # UI: the grey chairs that an admin closed.
    def closed_seats(self, show_id: int) -> frozenset[str]:
        return frozenset(s for s, booking in self._db.taken_seats(show_id).items() if booking is None)


# UI: Confirm booking on the Payment screen, the ticket, My bookings and Cancel booking.
class BookingService:
    def __init__(self, db: Database, clock: Clock) -> None:
        self._db = db
        self._clock = clock

    def book(self, user: User, show_id: int, seats: list[str],
             payment: PaymentMethod | None = None) -> Booking:
        """Book seats. Any kind of payment works because they all have pay()."""
        payment = payment or CashPayment()
        if not seats:
            raise BookingError("Choose at least one seat.")
        if len(seats) > MAX_SEATS_PER_BOOKING:
            raise BookingError(f"You can book up to {MAX_SEATS_PER_BOOKING} seats at once.")
        if len(set(seats)) != len(seats):
            raise BookingError("The same seat was chosen twice.")
        with self._db.transaction():
            show = self._db.show(show_id)
            self._check_open(show)
            order = show.hall.seats
            taken = self._db.taken_seats(show_id)
            for seat in seats:
                if seat not in order:
                    raise BookingError(f"{show.hall.name} has no seat {seat}.")
                if seat in taken:
                    raise BookingError(f"Seat {seat} was just taken. Choose another one.")
            chosen = tuple(sorted(seats, key=order.index))
            total = sum(show.seat_price(seat) for seat in chosen)
            # [OOP: POLYMORPHISM] payment can be a CardPayment, WalletPayment or CashPayment.
            # The line below is the same for all of them, and each one runs its own pay().
            booking_id = self._db.add_booking(user.id, show_id, chosen, total, self._clock(),
                                              payment.pay(total))
        return self._db.booking(booking_id)

    def _check_open(self, show: Show) -> None:
        if show.cancelled:
            raise BookingError("This show was cancelled.")
        if show.starts_at <= self._clock():
            raise BookingError("This show has already started.")

    def bookings_of(self, user: User) -> list[Booking]:
        return self._db.bookings(user.id)

    def next_booking(self, user: User) -> Booking | None:
        coming = [b for b in self.bookings_of(user) if self.can_cancel(b)]
        return min(coming, key=lambda b: b.show.starts_at, default=None)

    def find(self, user: User, code: str) -> Booking:
        """Find a booking from text like 'CN-00012' or '12'. Tickets from the old version start with SC."""
        match = re.fullmatch(r"(?:(?:CN|SC)-?)?(\d{1,9})", code.strip().upper())
        if not match:
            raise ValidationError("A booking ID looks like CN-00012.")
        booking = self._db.booking(int(match.group(1)))
        if booking.user.id != user.id and not user.is_admin:
            # The same message as a missing booking, so IDs cannot be guessed.
            raise NotFoundError("No booking has this ID. Check the number on your ticket.")
        return booking

    def can_cancel(self, booking: Booking) -> bool:
        return booking.is_active and booking.show.starts_at > self._clock()

    # UI: the refund shown before cancelling: 100% from 24 hours, 75% from 3 hours, 50% from 1 hour.
    def refund_for(self, booking: Booking) -> int:
        hours_left = (booking.show.starts_at - self._clock()).total_seconds() / 3600
        for hours, share in REFUND_RULES:
            if hours_left >= hours:
                return round(booking.total * share)
        return 0

    def cancel(self, user: User, booking_id: int, expected_refund: int | None = None) -> Booking:
        """Cancel a booking. expected_refund is the amount the user was shown, if any."""
        with self._db.transaction():
            booking = self.find(user, str(booking_id))
            if not booking.is_active:
                raise BookingError("This booking is already cancelled.")
            if not self.can_cancel(booking):
                raise BookingError("This show has already started, so the booking cannot be cancelled.")
            refund = self.refund_for(booking)
            if expected_refund not in (None, refund):
                raise BookingError(f"Your refund is now {money(refund)}. Cancel again if you still want to.")
            self._db.close_booking(booking.id, CANCELLED, refund)
        return self._db.booking(booking_id)


# [OOP: ENCAPSULATION] The object checks the user when it is created, so a customer can never get one.
# UI: the Admin pages: overview, movies, halls, shows, bookings and seats.
class AdminService:
    """Changes only an admin may make. Form values arrive as the text typed."""

    def __init__(self, db: Database, clock: Clock, user: User) -> None:
        if not user.is_admin:
            raise PermissionDenied("Only an admin can open this page.")
        self._db = db
        self._clock = clock

    def _upcoming(self) -> list[Show]:
        return [show for show in self._db.shows() if show.starts_at > self._clock()]

    # ---------- movies ----------
    # UI: Admin: Movies, Add movie and Edit.
    def save_movie(self, form: Mapping[str, str], movie_id: int | None = None) -> int:
        title = clean_text(form["title"], "Title", 1, 60)
        description = clean_text(form["description"], "Description", 10, 500)
        genre = clean_choice(form["genre"], "Genre", GENRES)
        duration = clean_int(form["duration"], "Duration", SHORTEST_MOVIE, LONGEST_MOVIE)
        certificate = clean_choice(form["certificate"], "Age rating", CERTIFICATES)
        score = clean_score(form["score"])
        poster = form.get("poster", "")
        if poster and not (POSTER_DIR / Path(poster).name).is_file():
            raise ValidationError("This poster is not in the assets/posters folder.")
        release_date = clean_date(form["release_date"]).isoformat() if form.get("release_date", "").strip() else ""
        if any(m.title.lower() == title.lower() and m.id != movie_id for m in self._db.movies()):
            raise ValidationError(f"'{title}' is already in the movie list.")
        with self._db.transaction():
            unfinished = {show.id for show in self._db.shows()
                          if show.movie.id == movie_id and show.busy_until > self._clock()}
            saved = self._db.save_movie(movie_id, title, description, genre, duration, certificate, score,
                                        Path(poster).name, release_date)
            for show in self._db.shows():       # a longer movie may now run into the next show
                if show.id in unfinished:
                    self._check_released(show.movie, show.starts_at)
                    self._check_hall_free(show.id, show.hall.id, show.starts_at, show.busy_until)
        return saved

    def delete_movie(self, movie_id: int) -> None:
        if any(show.movie.id == movie_id for show in self._upcoming()):
            raise ValidationError("This movie has upcoming shows. Cancel those shows first.")
        self._db.archive_movie(movie_id)

    # ---------- halls ----------
    # UI: Admin: Halls, Add hall and Edit.
    def save_hall(self, form: Mapping[str, str], hall_id: int | None = None) -> int:
        name = clean_text(form["name"], "Hall name", 2, 30)
        rows = clean_int(form["rows"], "Rows", 1, 26)
        cols = clean_int(form["cols"], "Seats per row", 1, 20)
        vip_rows = clean_int(form["vip_rows"], "VIP rows", 0, rows)
        for hall in self._db.halls():
            if hall.id != hall_id and hall.name.lower() == name.lower():
                raise ValidationError(f"A hall named '{name}' already exists.")
            if hall.id == hall_id and (hall.rows, hall.cols, hall.vip_rows) != (rows, cols, vip_rows):
                self._check_hall_unused(hall_id, "Its seats cannot be changed until they are over.")
        return self._db.save_hall(hall_id, name, rows, cols, vip_rows)

    def delete_hall(self, hall_id: int) -> None:
        self._check_hall_unused(hall_id, "Cancel those shows first.")
        self._db.archive_hall(hall_id)

    def _check_hall_unused(self, hall_id: int, advice: str) -> None:
        if any(show.hall.id == hall_id for show in self._upcoming()):
            raise ValidationError(f"This hall has upcoming shows. {advice}")

    # ---------- shows ----------
    # UI: Admin: Shows, Add show and Edit.
    def save_show(self, form: Mapping[str, str | int], show_id: int | None = None) -> int:
        movie = next((m for m in self._db.movies() if m.id == form["movie_id"]), None)
        hall = next((h for h in self._db.halls() if h.id == form["hall_id"]), None)
        if movie is None or hall is None:
            raise ValidationError("Choose a movie and a hall.")
        starts_at = clean_moment(form["date"], form["time"])
        price = clean_int(form["price"], "Ticket price", 1, 100_000)
        if starts_at <= self._clock():
            raise ValidationError("The show must start in the future.")
        self._check_released(movie, starts_at)
        ends = Show(0, movie, hall, starts_at, price).busy_until
        with self._db.transaction():
            if show_id is not None:
                # Cancelled bookings count too: their tickets and refunds still name this show.
                if any(booking.show.id == show_id for booking in self._db.bookings()):
                    raise ValidationError("This show has booking records, so it cannot be changed. "
                                          "Cancel it and add a new show instead.")
                if self._db.show(show_id).hall.id != hall.id:
                    self._db.release_closed_seats(show_id)
            self._check_hall_free(show_id, hall.id, starts_at, ends)
            return self._db.save_show(show_id, movie.id, hall.id, starts_at, price)

    @staticmethod
    def _check_released(movie: Movie, starts_at: datetime) -> None:
        if movie.is_coming(starts_at.date()):
            raise ValidationError(f"{movie.title} has a show before its release date, {movie.release_date}.")

    def _check_hall_free(self, show_id: int | None, hall_id: int,
                         starts: datetime, ends: datetime) -> None:
        for other in self._db.shows():
            if other.id == show_id or other.hall.id != hall_id:
                continue
            if starts < other.busy_until and other.starts_at < ends:
                raise ValidationError(
                    f"{other.hall.name} is busy with '{other.movie.title}' from "
                    f"{format_time(other.starts_at)} to {format_time(other.busy_until)}.")

    # UI: Admin: Shows, Cancel show.
    def cancel_show(self, show_id: int) -> int:
        """Cancel a show, refund everyone in full and return how many bookings that was."""
        with self._db.transaction():
            show = self._db.show(show_id)
            if show.cancelled or show.starts_at <= self._clock():
                raise ValidationError("Only an upcoming show can be cancelled.")
            affected = [b for b in self._db.bookings() if b.show.id == show_id and b.is_active]
            for booking in affected:
                self._db.close_booking(booking.id, SHOW_CANCELLED, booking.total)
            self._db.mark_show_cancelled(show_id)
        return len(affected)

    # ---------- bookings and seats ----------
    # UI: the four numbers on Admin: Overview.
    def summary(self) -> dict[str, int]:
        """The numbers on the admin overview."""
        bookings = self._db.bookings()
        return {"upcoming_shows": len(self._upcoming()),
                "tickets_sold": sum(len(b.seats) for b in bookings if b.is_active),
                "income": sum(b.total - b.refund for b in bookings),
                "refunds": sum(b.refund for b in bookings)}

    def all_bookings(self) -> list[Booking]:
        return self._db.bookings()

    # UI: Admin: Seats, a click closes or opens a chair.
    def toggle_seat(self, show_id: int, seat: str) -> bool:
        """Close an open seat or reopen a closed one. Returns True when it is now closed."""
        with self._db.transaction():
            show = self._db.show(show_id)
            if seat not in show.hall.seats:
                raise ValidationError(f"{show.hall.name} has no seat {seat}.")
            taken = self._db.taken_seats(show_id)
            if taken.get(seat) is not None:
                raise ValidationError(f"Seat {seat} belongs to booking {BOOKING_PREFIX}-{taken[seat]:05d}. "
                                      "Cancel that booking to free it.")
            if seat in taken:
                self._db.release_closed_seat(show_id, seat)
                return False
            self._db.take_seats(show_id, (seat,), None)
            return True


# [OOP: COMPOSITION] Services creates its own AuthService, CatalogService and BookingService.
# They are its parts. The Database comes from outside, so that one is AGGREGATION.
# UI: main.py makes one Services object and every screen uses it. The web app makes one for each page request.
class Services:
    """Creates the services once and hands them to the user interface."""

    def __init__(self, db: Database, clock: Clock = datetime.now) -> None:
        self._db = db
        self.clock = clock
        self.auth = AuthService(db)
        self.catalog = CatalogService(db, clock)
        self.bookings = BookingService(db, clock)

    def admin_for(self, user: User) -> AdminService:
        return AdminService(self._db, self.clock, user)


# ====================================================================================================
# PART 7: THE VIEW FROM A SEAT
# Works out what a customer sees from a seat. There are no graphics here, only simple rules.
# The distances are approximate. They belong to the hall that the app draws, not to a real building.
# ====================================================================================================
# The hall in metres. The 3D hall and the seat preview both use these numbers.
SEAT_WIDTH, ROW_DEPTH, STEP = 1.05, 1.45, .36       # chair to chair, row to row, and how much a row is raised
AISLE = 1.1                                         # the path in the middle
FIRST_ROW = 5.3 + ROW_DEPTH / 2                     # from the screen to the first row
SCREEN_SHAPE = 2.1                                  # the width of the cinema screen divided by its height
SCREEN_BOTTOM = 1.0
EYE_HEIGHT = 1.35
CENTER_PART = .34                                   # the middle third of a row counts as the center


# UI: the size of the room and the screen in the 360 degree hall and the seat preview.
class HallSize:
    """The size of the room and its screen. A hall with more seats gets a larger screen."""

    def __init__(self, hall: Hall) -> None:
        self.half_width = (hall.cols * SEAT_WIDTH + AISLE) / 2 + 1.2
        self.screen_half = self.half_width * .88
        self.screen_top = SCREEN_BOTTOM + self.screen_half * 2 / SCREEN_SHAPE
        self.height = max(hall.rows * STEP + 3.2, self.screen_top + .5)


# [OOP: CLASS AND OBJECT] One object is the view from one seat.
# UI: "Your view from this seat", and on the web the text under the chosen seats.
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
