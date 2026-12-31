# One movie in one hall at one time.
# OOP concept : ENCAPSULATION and HAS-A (strictly aggregation)
# Where       : Show.__booked is private; a Show has a Movie and a Hall
# Why         : seats change only through book_seat() and free_seat()
# UI path     : Main Menu > Customer section > See the seat map of a show

from datetime import datetime, timedelta

from config import CLEANING_MINUTES
from helpers import parse_date, parse_time, percent, seat_sort_key


# [R1: CLASSES AND OBJECTS] One Show object is one movie in one hall at one time.
# UI: Main Menu > Admin section > Manage shows > Schedule a show
# [R6: COMPOSITION] A Show has a Movie and a Hall. Strictly this is aggregation,
# because they are made before the show and stay after it is removed.
class Show:
    def __init__(self, show_id, movie, hall, time, price, show_date=None):
        self.show_id = show_id
        self.movie = movie                # composition: a Show has a Movie
        self.hall = hall                  # composition: a Show has a Hall
        self.time = time
        self.price = price
        self.show_date = show_date or datetime.now().date().isoformat()
        self.cancelled = False
        self.__booked = []                # private: cannot be changed from outside

    def is_available(self, seat):
        return seat in self.hall.all_seats() and seat not in self.__booked

    # [R2: ENCAPSULATION] __booked is private. Other classes must use these methods.
    # UI: Main Menu > Customer section > Book tickets
    def book_seat(self, seat):
        self.__booked.append(seat)

    def free_seat(self, seat):
        self.__booked.remove(seat)

    # ----- extra methods that only read the private list -----
    # [R2: ENCAPSULATION] Gives a sorted copy, so the private list stays safe.
    # UI: Main Menu > Customer section > See the seat map of a show
    def get_booked(self):
        return sorted(self.__booked, key=seat_sort_key)

    def load_booked(self, seats):
        """Used when data is loaded from the file."""
        self.__booked = list(seats)

    def booked_count(self):
        return len(self.__booked)

    def free_count(self):
        return self.hall.total_seats() - len(self.__booked)

    def occupancy(self):
        return percent(len(self.__booked), self.hall.total_seats())

    # ----- time work -----
    def starts_at(self):
        day = parse_date(self.show_date)
        return datetime(day.year, day.month, day.day) + timedelta(minutes=parse_time(self.time))

    def ends_at(self):
        return self.starts_at() + timedelta(minutes=self.movie.duration + CLEANING_MINUTES)

    def overlaps(self, other):
        """True when both shows use the same hall at the same time."""
        if self.hall.hall_no != other.hall.hall_no:
            return False
        return self.starts_at() < other.ends_at() and other.starts_at() < self.ends_at()

    def label(self):
        return f"{self.movie.title} | {self.show_date} {self.time} | {self.hall.title()}"

    def draw_map(self):
        return self.hall.draw_map(self.__booked)

    def to_dict(self):
        return {"id": self.show_id, "movie_id": self.movie.movie_id, "hall_no": self.hall.hall_no,
                "time": self.time, "price": self.price, "date": self.show_date,
                "cancelled": self.cancelled, "booked": self.get_booked()}
