# TESTING: 71 automatic tests (python main.py --test).
# OOP concept : INHERITANCE, every test class is a child of unittest.TestCase
# UI path     : Main Menu > Requirements map > R10 Testing

import os
import sys
import tempfile
import unittest
from datetime import datetime

from config import PREMIUM_DISCOUNT
from errors import (
    BookingError, CancellationError, CinemaError, InvalidSeatError, NotFoundError, PaymentError,
    SeatNotAvailableError, ShowConflictError, ValidationError)
from helpers import (
    format_table, format_time, luhn_valid, money, parse_date, parse_time, percent, seat_label,
    split_seat, validate_email, validate_name, validate_phone)
from models.booking import Booking
from models.coupon import Coupon
from models.customer import Customer, PremiumCustomer
from payments.base_payment import PaymentMethod
from payments.payment_types import CardPayment, WalletPayment
from services.cinema import Cinema
from services.data_store import DataStore
from services.demo_data import load_demo_data, run_demo
from services.reports import ReportGenerator
from tickets.base_ticket import Ticket
from tickets.ticket_types import RegularTicket, StudentTicket, VIPTicket

FIXED_NOW = datetime(2026, 12, 5, 10, 0)


def make_cinema():
    """A small cinema with a fixed clock, used by all the tests."""
    Booking.count = 0
    cinema = Cinema("Test Cinema", clock=lambda: FIXED_NOW)
    cinema.add_movie("Space Quest", "Sci-Fi", 120, "PG-13")      # movie 1
    cinema.add_movie("Funny Days", "Comedy", 95)                 # movie 2
    cinema.add_hall(1, 5, 8, 1, "Gold")                          # rows A-E, row E is VIP
    cinema.add_hall(2, 4, 6, 0, "Standard")                      # no VIP seats
    show = cinema.schedule_show(1, 1, "2026-12-07", "6:00 PM", 800)
    return cinema, show


# [R10: TESTING] Tests the helper and validation functions (R9).
class TestHelpers(unittest.TestCase):
    def test_parse_time(self):
        self.assertEqual(parse_time("6:00 PM"), 1080)
        self.assertEqual(parse_time("18:00"), 1080)
        self.assertEqual(parse_time("12:00 AM"), 0)
        self.assertEqual(parse_time("12:30 pm"), 750)

    def test_parse_time_wrong(self):
        for text in ("", "6", "25:00", "6:75", "13:00 PM", "abc"):
            with self.assertRaises(ValidationError):
                parse_time(text)

    def test_format_time(self):
        self.assertEqual(format_time(1080), "6:00 PM")
        self.assertEqual(format_time(0), "12:00 AM")
        self.assertEqual(format_time(750), "12:30 PM")

    def test_parse_date(self):
        self.assertEqual(parse_date("2026-12-05").day, 5)
        with self.assertRaises(ValidationError):
            parse_date("05/12/2026")

    def test_phone(self):
        self.assertEqual(validate_phone("03001234567"), "0300-1234567")
        self.assertEqual(validate_phone("0300-1234567"), "0300-1234567")
        for text in ("12345", "04001234567", "0300-12345678"):
            with self.assertRaises(ValidationError):
                validate_phone(text)

    def test_name_and_email(self):
        self.assertEqual(validate_name("  Ali   Raza "), "Ali Raza")
        with self.assertRaises(ValidationError):
            validate_name("Ali123")
        with self.assertRaises(ValidationError):
            validate_email("not-an-email")
        self.assertEqual(validate_email(""), "")

    def test_luhn(self):
        self.assertTrue(luhn_valid("4111 1111 1111 1111"))
        self.assertFalse(luhn_valid("4111111111111112"))
        self.assertFalse(luhn_valid("1234"))

    def test_seats(self):
        self.assertEqual(split_seat("b12"), (1, 12))
        self.assertEqual(seat_label(2, 5), "C5")
        with self.assertRaises(InvalidSeatError):
            split_seat("12B")

    def test_table(self):
        self.assertIn("no records", format_table(["A"], []))
        text = format_table(["ID", "Name"], [[1, "Ali"]])
        self.assertIn("| 1  | Ali  |", text)

    def test_money_and_percent(self):
        self.assertEqual(money(1200), "Rs. 1,200")
        self.assertEqual(percent(1, 4), 25.0)
        self.assertEqual(percent(1, 0), 0.0)


# [R10: TESTING] Tests private data, abstract classes, tickets and customers (R2 to R5).
class TestClasses(unittest.TestCase):
    def setUp(self):
        self.cinema, self.show = make_cinema()

    def test_movie_text(self):
        movie = self.cinema.get_movie(1)
        self.assertEqual(str(movie), "1. Space Quest (Sci-Fi, 120 min)")
        self.assertEqual(movie.duration_text(), "2h 00m")
        self.assertFalse(movie.is_long())
        self.assertTrue(movie.matches("sci"))

    def test_hall_seats(self):
        hall = self.cinema.get_hall(1)
        self.assertEqual(len(hall.all_seats()), 40)
        self.assertTrue(hall.seat_exists("E8"))
        self.assertFalse(hall.seat_exists("F1"))
        self.assertFalse(hall.seat_exists("A9"))
        self.assertTrue(hall.is_vip_seat("E3"))
        self.assertFalse(hall.is_vip_seat("D3"))
        self.assertEqual(len(hall.vip_seats()), 8)
        self.assertEqual(len(hall.regular_seats()), 32)
        self.assertIn("SCREEN", hall.draw_map([]))

    def test_encapsulation(self):
        self.assertFalse(hasattr(self.show, "__booked"))
        customer = self.cinema.register_customer("Ali Raza", "0300-1234567")
        self.assertFalse(hasattr(customer, "__points"))
        self.assertEqual(customer.get_points(), 0)

    def test_show_seats(self):
        self.assertTrue(self.show.is_available("A1"))
        self.show.book_seat("A1")
        self.assertFalse(self.show.is_available("A1"))
        self.assertEqual(self.show.get_booked(), ["A1"])
        self.assertEqual(self.show.free_count(), 39)
        self.show.free_seat("A1")
        self.assertTrue(self.show.is_available("A1"))
        self.assertFalse(self.show.is_available("Z9"))

    def test_abstract_classes(self):
        with self.assertRaises(TypeError):
            Ticket(100, "Plain")
        with self.assertRaises(TypeError):
            PaymentMethod("Plain")

    def test_ticket_prices(self):
        self.assertEqual(RegularTicket(800).get_price(), 800)
        self.assertEqual(VIPTicket(800).get_price(), 1200)
        self.assertEqual(StudentTicket(800).get_price(), 640)
        self.assertIsInstance(VIPTicket(800), Ticket)

    def test_customer_inheritance(self):
        regular = Customer(1, "Ali", "0300-1234567")
        premium = PremiumCustomer(2, "Sara", "0311-2345678")
        self.assertIsInstance(premium, Customer)
        self.assertEqual(regular.get_discount_rate(), 0.0)
        self.assertEqual(premium.get_discount_rate(), PREMIUM_DISCOUNT)
        self.assertEqual(premium.points_multiplier(), 2)
        self.assertEqual(premium.get_type(), "Premium")

    def test_points(self):
        customer = Customer(1, "Ali", "0300-1234567")
        customer.add_points(10)
        customer.use_points(4)
        self.assertEqual(customer.get_points(), 6)
        with self.assertRaises(BookingError):
            customer.use_points(7)
        customer.remove_points(100)
        self.assertEqual(customer.get_points(), 0)

    def test_coupon(self):
        coupon = Coupon("save10", 10, 2, "2026-12-31")
        self.assertEqual(coupon.code, "SAVE10")
        self.assertEqual(coupon.discount_for(800), 80)
        self.assertTrue(coupon.is_valid_on("2026-12-05"))
        self.assertFalse(coupon.is_valid_on("2027-01-01"))
        coupon.mark_used()
        coupon.mark_used()
        self.assertFalse(coupon.is_valid_on("2026-12-05"))
        coupon.release()
        self.assertTrue(coupon.is_valid_on("2026-12-05"))


# [R10: TESTING] Tests movies, halls, shows, customers and coupons (R7, R9).
class TestManagement(unittest.TestCase):
    def setUp(self):
        self.cinema, self.show = make_cinema()

    def test_duplicate_movie(self):
        with self.assertRaises(ValidationError):
            self.cinema.add_movie("space quest", "Sci-Fi", 100)

    def test_movie_rules(self):
        with self.assertRaises(ValidationError):
            self.cinema.add_movie("Short", "Comedy", 10)
        with self.assertRaises(ValidationError):
            self.cinema.add_movie("Bad Rating", "Comedy", 100, "X")

    def test_remove_movie(self):
        with self.assertRaises(BookingError):
            self.cinema.remove_movie(1)
        self.cinema.remove_movie(2)
        with self.assertRaises(NotFoundError):
            self.cinema.get_movie(2)

    def test_search(self):
        self.assertEqual([m.title for m in self.cinema.search_movies("comedy")], ["Funny Days"])
        self.assertEqual(self.cinema.search_movies("zzz"), [])
        with self.assertRaises(ValidationError):
            self.cinema.search_movies("  ")

    def test_hall_rules(self):
        with self.assertRaises(ValidationError):
            self.cinema.add_hall(1, 5, 5)
        with self.assertRaises(ValidationError):
            self.cinema.add_hall(5, 30, 5)
        with self.assertRaises(ValidationError):
            self.cinema.add_hall(5, 5, 5, vip_rows=6)

    def test_show_conflict(self):
        with self.assertRaises(ShowConflictError):
            self.cinema.schedule_show(2, 1, "2026-12-07", "7:00 PM", 600)
        # the first show ends at 8:15 PM (120 minutes + 15 cleaning)
        with self.assertRaises(ShowConflictError):
            self.cinema.schedule_show(2, 1, "2026-12-07", "8:00 PM", 600)
        self.cinema.schedule_show(2, 1, "2026-12-07", "8:15 PM", 600)
        self.cinema.schedule_show(2, 2, "2026-12-07", "6:00 PM", 600)     # other hall is fine

    def test_show_in_past(self):
        with self.assertRaises(ValidationError):
            self.cinema.schedule_show(1, 2, "2026-12-04", "6:00 PM", 800)
        with self.assertRaises(ValidationError):
            self.cinema.schedule_show(1, 2, "2026-12-05", "9:00 AM", 800)

    def test_list_and_remove_show(self):
        other = self.cinema.schedule_show(2, 2, "2026-12-06", "4:00 PM", 600)
        self.assertEqual([s.show_id for s in self.cinema.list_shows()], [other.show_id, self.show.show_id])
        self.assertEqual(self.cinema.list_shows(date_text="2026-12-07"), [self.show])
        self.assertEqual(self.cinema.list_shows(movie_id=2), [other])
        self.cinema.remove_show(other.show_id)
        self.assertEqual(len(self.cinema.shows), 1)

    def test_register_customer(self):
        customer = self.cinema.register_customer("Ali Raza", "03001234567", "ali@example.com")
        self.assertEqual(customer.phone, "0300-1234567")
        self.assertIs(self.cinema.find_customer("0300-1234567"), customer)
        self.assertIsNone(self.cinema.find_customer("0311-2345678"))
        with self.assertRaises(ValidationError):
            self.cinema.register_customer("Other Person", "0300-1234567")

    def test_coupon_rules(self):
        with self.assertRaises(ValidationError):
            self.cinema.add_coupon("a", 10, 5, "2026-12-31")
        self.cinema.add_coupon("SAVE10", 10, 5, "2026-12-31")
        with self.assertRaises(ValidationError):
            self.cinema.add_coupon("save10", 10, 5, "2026-12-31")
        with self.assertRaises(ValidationError):
            self.cinema.add_coupon("BIG", 95, 5, "2026-12-31")


# [R10: TESTING] Tests booking, discounts, points and payments (R5, R7).
class TestBooking(unittest.TestCase):
    def setUp(self):
        self.cinema, self.show = make_cinema()
        self.ali = self.cinema.register_customer("Ali Raza", "0300-1234567")

    def test_regular_booking(self):
        booking = self.cinema.book_ticket(self.ali, self.show, "a1")
        self.assertEqual(booking.seat, "A1")
        self.assertEqual(booking.final_amount(), 800)
        self.assertEqual(booking.status, "Confirmed")
        self.assertFalse(self.show.is_available("A1"))
        self.assertEqual(self.ali.get_points(), 8)
        self.assertIn("TICKET RECEIPT", booking.receipt())

    def test_same_seat_twice(self):
        self.cinema.book_ticket(self.ali, self.show, "A1")
        with self.assertRaises(SeatNotAvailableError):
            self.cinema.book_ticket(self.ali, self.show, "A1")

    def test_wrong_seat(self):
        for seat in ("Z9", "A9", "12", ""):
            with self.assertRaises(InvalidSeatError):
                self.cinema.book_ticket(self.ali, self.show, seat)

    def test_vip_rules(self):
        with self.assertRaises(InvalidSeatError):
            self.cinema.book_ticket(self.ali, self.show, "E1", "regular")
        with self.assertRaises(InvalidSeatError):
            self.cinema.book_ticket(self.ali, self.show, "A1", "vip")
        booking = self.cinema.book_ticket(self.ali, self.show, "E1", "vip")
        self.assertEqual(booking.final_amount(), 1200)
        self.assertEqual(self.cinema.ticket_type_for(self.show, "E2"), "vip")
        self.assertEqual(self.cinema.ticket_type_for(self.show, "A2"), "regular")

    def test_student_ticket(self):
        with self.assertRaises(BookingError):
            self.cinema.book_ticket(self.ali, self.show, "A1", "student")
        student = self.cinema.register_customer("Hamza Malik", "0322-3456789", student_id="S-1")
        booking = self.cinema.book_ticket(student, self.show, "A1", "student")
        self.assertEqual(booking.final_amount(), 640)

    def test_unknown_ticket_type(self):
        with self.assertRaises(BookingError):
            self.cinema.book_ticket(self.ali, self.show, "A1", "gold")

    def test_premium_customer(self):
        sara = self.cinema.register_customer("Sara Khan", "0311-2345678", premium=True)
        booking = self.cinema.book_ticket(sara, self.show, "A1")
        self.assertEqual(booking.discount, 80)
        self.assertEqual(booking.final_amount(), 720)
        self.assertEqual(sara.get_points(), 14)             # 7 points, doubled

    def test_coupon(self):
        coupon = self.cinema.add_coupon("save10", 10, 2, "2026-12-31")
        first = self.cinema.book_ticket(self.ali, self.show, "A1", coupon_code="SAVE10")
        self.assertEqual(first.final_amount(), 720)
        self.cinema.book_ticket(self.ali, self.show, "A2", coupon_code="save10")
        self.assertEqual(coupon.used, 2)
        with self.assertRaises(BookingError):
            self.cinema.book_ticket(self.ali, self.show, "A3", coupon_code="SAVE10")
        with self.assertRaises(BookingError):
            self.cinema.book_ticket(self.ali, self.show, "A3", coupon_code="NOPE")

    def test_expired_coupon(self):
        self.cinema.add_coupon("OLD", 10, 5, "2026-12-01")
        with self.assertRaises(BookingError):
            self.cinema.book_ticket(self.ali, self.show, "A1", coupon_code="OLD")

    def test_member_and_coupon_together(self):
        sara = self.cinema.register_customer("Sara Khan", "0311-2345678", premium=True)
        self.cinema.add_coupon("SAVE10", 10, 5, "2026-12-31")
        booking = self.cinema.book_ticket(sara, self.show, "E1", "vip", coupon_code="SAVE10")
        self.assertEqual(booking.amount, 1200)
        self.assertEqual(booking.discount, 120 + 108)
        self.assertEqual(booking.final_amount(), 972)
        self.assertEqual(sara.get_points(), 18)

    def test_loyalty_points(self):
        self.cinema.book_ticket(self.ali, self.show, "A1")              # earns 8 points
        booking = self.cinema.book_ticket(self.ali, self.show, "A2", points_to_use=5)
        self.assertEqual(booking.final_amount(), 795)
        self.assertEqual(self.ali.get_points(), 8 - 5 + 7)
        with self.assertRaises(BookingError):
            self.cinema.book_ticket(self.ali, self.show, "A3", points_to_use=99)
        with self.assertRaises(BookingError):
            self.cinema.book_ticket(self.ali, self.show, "A3", points_to_use=-1)

    def test_points_limit(self):
        self.ali.add_points(1000)
        with self.assertRaises(BookingError):
            self.cinema.book_ticket(self.ali, self.show, "A1", points_to_use=241)
        booking = self.cinema.book_ticket(self.ali, self.show, "A1", points_to_use=240)
        self.assertEqual(booking.final_amount(), 560)

    def test_multiple_seats(self):
        made = self.cinema.book_multiple(self.ali, self.show, ["A1", "a2", "E1"])
        self.assertEqual([b.ticket.type_name for b in made], ["Regular", "Regular", "VIP"])
        self.assertEqual(self.show.booked_count(), 3)
        self.assertEqual(sum(b.final_amount() for b in made), 800 + 800 + 1200)

    def test_multiple_seat_rules(self):
        with self.assertRaises(BookingError):
            self.cinema.book_multiple(self.ali, self.show, [])
        with self.assertRaises(BookingError):
            self.cinema.book_multiple(self.ali, self.show, ["A1", "A1"])
        with self.assertRaises(BookingError):
            self.cinema.book_multiple(self.ali, self.show, ["A1", "A2", "A3", "A4", "B1", "B2", "B3"])
        self.cinema.book_ticket(self.ali, self.show, "B1")
        with self.assertRaises(SeatNotAvailableError):
            self.cinema.book_multiple(self.ali, self.show, ["A1", "B1"])
        self.assertTrue(self.show.is_available("A1"))                  # nothing was booked

    def test_group_coupon_first_ticket_only(self):
        self.cinema.add_coupon("SAVE10", 10, 5, "2026-12-31")
        made = self.cinema.book_multiple(self.ali, self.show, ["A1", "A2"], coupon_code="SAVE10")
        self.assertEqual([b.final_amount() for b in made], [720, 800])

    def test_card_payment(self):
        card = CardPayment("4111 1111 1111 1111", "Ali Raza")
        booking = self.cinema.book_ticket(self.ali, self.show, "A1", payment=card)
        self.assertEqual(booking.payment_name, "Card")
        self.assertEqual(booking.payment_ref, "CARD-****1111")
        with self.assertRaises(PaymentError):
            CardPayment("1234 5678 9012 3456", "Ali Raza")

    def test_wallet_payment(self):
        wallet = WalletPayment("0300-1234567", 1000)
        self.cinema.book_ticket(self.ali, self.show, "A1", payment=wallet)
        self.assertEqual(wallet.get_balance(), 200)
        with self.assertRaises(PaymentError):
            self.cinema.book_ticket(self.ali, self.show, "A2", payment=wallet)
        self.assertTrue(self.show.is_available("A2"))

    def test_wallet_rollback(self):
        wallet = WalletPayment("0300-1234567", 1000)
        with self.assertRaises(PaymentError):
            self.cinema.book_multiple(self.ali, self.show, ["A1", "A2"], payment=wallet)
        self.assertEqual(wallet.get_balance(), 1000)
        self.assertEqual(self.show.booked_count(), 0)
        self.assertEqual(self.cinema.bookings, [])
        self.assertEqual(self.ali.get_points(), 0)

    def test_started_show(self):
        self.cinema._clock = lambda: datetime(2026, 12, 7, 18, 30)
        with self.assertRaises(BookingError):
            self.cinema.book_ticket(self.ali, self.show, "A1")


# [R10: TESTING] Tests the refund rules and cancelled shows.
class TestCancellation(unittest.TestCase):
    def setUp(self):
        self.cinema, self.show = make_cinema()
        self.ali = self.cinema.register_customer("Ali Raza", "0300-1234567")
        self.booking = self.cinema.book_ticket(self.ali, self.show, "A1")

    def set_time(self, year, month, day, hour, minute):
        self.cinema._clock = lambda: datetime(year, month, day, hour, minute)

    def test_full_refund(self):
        self.assertEqual(self.cinema.cancel_booking(self.booking.booking_id), 800)
        self.assertEqual(self.booking.status, "Cancelled")
        self.assertTrue(self.show.is_available("A1"))
        self.assertEqual(self.ali.get_points(), 0)
        self.assertEqual(self.booking.net_amount(), 0)

    def test_refund_75(self):
        self.set_time(2026, 12, 6, 20, 0)                      # 22 hours before
        self.assertEqual(self.cinema.cancel_booking(self.booking.booking_id), 600)

    def test_refund_50(self):
        self.set_time(2026, 12, 7, 16, 30)                     # 1.5 hours before
        self.assertEqual(self.cinema.cancel_booking(self.booking.booking_id), 400)

    def test_no_refund(self):
        self.set_time(2026, 12, 7, 17, 30)                     # 30 minutes before
        self.assertEqual(self.cinema.cancel_booking(self.booking.booking_id), 0)
        self.assertEqual(self.booking.net_amount(), 800)

    def test_after_start(self):
        self.set_time(2026, 12, 7, 18, 0)
        with self.assertRaises(CancellationError):
            self.cinema.cancel_booking(self.booking.booking_id)

    def test_cancel_twice(self):
        self.cinema.cancel_booking(self.booking.booking_id)
        with self.assertRaises(CancellationError):
            self.cinema.cancel_booking(self.booking.booking_id)

    def test_only_owner_can_cancel(self):
        other = self.cinema.register_customer("Mina Shah", "0333-4567890")
        with self.assertRaises(CancellationError):
            self.cinema.cancel_booking(self.booking.booking_id, requester=other)
        self.assertTrue(self.booking.is_active())

    def test_unknown_booking(self):
        with self.assertRaises(NotFoundError):
            self.cinema.cancel_booking(999)

    def test_coupon_and_points_come_back(self):
        coupon = self.cinema.add_coupon("SAVE10", 10, 5, "2026-12-31")
        booking = self.cinema.book_ticket(self.ali, self.show, "A2", coupon_code="SAVE10", points_to_use=4)
        points_before = self.ali.get_points()
        self.cinema.cancel_booking(booking.booking_id)
        self.assertEqual(coupon.used, 0)
        self.assertEqual(self.ali.get_points(), points_before - booking.points_earned + 4)

    def test_cancel_show(self):
        other = self.cinema.register_customer("Mina Shah", "0333-4567890")
        self.cinema.book_ticket(other, self.show, "B1")
        refunded = self.cinema.cancel_show(self.show.show_id)
        self.assertEqual(len(refunded), 2)
        self.assertEqual({b.status for b in refunded}, {"Show Cancelled"})
        self.assertEqual(sum(b.refund for b in refunded), 1600)
        self.assertEqual(self.show.booked_count(), 0)
        self.assertTrue(self.show.cancelled)
        with self.assertRaises(BookingError):
            self.cinema.book_ticket(other, self.show, "C1")
        with self.assertRaises(CancellationError):
            self.cinema.cancel_show(self.show.show_id)
        self.assertEqual(self.cinema.list_shows(), [])
        self.assertEqual(len(self.cinema.list_shows(include_cancelled=True)), 1)

    def test_remove_show_with_bookings(self):
        with self.assertRaises(BookingError):
            self.cinema.remove_show(self.show.show_id)


# [R10: TESTING] Tests the numbers in the reports.
class TestReports(unittest.TestCase):
    def setUp(self):
        self.cinema, self.show = make_cinema()
        self.ali = self.cinema.register_customer("Ali Raza", "0300-1234567")
        self.mina = self.cinema.register_customer("Mina Shah", "0333-4567890")
        self.first = self.cinema.book_ticket(self.ali, self.show, "A1")
        self.cinema.book_ticket(self.mina, self.show, "B1")
        self.cinema._clock = lambda: datetime(2026, 12, 6, 20, 0)
        self.cinema.cancel_booking(self.first.booking_id)           # 75% refund
        self.reports = ReportGenerator(self.cinema)

    def test_money(self):
        self.assertEqual(self.reports.total_revenue(), 800 + 200)
        self.assertEqual(self.reports.total_refunded(), 600)
        self.assertEqual(self.reports.tickets_sold(), 1)

    def test_counts(self):
        self.assertEqual(self.reports.status_counts(), {"Confirmed": 1, "Cancelled": 1})
        self.assertEqual(self.reports.tickets_by_type(), {"Regular": 1})

    def test_groups(self):
        self.assertEqual(self.reports.revenue_by_movie(), [("Space Quest", 1000)])
        self.assertEqual(self.reports.revenue_by_date(), [("2026-12-07", 1000)])
        self.assertEqual(self.reports.top_customers(1)[0][0], self.mina)

    def test_occupancy(self):
        rows = self.reports.occupancy_rows()
        self.assertEqual(rows[0][5], "1/40")
        self.assertIs(self.reports.busiest_show(), self.show)

    def test_text(self):
        self.assertIn("SALES SUMMARY", self.reports.summary_text())
        self.assertIn("Space Quest", self.reports.revenue_by_movie_table())
        self.assertIn("Mina Shah", self.reports.top_customers_table())
        self.assertIn("1/40", self.reports.occupancy_table())

    def test_empty_cinema(self):
        empty = ReportGenerator(Cinema("Empty"))
        self.assertEqual(empty.total_revenue(), 0)
        self.assertIsNone(empty.busiest_show())
        self.assertIn("SALES SUMMARY", empty.summary_text())


# [R10: TESTING] Tests saving and loading with a temporary file (R8).
class TestStorage(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, "data.json")

    def tearDown(self):
        self.folder.cleanup()

    def test_round_trip(self):
        cinema, show = make_cinema()
        ali = cinema.register_customer("Ali Raza", "0300-1234567")
        sara = cinema.register_customer("Sara Khan", "0311-2345678", premium=True)
        cinema.add_coupon("SAVE10", 10, 5, "2026-12-31")
        cinema.book_ticket(ali, show, "A1")
        cinema.book_ticket(sara, show, "E2", "vip", coupon_code="SAVE10")
        store = DataStore(self.path)
        store.save(cinema)

        loaded = store.load(clock=lambda: FIXED_NOW)
        self.assertEqual(loaded.name, "Test Cinema")
        self.assertEqual(len(loaded.bookings), 2)
        loaded_show = loaded.get_show(show.show_id)
        self.assertEqual(loaded_show.get_booked(), ["A1", "E2"])
        loaded_sara = loaded.find_customer("0311-2345678")
        self.assertEqual(loaded_sara.get_type(), "Premium")
        self.assertEqual(loaded_sara.get_points(), sara.get_points())
        self.assertEqual(loaded.coupons["SAVE10"].used, 1)
        self.assertEqual(loaded.bookings[1].final_amount(), 972)

        next_booking = loaded.book_ticket(loaded.find_customer("0300-1234567"), loaded_show, "A2")
        self.assertEqual(next_booking.booking_id, 3)
        new_customer = loaded.register_customer("Mina Shah", "0333-4567890")
        self.assertEqual(new_customer.cust_id, 3)

    def test_cancelled_data_survives(self):
        cinema, show = make_cinema()
        ali = cinema.register_customer("Ali Raza", "0300-1234567")
        booking = cinema.book_ticket(ali, show, "A1")
        cinema.cancel_booking(booking.booking_id)
        cinema.cancel_show(show.show_id)
        DataStore(self.path).save(cinema)
        loaded = DataStore(self.path).load(clock=lambda: FIXED_NOW)
        self.assertTrue(loaded.get_show(show.show_id).cancelled)
        self.assertEqual(loaded.bookings[0].status, "Cancelled")
        self.assertEqual(loaded.bookings[0].refund, 800)

    def test_missing_file(self):
        with self.assertRaises(NotFoundError):
            DataStore(self.path).load()

    def test_damaged_file(self):
        with open(self.path, "w", encoding="utf-8") as stream:
            stream.write("this is not json")
        with self.assertRaises(CinemaError):
            DataStore(self.path).load()
        with open(self.path, "w", encoding="utf-8") as stream:
            stream.write("{}")
        with self.assertRaises(CinemaError):
            DataStore(self.path).load()


# [R10: TESTING] Tests the demo data and the automatic demo.
class TestDemo(unittest.TestCase):
    def test_demo_data(self):
        Booking.count = 0
        cinema = Cinema("Demo", clock=lambda: FIXED_NOW)
        load_demo_data(cinema)
        self.assertEqual(len(cinema.movies), 5)
        self.assertEqual(len(cinema.halls), 3)
        self.assertEqual(len(cinema.shows), 9)
        self.assertEqual(len(cinema.customers), 4)
        self.assertEqual(len(cinema.bookings), 7)
        self.assertTrue(ReportGenerator(cinema).total_revenue() > 0)

    def test_demo_runs(self):
        import contextlib
        import io
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            Booking.count = 0
            run_demo()
        text = buffer.getvalue()
        self.assertIn("TICKET RECEIPT", text)
        self.assertIn("Refused:", text)
        self.assertIn("SALES SUMMARY", text)


# [R10: TESTING] Finds and runs every test class in this file.
def run_tests():
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return result.wasSuccessful()
