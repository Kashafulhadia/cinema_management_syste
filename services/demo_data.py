# Demo data and the automatic demo (python main.py --demo).
# OOP concept : none, two functions that use the other classes
# UI path     : Main Menu > Load demo data

from datetime import timedelta

from errors import CinemaError
from helpers import banner, bookings_table, halls_table, money, movies_table, shows_table
from payments.payment_types import WalletPayment
from services.cinema import Cinema
from services.reports import ReportGenerator


def load_demo_data(cinema):
    """Fill the cinema with movies, halls, shows, customers and a few bookings."""
    movie_data = [
        ("Space Quest", "Sci-Fi", 120, "PG-13", "English"),
        ("Funny Days", "Comedy", 95, "PG", "English"),
        ("Dark Harbor", "Thriller", 135, "R", "English"),
        ("Tiny Heroes", "Animation", 88, "G", "English"),
        ("Long Road Home", "Drama", 165, "PG", "Urdu"),
    ]
    for title, genre, duration, rating, language in movie_data:
        cinema.add_movie(title, genre, duration, rating, language)

    cinema.add_hall(1, 6, 10, 2, "Gold")
    cinema.add_hall(2, 5, 8, 0, "Standard")
    cinema.add_hall(3, 4, 6, 1, "Mini")

    base = cinema.now().date()

    def day(offset):
        return (base + timedelta(days=offset)).isoformat()

    plan = [
        (1, 1, day(1), "6:00 PM", 800), (2, 2, day(1), "4:00 PM", 600),
        (4, 3, day(1), "2:00 PM", 500), (3, 1, day(1), "9:30 PM", 800),
        (5, 2, day(2), "7:00 PM", 700), (1, 1, day(2), "6:00 PM", 800),
        (2, 3, day(2), "8:00 PM", 600), (3, 1, day(3), "7:00 PM", 850),
        (4, 2, day(3), "3:00 PM", 500),
    ]
    shows = [cinema.schedule_show(*item) for item in plan]

    ali = cinema.register_customer("Ali Raza", "0300-1234567", "ali@example.com")
    sara = cinema.register_customer("Sara Khan", "0311-2345678", premium=True)
    hamza = cinema.register_customer("Hamza Malik", "0322-3456789", student_id="S-1021")
    mina = cinema.register_customer("Mina Shah", "0333-4567890")

    cinema.add_coupon("WELCOME10", 10, 50, day(30))
    cinema.add_coupon("FAMILY20", 20, 5, day(10))

    cinema.book_multiple(ali, shows[0], ["A1", "A2", "A3"])
    cinema.book_ticket(sara, shows[0], "F5", "vip", coupon_code="WELCOME10")
    cinema.book_multiple(hamza, shows[1], ["B2", "B3"], prefer_student=True)
    cinema.book_ticket(mina, shows[3], "E3", "vip")
    return cinema



def run_demo():
    cinema = Cinema("Star Cinema")
    load_demo_data(cinema)
    reports = ReportGenerator(cinema)
    ali = cinema.find_customer("0300-1234567")
    sara = cinema.find_customer("0311-2345678")
    hamza = cinema.find_customer("0322-3456789")

    print(banner(f"{cinema.name.upper()} - DEMO"))
    print("\nMovies now showing:")
    print(movies_table(cinema.list_movies()))
    print("\nHalls:")
    print(halls_table(cinema.list_halls()))
    print("\nUpcoming shows:")
    print(shows_table(cinema.list_shows(upcoming_only=True)))

    show = [s for s in cinema.list_shows() if s.hall.hall_no == 1][0]      # first show in the Gold hall
    print(f"\nSeat map for show {show.show_id} ({show.label()}):")
    print(show.draw_map())

    print("\n--- Ali books seat B1 with a coupon ---")
    booking = cinema.book_ticket(ali, show, "B1", coupon_code="WELCOME10")
    print(booking.receipt())

    print("\n--- Someone tries to take the same seat again ---")
    try:
        cinema.book_ticket(hamza, show, "B1")
    except CinemaError as error:
        print("Refused:", error)

    print("\n--- Wrong seat and wrong ticket type ---")
    for seat, kind in (("Z9", "regular"), ("F1", "regular"), ("C1", "vip")):
        try:
            cinema.book_ticket(hamza, show, seat, kind)
        except CinemaError as error:
            print(f"Refused ({seat}, {kind}):", error)

    print("\n--- Sara (premium) pays with a wallet ---")
    wallet = WalletPayment("0311-2345678", 5000)
    paid = cinema.book_ticket(sara, show, "F7", "vip", payment=wallet)
    print(f"Paid {money(paid.final_amount())}, wallet left: {money(wallet.get_balance())}")
    print(f"Sara now has {sara.get_points()} loyalty points.")

    print("\n--- Ali cancels one booking ---")
    refund = cinema.cancel_booking(booking.booking_id, requester=ali)
    print(f"Booking {booking.booking_id} cancelled. Refund: {money(refund)}")

    print("\n--- All bookings ---")
    print(bookings_table(cinema.bookings))

    print("\n--- Manager cancels a show ---")
    funny = [s for s in cinema.list_shows() if s.movie.title == "Funny Days"][0]
    refunded = cinema.cancel_show(funny.show_id)
    print(f"{len(refunded)} booking(s) refunded in full.")

    print("\nOccupancy:")
    print(reports.occupancy_table())
    print("\nRevenue by movie:")
    print(reports.revenue_by_movie_table())
    print()
    print(reports.summary_text())
