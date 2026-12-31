"""Tests for the business rules. Run: python -m unittest"""
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from cinema.config import POSTER_DIR
from cinema.database import Database
from cinema.errors import BookingError, NotFoundError, PaymentError, PermissionDenied, ValidationError
from cinema.payments import CardPayment, CashPayment, WalletPayment
from cinema.seed import prepare_sample_data
from cinema.ui import artwork
from cinema.models import Hall
from cinema.seat_view import HallSize, SeatView
from cinema.services import Services, hash_password

NOW = datetime(2026, 12, 5, 10, 0)
HASHED = hash_password("password1")      # hashing is slow on purpose, so do it once
MOVIE = {"title": "Space Quest", "description": "A long enough description.", "genre": "Sci-Fi",
         "duration": "120", "certificate": "PG", "score": "8.1"}


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.now = NOW
        self.db = Database(":memory:")
        self.addCleanup(self.db.close)
        self.services = Services(self.db, clock=lambda: self.now)
        self.boss = self.db.add_user("boss", "The Boss", HASHED, "admin")
        self.ali = self.db.add_user("ali", "Ali Raza", HASHED, "customer")
        self.sara = self.db.add_user("sara", "Sara Khan", HASHED, "customer")
        self.admin = self.services.admin_for(self.boss)
        self.movie = self.admin.save_movie(MOVIE)
        self.hall = self.admin.save_hall({"name": "Gold", "rows": "5", "cols": "8", "vip_rows": "1"})
        self.show = self.admin.save_show(self.show_form())

    def show_form(self, **changes):
        return {"movie_id": self.movie, "hall_id": self.hall, "date": "2026-12-07",
                "time": "6:00 PM", "price": "800", **changes}

    def book(self, *seats, user=None):
        return self.services.bookings.book(user or self.ali, self.show, list(seats))


class DatabaseTests(ServiceTest):
    def test_old_database_gets_poster_movies_once(self):
        booking = self.book("A1")
        prepare_sample_data(self.db, self.services)
        movies, shows = self.services.catalog.movies(), len(self.db.shows())
        self.assertEqual(len(movies), 20)           # the old movie and the 19 with posters
        self.assertIn(booking.id, [b.id for b in self.db.bookings()])
        for movie in movies:                        # an admin removes every poster
            self.db.save_movie(movie.id, movie.title, movie.description, movie.genre, movie.duration,
                               movie.certificate, movie.score, "")
        prepare_sample_data(self.db, self.services)
        self.assertEqual(len(self.db.shows()), shows)

    def test_failed_save_is_undone(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.db"
            db, other = Database(path), sqlite3.connect(path, isolation_level=None)
            try:
                db._db.execute("PRAGMA busy_timeout = 50")
                other.execute("BEGIN")
                other.execute("SELECT * FROM halls").fetchall()     # another program is reading
                with self.assertRaises(sqlite3.OperationalError), db.transaction():
                    db.save_hall(None, "Lost", 3, 4, 0)
                other.execute("COMMIT")
                with db.transaction():
                    db.save_hall(None, "Saved", 3, 4, 0)
                self.assertEqual([hall.name for hall in db.halls()], ["Saved"])
            finally:
                other.close()
                db.close()


class AuthTests(ServiceTest):
    def test_log_in(self):
        self.assertEqual(self.services.auth.log_in("ALI", "password1").id, self.ali.id)
        for name, password in (("ali", "wrong"), ("nobody", "password1")):
            with self.assertRaises(ValidationError):
                self.services.auth.log_in(name, password)

    def test_sign_up_rules(self):
        for args in (("Ali", "ali", "password1"), ("Ali", "new", "short"), ("Ali", "a b", "password1"),
                     ("", "new", "password1")):
            with self.assertRaises(ValidationError):
                self.services.auth.sign_up(*args)

    def test_password_is_not_stored(self):
        self.assertNotIn("password1", self.db.find_login("ali")[1])

    def test_sign_up_then_log_in(self):
        user = self.services.auth.sign_up("Mina Shah", "mina", "password2")
        self.assertEqual(self.services.auth.log_in("mina", "password2"), user)
        self.assertFalse(user.is_admin)

    def test_customer_is_not_admin(self):
        with self.assertRaises(PermissionDenied):
            self.services.admin_for(self.ali)


class BookingTests(ServiceTest):
    def test_booking_takes_seats_and_adds_vip_price(self):
        booking = self.book("E1", "A1")
        self.assertEqual(booking.seats, ("A1", "E1"))
        self.assertEqual(booking.total, 800 + 1200)
        self.assertEqual(self.services.catalog.booked_seats(self.show), {"A1", "E1"})

    def test_taken_seat_books_nothing(self):
        self.book("A1")
        with self.assertRaises(BookingError):
            self.book("A2", "A1", user=self.sara)
        self.assertEqual(self.services.catalog.booked_seats(self.show), {"A1"})
        self.assertEqual(self.services.bookings.bookings_of(self.sara), [])

    def test_bad_seat_choices(self):
        for seats in ((), ("Z9",), ("A1", "A1"), ("A1", "A2", "A3", "A4", "A5", "A6", "A7")):
            with self.assertRaises(BookingError):
                self.book(*seats)

    def test_started_show(self):
        booking = self.book("A1")
        self.now = datetime(2026, 12, 7, 18, 0)
        with self.assertRaises(BookingError):
            self.book("A2")
        with self.assertRaises(BookingError):
            self.services.bookings.cancel(self.ali, booking.id)

    def test_refund_depends_on_time_left(self):
        for hours, expected in ((24, 800), (23, 600), (3, 600), (2, 400), (0.5, 0)):
            self.now = NOW
            booking = self.book("A1")
            self.now = datetime(2026, 12, 7, 18) - timedelta(hours=hours)
            self.assertEqual(self.services.bookings.cancel(self.ali, booking.id).refund, expected)
            self.assertEqual(self.services.catalog.booked_seats(self.show), frozenset())

    def test_refund_change_needs_new_confirmation(self):
        booking = self.book("A1")
        self.now = datetime(2026, 12, 7, 0, 0)
        with self.assertRaises(BookingError):
            self.services.bookings.cancel(self.ali, booking.id, expected_refund=800)
        self.assertEqual(self.services.bookings.cancel(self.ali, booking.id, 600).refund, 600)

    def test_cancelled_ticket_looks_different(self):
        booking = self.book("A1")
        cancelled = self.services.bookings.cancel(self.ali, booking.id)
        self.assertNotEqual(artwork.ticket(booking).tobytes(), artwork.ticket(cancelled).tobytes())

    def test_every_payment_method(self):
        payments = (("A1", CashPayment(), "Cash at the counter"), ("A2", WalletPayment("0300-1234567"), "Wallet ending 4567"),
                    ("A3", CardPayment("4111 1111 1111 1111", "Ali Raza"), "Card ending 1111"))
        for seat, payment, expected in payments:
            booking = self.services.bookings.book(self.ali, self.show, [seat], payment)
            self.assertEqual(booking.payment, expected)

    def test_wrong_payment_details(self):
        for make in (lambda: CardPayment("4111 1111 1111 1112", "Ali"), lambda: CardPayment("abc", "Ali"),
                     lambda: WalletPayment("12345")):
            with self.assertRaises(PaymentError):
                make()

    def test_cancel_twice(self):
        booking = self.book("A1")
        self.services.bookings.cancel(self.ali, booking.id)
        with self.assertRaises(BookingError):
            self.services.bookings.cancel(self.ali, booking.id)

    def test_find_is_private(self):
        booking = self.book("A1")
        bookings = self.services.bookings
        self.assertEqual(bookings.find(self.ali, booking.code.lower()).id, booking.id)
        self.assertEqual(bookings.find(self.boss, str(booking.id)).id, booking.id)
        with self.assertRaises(NotFoundError):
            bookings.find(self.sara, booking.code)
        with self.assertRaises(NotFoundError):
            bookings.cancel(self.sara, booking.id)
        with self.assertRaises(ValidationError):
            bookings.find(self.ali, "hello")


class AdminTests(ServiceTest):
    def test_movie_rules(self):
        for change in ({"title": "space quest"}, {"title": "New", "duration": "abc"},
                       {"title": "New", "score": "11"}, {"title": "New", "genre": "Other"}):
            with self.assertRaises(ValidationError):
                self.admin.save_movie({**MOVIE, **change})

    def test_update_and_delete_movie(self):
        self.admin.save_movie({**MOVIE, "title": "Star Quest"}, self.movie)
        self.assertEqual(self.services.catalog.movie(self.movie).title, "Star Quest")
        with self.assertRaises(ValidationError):
            self.admin.delete_movie(self.movie)
        booking = self.book("A1")
        self.admin.cancel_show(self.show)
        self.admin.delete_movie(self.movie)
        self.assertEqual(self.services.catalog.movies(), [])
        history = self.services.bookings.find(self.ali, booking.code)   # old bookings still open
        self.assertEqual(history.show.movie.title, "Star Quest")

    def test_summary(self):
        self.book("A1", "A2")
        self.services.bookings.cancel(self.ali, self.book("A3").id)
        self.assertEqual(self.admin.summary(),
                         {"upcoming_shows": 1, "tickets_sold": 2, "income": 1600, "refunds": 800})

    def test_release_date(self):
        coming = self.admin.save_movie({**MOVIE, "title": "Later", "release_date": "2026-12-20"})
        self.assertEqual([m.id for m in self.services.catalog.coming_soon()], [coming])
        self.assertEqual(self.services.catalog.availability(),
                         {self.movie: "Next show Mon 7 Dec 2026", coming: "Coming Sun 20 Dec 2026"})
        with self.assertRaises(ValidationError):            # a show before the release
            self.admin.save_show(self.show_form(movie_id=coming, date="2026-12-19"))
        self.admin.save_show(self.show_form(movie_id=coming, date="2026-12-20"))
        self.assertNotIn(coming, [m.id for m in self.services.catalog.now_showing()])
        with self.assertRaises(ValidationError):            # the release cannot move behind a show
            self.admin.save_movie({**MOVIE, "release_date": "2027-01-01"}, self.movie)
        with self.assertRaises(ValidationError):
            self.admin.save_movie({**MOVIE, "title": "Bad", "release_date": "soon"})
        self.now += timedelta(days=15)
        self.assertEqual(self.services.catalog.coming_soon(), [])

    def test_old_ticket_codes_still_work(self):
        booking = self.book("A1")
        for code in (booking.code, f"SC-{booking.id:05d}", str(booking.id)):
            self.assertEqual(self.services.bookings.find(self.ali, code), booking)

    def test_poster_must_exist(self):
        with self.assertRaises(ValidationError):
            self.admin.save_movie({**MOVIE, "poster": "missing.png"}, self.movie)

    def test_shows_cannot_overlap(self):
        for text in ("7:00 PM", "20:00", "4:00 PM"):
            with self.assertRaises(ValidationError):
                self.admin.save_show(self.show_form(time=text))
        self.admin.save_show(self.show_form(time="8:15 PM"))
        with self.assertRaises(ValidationError):        # longer movie would hit the 8:15 show
            self.admin.save_movie({**MOVIE, "duration": "150"}, self.movie)
        self.assertEqual(self.services.catalog.movie(self.movie).duration, 120)

    def test_show_date_rules(self):
        for change in ({"date": "2026-12-04"}, {"date": "tomorrow"}, {"date": "9999-12-31"}, {"time": "25:00"}):
            with self.assertRaises(ValidationError):
                self.admin.save_show(self.show_form(**change))

    def test_booked_show_and_hall_are_locked(self):
        self.admin.save_show(self.show_form(price="900"), self.show)
        self.book("A1")
        with self.assertRaises(ValidationError):
            self.admin.save_show(self.show_form(price="100"), self.show)
        with self.assertRaises(ValidationError):
            self.admin.save_hall({"name": "Gold", "rows": "2", "cols": "8", "vip_rows": "1"}, self.hall)
        with self.assertRaises(ValidationError):
            self.admin.delete_hall(self.hall)
        self.admin.save_hall({"name": "Platinum", "rows": "5", "cols": "8", "vip_rows": "1"}, self.hall)

    def test_cancelled_booking_still_locks_show(self):
        self.services.bookings.cancel(self.ali, self.book("A1").id)
        with self.assertRaises(ValidationError):
            self.admin.save_show(self.show_form(date="2026-12-09"), self.show)

    def test_longer_movie_checks_running_show(self):
        other = self.admin.save_movie({**MOVIE, "title": "Other"})
        self.admin.save_show(self.show_form(movie_id=other, time="8:15 PM"))
        self.now = datetime(2026, 12, 7, 19, 0)
        with self.assertRaises(ValidationError):
            self.admin.save_movie({**MOVIE, "duration": "300"}, self.movie)

    def test_cancel_show_refunds_everyone(self):
        self.book("A1")
        self.book("E1", user=self.sara)
        self.assertEqual(self.admin.cancel_show(self.show), 2)
        self.assertEqual({b.refund for b in self.admin.all_bookings()}, {800, 1200})
        self.assertEqual(self.services.catalog.upcoming_shows(), [])
        with self.assertRaises(BookingError):
            self.book("A2")

    def test_close_and_reopen_seat(self):
        self.assertTrue(self.admin.toggle_seat(self.show, "A1"))
        with self.assertRaises(BookingError):
            self.book("A1")
        self.assertFalse(self.admin.toggle_seat(self.show, "A1"))
        self.book("A1")
        with self.assertRaises(ValidationError):
            self.admin.toggle_seat(self.show, "A1")


class SeatViewTests(unittest.TestCase):
    HALL = Hall(1, "Gold", 7, 12, 2)

    def view(self, seat):
        return SeatView(self.HALL, seat)

    def test_rows_are_front_middle_or_back(self):
        self.assertEqual([self.view(f"{row}6").position for row in "ABCDEFG"],
                         ["Front"] * 3 + ["Middle"] * 2 + ["Back"] * 2)
        distances = [self.view(f"{row}6").distance for row in "ABCDEFG"]
        self.assertEqual(distances, sorted(set(distances)))         # every row is further away

    def test_seats_are_left_center_or_right(self):
        self.assertEqual([self.view(f"D{number}").side for number in range(1, 13)],
                         ["Left"] * 4 + ["Center"] * 4 + ["Right"] * 4)
        self.assertGreater(self.view("D1").angle, self.view("D4").angle)
        self.assertEqual(self.view("D1").angle, self.view("D12").angle)
        self.assertEqual(self.view("D1").sideways, -self.view("D12").sideways)

    def test_every_hall_size_works(self):
        for rows, cols in ((1, 1), (1, 20), (26, 1), (26, 20)):
            hall = Hall(1, "Any", rows, cols, 0)
            for seat in hall.seats:
                view = SeatView(hall, seat)
                self.assertIn(view.position, ("Front", "Middle", "Back"))
                self.assertLess(abs(view.sideways), HallSize(hall).half_width)


class SeedTests(unittest.TestCase):
    def test_new_shows_respect_the_release_date(self):
        now = [NOW]
        db = Database(":memory:")
        self.addCleanup(db.close)
        services = Services(db, clock=lambda: now[0])
        prepare_sample_data(db, services)
        now[0] += timedelta(days=30)
        movie = next(m for m in db.movies() if m.title == "Iron Man")
        release = (now[0] + timedelta(days=60)).date().isoformat()
        db.save_movie(movie.id, movie.title, movie.description, movie.genre, movie.duration,
                      movie.certificate, movie.score, movie.poster, release)
        prepare_sample_data(db, services)
        titles = {show.movie.title for show in services.catalog.upcoming_shows()}
        self.assertNotIn("Iron Man", titles)
        self.assertIn("Killmonger", titles)

    def test_sample_data_and_new_shows_later(self):
        now = [NOW]
        db = Database(":memory:")
        self.addCleanup(db.close)
        services = Services(db, clock=lambda: now[0])
        prepare_sample_data(db, services)
        prepare_sample_data(db, services)
        self.assertEqual(len(services.catalog.now_showing()), 15)
        self.assertEqual(len(services.catalog.upcoming_shows()), 71)
        for movie in services.catalog.movies():
            self.assertTrue((POSTER_DIR / movie.poster).is_file(), movie.title)
            self.assertIsNotNone(artwork.load(POSTER_DIR / movie.poster), movie.title)
        self.check_no_overlaps(db)
        now[0] += timedelta(days=30)
        self.assertEqual(services.catalog.upcoming_shows(), [])
        prepare_sample_data(db, services)
        self.assertEqual(len(services.catalog.upcoming_shows()), 71)

        now[0] += timedelta(days=30)
        movie = services.catalog.movies("iron")[0]
        db.save_movie(movie.id, movie.title, movie.description, movie.genre, 240, "PG", 8.0)
        prepare_sample_data(db, services)
        self.assertLess(len(services.catalog.upcoming_shows()), 71)
        self.check_no_overlaps(db, after=now[0])

    def check_no_overlaps(self, db, after=NOW):
        shows = [show for show in db.shows() if show.starts_at > after]
        for show in shows:
            for other in shows:
                if show.id != other.id and show.hall.id == other.hall.id:
                    self.assertFalse(show.starts_at < other.busy_until and other.starts_at < show.busy_until)


if __name__ == "__main__":
    unittest.main()
