# One movie.
# OOP concept : CLASS and OBJECT
# Where       : class Movie
# Why         : keeps all the data of one movie together
# UI path     : Main Menu > Admin section > Manage movies > Add a movie

from config import LONG_MOVIE_MINUTES


# [R1: CLASSES AND OBJECTS] Each movie on the list is one Movie object.
# UI: Main Menu > Admin section > Manage movies > Add a movie
class Movie:
    def __init__(self, movie_id, title, genre, duration, rating="PG", language="English"):
        self.movie_id = movie_id
        self.title = title
        self.genre = genre
        self.duration = duration          # in minutes
        self.rating = rating
        self.language = language

    def __str__(self):
        return f"{self.movie_id}. {self.title} ({self.genre}, {self.duration} min)"

    def is_long(self):
        return self.duration >= LONG_MOVIE_MINUTES

    def duration_text(self):
        hours, minutes = divmod(self.duration, 60)
        return f"{hours}h {minutes:02d}m"

    def matches(self, keyword):
        """True if the keyword is inside the title, genre or language."""
        keyword = keyword.strip().lower()
        text = f"{self.title} {self.genre} {self.language}".lower()
        return keyword in text

    def to_dict(self):
        return {"id": self.movie_id, "title": self.title, "genre": self.genre,
                "duration": self.duration, "rating": self.rating, "language": self.language}

    @classmethod
    def from_dict(cls, data):
        return cls(data["id"], data["title"], data["genre"], data["duration"],
                   data.get("rating", "PG"), data.get("language", "English"))
