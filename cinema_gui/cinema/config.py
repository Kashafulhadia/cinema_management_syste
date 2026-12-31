"""Settings used across the application."""
from pathlib import Path

APP_NAME = "CINEORA"
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_DIR / "cinema.db"
ASSETS_DIR = PROJECT_DIR / "assets"
POSTER_DIR = ASSETS_DIR / "posters"
PICTURE_TYPES = (".png", ".jpg", ".jpeg", ".webp")

BOOKING_PREFIX = "CN"
CURRENCY = "Rs."
CLEANING_MINUTES = 15
SHORTEST_MOVIE, LONGEST_MOVIE = 5, 300          # minutes
FEATURED_MOVIES = 4
MAX_SEATS_PER_BOOKING = 6
VIP_MULTIPLIER = 1.5
# (hours before the show, share of the money given back)
REFUND_RULES = ((24, 1.00), (3, 0.75), (1, 0.50))

CERTIFICATES = ("G", "PG", "PG-13", "R")
GENRES = ("Sci-Fi", "Comedy", "Thriller", "Animation", "Drama", "Action", "Horror", "Romance", "Fantasy")

MIN_PASSWORD_LENGTH = 8
