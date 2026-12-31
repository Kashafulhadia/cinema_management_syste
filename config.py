# Settings and constants. Change prices, limits and rules here.
# OOP concept : none, only simple values
# UI path     : used by every menu

import hashlib

CURRENCY = "Rs."
CLEANING_MINUTES = 15            # gap kept between two shows in one hall
MAX_SEATS_PER_BOOKING = 6        # a customer can book up to 6 seats at once
MAX_POINTS_DISCOUNT = 0.30       # points can pay at most 30% of a ticket
POINTS_STEP = 100                # 1 loyalty point for every Rs. 100 paid
LONG_MOVIE_MINUTES = 150
RATINGS = ("G", "PG", "PG-13", "R")
DATA_FILE = "data/cinema_data.json"
ADMIN_PASSWORD_HASH = hashlib.sha256(b"admin123").hexdigest()

# (hours before the show, share of the money given back)
REFUND_RULES = ((24, 1.00), (3, 0.75), (1, 0.50))

PREMIUM_DISCOUNT = 0.10          # premium customers get 10% off
STUDENT_DISCOUNT = 0.20          # student tickets cost 20% less

LINE_WIDTH = 64
