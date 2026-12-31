# The Requirements map screen: explains R1 to R10 with live examples.
# OOP concept : shows all of them, using its own example cinema
# UI path     : Main Menu > Requirements map

import io
import os
import tempfile
import unittest

from errors import CinemaError
from helpers import (
    banner, money, parse_date, parse_time, validate_email, validate_name, validate_phone,
    validate_price, validate_title)
from models.booking import Booking
from models.customer import Customer, PremiumCustomer
from payments.base_payment import PaymentMethod
from payments.payment_types import CardPayment, CashPayment, WalletPayment
from services.cinema import Cinema
from services.data_store import DataStore
from services.demo_data import load_demo_data
from tests import test_cinema
from tickets.base_ticket import Ticket
from tickets.ticket_types import RegularTicket, StudentTicket, VIPTicket

MAIN = "Main Menu"
CUSTOMER_MENU = MAIN + " > Customer section"
ADMIN_MENU = MAIN + " > Admin section"
BOOK_PATH = CUSTOMER_MENU + " > Book tickets"
ADD_MOVIE_PATH = ADMIN_MENU + " > Manage movies > Add a movie"
ADD_HALL_PATH = ADMIN_MENU + " > Manage halls > Add a hall"
ADD_SHOW_PATH = ADMIN_MENU + " > Manage shows > Schedule a show"
NO_MENU = "no menu, run main.py with --test"

# Each requirement: (code, name, meaning, [(class or method, menu path, hint), ...])
REQUIREMENTS = (
    ("R1", "Classes and Objects",
     "A class is a plan. An object is a real thing made from that plan.",
     [("Movie", ADD_MOVIE_PATH, ""),
      ("Hall", ADD_HALL_PATH, ""),
      ("Show", ADD_SHOW_PATH, ""),
      ("Customer", CUSTOMER_MENU, "register with a new phone number"),
      ("Booking", BOOK_PATH, ""),
      ("Cinema", MAIN + " > Load demo data", "makes a new Cinema object")]),
    ("R2", "Encapsulation",
     "Important data is private and is changed only by methods of its class.",
     [("Show.__booked", CUSTOMER_MENU + " > See the seat map of a show", ""),
      ("Customer.__points", CUSTOMER_MENU + " > My loyalty points", ""),
      ("WalletPayment.__balance", BOOK_PATH, "pay with mobile wallet"),
      ("CardPayment.__last4", BOOK_PATH, "pay with card; the digits are not printed")]),
    ("R3", "Inheritance",
     "A child class takes everything from its parent and adds or changes a part.",
     [("PremiumCustomer", ADMIN_MENU + " > See customers", "look at the Type column"),
      ("RegularTicket", BOOK_PATH, "choose a normal seat"),
      ("VIPTicket", BOOK_PATH, "choose a seat in a VIP row"),
      ("StudentTicket", BOOK_PATH, "customer needs a student ID"),
      ("CashPayment", BOOK_PATH, "payment method 1"),
      ("CardPayment", BOOK_PATH, "payment method 2"),
      ("WalletPayment", BOOK_PATH, "payment method 3"),
      ("ValidationError", CUSTOMER_MENU, "a child of CinemaError; R7 lists all 8")]),
    ("R4", "Abstraction",
     "An abstract class says what must be done. Its children say how.",
     [("Ticket.get_price", BOOK_PATH, "every ticket must have a price"),
      ("PaymentMethod.charge", BOOK_PATH, "every payment must take money"),
      ("PaymentMethod.refund", BOOK_PATH, "every payment must give money back")]),
    ("R5", "Polymorphism",
     "The same method call gives a different result for each kind of object.",
     [("Ticket.get_price", BOOK_PATH, "book a normal and a VIP seat together"),
      ("PaymentMethod.charge", BOOK_PATH, "try cash, card and wallet"),
      ("PaymentMethod.refund", BOOK_PATH, "runs only when a group booking fails half way"),
      ("Customer.get_discount_rate", BOOK_PATH, "a premium customer pays 10% less"),
      ("Customer.points_multiplier", CUSTOMER_MENU + " > My loyalty points",
       "a premium customer earns double")]),
    ("R6", "Composition",
     "A big object is built from smaller objects (a 'has a' relation).",
     [("Cinema", MAIN + " > Load demo data", "composition: it makes and keeps its own objects"),
      ("Show", ADD_SHOW_PATH, "strictly aggregation: the Movie and Hall already exist"),
      ("Booking", BOOK_PATH, "strictly aggregation: the Customer and Show already exist")]),
    ("R7", "Exception Handling",
     "Errors are caught and shown as a friendly message. The program goes on.",
     [("CinemaError", MAIN, "the parent of all the errors below"),
      ("ValidationError", CUSTOMER_MENU, "type 12345 as the phone number"),
      ("NotFoundError", CUSTOMER_MENU + " > See the seat map of a show", "type show ID 999"),
      ("InvalidSeatError", BOOK_PATH, "choose seat Z9"),
      ("SeatNotAvailableError", BOOK_PATH, "choose a booked seat"),
      ("ShowConflictError", ADD_SHOW_PATH, "use the same hall and time twice"),
      ("BookingError", BOOK_PATH, "type a wrong coupon code"),
      ("CancellationError", CUSTOMER_MENU + " > Cancel a booking",
       "type the booking ID of another customer"),
      ("PaymentError", BOOK_PATH, "type a wrong card number"),
      ("ConsoleUI.guard", MAIN, "every menu action runs inside guard()")]),
    ("R8", "File Handling",
     "Data is written to a file, so it is still there after the program closes.",
     [("DataStore.save", MAIN + " > Save data to file", ""),
      ("DataStore.load", MAIN + " > Load data from file", "")]),
    ("R9", "Input Validation",
     "What the user types is checked before it is used.",
     [("validate_name", CUSTOMER_MENU, "register with the name Ali123"),
      ("validate_title", ADD_MOVIE_PATH, "type a title longer than 60 letters"),
      ("validate_phone", CUSTOMER_MENU, "type 12345"),
      ("validate_email", CUSTOMER_MENU, "register with a wrong email"),
      ("validate_price", ADD_SHOW_PATH, "type a price above 100000"),
      ("parse_time", ADD_SHOW_PATH, "type 25:00"),
      ("parse_date", CUSTOMER_MENU + " > See shows", "type 05/12/2026")]),
    ("R10", "Testing",
     "Small automatic checks prove that the code gives the right answers.",
     [("TestHelpers", NO_MENU, "time, date, phone, seats"),
      ("TestClasses", NO_MENU, "movie, hall, show, tickets, customers"),
      ("TestManagement", NO_MENU, "movies, halls, shows, coupons"),
      ("TestBooking", NO_MENU, "seats, discounts, payments"),
      ("TestCancellation", NO_MENU, "refund rules"),
      ("TestReports", NO_MENU, "sales numbers"),
      ("TestStorage", NO_MENU, "saving and loading"),
      ("TestDemo", NO_MENU, "demo data and demo run")]),
)


class RequirementsMap:
    """Explains R1 to R10 and runs a small live example of each one.
    The examples use their own cinema, so the real data never changes."""

    def __init__(self):
        self.examples = {
            "R1": self.classes_example, "R2": self.encapsulation_example,
            "R3": self.inheritance_example, "R4": self.abstraction_example,
            "R5": self.polymorphism_example, "R6": self.composition_example,
            "R7": self.exception_example, "R8": self.file_example,
            "R9": self.validation_example, "R10": self.testing_example}

    def titles(self):
        return [f"{code} {name}" for code, name, _, _ in REQUIREMENTS]

    def show(self, number):
        """Print one requirement (1 to 10) and run its live example."""
        code, name, meaning, uses = REQUIREMENTS[number - 1]
        print("\n" + banner(f"{code}: {name.upper()}"))
        print(f"Meaning: {meaning}")
        print("\nWhere it is used:")
        for item, path, hint in uses:
            print(f"  {item}" + (f"  ({hint})" if hint else ""))
            print(f"      UI: {path}")
        print("\nLive example (made now, nothing is saved):")
        saved_count = Booking.count       # the examples also make bookings
        try:
            self.examples[code]()
        finally:
            Booking.count = saved_count   # the real booking numbers continue as before

    def example_cinema(self):
        """A separate cinema that only the examples use."""
        Booking.count = 0
        return load_demo_data(Cinema("Example Cinema"))

    def print_error(self, action):
        """Run an action that should fail and print the error it raises."""
        try:
            action()
        except (CinemaError, AttributeError, TypeError) as error:
            print(f"  {type(error).__name__}: {error}")

    def classes_example(self):
        cinema = self.example_cinema()
        booking = cinema.bookings[0]
        show = booking.show
        for item, text in ((show.movie, show.movie), (show.hall, show.hall.title()),
                           (show, show.label()), (booking.customer, booking.customer),
                           (booking, f"booking {booking.booking_id}, seat {booking.seat}"),
                           (cinema, cinema.name)):
            print(f"  {type(item).__name__:<9}: {text}")

    def encapsulation_example(self):
        cinema = self.example_cinema()
        show = cinema.get_show(1)
        customer = cinema.find_customer("0300-1234567")
        wallet = WalletPayment("0300-1234567", 1000)
        card = CardPayment("4111 1111 1111 1111", "Ali Raza")
        print("  Reading the private data from outside fails:")
        for item, private_name in ((show, "__booked"), (customer, "__points"),
                                   (wallet, "__balance"), (card, "__last4")):
            self.print_error(lambda: getattr(item, private_name))
        print("  The methods of the class work:")
        print(f"  show.get_booked()     -> {show.get_booked()}")
        print(f"  customer.get_points() -> {customer.get_points()}")
        print(f"  wallet.get_balance()  -> {wallet.get_balance()}")
        print(f"  card.charge(800)      -> {card.charge(800)}")

    def inheritance_example(self):
        for parent in (Customer, Ticket, PaymentMethod, CinemaError):
            children = ", ".join(child.__name__ for child in parent.__subclasses__())
            print(f"  {parent.__name__} -> {children}")
        sara = PremiumCustomer(1, "Sara Khan", "0311-2345678")
        sara.add_points(10)
        print(f"  {sara.name} is a PremiumCustomer but uses add_points() from Customer:"
              f" {sara.get_points()} points")

    def abstraction_example(self):
        print("  An abstract class cannot make an object:")
        self.print_error(lambda: Ticket(800, "Plain"))
        self.print_error(lambda: PaymentMethod("Plain"))
        print("  A child class that writes the missing methods can:")
        print(f"  RegularTicket(800).get_price() -> {money(RegularTicket(800).get_price())}")
        print(f"  CashPayment().charge(800)      -> {CashPayment().charge(800)}")

    def polymorphism_example(self):
        base = 800
        print(f"  ticket.get_price() when the show price is {money(base)}:")
        for ticket in (RegularTicket(base), VIPTicket(base), StudentTicket(base)):
            print(f"    {ticket.type_name:<8}: {money(ticket.get_price())}")
        print("  payment.charge() and payment.refund():")
        for payment in (CashPayment(), CardPayment("4111 1111 1111 1111", "Ali Raza"),
                        WalletPayment("0300-1234567", 1000)):
            print(f"    {payment.name:<8}: {payment.charge(base)}, {payment.refund(base)}")
        print("  customer.get_discount_rate() and customer.points_multiplier():")
        for customer in (Customer(1, "Ali Raza", "0300-1234567"),
                         PremiumCustomer(2, "Sara Khan", "0311-2345678")):
            print(f"    {customer.get_type():<8}: {customer.get_discount_rate() * 100:.0f}% off,"
                  f" points x{customer.points_multiplier()}")

    def composition_example(self):
        cinema = self.example_cinema()
        booking = cinema.bookings[0]
        print(f"  Cinema has {len(cinema.movies)} movies, {len(cinema.halls)} halls,"
              f" {len(cinema.shows)} shows and {len(cinema.bookings)} bookings.")
        print(f"  Booking {booking.booking_id} has a Customer ({booking.customer.name}), a Show"
              f" ({booking.show.movie.title}) and a Ticket ({booking.ticket.type_name}).")
        empty_show = [s for s in cinema.list_shows() if s.booked_count() == 0][0]
        movie = empty_show.movie
        cinema.remove_show(empty_show.show_id)
        print(f"  Show {empty_show.show_id} was removed. Is its movie '{movie.title}' still there?"
              f" {'Yes' if movie in cinema.list_movies() else 'No'}")
        print("  The movie lives without the show, so Show -> Movie is strictly aggregation.")

    def exception_example(self):
        cinema = self.example_cinema()
        show = cinema.get_show(1)
        ali = cinema.find_customer("0300-1234567")
        sara = cinema.find_customer("0311-2345678")
        for action in (
                lambda: validate_phone("12345"),
                lambda: cinema.get_movie(99),
                lambda: cinema.book_ticket(ali, show, "Z9"),
                lambda: cinema.book_ticket(ali, show, "A1"),
                lambda: cinema.schedule_show(2, 1, show.show_date, show.time, 600),
                lambda: cinema.book_ticket(ali, show, "B1", coupon_code="NOPE"),
                lambda: cinema.cancel_booking(cinema.bookings[0].booking_id, requester=sara),
                lambda: WalletPayment("0300-1234567", 100).charge(800)):
            self.print_error(action)
        print("  All 8 errors were caught and the program is still running.")

    def file_example(self):
        cinema = self.example_cinema()
        with tempfile.TemporaryDirectory() as folder:
            store = DataStore(os.path.join(folder, "example.json"))
            store.save(cinema)
            print(f"  save(): wrote {os.path.getsize(store.path)} bytes to a temporary file")
            loaded = store.load()
        print(f"  load(): read back {len(loaded.movies)} movies and {len(loaded.bookings)} bookings")
        print(f"  Same data as before saving? {'Yes' if loaded.to_dict() == cinema.to_dict() else 'No'}")
        print("  The temporary file is deleted. Your own data file was not used.")

    def validation_example(self):
        for check, good, bad in (
                (validate_name, "  Ali   Raza ", "Ali123"), (validate_title, "Space Quest", ""),
                (validate_phone, "03001234567", "12345"), (validate_email, "ali@example.com", "ali@"),
                (validate_price, 800, -5), (parse_time, "6:00 PM", "25:00"),
                (parse_date, "2026-12-05", "05/12/2026")):
            print(f"  {check.__name__}({good!r}) -> {check(good)}")
            print(f"  {check.__name__}({bad!r}) is refused:")
            self.print_error(lambda: check(bad))

    def testing_example(self):
        """Run every test class. The tests use their own cinema and temporary files."""
        suite = unittest.defaultTestLoader.loadTestsFromModule(test_cinema)
        result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        failed = len(result.failures) + len(result.errors)
        print(f"  Tests run: {result.testsRun}, passed: {result.testsRun - failed}, failed: {failed}")
