# The main class that joins everything.
# OOP concept : COMPOSITION
# Where       : Cinema makes and keeps movies, halls, shows, customers, bookings, coupons
# Why         : all the rules of the cinema are in one place
# UI path     : Main Menu > Load demo data

import re
from datetime import datetime

from config import MAX_POINTS_DISCOUNT, MAX_SEATS_PER_BOOKING, POINTS_STEP, RATINGS, REFUND_RULES
from errors import (
    BookingError, CancellationError, CinemaError, InvalidSeatError, NotFoundError,
    SeatNotAvailableError, ShowConflictError, ValidationError)
from helpers import (
    IdGenerator, format_time, normalize_time, parse_date, validate_email, validate_name,
    validate_phone, validate_price, validate_title)
from models.booking import Booking
from models.coupon import Coupon
from models.customer import Customer, PremiumCustomer
from models.hall import Hall
from models.movie import Movie
from models.show import Show
from payments.payment_types import CashPayment
from tickets.ticket_types import TICKET_TYPES


# [R1: CLASSES AND OBJECTS] The main object that joins all the other classes.
# UI: Main Menu > Load demo data
# [R6: COMPOSITION] True composition: Cinema makes and keeps its own movies, halls,
# shows, customers, bookings and coupons.
class Cinema:
    def __init__(self, name, clock=None):
        self.name = name
        self.movies = {}                  # movie_id -> Movie
        self.halls = {}                   # hall_no  -> Hall
        self.shows = {}                   # show_id  -> Show
        self.customers = {}               # cust_id  -> Customer
        self.bookings = []                # every Booking ever made
        self.coupons = {}                 # code     -> Coupon
        self._clock = clock or datetime.now
        self._movie_ids = IdGenerator()
        self._show_ids = IdGenerator()
        self._customer_ids = IdGenerator()

    # ------------------------------------------------------------------
    # time
    # ------------------------------------------------------------------
    def now(self):
        return self._clock()

    def today(self):
        return self.now().date().isoformat()

    # ------------------------------------------------------------------
    # movies
    # ------------------------------------------------------------------
    # [R9: INPUT VALIDATION] All values are checked first.
    # UI: Main Menu > Admin section > Manage movies > Add a movie
    # [R6: COMPOSITION] The Movie object is made here, inside Cinema.
    def add_movie(self, title, genre, duration, rating="PG", language="English"):
        title = validate_title(title)
        genre = validate_name(genre, "Genre")
        language = validate_name(language, "Language")
        if not isinstance(duration, int) or duration < 30 or duration > 300:
            raise ValidationError("Duration must be a whole number between 30 and 300 minutes.")
        if rating not in RATINGS:
            raise ValidationError("Rating must be one of: " + ", ".join(RATINGS))
        for movie in self.movies.values():
            if movie.title.lower() == title.lower():
                raise ValidationError(f"'{title}' is already in the movie list.")
        movie = Movie(self._movie_ids.next(), title, genre, duration, rating, language)
        self.movies[movie.movie_id] = movie
        return movie

    def get_movie(self, movie_id):
        if movie_id not in self.movies:
            raise NotFoundError(f"There is no movie with id {movie_id}.")
        return self.movies[movie_id]

    def remove_movie(self, movie_id):
        movie = self.get_movie(movie_id)
        for show in self.shows.values():
            if show.movie is movie:
                raise BookingError("This movie still has shows. Remove those shows first.")
        del self.movies[movie_id]
        return movie

    def list_movies(self):
        return sorted(self.movies.values(), key=lambda m: m.title.lower())

    def search_movies(self, keyword):
        if not keyword.strip():
            raise ValidationError("Please type a word to search.")
        return [m for m in self.list_movies() if m.matches(keyword)]

    # ------------------------------------------------------------------
    # halls
    # ------------------------------------------------------------------
    def add_hall(self, hall_no, rows, cols, vip_rows=0, name=""):
        if not isinstance(hall_no, int) or hall_no < 1:
            raise ValidationError("Hall number must be 1 or more.")
        if hall_no in self.halls:
            raise ValidationError(f"Hall {hall_no} already exists.")
        if not 1 <= rows <= 26:
            raise ValidationError("A hall can have 1 to 26 rows.")
        if not 1 <= cols <= 20:
            raise ValidationError("A hall can have 1 to 20 seats in a row.")
        if not 0 <= vip_rows <= rows:
            raise ValidationError("VIP rows cannot be more than the total rows.")
        name = validate_name(name, "Hall name") if name.strip() else ""
        hall = Hall(hall_no, rows, cols, vip_rows, name)
        self.halls[hall_no] = hall
        return hall

    def get_hall(self, hall_no):
        if hall_no not in self.halls:
            raise NotFoundError(f"There is no hall number {hall_no}.")
        return self.halls[hall_no]

    def list_halls(self):
        return [self.halls[number] for number in sorted(self.halls)]

    # ------------------------------------------------------------------
    # shows
    # ------------------------------------------------------------------
    # [R9: INPUT VALIDATION] Checks price, date, time and a free hall before adding the show.
    # UI: Main Menu > Admin section > Manage shows > Schedule a show
    def schedule_show(self, movie_id, hall_no, show_date, time_text, price):
        movie = self.get_movie(movie_id)
        hall = self.get_hall(hall_no)
        validate_price(price)
        show = Show(0, movie, hall, normalize_time(time_text), price, parse_date(show_date).isoformat())
        if show.starts_at() <= self.now():
            raise ValidationError("A show cannot be scheduled in the past.")
        for other in self.shows.values():
            if not other.cancelled and show.overlaps(other):
                free_from = other.ends_at()
                raise ShowConflictError(
                    f"{hall.title()} is busy at that time with '{other.movie.title}' "
                    f"(free again at {format_time(free_from.hour * 60 + free_from.minute)}).")
        show.show_id = self._show_ids.next()
        self.shows[show.show_id] = show
        return show

    def get_show(self, show_id):
        if show_id not in self.shows:
            raise NotFoundError(f"There is no show with id {show_id}.")
        return self.shows[show_id]

    def list_shows(self, date_text=None, movie_id=None, upcoming_only=False, include_cancelled=False):
        result = []
        for show in self.shows.values():
            if show.cancelled and not include_cancelled:
                continue
            if date_text and show.show_date != date_text:
                continue
            if movie_id is not None and show.movie.movie_id != movie_id:
                continue
            if upcoming_only and show.starts_at() <= self.now():
                continue
            result.append(show)
        return sorted(result, key=lambda s: (s.starts_at(), s.hall.hall_no))

    def remove_show(self, show_id):
        show = self.get_show(show_id)
        if any(b.show is show for b in self.bookings):
            raise BookingError("This show has booking records. Use 'cancel show' instead.")
        del self.shows[show_id]
        return show

    def cancel_show(self, show_id):
        """Cancel a show and give every customer a full refund."""
        show = self.get_show(show_id)
        if show.cancelled:
            raise CancellationError("This show is already cancelled.")
        refunded = []
        for booking in self.bookings:
            if booking.show is show and booking.is_active():
                self._close_booking(booking, "Show Cancelled", booking.final_amount())
                refunded.append(booking)
        show.cancelled = True
        return refunded

    # ------------------------------------------------------------------
    # customers
    # ------------------------------------------------------------------
    # [R9: INPUT VALIDATION] Checks name, phone and email.
    # UI: Main Menu > Customer section
    # [R3: INHERITANCE] Makes a Customer or its child PremiumCustomer.
    def register_customer(self, name, phone, email="", premium=False, student_id=""):
        name = validate_name(name)
        phone = validate_phone(phone)
        email = validate_email(email)
        if self.find_customer(phone) is not None:
            raise ValidationError("This phone number is already registered.")
        kind = PremiumCustomer if premium else Customer
        customer = kind(self._customer_ids.next(), name, phone, email, student_id.strip())
        self.customers[customer.cust_id] = customer
        return customer

    def find_customer(self, phone):
        phone = validate_phone(phone)
        for customer in self.customers.values():
            if customer.phone == phone:
                return customer
        return None

    def list_customers(self):
        return sorted(self.customers.values(), key=lambda c: c.name.lower())

    # ------------------------------------------------------------------
    # coupons
    # ------------------------------------------------------------------
    def add_coupon(self, code, percent_off, max_uses, expiry):
        code = code.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{3,15}", code):
            raise ValidationError("Coupon code must have 3 to 15 letters or digits.")
        if code in self.coupons:
            raise ValidationError(f"Coupon {code} already exists.")
        if not 1 <= percent_off <= 90:
            raise ValidationError("Coupon discount must be between 1% and 90%.")
        if max_uses < 1:
            raise ValidationError("A coupon must be usable at least once.")
        parse_date(expiry)
        coupon = Coupon(code, percent_off, max_uses, expiry)
        self.coupons[code] = coupon
        return coupon

    def get_valid_coupon(self, code):
        coupon = self.coupons.get(code.strip().upper())
        if coupon is None:
            raise BookingError("Coupon code was not found.")
        if not coupon.is_valid_on(self.today()):
            raise BookingError("This coupon is expired or already fully used.")
        return coupon

    # ------------------------------------------------------------------
    # booking
    # ------------------------------------------------------------------
    def ticket_type_for(self, show, seat, prefer_student=False):
        """VIP seats need VIP tickets. Other seats use regular or student."""
        if show.hall.is_vip_seat(seat):
            return "vip"
        return "student" if prefer_student else "regular"

    def _check_seat(self, show, seat, ticket_type, customer):
        if ticket_type not in TICKET_TYPES:
            raise BookingError(f"Unknown ticket type '{ticket_type}'.")
        if show.cancelled:
            raise BookingError("This show has been cancelled.")
        if show.starts_at() <= self.now():
            raise BookingError("This show has already started.")
        if not show.hall.seat_exists(seat):
            raise InvalidSeatError(f"Seat {seat} does not exist in {show.hall.title()}.")
        if not show.is_available(seat):
            raise SeatNotAvailableError(f"Sorry, seat {seat} is not available.")
        vip_seat = show.hall.is_vip_seat(seat)
        if ticket_type == "vip" and not vip_seat:
            raise InvalidSeatError("VIP tickets can only be used on VIP seats.")
        if ticket_type != "vip" and vip_seat:
            raise InvalidSeatError(f"Seat {seat} is a VIP seat. Please choose a VIP ticket.")
        if ticket_type == "student" and not customer.student_id:
            raise BookingError("A student ticket needs a student ID in the customer record.")

    # [R5: POLYMORPHISM] get_price(), get_discount_rate(), charge() and points_multiplier()
    # are called here without asking which child class is used.
    # UI: Main Menu > Customer section > Book tickets
    def book_ticket(self, customer, show, seat, ticket_type="regular", coupon_code="",
                    points_to_use=0, payment=None):
        """Book one seat. Returns the new Booking or raises a CinemaError."""
        seat = seat.strip().upper()
        self._check_seat(show, seat, ticket_type, customer)
        if not isinstance(points_to_use, int) or points_to_use < 0:
            raise BookingError("Points to use must be a whole number (0 or more).")

        ticket = TICKET_TYPES[ticket_type](show.price)
        price = round(ticket.get_price())

        # discounts are taken one after the other
        member_discount = round(price * customer.get_discount_rate())
        remaining = price - member_discount

        coupon = None
        coupon_discount = 0
        if coupon_code.strip():
            coupon = self.get_valid_coupon(coupon_code)
            coupon_discount = coupon.discount_for(remaining)
            remaining -= coupon_discount

        points_discount = 0
        if points_to_use > 0:
            limit = int(remaining * MAX_POINTS_DISCOUNT)
            if points_to_use > customer.get_points():
                raise BookingError(f"You only have {customer.get_points()} points.")
            if points_to_use > limit:
                raise BookingError(f"Points can pay at most {limit} of this ticket.")
            points_discount = points_to_use
            remaining -= points_discount

        if payment is None:
            payment = CashPayment()
        reference = payment.charge(remaining)          # may raise PaymentError

        # nothing below this line can fail
        booking = Booking(customer, show, seat, ticket)
        booking.amount = price
        booking.discount = member_discount + coupon_discount + points_discount
        booking.coupon_code = coupon.code if coupon else ""
        booking.points_used = points_discount
        booking.payment_name = payment.name
        booking.payment_ref = reference
        booking.booked_on = self.now().strftime("%Y-%m-%d %H:%M")
        booking.points_earned = int(remaining // POINTS_STEP) * customer.points_multiplier()

        show.book_seat(seat)
        customer.use_points(points_discount)
        customer.add_points(booking.points_earned)
        if coupon:
            coupon.mark_used()
        self.bookings.append(booking)
        return booking

    # [R7: EXCEPTION HANDLING] If one seat fails, the seats booked before it are given back.
    # UI: Main Menu > Customer section > Book tickets
    # [R5: POLYMORPHISM] In the booking logic, only this rollback calls payment.refund().
    def book_multiple(self, customer, show, seats, prefer_student=False, coupon_code="",
                      points_to_use=0, payment=None):
        """Book several seats together. Coupon and points work on the first ticket only.
        If one seat fails, all the seats booked before it are given back."""
        seats = [s.strip().upper() for s in seats if s.strip()]
        if not seats:
            raise BookingError("Please choose at least one seat.")
        if len(seats) > MAX_SEATS_PER_BOOKING:
            raise BookingError(f"You can book at most {MAX_SEATS_PER_BOOKING} seats at once.")
        if len(set(seats)) != len(seats):
            raise BookingError("The same seat was typed two times.")

        types = {}
        for seat in seats:
            types[seat] = self.ticket_type_for(show, seat, prefer_student)
            self._check_seat(show, seat, types[seat], customer)

        if payment is None:
            payment = CashPayment()
        made = []
        try:
            for index, seat in enumerate(seats):
                first = index == 0
                made.append(self.book_ticket(customer, show, seat, types[seat],
                                             coupon_code if first else "",
                                             points_to_use if first else 0, payment))
        except CinemaError:
            for booking in reversed(made):
                payment.refund(booking.final_amount())
                self._remove_booking(booking)
            raise
        return made

    def _close_booking(self, booking, status, refund):
        """Common work for a cancelled booking: free seat, fix points and coupon."""
        booking.status = status
        booking.refund = refund
        booking.show.free_seat(booking.seat)
        booking.customer.remove_points(booking.points_earned)
        booking.customer.add_points(booking.points_used)
        if booking.coupon_code and booking.coupon_code in self.coupons:
            self.coupons[booking.coupon_code].release()

    def _remove_booking(self, booking):
        self._close_booking(booking, "Removed", 0)
        self.bookings.remove(booking)

    # ------------------------------------------------------------------
    # cancellation
    # ------------------------------------------------------------------
    def refund_share(self, show):
        """How much of the money comes back, depending on the time left."""
        hours_left = (show.starts_at() - self.now()).total_seconds() / 3600
        for hours, share in REFUND_RULES:
            if hours_left >= hours:
                return share
        return 0.0

    def cancel_booking(self, booking_id, requester=None):
        booking = self.get_booking(booking_id)
        if requester is not None and booking.customer is not requester:
            raise CancellationError("You can only cancel your own bookings.")
        if not booking.is_active():
            raise CancellationError(f"This booking is already {booking.status.lower()}.")
        if booking.show.starts_at() <= self.now():
            raise CancellationError("The show has already started, so it cannot be cancelled.")
        refund = round(booking.final_amount() * self.refund_share(booking.show))
        self._close_booking(booking, "Cancelled", refund)
        return refund

    # ------------------------------------------------------------------
    # looking up bookings
    # ------------------------------------------------------------------
    def get_booking(self, booking_id):
        for booking in self.bookings:
            if booking.booking_id == booking_id:
                return booking
        raise NotFoundError(f"There is no booking with id {booking_id}.")

    def bookings_of(self, customer):
        return [b for b in self.bookings if b.customer is customer]

    # ------------------------------------------------------------------
    # saving and loading (used by DataStore)
    # ------------------------------------------------------------------
    def to_dict(self):
        return {"name": self.name,
                "movies": [m.to_dict() for m in self.list_movies()],
                "halls": [h.to_dict() for h in self.list_halls()],
                "shows": [s.to_dict() for s in self.shows.values()],
                "customers": [c.to_dict() for c in self.customers.values()],
                "coupons": [c.to_dict() for c in self.coupons.values()],
                "bookings": [b.to_dict() for b in self.bookings]}

    @classmethod
    def from_dict(cls, data, clock=None):
        cinema = cls(data["name"], clock)
        for item in data["movies"]:
            movie = Movie.from_dict(item)
            cinema.movies[movie.movie_id] = movie
            cinema._movie_ids.ensure_above(movie.movie_id)
        for item in data["halls"]:
            hall = Hall.from_dict(item)
            cinema.halls[hall.hall_no] = hall
        for item in data["shows"]:
            show = Show(item["id"], cinema.movies[item["movie_id"]], cinema.halls[item["hall_no"]],
                        item["time"], item["price"], item["date"])
            show.cancelled = item.get("cancelled", False)
            show.load_booked(item["booked"])
            cinema.shows[show.show_id] = show
            cinema._show_ids.ensure_above(show.show_id)
        for item in data["customers"]:
            customer = Customer.from_dict(item)
            cinema.customers[customer.cust_id] = customer
            cinema._customer_ids.ensure_above(customer.cust_id)
        for item in data["coupons"]:
            coupon = Coupon.from_dict(item)
            cinema.coupons[coupon.code] = coupon
        for item in data["bookings"]:
            cinema.bookings.append(Booking.from_dict(item, cinema.customers, cinema.shows))
        Booking.count = max([b.booking_id for b in cinema.bookings] + [0])
        return cinema
