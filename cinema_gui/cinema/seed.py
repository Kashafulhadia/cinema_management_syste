"""Sample data for a new database."""
from datetime import date, datetime, timedelta

from .database import Database
from .models import Show
from .sample_movies import COMING_SOON, MOVIES
from .services import Services

ADMIN_LOGIN = ("admin", "admin123")
CUSTOMER_LOGIN = ("ali", "cinema123")

HALLS = (("Gold", 7, 12, 2), ("Standard", 6, 10, 0), ("Mini", 5, 8, 1))
# (movie, hall, time, price) for even and odd days
DAY_PLANS = (
    (("Iron Man", "Gold", "18:00", 850),
     ("Superhero Party", "Standard", "14:00", 600), ("Killmonger", "Standard", "16:30", 750),
     ("Blood of the Fallen", "Standard", "19:00", 700), ("Meteor Watch", "Mini", "13:00", 500),
     ("Tomb of Echoes", "Mini", "16:00", 650), ("Iron Man", "Mini", "19:00", 800)),
    (("Killmonger", "Gold", "17:30", 850),
     ("Iron Man", "Gold", "20:00", 900), ("Meteor Watch", "Standard", "12:00", 500),
     ("Tomb of Echoes", "Standard", "15:00", 650), ("Blood of the Fallen", "Standard", "20:30", 700),
     ("Superhero Party", "Mini", "14:00", 600), ("Tomb of Echoes", "Mini", "20:00", 700)),
)
# the movies that came with CINEORA, in the free time between the shows above
CINEORA_PLANS = (
    (("Avengers: Doomsday", "Gold", "11:45", 900), ("Dune: Part Three", "Gold", "14:50", 900),
     ("Spider-Man", "Standard", "09:30", 700), ("The Kid", "Standard", "11:50", 400),
     ("Harry Potter and the Sorcerer's Stone", "Mini", "10:00", 750), ("The Maze Runner", "Mini", "21:25", 700)),
    (("Avengers: Doomsday", "Gold", "11:45", 900), ("The Maze Runner", "Standard", "09:30", 700),
     ("Spider-Man", "Standard", "17:35", 750), ("Harry Potter and the Sorcerer's Stone", "Mini", "10:00", 750),
     ("Dune: Part Three", "Mini", "16:15", 850), ("Sintel", "Mini", "09:00", 200),
     ("Big Buck Bunny", "Mini", "13:05", 200), ("Night of the Living Dead", "Gold", "22:30", 600)),
)
DAYS = 5
DATA_VERSION = 2            # 1: movies with posters, 2: the CINEORA movies


def prepare_sample_data(db: Database, services: Services) -> None:
    """Fill an empty database, or add the new movies to one from an older version of the app.

    Later, add new sample shows once all the old ones have passed.
    """
    now = services.clock()
    if not db.has_users():
        with db.transaction():
            _add_people_movies_and_halls(db, services)
            _add_shows(db, now)
        _add_bookings(db, services)
        return
    if db.version < DATA_VERSION:
        with db.transaction():
            _add_new_movies(db, now)
    if not any(show.starts_at > now for show in db.shows(include_cancelled=True)):
        with db.transaction():
            _add_shows(db, now)


def _add_people_movies_and_halls(db: Database, services: Services) -> None:
    services.auth.sign_up("Admin", *ADMIN_LOGIN, role="admin")
    services.auth.sign_up("Ali Raza", *CUSTOMER_LOGIN)
    services.auth.sign_up("Sara Khan", "sara", "cinema123")
    _add_movies(db, services.clock().date())
    for hall in HALLS:
        db.save_hall(None, *hall)


def _add_movies(db: Database, today: date) -> set[str]:
    """Add the sample movies that are missing and return their titles."""
    known = {movie.title.lower() for movie in db.movies(include_archived=True)}
    dated = [(*details, (today + timedelta(days=days)).isoformat()) for *details, days in COMING_SOON]
    new = [movie for movie in ((*movie, "") for movie in MOVIES) if movie[0].lower() not in known]
    new += [movie for movie in dated if movie[0].lower() not in known]
    for title, genre, duration, certificate, score, poster, description, release_date in new:
        db.save_movie(None, title, description, genre, duration, certificate, score, poster, release_date)
    db.version = DATA_VERSION
    return {movie[0] for movie in new}


def _add_new_movies(db: Database, now: datetime) -> None:
    """Add only what is new. Old movies, shows and bookings stay as they are."""
    new_titles = _add_movies(db, now.date())
    if new_titles:
        _add_shows(db, now, new_titles)


def _add_shows(db: Database, now: datetime, only: set[str] | None = None) -> None:
    """Add shows for the next days. With only, the other movies get no new shows."""
    movies = {movie.title: movie for movie in db.movies()}
    halls = {hall.name: hall for hall in db.halls()}
    shows = db.shows()
    for day in range(1, DAYS + 1):
        for title, hall_name, clock_text, price in DAY_PLANS[day % 2] + CINEORA_PLANS[day % 2]:
            movie, hall = movies.get(title), halls.get(hall_name)
            if movie is None or hall is None or (only is not None and title not in only):
                continue                                # deleted or renamed by the admin
            hour, minute = map(int, clock_text.split(":"))
            starts_at = (now + timedelta(days=day)).replace(hour=hour, minute=minute, second=0, microsecond=0)
            if movie.is_coming(starts_at.date()):
                continue                                # not released yet on this day
            new = Show(0, movie, hall, starts_at, price)
            if any(old.hall.id == hall.id and new.starts_at < old.busy_until
                   and old.starts_at < new.busy_until for old in shows):
                continue                                # the hall is busy with another show
            db.save_show(None, movie.id, hall.id, starts_at, price)
            shows = [*shows, new]


def _add_bookings(db: Database, services: Services) -> None:
    ali, sara = (db.find_login(name)[0] for name in (CUSTOMER_LOGIN[0], "sara"))
    for movie in services.catalog.now_showing():
        show = services.catalog.upcoming_shows(movie.id)[0]
        services.bookings.book(sara, show.id, ["C4", "C5", "C6"])
        services.bookings.book(sara, show.id, ["D2", "D3"])
    first = services.catalog.upcoming_shows(services.catalog.movies("iron")[0].id)[0]
    services.bookings.book(ali, first.id, ["E6", "E7"])
