"""Tests for the web app: python -m unittest cinema_web.tests.test_web"""
import html
import json
import os
import re
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock

from cinema_web.app import create_app
from cinema_web.security import MAX_FAILED_LOGINS
from cinema_web.settings import load_settings

NOW = datetime(2027, 1, 1, 12, 0)
CARD = {"method": "Card", "card_number": "4242 4242 4242 4242", "card_holder": "Ali Raza"}


class WebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        """Fill one database for the whole class. Every test gets its own copy."""
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.filled = os.path.join(folder.name, "filled.db")
        create_app({"DATABASE": cls.filled, "CLOCK": lambda: NOW, "ADMIN_PASSWORD": "secret-admin"})

    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.now = NOW
        self.path = os.path.join(self.folder.name, "test.db")
        shutil.copy(self.filled, self.path)
        self.app = self.make_app()
        self.client = self.app.test_client()

    def make_app(self):
        return create_app({"DATABASE": self.path, "CLOCK": lambda: self.now, "SECRET_KEY": "test",
                           "ADMIN_PASSWORD": "secret-admin", "SESSION_COOKIE_SECURE": False, "TESTING": True,
                           "PROPAGATE_EXCEPTIONS": False})

    def post(self, path, data=None, client=None):
        client = client or self.client
        client.get("/login")
        with client.session_transaction() as session:
            token = session["form_token"]
        return client.post(path, data={**(data or {}), "form_token": token}, follow_redirects=True)

    def log_in(self, name="ali", password="cinema123", client=None):
        return self.post("/login", {"username": name, "password": password}, client)

    def first_show(self) -> int:
        return int(re.search(r"/shows/(\d+)/seats", self.client.get("/showtimes").text)[1])

    def book(self, seats=("A1", "A2"), extra=None):
        show = self.first_show()
        return self.post(f"/shows/{show}/payment", {"seats": list(seats), **(extra or CARD)})


class PublicPages(WebTest):
    def test_pages_open_without_an_account(self):
        show = self.first_show()
        for path in ("/", "/movies", "/movies?search=iron", "/movies/1", "/showtimes", f"/shows/{show}/seats",
                     "/login", "/signup", "/healthz"):
            with self.subTest(path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_every_poster_on_the_movie_page_exists(self):
        names = set(re.findall(r'src="(/posters/[^"]+)"', self.client.get("/movies").text))
        self.assertGreater(len(names), 10)
        for name in names:
            with self.client.get(name) as answer:
                self.assertEqual(answer.status_code, 200)

    def test_the_3d_hall_has_every_chair_of_the_hall(self):
        page = self.client.get(f"/shows/{self.first_show()}/seats").text
        scene = json.loads(html.unescape(re.search(r'data-hall="([^"]+)"', page)[1]))
        boxes = re.findall(r'name="seats" value="(\w+)"', page)
        self.assertEqual([chair["seat"] for chair in scene["chairs"]], boxes)
        self.assertTrue(all(abs(chair["x"]) < scene["halfWidth"] for chair in scene["chairs"]))
        self.assertTrue(all(scene["back"] < chair["y"] < scene["front"] for chair in scene["chairs"]))
        self.assertGreater(scene["rows"][-1]["floor"], scene["rows"][0]["floor"])
        for name in ("hall3d.js", "three.module.min.js"):
            with self.client.get(f"/static/{name}") as answer:
                self.assertEqual(answer.status_code, 200)

    def test_missing_pages(self):
        for path in ("/nothing", "/movies/9999", "/shows/9999/seats", "/posters/../cinema.db"):
            with self.subTest(path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_search_text_is_escaped(self):
        self.assertNotIn("<script>x", self.client.get("/movies?search=<script>x").text)

    def test_private_pages_ask_to_sign_in(self):
        for path in ("/bookings", "/bookings/1", "/bookings/1/cancel", "/admin/", "/admin/movies/new"):
            with self.subTest(path):
                self.assertEqual(self.client.get(path).location, "/login")


class Accounts(WebTest):
    def test_sign_up_then_sign_out(self):
        page = self.post("/signup", {"full_name": "Hina Khan", "username": "hina", "password": "longenough"})
        self.assertIn("Hina Khan", page.text)
        self.post("/logout")
        self.assertEqual(self.client.get("/bookings").location, "/login")

    def test_wrong_password_and_short_password(self):
        self.assertIn("username or password is wrong", self.log_in(password="wrong").text)
        page = self.post("/signup", {"full_name": "Hina", "username": "hina", "password": "short"})
        self.assertIn("at least 8", page.text)

    def test_too_many_wrong_passwords(self):
        for _ in range(MAX_FAILED_LOGINS):
            self.log_in(password="wrong")
        self.assertIn("Too many wrong passwords", self.log_in().text)

    def test_blocking_one_visitor_does_not_block_another(self):
        for _ in range(MAX_FAILED_LOGINS):
            self.log_in(password="wrong")
        self.client.environ_base["HTTP_CF_CONNECTING_IP"] = "203.0.113.9"
        self.assertIn("Too many", self.log_in().text)       # anyone can send this header to a plain server
        self.app.config["BEHIND_CLOUDFLARE"] = True
        self.assertIn("Ali Raza", self.log_in().text)

    def test_same_username_at_the_same_moment(self):
        with mock.patch("cinema.logic.AuthService.sign_up", side_effect=sqlite3.IntegrityError):
            page = self.post("/signup", {"full_name": "Hina", "username": "hina", "password": "longenough"})
        self.assertIn("username is taken", page.text)

    def test_form_without_token_is_refused(self):
        answer = self.client.post("/login", data={"username": "ali", "password": "cinema123"})
        self.assertEqual(answer.status_code, 400)

    def test_old_cookie_is_useless_after_the_database_is_reset(self):
        self.log_in()
        self.assertEqual(self.client.get("/bookings").status_code, 200)
        self.path = os.path.join(self.folder.name, "new.db")
        new_client = self.make_app().test_client()
        cookie = self.client.get_cookie("session")
        new_client.set_cookie("session", cookie.value)
        self.assertEqual(new_client.get("/bookings").location, "/login")


class Booking(WebTest):
    def test_seats_survive_signing_in(self):
        show = self.first_show()
        self.client.get(f"/shows/{show}/payment?seats=A1&seats=A2")
        page = self.log_in()
        self.assertIn("Confirm booking", page.text)
        self.assertIn("A1, A2", page.text)

    def test_every_way_to_pay(self):
        self.log_in()
        self.assertIn("Card ending 4242", self.book().text)
        wallet = self.book(("A3",), {"method": "Wallet", "phone": "0300-1234567"})
        self.assertIn("Wallet ending 4567", wallet.text)
        self.assertIn("Cash at the counter", self.book(("A4",), {"method": "Cash"}).text)

    def test_wrong_card_keeps_the_seats_but_not_the_number(self):
        self.log_in()
        page = self.book(extra={**CARD, "card_number": "1234 5678 1234 5678"}).text
        self.assertIn("card number is not valid", page)
        self.assertIn('value="A2"', page)
        self.assertNotIn("1234 5678", page)

    def test_seats_that_cannot_be_booked(self):
        self.log_in()
        self.book()
        self.assertIn("was just taken", self.book().text)
        self.assertIn("not in this hall", self.book(("Z99",)).text)
        self.assertIn("at least one seat", self.book(()).text)
        self.assertIn("up to 6 seats", self.book([f"B{n}" for n in range(1, 8)]).text)

    def test_started_show_is_closed(self):
        show = self.first_show()
        self.now += timedelta(days=3)
        self.assertIn("already started", self.client.get(f"/shows/{show}/seats", follow_redirects=True).text)

    def test_cancel_gives_the_refund_that_was_shown(self):
        self.log_in()
        booking = re.search(r"CN-(\d+)", self.book().text)[1]
        page = self.client.get(f"/bookings/{int(booking)}/cancel").text
        refund = re.search(r'name="refund" value="(\d+)"', page)[1]
        self.assertIn("Refund is now".lower(), self.post(f"/bookings/{int(booking)}/cancel", {"refund": "1"}).text.lower())
        self.assertEqual(self.post(f"/bookings/{int(booking)}/cancel", {"refund": "9" * 5000}).status_code, 200)
        self.assertIn("no longer valid", self.post(f"/bookings/{int(booking)}/cancel", {"refund": refund}).text)

    def test_find_by_code_and_other_peoples_tickets(self):
        self.log_in()
        code = re.search(r"CN-\d+", self.book().text)[0]
        self.assertIn(code, self.client.get(f"/bookings?code={code}", follow_redirects=True).text)
        other = self.app.test_client()
        self.log_in("sara", client=other)
        self.assertEqual(other.get(f"/bookings/{int(code[3:])}").status_code, 404)
        self.assertEqual(other.get(f"/bookings/{int(code[3:])}/cancel").status_code, 404)


class Admin(WebTest):
    MOVIE = {"title": "Test Movie", "description": "A long enough text.", "genre": "Drama", "duration": "90",
             "certificate": "PG", "score": "7.5", "release_date": "", "poster": ""}

    def admin(self):
        return self.log_in("admin", "secret-admin")

    def test_only_the_admin_gets_in(self):
        self.log_in()
        for path in ("/admin/", "/admin/movies", "/admin/bookings"):
            self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.post("/admin/movies/1/delete").status_code, 403)

    def test_default_password_does_not_work(self):
        self.assertIn("is wrong", self.log_in("admin", "admin123").text)

    def test_pages_open(self):
        self.assertIn("Overview", self.admin().text)
        show = self.first_show()
        for path in ("", "movies", "movies/new", "movies/1", "halls", "halls/new", "halls/1", "shows", "shows/new",
                     f"shows/{show}", f"shows/{show}/seats", "bookings"):
            with self.subTest(path):
                self.assertEqual(self.client.get(f"/admin/{path}").status_code, 200)
        self.assertEqual(self.client.get("/admin/movies/9999").status_code, 404)

    def test_movie_hall_and_show(self):
        self.admin()
        self.assertIn("Test Movie", self.post("/admin/movies/new", self.MOVIE).text)
        self.assertIn("already in the movie list", self.post("/admin/movies/new", self.MOVIE).text)
        self.assertIn("Blue", self.post("/admin/halls/new", {"name": "Blue", "rows": "4", "cols": "5", "vip_rows": "1"}).text)
        page = self.client.get("/admin/shows/new").text
        movie = re.search(r'value="(\d+)"[^>]*>Test Movie', page)[1]
        hall = re.search(r'value="(\d+)"[^>]*>Blue', page)[1]
        form = {"movie_id": movie, "hall_id": hall, "date": "2027-01-03", "time": "18:00", "price": "500"}
        self.assertIn("Saved.", self.post("/admin/shows/new", form).text)
        self.assertIn("is busy with", self.post("/admin/shows/new", form).text)
        self.assertIn("has upcoming shows", self.post(f"/admin/movies/{movie}/delete").text)
        self.assertIn("Choose a movie", self.post("/admin/shows/new", {**form, "movie_id": "x"}).text)

    def test_close_a_seat_and_cancel_a_show(self):
        self.admin()
        show = self.first_show()
        self.assertIn("now closed", self.post(f"/admin/shows/{show}/seats", {"seat": "A1"}).text)
        self.assertIn("was just taken", self.book(("A1",)).text)
        self.assertIn("now open", self.post(f"/admin/shows/{show}/seats", {"seat": "A1"}).text)
        self.assertIn("Show cancelled", self.post(f"/admin/shows/{show}/cancel").text)


class Settings(WebTest):
    def test_server_needs_its_secrets(self):
        with mock.patch.dict(os.environ, {"RENDER": "true"}, clear=True), self.assertRaises(RuntimeError):
            load_settings()

    def test_new_shows_appear_when_the_old_ones_are_over(self):
        self.now += timedelta(days=30)
        self.assertIn("/seats", self.client.get("/showtimes").text)

    def test_security_headers(self):
        self.assertIn("default-src 'self'", self.client.get("/").headers["Content-Security-Policy"])


if __name__ == "__main__":
    unittest.main()
