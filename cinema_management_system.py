"""
Cinema Management System (CINEORA)
==================================
Course  : Object Oriented Programming
Language: Python 3.10 or newer. The web pages need one library: Flask

This program sells cinema tickets: movies, halls, show times, a seat map,
three ways to pay, tickets, cancellation with refunds, and admin pages.

This file holds THE LOGIC: every class and every rule of the cinema.
database.py      saves and reads the data (all SQL is there)
pages folder     the screens, one file for each page. A page only shows things.

OOP concepts used in this project
---------------------------------
Class / Object    : User, Movie, Hall, Show, Booking ...      Sections 5 to 8
                    one Movie object is one movie card on the screen
Encapsulation     : private data such as CardPayment.__last_four   Section 9
                    the ticket shows only the last 4 digits of a card
                    Database._db, only its own methods can use it  database.py
Abstraction       : PaymentMethod is an abstract class             Section 9
                    it says that every payment must have pay()
Inheritance       : CardPayment, WalletPayment and CashPayment     Section 9
                    (from PaymentMethod), and all the errors       Section 2
                    (from CinemaError)
Polymorphism      : payment.pay(total) works for every payment    Section 13
                    one Confirm button, three different results
Aggregation       : a Show has a Movie and a Hall,            Sections 7 and 8
                    a Booking has a User and a Show
Composition       : Services creates its own AuthService,         Section 15
                    CatalogService and BookingService
Property          : Movie.duration_text, Booking.code         Sections 6 and 8
                    the screen shows "2h 06m" and "CN-00012"
Static method     : CardPayment._passes_luhn()                     Section 9
                    "This card number is not valid"
Exception handling: a rule raises an error, the page shows it      Section 2
                    a red message instead of a crash

Which page uses which concept
-----------------------------
pages/home_page.py           Home                 Class / Object, Property
pages/movies_page.py         Movies, one movie    Class / Object, Property
pages/showtimes_page.py      Show times           Aggregation
pages/seats_page.py          Seat map             Aggregation, Exception handling
pages/hall_scene.py          3D hall              Class / Object, Aggregation, Composition
pages/payment_page.py        Payment              Abstraction, Inheritance, Polymorphism
pages/ticket_page.py         Ticket               Encapsulation, Aggregation, Property
pages/my_bookings_page.py    My bookings, cancel  Encapsulation, Exception handling
pages/login_page.py          Sign in, sign up     Encapsulation, Exception handling
pages/admin_overview_page.py Admin: numbers       Encapsulation
pages/admin_movies_page.py   Admin: movies        Encapsulation, Exception handling
pages/admin_halls_page.py    Admin: halls         Class / Object, Exception handling
pages/admin_shows_page.py    Admin: shows         Aggregation, Exception handling
pages/admin_seats_page.py    Admin: close a seat  Class / Object
pages/admin_bookings_page.py Admin: all bookings  Aggregation
pages/layout.py, pages/admin_layout.py, pages/security.py and pages/website.py
                          parts shared by all pages (menu, form safety, start)

How to run
----------
    pip install flask                             only the first time
    python cinema_management_system.py            the website, http://127.0.0.1:8000
    python cinema_management_system.py --demo     every concept in the terminal
    python cinema_management_system.py --test     the self tests

Logins: customer  ali / cinema123        admin  admin / admin123

How to read the comments
------------------------
    [OOP: ...]  the concept used at this place, and how
    UI:         what the user sees because of this code
"""
import hashlib
import hmac
import math
import os
import re
import sys
import unittest
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path


# =============================================================================
# SECTION 1 : SETTINGS
# =============================================================================
# Numbers and names used in the whole project. Change a rule here, for example
# the refund, and every page follows it.
PROJECT_DIR = Path(__file__).resolve().parent
DATABASE_PATH = PROJECT_DIR / "cinema_data.db"     # made by itself on the first run
POSTER_DIR = PROJECT_DIR / "posters"
PICTURE_TYPES = (".png", ".jpg", ".jpeg", ".webp")

BOOKING_PREFIX = "CN"
CURRENCY = "Rs."
CLEANING_MINUTES = 15
SHORTEST_MOVIE, LONGEST_MOVIE = 5, 300          # minutes
MAX_SEATS_PER_BOOKING = 6
VIP_MULTIPLIER = 1.5
# (hours before the show, share of the money given back)
REFUND_RULES = ((24, 1.00), (3, 0.75), (1, 0.50))

CERTIFICATES = ("G", "PG", "PG-13", "R")
GENRES = ("Sci-Fi", "Comedy", "Thriller", "Animation", "Drama", "Action", "Horror", "Romance", "Fantasy")

MIN_PASSWORD_LENGTH = 8


# =============================================================================
# SECTION 2 : OUR OWN ERRORS (inheritance + exception handling)
# =============================================================================
# [OOP: INHERITANCE] CinemaError is the parent. Every other error is its child.
# [OOP: EXCEPTION HANDLING] The rules below raise these errors and the pages catch them.
# UI: the text is shown in a red box, for example "Seat A1 was just taken. Choose another one."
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


# =============================================================================
# SECTION 3 : CHECKING WHAT THE USER TYPED
# =============================================================================
# Plain functions, not classes, because they keep no data.
# UI: every form uses them: sign up, payment, and the admin forms.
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


# =============================================================================
# SECTION 4 : SMALL HELPER FUNCTIONS
# =============================================================================
# They turn a price, a date or a time into the text on the screen.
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


# =============================================================================
# SECTION 5 : USER (class and object + property)
# =============================================================================
# [OOP: CLASS AND OBJECT] Sections 5 to 8 have one class for each real thing in a cinema.
# [OOP: ENCAPSULATION] frozen=True makes an object read-only, so a page cannot change a
# price or a seat by mistake.
# Pages: pages/login_page.py, pages/layout.py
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


# =============================================================================
# SECTION 6 : MOVIE AND HALL (class and object + property)
# =============================================================================
# Pages: pages/home_page.py, pages/movies_page.py, pages/seats_page.py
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
    poster: str = ""            # file name inside the posters folder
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


# =============================================================================
# SECTION 7 : SHOW (aggregation)
# =============================================================================
# Pages: pages/showtimes_page.py, pages/movies_page.py, pages/admin_shows_page.py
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


# =============================================================================
# SECTION 8 : BOOKING (aggregation + property)
# =============================================================================
# Pages: pages/ticket_page.py, pages/my_bookings_page.py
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


# =============================================================================
# SECTION 9 : PAYMENT METHODS (abstraction + inheritance + encapsulation)
# =============================================================================
# Ways to pay. Every class has the same pay() method, so the booking code can use any of them.
# This is a practice project: no real money moves and card numbers are never saved.
#
#               PaymentMethod   (abstract parent)
#              /      |       \
#    CashPayment  CardPayment  WalletPayment
#
# Page: pages/payment_page.py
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


# =============================================================================
# SECTION 10 : DATABASE (encapsulation)
# =============================================================================
# The Database class and all SQL are in their own file: database.py
# The two files use each other: database.py needs the classes above, and the services
# below need Database. The first line lets database.py find this file when it is started
# directly, so the import must stay here, after the classes.
sys.modules["cinema_management_system"] = sys.modules[__name__]
from database import Database  # noqa: E402


# =============================================================================
# SECTION 11 : ACCOUNTS (encapsulation)
# =============================================================================
# Page: pages/login_page.py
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


# =============================================================================
# SECTION 12 : LOOKING UP MOVIES, SHOWS AND SEATS
# =============================================================================
# Pages: pages/home_page.py, pages/movies_page.py, pages/showtimes_page.py, pages/seats_page.py
# UI: Dashboard, Movies, movie details, Show times, and the colours of the seat map.
class CatalogService:
    """Looking up movies, shows and seats."""

    def __init__(self, db: Database, clock: Clock) -> None:
        self._db = db
        self._clock = clock

    def movies(self, search: str = "") -> list[Movie]:
        word = search.strip().lower()
        return [m for m in self._db.movies() if word in f"{m.title} {m.genre}".lower()]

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


# =============================================================================
# SECTION 13 : BOOKING AND CANCELLING (polymorphism)
# =============================================================================
# Look for payment.pay(total) in book(). That one line is the polymorphism of this project.
# Pages: pages/payment_page.py, pages/my_bookings_page.py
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


# =============================================================================
# SECTION 14 : ADMIN WORK (encapsulation)
# =============================================================================
# Pages: all the pages/admin_..._page.py files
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
            raise ValidationError("This poster is not in the posters folder.")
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


# =============================================================================
# SECTION 15 : SERVICES (composition)
# =============================================================================
# This class joins everything. Every page works through one Services object.
# [OOP: COMPOSITION] Services creates its own AuthService, CatalogService and BookingService.
# They are its parts. The Database comes from outside, so that one is AGGREGATION.
# UI: pages/website.py makes one Services object for each page request, and the page uses it.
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


# =============================================================================
# SECTION 16 : THE VIEW FROM A SEAT (class and object + property)
# =============================================================================
# Works out what a customer sees from a seat. The distances are approximate.
# Pages: pages/seats_page.py, pages/hall_scene.py (the 3D hall)
# The hall in metres.
SEAT_WIDTH, ROW_DEPTH, STEP = 1.05, 1.45, .36       # chair to chair, row to row, and how much a row is raised
AISLE = 1.1                                         # the path in the middle
FIRST_ROW = 5.3 + ROW_DEPTH / 2                     # from the screen to the first row
SCREEN_SHAPE = 2.1                                  # the width of the cinema screen divided by its height
SCREEN_BOTTOM = 1.0
EYE_HEIGHT = 1.35
CENTER_PART = .34                                   # the middle third of a row counts as the center


# UI: the size of the room and the screen in the 3D hall.
class HallSize:
    """The size of the room and its screen. A hall with more seats gets a larger screen."""

    def __init__(self, hall: Hall) -> None:
        self.half_width = (hall.cols * SEAT_WIDTH + AISLE) / 2 + 1.2
        self.screen_half = self.half_width * .88
        self.screen_top = SCREEN_BOTTOM + self.screen_half * 2 / SCREEN_SHAPE
        self.height = max(hall.rows * STEP + 3.2, self.screen_top + .5)


# [OOP: CLASS AND OBJECT] One object is the view from one seat.
# UI: the text under the chosen seats, for example "Middle row, center, about 10 m from the screen".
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


# =============================================================================
# SECTION 17 : SAMPLE DATA
# =============================================================================
# Movies, halls, shows and two customers, so that a new database is not empty.
# The ratings and descriptions, and some running times, are sample text.
# title, genre, minutes, age rating, score, poster file in the posters folder, description
MOVIES = (
    ("Iron Man", "Action", 126, "PG-13", 8.9, "034fcb2137aeb568b401708e55c0961a.jpg",
     "Captured and forced to build a weapon, inventor Tony Stark builds a suit of armour instead, "
     "and comes home determined to change what his company stands for."),
    ("Meteor Watch", "Sci-Fi", 97, "PG", 7.4,
     "black-3d-national-meteor-watch-day-poster-design-template-3b2104d09be6811f5d7e26db98120de7.webp",
     "Friends gather on a hill to watch a meteor shower, until one of them notices that the "
     "lights in the sky are changing direction."),
    ("Killmonger", "Action", 118, "PG-13", 8.6, "e134b7d315c09232dab3fadf15d008fc.jpg",
     "Erik Killmonger has trained his whole life for one journey: back to Wakanda, to claim "
     "the throne he believes was taken from him."),
    ("Superhero Party", "Comedy", 104, "PG-13", 7.2,
     "superhero-party-flyer-template-design-99f093d61db1993b4ff7de959f4b910b.webp",
     "The city's most serious hero is invited to a costume party, and nobody believes that "
     "his suit is real."),
    ("Blood of the Fallen", "Horror", 112, "R", 7.8,
     "vintage-dark-metal-apocalyptic-goth-album-c-design-template-0e341ba36760d971c66c31dae38c9842_"
     "5d6f1433-2b1c-4c37-9881-b61b0e6ba0f0_thumb.webp",
     "When the ground cracks open around an abandoned cathedral, the last family in the valley "
     "learns what it was built to keep down."),
    ("Tomb of Echoes", "Thriller", 121, "PG-13", 8.0,
     "vintage-doom-metal-album-cover-art-\u2014-ruined-c-design-template-784c2284a50783622645d1128fd159c3_"
     "b790e703-f0d6-4917-8a6b-fe13b2133e14_thumb.webp",
     "A sound engineer records the silence inside a ruined tower and hears a conversation "
     "that has not happened yet."),
    ("Harry Potter and the Sorcerer's Stone", "Fantasy", 152, "PG", 8.8, "24e2840091aa7b50d6ca838101e60c94.jpg",
     "On his eleventh birthday, an orphan learns that he is a wizard and leaves for Hogwarts, "
     "where a hidden stone and an old enemy are waiting."),
    ("Dune: Part Three", "Sci-Fi", 165, "PG-13", 9.0, "349ac93fa4df793ddc1f3ee7e0a8c6ec.jpg",
     "Paul Atreides rules as emperor, but the war fought in his name has grown beyond his control."),
    ("Avengers: Doomsday", "Action", 165, "PG-13", 9.1, "cb09119585a6a77efd2d740a374fd7c7.jpg",
     "Heroes from different worlds must stand together when Doctor Doom arrives."),
    ("The Maze Runner", "Sci-Fi", 113, "PG-13", 7.9, "d624ee7be8e8fc79a775e609bdc702b5.jpg",
     "Thomas wakes up in a field surrounded by a giant maze, with no memory and no way out "
     "except through it."),
    ("Spider-Man", "Action", 121, "PG-13", 8.5, "558391cf60d66872f8bea69f57129ec5.jpg",
     "A shy student is bitten by a strange spider and learns that great power comes with "
     "great responsibility."),
    ("Night of the Living Dead", "Horror", 96, "R", 7.8, "night-of-the-living-dead.jpg",
     "Strangers lock themselves in a farmhouse as the dead begin to walk outside."),
    ("The Kid", "Comedy", 68, "G", 8.2, "the-kid.jpg",
     "Charlie Chaplin's tramp finds a baby in the street and raises him as his own."),
    ("Sintel", "Fantasy", 15, "PG-13", 7.5, "sintel.jpg",
     "A lonely young woman crosses the world to find the baby dragon that was taken from her. A short film."),
    ("Big Buck Bunny", "Animation", 10, "G", 7.3, "big-buck-bunny.jpg",
     "A gentle giant rabbit has had enough of three bullies in the forest. A short film."),
)
# title, genre, minutes, age rating, score, poster file, description, days until the release
COMING_SOON = (
    ("Scarlet Witch", "Fantasy", 128, "PG-13", 8.4, "11959fa3ae8e6ce2f74c7aacd9344187.jpg",
     "Wanda Maximoff faces the chaos magic that made her powerful and cost her everything.", 19),
    ("The Gold Rush", "Comedy", 95, "G", 8.1, "the-gold-rush.jpg",
     "Charlie Chaplin's tramp travels to the frozen Klondike to look for gold and finds love.", 26),
    ("Sprite Fright", "Animation", 11, "PG-13", 7.6, "sprite-fright.jpg",
     "Rowdy teenagers on a forest trip meet mushroom sprites that are not as sweet as they look. "
     "A short film.", 33),
    ("Cosmos Laundromat", "Animation", 12, "PG-13", 7.4, "cosmos-laundromat.jpg",
     "On a lonely island, a sheep that has given up meets a salesman who offers him every life "
     "he could want. A short film.", 47),
)

ADMIN_LOGIN = ("admin", "admin123")
CUSTOMER_LOGIN = ("ali", "cinema123")

HALLS = (("Gold", 7, 12, 2), ("Standard", 6, 10, 0), ("Mini", 5, 8, 1))
# (movie, hall, time, price) for even and odd days
DAY_PLANS = (
    (("Iron Man", "Gold", "18:00", 850),
     ("Superhero Party", "Standard", "14:00", 600), ("Killmonger", "Standard", "16:30", 750),
     ("Blood of the Fallen", "Standard", "19:00", 700), ("Meteor Watch", "Mini", "13:00", 500),
     ("Tomb of Echoes", "Mini", "16:00", 650), ("Iron Man", "Mini", "19:00", 800)),
    (("Killmonger", "Gold", "17:30", 850),
     ("Iron Man", "Gold", "20:00", 900), ("Meteor Watch", "Standard", "12:00", 500),
     ("Tomb of Echoes", "Standard", "15:00", 650), ("Blood of the Fallen", "Standard", "20:30", 700),
     ("Superhero Party", "Mini", "14:00", 600), ("Tomb of Echoes", "Mini", "20:00", 700)),
)
# the movies that came with CINEORA, in the free time between the shows above
CINEORA_PLANS = (
    (("Avengers: Doomsday", "Gold", "11:45", 900), ("Dune: Part Three", "Gold", "14:50", 900),
     ("Spider-Man", "Standard", "09:30", 700), ("The Kid", "Standard", "11:50", 400),
     ("Harry Potter and the Sorcerer's Stone", "Mini", "10:00", 750), ("The Maze Runner", "Mini", "21:25", 700)),
    (("Avengers: Doomsday", "Gold", "11:45", 900), ("The Maze Runner", "Standard", "09:30", 700),
     ("Spider-Man", "Standard", "17:35", 750), ("Harry Potter and the Sorcerer's Stone", "Mini", "10:00", 750),
     ("Dune: Part Three", "Mini", "16:15", 850), ("Sintel", "Mini", "09:00", 200),
     ("Big Buck Bunny", "Mini", "13:05", 200), ("Night of the Living Dead", "Gold", "22:30", 600)),
)
DAYS = 5
DATA_VERSION = 2            # 1: movies with posters, 2: the CINEORA movies


def prepare_sample_data(db: Database, services: Services) -> None:
    """Fill an empty database, or add the new movies to one from an older version of the app.

    Later, add new sample shows once all the old ones have passed.
    """
    now = services.clock()
    if not db.has_users():
        with db.transaction():
            _add_people_movies_and_halls(db, services)
            _add_shows(db, now)
        _add_bookings(db, services)
        return
    if db.version < DATA_VERSION:
        with db.transaction():
            _add_new_movies(db, now)
    if not any(show.starts_at > now for show in db.shows(include_cancelled=True)):
        with db.transaction():
            _add_shows(db, now)


def _add_people_movies_and_halls(db: Database, services: Services) -> None:
    services.auth.sign_up("Admin", *ADMIN_LOGIN, role="admin")
    services.auth.sign_up("Ali Raza", *CUSTOMER_LOGIN)
    services.auth.sign_up("Sara Khan", "sara", "cinema123")
    _add_movies(db, services.clock().date())
    for hall in HALLS:
        db.save_hall(None, *hall)


def _add_movies(db: Database, today: date) -> set[str]:
    """Add the sample movies that are missing and return their titles."""
    known = {movie.title.lower() for movie in db.movies(include_archived=True)}
    dated = [(*details, (today + timedelta(days=days)).isoformat()) for *details, days in COMING_SOON]
    new = [movie for movie in ((*movie, "") for movie in MOVIES) if movie[0].lower() not in known]
    new += [movie for movie in dated if movie[0].lower() not in known]
    for title, genre, duration, certificate, score, poster, description, release_date in new:
        db.save_movie(None, title, description, genre, duration, certificate, score, poster, release_date)
    db.version = DATA_VERSION
    return {movie[0] for movie in new}


def _add_new_movies(db: Database, now: datetime) -> None:
    """Add only what is new. Old movies, shows and bookings stay as they are."""
    new_titles = _add_movies(db, now.date())
    if new_titles:
        _add_shows(db, now, new_titles)


def _add_shows(db: Database, now: datetime, only: set[str] | None = None) -> None:
    """Add shows for the next days. With only, the other movies get no new shows."""
    movies = {movie.title: movie for movie in db.movies()}
    halls = {hall.name: hall for hall in db.halls()}
    shows = db.shows()
    for day in range(1, DAYS + 1):
        for title, hall_name, clock_text, price in DAY_PLANS[day % 2] + CINEORA_PLANS[day % 2]:
            movie, hall = movies.get(title), halls.get(hall_name)
            if movie is None or hall is None or (only is not None and title not in only):
                continue                                # deleted or renamed by the admin
            hour, minute = map(int, clock_text.split(":"))
            starts_at = (now + timedelta(days=day)).replace(hour=hour, minute=minute, second=0, microsecond=0)
            if movie.is_coming(starts_at.date()):
                continue                                # not released yet on this day
            new = Show(0, movie, hall, starts_at, price)
            if any(old.hall.id == hall.id and new.starts_at < old.busy_until
                   and old.starts_at < new.busy_until for old in shows):
                continue                                # the hall is busy with another show
            db.save_show(None, movie.id, hall.id, starts_at, price)
            shows = [*shows, new]


def _add_bookings(db: Database, services: Services) -> None:
    ali, sara = (db.find_login(name)[0] for name in (CUSTOMER_LOGIN[0], "sara"))
    for movie in services.catalog.now_showing():
        show = services.catalog.upcoming_shows(movie.id)[0]
        services.bookings.book(sara, show.id, ["C4", "C5", "C6"])
        services.bookings.book(sara, show.id, ["D2", "D3"])
    first = services.catalog.upcoming_shows(services.catalog.movies("iron")[0].id)[0]
    services.bookings.book(ali, first.id, ["E6", "E7"])


# =============================================================================
# SECTION 18 : DEMO (run with:  python cinema_management_system.py --demo)
# =============================================================================
def run_demo() -> None:
    """Shows every OOP concept in the terminal. Nothing is saved."""
    def show(concept: str, *lines: str) -> None:
        print(f"\n{concept}\n{'-' * len(concept)}", *lines, sep="\n")

    db = Database(":memory:")
    services = Services(db)
    prepare_sample_data(db, services)
    ali = services.auth.log_in(*CUSTOMER_LOGIN)
    next_show = services.catalog.upcoming_shows()[0]
    movie, hall = next_show.movie, next_show.hall

    show("1. Class and object", f"{movie.title} and {services.catalog.movies()[1].title} are two objects of class Movie")
    card = CardPayment("4242 4242 4242 4242", "Ali Raza")
    try:
        print(card.__last_four)
    except AttributeError as error:
        show("2. Encapsulation", "card.__last_four is private:", f"AttributeError: {error}")
    show("3. Inheritance", f"CardPayment is a PaymentMethod: {isinstance(card, PaymentMethod)}",
         f"ValidationError is a CinemaError: {issubclass(ValidationError, CinemaError)}")
    try:
        PaymentMethod()
    except TypeError as error:
        show("4. Abstraction", f"PaymentMethod() gives TypeError: {error}")
    bookings = [services.bookings.book(ali, next_show.id, [seat], payment) for seat, payment in
                (("A1", card), ("A2", WalletPayment("0300-1234567")), ("A3", CashPayment()))]
    show("5. Polymorphism", "The same line, payment.pay(total), gave:", *(f"  {b.payment}" for b in bookings))
    show("6. Aggregation", f"The show has a movie ({movie.title}) and a hall ({hall.name})")
    show("7. Composition", "Services made its own parts:", *(f"  {type(part).__name__}" for part in
                                                          (services.auth, services.catalog, services.bookings)))
    show("8. Property", f"movie.duration = {movie.duration}, movie.duration_text = {movie.duration_text}",
         f"booking.id = {bookings[0].id}, booking.code = {bookings[0].code}")
    show("9. Static method", f"CardPayment._passes_luhn('1234567812345678') = {CardPayment._passes_luhn('1234567812345678')}")
    try:
        services.bookings.book(ali, next_show.id, ["A1"])
    except BookingError as error:
        show("10. Exception handling", f"BookingError: {error}")
    db.close()


# =============================================================================
# SECTION 19 : SELF TESTS (run with:  python cinema_management_system.py --test)
# =============================================================================
class TestConcepts(unittest.TestCase):
    """One test for each concept and for the most important rules."""

    def setUp(self) -> None:
        self.now = datetime(2027, 1, 1, 12, 0)
        self.db = Database(":memory:")
        self.addCleanup(self.db.close)
        self.services = Services(self.db, lambda: self.now)
        prepare_sample_data(self.db, self.services)
        self.ali = self.services.auth.log_in(*CUSTOMER_LOGIN)
        self.show = self.services.catalog.upcoming_shows()[0]

    def book(self, *seats: str, payment: PaymentMethod | None = None) -> Booking:
        return self.services.bookings.book(self.ali, self.show.id, list(seats), payment)

    def test_encapsulation(self) -> None:
        card = CardPayment("4242 4242 4242 4242", "Ali Raza")
        self.assertFalse(hasattr(card, "__last_four"))
        self.assertNotIn("4242424242424242", str(vars(card)))

    def test_abstraction(self) -> None:
        with self.assertRaises(TypeError):
            PaymentMethod()

    def test_inheritance(self) -> None:
        for child in (CashPayment, CardPayment, WalletPayment):
            self.assertTrue(issubclass(child, PaymentMethod))
        for child in (ValidationError, NotFoundError, BookingError, PaymentError, PermissionDenied):
            self.assertTrue(issubclass(child, CinemaError))

    def test_polymorphism(self) -> None:
        ways = {"Card ending 4242": CardPayment("4242 4242 4242 4242", "Ali Raza"),
                "Wallet ending 4567": WalletPayment("0300-1234567"), "Cash at the counter": CashPayment()}
        for number, (text, payment) in enumerate(ways.items(), start=1):
            self.assertEqual(self.book(f"A{number}", payment=payment).payment, text)

    def test_properties(self) -> None:
        self.assertEqual(Movie(1, "X", "", "Drama", 126, "PG", 7).duration_text, "2h 06m")
        self.assertRegex(self.book("A1").code, r"CN-[0-9]{5}")

    def test_wrong_card_and_phone(self) -> None:
        with self.assertRaises(PaymentError):
            CardPayment("1234 5678 1234 5678", "Ali Raza")
        with self.assertRaises(PaymentError):
            WalletPayment("12345")

    def test_a_seat_is_sold_only_once(self) -> None:
        self.book("A1")
        with self.assertRaisesRegex(BookingError, "just taken"):
            self.book("A1")

    def test_vip_price(self) -> None:
        hall = Hall(1, "Gold", 7, 12, 2)
        show = Show(1, self.show.movie, hall, self.now, 1000)
        self.assertEqual((show.seat_price("A1"), show.seat_price("G1")), (1000, 1500))

    def test_refund_rules(self) -> None:
        booking = self.book("A1")
        for hours, share in ((24, 1), (3, .75), (1, .5), (.5, 0)):
            self.now = self.show.starts_at - timedelta(hours=hours)
            self.assertEqual(self.services.bookings.refund_for(booking), round(booking.total * share))

    def test_only_an_admin_gets_admin_service(self) -> None:
        with self.assertRaises(PermissionDenied):
            self.services.admin_for(self.ali)


# =============================================================================
# SECTION 20 : START
# =============================================================================
def main() -> None:
    if "--demo" in sys.argv:
        run_demo()
    elif "--test" in sys.argv:
        unittest.main(argv=sys.argv[:1])
    else:
        from pages.website import start_website     # the pages are loaded only when they are needed
        start_website()


if __name__ == "__main__":
    main()
