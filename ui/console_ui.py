# All the menus. EXCEPTION HANDLING: guard() shows errors as messages.
# OOP concept : COMPOSITION
# Where       : ConsoleUI makes its own DataStore (its first Cinema is passed in)
# Why         : a CinemaError never stops the menu
# UI path     : Main Menu

from config import (
    ADMIN_PASSWORD_HASH, DATA_FILE, LINE_WIDTH, MAX_POINTS_DISCOUNT, POINTS_STEP, RATINGS)
from errors import CancellationError, CinemaError, NotFoundError
from helpers import (
    ask_int, ask_text, ask_yes_no, banner, bookings_table, coupons_table, customers_table,
    halls_table, hash_password, money, movies_table, parse_date, shows_table)
from models.booking import Booking
from payments.payment_types import CardPayment, CashPayment, WalletPayment
from services.cinema import Cinema
from services.data_store import DataStore
from services.demo_data import load_demo_data
from services.reports import ReportGenerator
from ui.requirements_map import RequirementsMap


# [R6: COMPOSITION] The UI makes its own DataStore, but the first Cinema is passed in.
class ConsoleUI:
    def __init__(self, cinema, data_file=DATA_FILE):
        self.cinema = cinema
        self.store = DataStore(data_file)

    @property
    def reports(self):
        return ReportGenerator(self.cinema)

    # ------------------------------------------------------------------
    # small helpers
    # ------------------------------------------------------------------
    def menu(self, title, options, back_text="Back"):
        print("\n" + f" {title} ".center(LINE_WIDTH, "-"))
        for number, text in enumerate(options, 1):
            print(f" {number}. {text}")
        print(f" 0. {back_text}")
        return ask_int("Choose: ", 0, len(options))

    # [R7: EXCEPTION HANDLING] Every menu action runs here, so a CinemaError never stops the menu.
    # UI: Main Menu
    def guard(self, action):
        """Run one menu action. A CinemaError is shown as a friendly message."""
        try:
            action()
        except CinemaError as error:
            print(f"\n  Error: {error}")

    def choose_show(self, upcoming_only=True):
        shows = self.cinema.list_shows(upcoming_only=upcoming_only)
        if not shows:
            raise NotFoundError("There are no shows to choose from.")
        print(shows_table(shows))
        return self.cinema.get_show(ask_int("Enter show ID: ", 1))

    # [R5: POLYMORPHISM] Returns one of three payment objects. The caller treats them the same.
    # UI: Main Menu > Customer section > Book tickets
    def choose_payment(self):
        print("\nPayment method:\n 1. Cash at the counter\n 2. Card\n 3. Mobile wallet")
        choice = ask_int("Choose: ", 1, 3)
        if choice == 1:
            return CashPayment()
        if choice == 2:
            number = ask_text("Card number (16 digits): ")
            holder = ask_text("Card holder name: ")
            return CardPayment(number, holder)
        phone = ask_text("Wallet phone number: ")
        balance = ask_int("Money in wallet (Rs.): ", 0)
        return WalletPayment(phone, balance)

    # ------------------------------------------------------------------
    # main menu
    # ------------------------------------------------------------------
    def run(self):
        print(banner(f"WELCOME TO {self.cinema.name.upper()}"))
        while True:
            choice = self.menu("MAIN MENU", ["Customer section", "Admin section", "Load demo data",
                                             "Save data to file", "Load data from file",
                                             "Requirements map"],
                               back_text="Exit")
            if choice == 0:
                print("Goodbye!")
                return
            actions = {1: self.customer_section, 2: self.admin_section, 3: self.load_demo,
                       4: self.save_data, 5: self.load_data, 6: self.requirements_map}
            self.guard(actions[choice])

    def load_demo(self):
        if self.cinema.movies and not ask_yes_no("This will replace the current data. Continue?"):
            return
        Booking.count = 0
        self.cinema = Cinema(self.cinema.name)
        load_demo_data(self.cinema)
        print("Demo data is ready: 5 movies, 3 halls, 9 shows, 4 customers.")

    # [R8: FILE HANDLING] Calls DataStore.save().
    # UI: Main Menu > Save data to file
    def save_data(self):
        self.store.save(self.cinema)
        print(f"Data saved in '{self.store.path}'.")

    # [R8: FILE HANDLING] Calls DataStore.load().
    # UI: Main Menu > Load data from file
    def load_data(self):
        self.cinema = self.store.load()
        print(f"Data loaded from '{self.store.path}'.")

    # New screen: explains R1 to R10 and shows a live example of each one.
    # UI: Main Menu > Requirements map
    def requirements_map(self):
        requirements = RequirementsMap()
        while True:
            choice = self.menu("REQUIREMENTS MAP", requirements.titles())
            if choice == 0:
                return
            self.guard(lambda: requirements.show(choice))

    # ------------------------------------------------------------------
    # customer section
    # ------------------------------------------------------------------
    def customer_section(self):
        customer = self.customer_login()
        if customer is None:
            return
        print(f"\nHello, {customer.name}! You are a {customer.get_type()} customer.")
        while True:
            choice = self.menu(f"CUSTOMER MENU - {customer.name}", [
                "See all movies", "Search movies", "See shows", "See the seat map of a show",
                "Book tickets", "My bookings", "Cancel a booking", "My loyalty points"])
            if choice == 0:
                return
            actions = {
                1: self.show_movies, 2: self.search_movies, 3: self.show_shows,
                4: self.show_seat_map, 5: lambda: self.book_tickets(customer),
                6: lambda: self.my_bookings(customer), 7: lambda: self.cancel_my_booking(customer),
                8: lambda: self.show_points(customer)}
            self.guard(actions[choice])

    # [R9: INPUT VALIDATION] The phone number is checked before the customer is searched.
    # UI: Main Menu > Customer section
    def customer_login(self):
        phone = ask_text("Enter your phone number (example 0300-1234567): ")
        customer = self.cinema.find_customer(phone)
        if customer is not None:
            return customer
        print("This number is new to us.")
        if not ask_yes_no("Do you want to register now?"):
            return None
        name = ask_text("Full name: ")
        email = ask_text("Email (press Enter to skip): ", allow_empty=True)
        student_id = ask_text("Student ID (press Enter if you are not a student): ", allow_empty=True)
        premium = ask_yes_no("Join premium (10% discount and double points)?")
        customer = self.cinema.register_customer(name, phone, email, premium, student_id)
        print(f"Welcome, {customer.name}! Your customer id is {customer.cust_id}.")
        return customer

    def show_movies(self):
        print(movies_table(self.cinema.list_movies()))

    def search_movies(self):
        word = ask_text("Search by title, genre or language: ")
        found = self.cinema.search_movies(word)
        print(movies_table(found) if found else "  No movie matches your search.")

    def show_shows(self):
        text = ask_text("Date (like 2026-12-05) or press Enter for all upcoming: ", allow_empty=True)
        if text:
            parse_date(text)
            shows = self.cinema.list_shows(date_text=text, upcoming_only=True)
        else:
            shows = self.cinema.list_shows(upcoming_only=True)
        print(shows_table(shows) if shows else "  No shows found.")

    def show_seat_map(self):
        show = self.choose_show()
        print(f"\n{show.label()}")
        print(show.draw_map())
        print(f"Free seats: {show.free_count()} of {show.hall.total_seats()}")

    # [R1: CLASSES AND OBJECTS] Show, Customer, payment and Booking objects work together here.
    # UI: Main Menu > Customer section > Book tickets
    def book_tickets(self, customer):
        show = self.choose_show()
        print(f"\n{show.label()}   Ticket price: {money(show.price)}")
        print(show.draw_map())
        if show.hall.vip_rows:
            print(f"The last {show.hall.vip_rows} row(s) are VIP seats (VIP ticket costs 50% more).")
        text = ask_text("Seats to book, separated by commas (example A1,A2): ")
        seats = [s for s in text.replace(" ", "").split(",") if s]

        prefer_student = False
        if customer.student_id:
            prefer_student = ask_yes_no("Use student tickets for the regular seats?")
        coupon = ask_text("Coupon code (press Enter to skip): ", allow_empty=True)
        points = 0
        if customer.get_points() > 0:
            points = ask_int(f"Points to use (you have {customer.get_points()}, 0 for none): ",
                             0, customer.get_points())
        payment = self.choose_payment()

        made = self.cinema.book_multiple(customer, show, seats, prefer_student, coupon, points, payment)
        for booking in made:
            print(booking.receipt())
        total = sum(b.final_amount() for b in made)
        print(f"\nTotal paid for {len(made)} ticket(s): {money(total)}")
        print(f"You now have {customer.get_points()} loyalty points.")

    def my_bookings(self, customer):
        bookings = self.cinema.bookings_of(customer)
        print(bookings_table(bookings) if bookings else "  You have no bookings yet.")

    def cancel_my_booking(self, customer):
        active = [b for b in self.cinema.bookings_of(customer) if b.is_active()]
        if not active:
            raise NotFoundError("You have no active bookings to cancel.")
        print(bookings_table(active))
        booking = self.cinema.get_booking(ask_int("Booking ID to cancel: ", 1))
        if booking.customer is not customer or not booking.is_active():
            raise CancellationError("Please choose one of your active bookings.")
        share = self.cinema.refund_share(booking.show)
        money_back = round(booking.final_amount() * share)
        print(f"If you cancel now you get {share * 100:.0f}% back ({money(money_back)}).")
        if ask_yes_no("Cancel this booking?"):
            refund = self.cinema.cancel_booking(booking.booking_id, requester=customer)
            print(f"Booking {booking.booking_id} cancelled. Refund: {money(refund)}")

    def show_points(self, customer):
        print(f"\nYou have {customer.get_points()} loyalty points.")
        print(f"You earn 1 point for every {money(POINTS_STEP)} you pay"
              f"{' (double for premium)' if customer.points_multiplier() == 2 else ''}.")
        print(f"1 point = {money(1)} off, up to {MAX_POINTS_DISCOUNT * 100:.0f}% of one ticket.")

    # ------------------------------------------------------------------
    # admin section
    # ------------------------------------------------------------------
    def admin_section(self):
        for _ in range(3):
            if hash_password(ask_text("Admin password: ")) == ADMIN_PASSWORD_HASH:
                break
            print("  Wrong password.")
        else:
            print("Too many wrong tries.")
            return
        while True:
            choice = self.menu("ADMIN MENU", ["Manage movies", "Manage halls", "Manage shows",
                                              "See customers", "Manage coupons", "See all bookings",
                                              "Reports"])
            if choice == 0:
                return
            actions = {1: self.admin_movies, 2: self.admin_halls, 3: self.admin_shows,
                       4: lambda: print(customers_table(self.cinema.list_customers())),
                       5: self.admin_coupons,
                       6: lambda: print(bookings_table(self.cinema.bookings)),
                       7: self.reports_menu}
            self.guard(actions[choice])

    def admin_movies(self):
        choice = self.menu("MOVIES", ["List movies", "Add a movie", "Remove a movie"])
        if choice == 1:
            self.show_movies()
        elif choice == 2:
            title = ask_text("Title: ")
            genre = ask_text("Genre: ")
            duration = ask_int("Length in minutes: ", 30, 300)
            rating = ask_text(f"Rating ({', '.join(RATINGS)}): ").upper()
            language = ask_text("Language (press Enter for English): ", allow_empty=True) or "English"
            movie = self.cinema.add_movie(title, genre, duration, rating, language)
            print(f"Added: {movie}")
        elif choice == 3:
            self.show_movies()
            movie = self.cinema.remove_movie(ask_int("Movie ID to remove: ", 1))
            print(f"Removed: {movie.title}")

    def admin_halls(self):
        choice = self.menu("HALLS", ["List halls", "Add a hall"])
        if choice == 1:
            print(halls_table(self.cinema.list_halls()))
        elif choice == 2:
            number = ask_int("Hall number: ", 1)
            rows = ask_int("Number of rows (1-26): ", 1, 26)
            cols = ask_int("Seats in each row (1-20): ", 1, 20)
            vip_rows = ask_int("How many back rows are VIP: ", 0, rows)
            name = ask_text("Hall name (press Enter to skip): ", allow_empty=True)
            hall = self.cinema.add_hall(number, rows, cols, vip_rows, name)
            print(f"Added {hall.title()} with {hall.total_seats()} seats.")

    def admin_shows(self):
        choice = self.menu("SHOWS", ["List all shows", "Schedule a show", "Cancel a show",
                                     "Remove a show", "Seat map of a show"])
        if choice == 1:
            shows = self.cinema.list_shows(include_cancelled=True)
            print(shows_table(shows) if shows else "  No shows yet.")
        elif choice == 2:
            print(movies_table(self.cinema.list_movies()))
            movie_id = ask_int("Movie ID: ", 1)
            print(halls_table(self.cinema.list_halls()))
            hall_no = ask_int("Hall number: ", 1)
            show_date = ask_text("Date (like 2026-12-05): ")
            time_text = ask_text("Start time (like 6:00 PM): ")
            price = ask_int("Ticket price (Rs.): ", 1)
            show = self.cinema.schedule_show(movie_id, hall_no, show_date, time_text, price)
            print(f"Show {show.show_id} scheduled: {show.label()}")
        elif choice == 3:
            show = self.choose_show()
            if ask_yes_no("Everyone with a booking gets a full refund. Cancel this show?"):
                refunded = self.cinema.cancel_show(show.show_id)
                print(f"Show cancelled. {len(refunded)} booking(s) refunded.")
        elif choice == 4:
            show = self.choose_show(upcoming_only=False)
            self.cinema.remove_show(show.show_id)
            print("Show removed.")
        elif choice == 5:
            self.show_seat_map()

    def admin_coupons(self):
        choice = self.menu("COUPONS", ["List coupons", "Add a coupon"])
        if choice == 1:
            coupons = list(self.cinema.coupons.values())
            print(coupons_table(coupons) if coupons else "  No coupons yet.")
        elif choice == 2:
            code = ask_text("Coupon code (letters and digits): ")
            percent_off = ask_int("Discount percent (1-90): ", 1, 90)
            max_uses = ask_int("How many times can it be used: ", 1)
            expiry = ask_text("Last valid date (like 2026-12-31): ")
            coupon = self.cinema.add_coupon(code, percent_off, max_uses, expiry)
            print(f"Coupon {coupon.code} added.")

    def reports_menu(self):
        choice = self.menu("REPORTS", ["Sales summary", "Revenue by movie", "Revenue by date",
                                       "Seat occupancy of shows", "Best customers"])
        reports = self.reports
        if choice == 1:
            print(reports.summary_text())
        elif choice == 2:
            print(reports.revenue_by_movie_table())
        elif choice == 3:
            print(reports.revenue_by_date_table())
        elif choice == 4:
            print(reports.occupancy_table())
        elif choice == 5:
            print(reports.top_customers_table())
