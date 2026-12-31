"""Plain read-only objects passed between the database, services and screens."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .config import BOOKING_PREFIX, CLEANING_MINUTES, CURRENCY, VIP_MULTIPLIER

CONFIRMED = "Confirmed"
CANCELLED = "Cancelled"
SHOW_CANCELLED = "Show cancelled"


def money(amount: int) -> str:
    return f"{CURRENCY} {amount:,}"


def format_time(moment: datetime) -> str:
    return moment.strftime("%I:%M %p").lstrip("0")


def format_date(moment: date) -> str:
    return f"{moment:%a} {moment.day} {moment:%b %Y}"


@dataclass(frozen=True)
class User:
    id: int
    username: str
    full_name: str
    role: str = "customer"

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


@dataclass(frozen=True)
class Movie:
    id: int
    title: str
    description: str
    genre: str
    duration: int
    certificate: str
    score: float
    archived: bool = False
    poster: str = ""            # file name inside assets/posters
    release_date: str = ""      # like 2027-01-15, or empty when the movie is already out

    def is_coming(self, today: date) -> bool:
        """True while the release date is still in the future."""
        return bool(self.release_date) and date.fromisoformat(self.release_date) > today

    @property
    def duration_text(self) -> str:
        hours, minutes = divmod(self.duration, 60)
        return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


@dataclass(frozen=True)
class Hall:
    id: int
    name: str
    rows: int
    cols: int
    vip_rows: int
    archived: bool = False

    @property
    def seats(self) -> tuple[str, ...]:
        return tuple(f"{chr(65 + row)}{col}"
                     for row in range(self.rows) for col in range(1, self.cols + 1))

    def is_vip(self, seat: str) -> bool:
        """The VIP rows are the last rows of the hall."""
        return ord(seat[0]) - 65 >= self.rows - self.vip_rows


@dataclass(frozen=True)
class Show:
    id: int
    movie: Movie
    hall: Hall
    starts_at: datetime
    price: int
    cancelled: bool = False

    @property
    def busy_until(self) -> datetime:
        return self.starts_at + timedelta(minutes=self.movie.duration + CLEANING_MINUTES)

    def seat_price(self, seat: str) -> int:
        return round(self.price * VIP_MULTIPLIER) if self.hall.is_vip(seat) else self.price

    @property
    def label(self) -> str:
        return (f"{self.movie.title}, {format_date(self.starts_at)}, "
                f"{format_time(self.starts_at)}, {self.hall.name}")


@dataclass(frozen=True)
class Booking:
    id: int
    user: User
    show: Show
    seats: tuple[str, ...]
    total: int
    status: str
    refund: int
    created_at: datetime
    payment: str = ""

    @property
    def code(self) -> str:
        return f"{BOOKING_PREFIX}-{self.id:05d}"

    @property
    def is_active(self) -> bool:
        return self.status == CONFIRMED

    @property
    def seats_text(self) -> str:
        return ", ".join(self.seats)
