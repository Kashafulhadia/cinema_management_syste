"""Business rules. The screens call these classes and never touch the database."""
import hashlib
import hmac
import os
import re
from collections.abc import Callable, Mapping
from datetime import date, datetime
from pathlib import Path

from .config import (BOOKING_PREFIX, CERTIFICATES, FEATURED_MOVIES, GENRES, LONGEST_MOVIE, MAX_SEATS_PER_BOOKING,
                     MIN_PASSWORD_LENGTH, PICTURE_TYPES, POSTER_DIR, REFUND_RULES, SHORTEST_MOVIE)
from .database import Database
from .errors import BookingError, NotFoundError, PermissionDenied, ValidationError
from .models import CANCELLED, SHOW_CANCELLED, Booking, Hall, Movie, Show, User, format_date, format_time, money
from .payments import CashPayment, PaymentMethod
from .validation import (clean_choice, clean_date, clean_int, clean_moment, clean_score, clean_text, clean_username)

Clock = Callable[[], datetime]


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def password_matches(password: str, stored: str) -> bool:
    salt = bytes.fromhex(stored.split("$")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)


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

    def now_showing(self) -> list[Movie]:
        """Released movies that can be booked, best rated first. Movies without a poster come last."""
        today = self._clock().date()
        movies = {show.movie.id: show.movie for show in self.upcoming_shows() if not show.movie.is_coming(today)}
        return sorted(movies.values(), key=lambda movie: (not movie.poster, -movie.score, movie.title))

    def show(self, show_id: int) -> Show:
        return self._db.show(show_id)

    def booked_seats(self, show_id: int) -> frozenset[str]:
        return frozenset(s for s, booking in self._db.taken_seats(show_id).items() if booking is not None)

    def closed_seats(self, show_id: int) -> frozenset[str]:
        return frozenset(s for s, booking in self._db.taken_seats(show_id).items() if booking is None)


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
    def summary(self) -> dict[str, int]:
        """The numbers on the admin overview."""
        bookings = self._db.bookings()
        return {"upcoming_shows": len(self._upcoming()),
                "tickets_sold": sum(len(b.seats) for b in bookings if b.is_active),
                "income": sum(b.total - b.refund for b in bookings),
                "refunds": sum(b.refund for b in bookings)}

    def all_bookings(self) -> list[Booking]:
        return self._db.bookings()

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
