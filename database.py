"""
DATABASE OF THE CINEMA
======================
What it does : Saves and reads everything: users, movies, halls, shows, seats and bookings.
               All SQL of the project is in this file. The data is in cinema_data.db.
Used by      : the services in cinema_management_system.py (Sections 11 to 15)

OOP concepts in this file
-------------------------
Encapsulation  : self._db is private. Other code cannot run SQL. It calls methods
                 such as movies() and add_booking().
Class / Object : one Database object is one open database. Its methods turn the rows
                 of a table into User, Movie, Hall, Show and Booking objects.
Aggregation    : shows() puts a Movie and a Hall into each Show, and bookings() puts
                 a User and a Show into each Booking.

The tables
----------
users, movies, halls, shows, bookings
taken_seats    which seat of a show is booked, or closed by the admin
"""
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from cinema_management_system import CONFIRMED, Booking, Hall, Movie, NotFoundError, Show, User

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
