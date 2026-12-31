"""Opens the real window and uses it like a person would. Run: python -m unittest"""
import time
import tkinter as tk
import unittest
from dataclasses import replace
from unittest.mock import patch

import customtkinter as ctk
from panda3d.core import Point2, Point3, TextureStage
from PIL import Image

from cinema.database import Database
from cinema.seat_view import SeatView
from cinema.seed import ADMIN_LOGIN, CUSTOMER_LOGIN, prepare_sample_data
from cinema.services import Services
from cinema.ui import artwork, motion
from cinema.ui.app import ADMIN_MENU, MENU, SCREENS, CinemaApp
from cinema.ui.auth_screen import AuthScreen
from cinema.ui.components import MovieCard, Popup
from cinema.ui.hall_3d import VIEWS, Hall3D
from cinema.ui.seat_map import SeatMap
from cinema.ui.seat_preview import Eye, ViewPainter
from cinema.ui.welcome_screen import WelcomeScreen


class InterfaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(setattr, motion, "enabled", motion.enabled)
        motion.enabled = False              # most tests are about what happens, not how it moves
        cls.db = Database(":memory:")
        cls.services = Services(cls.db)
        prepare_sample_data(cls.db, cls.services)
        try:
            cls.app = CinemaApp(cls.services)
        except tk.TclError as error:
            cls.db.close()
            raise unittest.SkipTest(f"No screen available: {error}")
        cls.errors = []
        cls.app.report_callback_exception = lambda *details: cls.errors.append(details)

    @classmethod
    def tearDownClass(cls):
        cls.app.destroy()
        cls.db.close()

    def setUp(self):
        self.errors.clear()
        motion.enabled = False
        self.app.deiconify()                # a minimised window draws nothing
        self.app.sign_out()
        self.app.update()

    def tearDown(self):
        self.app.update()
        self.assertEqual(self.errors, [])

    # ---------- helpers ----------
    def widgets(self, kind, parent=None):
        for child in (parent or self.app).winfo_children():
            if isinstance(child, kind):
                yield child
            yield from self.widgets(kind, child)

    def click(self, label, parent=None):
        button = next(b for b in self.widgets((ctk.CTkButton, tk.Button), parent) if b.cget("text") == label)
        button.invoke()
        self.app.update()

    def popup(self):
        return next(self.widgets(Popup))

    def log_in(self, login):
        screen = self.app._root_view
        screen.username.insert(0, login[0])
        screen.password.insert(0, login[1])
        self.click("Log in")

    def run_for(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.update()

    def pixel_of(self, hall, seat):
        """Where the head rest of a chair is in the picture of the 3D hall."""
        point = Point2()
        hall._lens.project(hall._camera.getRelativePoint(hall._chairs[seat], Point3(0, -.34, 1.1)), point)
        return int((point.x + 1) / 2 * hall.winfo_width()), int((1 - point.y) / 2 * hall.winfo_height())

    def click_3d(self, hall, seat):
        x, y = self.pixel_of(hall, seat)
        hall.event_generate("<ButtonPress-1>", x=x, y=y)
        hall.event_generate("<ButtonRelease-1>", x=x, y=y)
        self.app.update()

    def click_seat(self, seat):
        canvas = self.app.screen.map
        if isinstance(canvas, Hall3D):
            deadline = time.monotonic() + 5
            while canvas._window is None and time.monotonic() < deadline:
                self.app.update()           # wait until the hall has opened
            self.run_for(.1)
            self.click_3d(canvas, seat)
            return
        deadline = time.monotonic() + 5
        while canvas.bbox(seat) is None and time.monotonic() < deadline:
            self.app.update()               # wait until the window has drawn the hall
        self.assertIsNotNone(canvas.bbox(seat), "the seat map was never drawn")
        left, top, right, bottom = canvas.bbox(seat)
        canvas.event_generate("<Button-1>", x=(left + right) // 2, y=(top + bottom) // 2)
        self.app.update()

    def shown_text(self):
        return " ".join(str(label.cget("text")) for label in self.widgets(tk.Label))

    # ---------- tests ----------
    def test_wrong_login_then_sign_up(self):
        self.log_in(("ali", "wrong-password"))
        self.assertIn("wrong", self.app._root_view.problem)
        self.click("Create an account")
        self.assertEqual(self.app._root_view.problem, "")
        screen = self.app._root_view
        screen.full_name.insert(0, "Mina Shah")
        screen.username.insert(0, "mina")
        screen.password.insert(0, "password2")
        self.click("Sign up")
        self.assertIn("Nothing booked yet", self.shown_text())
        self.click("Sign out")
        self.assertIsInstance(self.app._root_view, AuthScreen)

    def test_book_and_cancel(self):
        self.log_in(CUSTOMER_LOGIN)
        self.click("Book tickets")
        self.app.screen.section.set("All movies")
        self.app.screen.search.insert(0, "tomb")
        self.app.screen.refresh()
        cards = list(self.widgets(MovieCard))
        self.assertEqual(len(cards), 1)
        self.click("View details", cards[0])
        self.click("Book now")
        seats = self.app.screen
        show = seats.show

        for seat in ("A1", "A2", "A1"):             # the second click on A1 removes it again
            self.click_seat(seat)
        self.assertEqual(seats.selected, ("A2",))
        self.click_seat("C4")                       # already booked in the sample data
        self.assertEqual(seats.selected, ("A2",))
        self.click_seat("A3")
        self.assertIn(f"{2 * show.price:,}", seats.total.cget("text"))
        self.click("Confirm seats")
        payment = self.app.screen
        payment.boxes[0].insert(0, "1234")
        self.click("Confirm booking")
        self.assertIn("not valid", payment.error.cget("text"))
        self.click("Change seats")
        self.assertEqual(self.app.screen.selected, ("A2", "A3"))
        self.click("Confirm seats")
        self.app.screen.boxes[0].insert(0, "4111 1111 1111 1111")
        self.app.screen.boxes[1].insert(0, "Ali Raza")
        self.click("Confirm booking")
        booking = self.app.screen.booking
        self.assertEqual(booking.seats, ("A2", "A3"))
        self.assertEqual(booking.payment, "Card ending 1111")
        self.assertIn("Booking confirmed", self.shown_text())

        self.click("Go to my bookings")
        self.assertIn(booking.code, self.shown_text())
        self.app.go("cancel")
        self.app.screen.code.insert(0, booking.code)
        self.click("Find booking")
        self.click("Cancel booking", self.app.screen.result)
        self.click("Keep booking", self.popup())
        self.assertIn("A2", self.services.catalog.booked_seats(show.id))
        self.click("Cancel booking", self.app.screen.result)
        self.click("Cancel booking", self.popup())
        self.assertIn(f"{booking.code} cancelled", self.shown_text())
        self.app.go("seats", show_id=show.id)
        self.assertNotIn("A2", self.app.screen.booked)

    def test_seat_limit_and_seat_taken_meanwhile(self):
        self.log_in(CUSTOMER_LOGIN)
        show = self.services.catalog.upcoming_shows()[-1]
        self.app.go("seats", show_id=show.id)
        for seat in ("A1", "A2", "A3", "A4", "A5", "A6", "A7"):
            self.click_seat(seat)
        self.assertEqual(len(self.app.screen.selected), 6)
        self.click("Confirm seats")
        sara = self.db.find_login("sara")[0]
        self.services.bookings.book(sara, show.id, ["A1"])
        self.click("Cash")
        self.click("Confirm booking")
        self.assertIn("just taken", self.shown_text())
        self.assertNotIn("A1", self.app.screen.selected)

    def test_admin_adds_edits_and_deletes_a_movie(self):
        self.log_in(ADMIN_LOGIN)
        self.app.go("admin", tab="Movies")
        self.click("Add movie")
        form = self.popup()
        form.inputs["title"].insert(0, "River Song")
        self.click("Save movie", form)
        self.assertIn("Description", form.error.cget("text"))      # stays open and explains
        for key, value in (("description", "A quiet film about a ferry."), ("duration", "100"), ("score", "7")):
            form.inputs[key].insert(0, value)
        self.click("Save movie", form)
        movie = self.services.catalog.movies("river")[0]
        self.app.screen.tab.edit(movie)
        form = self.popup()
        form.inputs["title"].insert("end", "s")
        self.click("Save movie", form)
        movie = self.services.catalog.movie(movie.id)
        self.assertEqual(movie.title, "River Songs")
        self.app.screen.tab.delete(movie)
        self.click("Delete movie", self.popup())
        self.assertEqual(self.services.catalog.movies("river"), [])

    def test_every_menu_button_opens_its_screen(self):
        self.log_in(ADMIN_LOGIN)
        for name, label, _icon in (*MENU, *ADMIN_MENU):
            self.click(label)
            self.assertIsInstance(self.app.screen, SCREENS[name])
        for tab in ("Overview", "Movies", "Halls", "Shows", "Bookings", "Seats"):
            self.app.screen.open_tab(tab)
            self.app.update()

    def test_hall_turns_all_the_way_round(self):
        """Drag, zoom and click in the real 3D hall, from every side."""
        self.log_in(CUSTOMER_LOGIN)
        show = self.services.catalog.upcoming_shows()[-1]
        self.app.go("seats", show_id=show.id)
        hall = self.app.screen.map
        self.assertIsInstance(hall, Hall3D)
        self.run_for(.2)
        turned, last = 0, hall.turn
        for _ in range(18):                                 # drag to the left again and again
            hall.event_generate("<ButtonPress-1>", x=300, y=200)
            for x in range(280, 199, -20):
                hall.event_generate("<B1-Motion>", x=x, y=200)
            hall.event_generate("<ButtonRelease-1>", x=200, y=200)
            self.run_for(.06)                               # the camera moves with the next frame
            turned += (hall.turn - last) % 360
            last = hall.turn
        self.assertGreater(turned, 360)
        self.assertEqual(self.app.screen.selected, ())      # dragging never chooses a seat
        far = hall.distance
        hall.event_generate("<MouseWheel>", delta=120)
        self.run_for(.06)
        self.assertLess(hall.distance, far)
        for view in VIEWS:                                  # the same chair can be clicked from every side
            self.click(view)
            self.run_for(1.2)
            before = self.app.screen.selected
            self.click_3d(hall, "A5")
            self.assertNotEqual(self.app.screen.selected, before, view)

    def test_simple_map_keeps_the_choice(self):
        self.log_in(CUSTOMER_LOGIN)
        self.app.go("seats", show_id=self.services.catalog.upcoming_shows()[-1].id)
        self.click_seat("D8")
        self.click("Simple map")
        self.click_seat("D9")
        self.assertEqual(self.app.screen.selected, ("D8", "D9"))
        self.click("360° hall")
        self.assertEqual(self.app.screen.selected, ("D8", "D9"))

    def test_movie_sections_and_genres(self):
        self.log_in(CUSTOMER_LOGIN)
        self.click("Movies")
        screen, catalog = self.app.screen, self.services.catalog
        for name, movies in (("Featured", catalog.featured()), ("Coming soon", catalog.coming_soon()),
                             ("All movies", catalog.movies()), ("Now showing", catalog.now_showing())):
            screen.section.set(name)
            screen.refresh()
            self.assertEqual(screen._shown, [movie.id for movie in movies])
        screen.genre.set("Horror")
        screen.refresh()
        self.assertEqual({catalog.movie(i).genre for i in screen._shown}, {"Horror"})
        self.app.open_movie(catalog.coming_soon()[0])
        self.app.update()
        self.assertIn("Coming ", self.shown_text())

    def test_password_can_be_shown(self):
        screen = self.app._root_view
        self.assertEqual(screen.password.cget("show"), "•")
        eye = next(b for b in self.widgets(tk.Button) if b.winfo_name() == "eye")
        eye.invoke()
        self.assertEqual(screen.password.cget("show"), "")
        eye.invoke()
        self.assertEqual(screen.password.cget("show"), "•")

    def test_sign_in_animations(self):
        """With animations on: the form appears, shakes when the password is wrong, then the app opens once."""
        motion.enabled = True
        self.app.show_login(animate=True)
        self.run_for(1)
        screen = self.app._root_view
        self.assertEqual(self.app.focus_lastfor(), screen.username)
        place = screen.coords("problem")
        self.log_in(("ali", "wrong-password"))
        self.run_for(.7)
        self.assertAlmostEqual(screen.coords("problem")[0], place[0], 3)       # the shake ends where it started
        screen.username.delete(0, "end")
        screen.password.delete(0, "end")
        self.log_in(CUSTOMER_LOGIN)
        self.click("Log in")                                    # an impatient second click changes nothing
        deadline = time.monotonic() + 5
        while self.app.user is None and time.monotonic() < deadline:
            self.app.update()
        self.assertEqual(self.app.user.username, CUSTOMER_LOGIN[0])
        self.app.sign_out()
        self.app.update()
        self.app.show_login()                                   # leaving in the middle of an animation is safe
        self.run_for(.3)

    def test_resize_keeps_the_form_as_it_is(self):
        """Making the window larger must not move the cursor out of the password box."""
        motion.enabled = True
        self.app.show_login(animate=True)
        self.run_for(1)
        screen = self.app._root_view
        screen.password.focus_set()
        screen.password.insert(0, "half")
        screen._show_problem("No")                  # shaking while the window changes
        self.addCleanup(self.app.geometry, self.app.geometry())
        self.app.geometry("1240x680")
        self.run_for(1)
        self.assertEqual(self.app.focus_lastfor(), screen.password)
        self.assertEqual(screen.password.get(), "half")
        self.assertTrue(screen.password.winfo_viewable())
        self.assertAlmostEqual(screen.coords("field1")[0], screen.at(119, 0)[0], 1)
        screen.username.insert(0, CUSTOMER_LOGIN[0])
        screen.password.delete(0, "end")
        screen.password.insert(0, CUSTOMER_LOGIN[1])
        screen.submit()
        self.app.geometry("1160x640")               # and once more during the zoom
        self.run_for(.3)
        self.assertFalse(self.app.user is None and screen.password.winfo_viewable())
        self.run_for(2)
        self.assertEqual(self.app.user.username, CUSTOMER_LOGIN[0])

    def test_book_with_the_keyboard(self):
        self.log_in(CUSTOMER_LOGIN)
        self.app.go("seats", show_id=self.services.catalog.upcoming_shows()[-1].id)
        self.app.update()
        self.app.screen.map.focus_force()           # keys only go to the window that has the focus
        self.app.update()
        self.app.screen.map.event_generate("<m>")
        self.app.update()
        self.assertIsInstance(self.app.screen.map, SeatMap)
        self.run_for(.3)
        self.app.screen.map.focus_force()
        self.app.update()
        self.app.screen.map.event_generate("<Right>")   # the first arrow key shows the cursor
        self.app.screen.map.event_generate("<space>")
        self.app.update()
        self.assertEqual(len(self.app.screen.selected), 1)

    def screen_edges(self, seat):
        """Draw the view from a seat and measure the left and right edge of the movie screen in it."""
        show = self.app.screen.show
        white = Image.new("RGB", (600, 285), "#FFFFFF")
        with patch("cinema.ui.seat_preview.movie_frame", return_value=white):
            painter = ViewPainter(show.hall, show.movie, Eye.in_seat(SeatView(show.hall, seat)), 400, 250)
            for column in range(400):
                painter._paint_column(column)
        picture = painter._image.convert("L").point(lambda v: 255 if v > 250 else 0)
        left, _top, right, _bottom = picture.getbbox()
        heights = []
        for x in (left + 1, right - 2):
            _l, top, _r, bottom = picture.crop((x, 0, x + 1, 250)).getbbox()
            heights.append(bottom - top)
        return right - left, *heights

    def test_preview_changes_with_the_seat(self):
        self.log_in(CUSTOMER_LOGIN)
        gold = next(s for s in self.services.catalog.upcoming_shows() if s.hall.name == "Gold")
        self.app.go("seats", show_id=gold.id)
        self.app.update()
        widths = [self.screen_edges(f"{row}6")[0] for row in "ADG"]
        self.assertGreater(widths[0], widths[1])                    # front, middle, back: smaller each time
        self.assertGreater(widths[1], widths[2])
        _width, left, right = self.screen_edges("D1")               # on the left, the left edge is nearer
        self.assertGreater(left, right + 10)
        _width, left, right = self.screen_edges("D12")
        self.assertGreater(right, left + 10)
        _width, left, right = self.screen_edges("D6")
        self.assertLessEqual(abs(left - right), 1)                  # from the center the screen is straight

    def test_preview_works_in_every_hall_size(self):
        """Chairs far away are only a few pixels wide, and that must not stop the drawing."""
        show = self.services.catalog.upcoming_shows()[0]
        for rows, cols in ((1, 1), (12, 8), (12, 20), (26, 20)):
            hall = replace(show.hall, rows=rows, cols=cols)
            for row in range(rows):
                for col in {1, cols // 2 + 1, cols}:
                    eye = Eye.in_seat(SeatView(hall, f"{chr(65 + row)}{col}"))
                    for width, height in ((196, 120), (262, 200)):
                        picture = ViewPainter(hall, show.movie, eye, width, height).paint()
                        self.assertEqual(picture.size, (width, height))

    def test_preview_follows_the_selection(self):
        self.log_in(CUSTOMER_LOGIN)
        gold = next(s for s in self.services.catalog.upcoming_shows() if s.hall.name == "Gold")
        self.app.go("seats", show_id=gold.id)
        screen, preview = self.app.screen, self.app.screen.preview
        details = lambda: {name: label.cget("text") for name, label in preview.details.items()}
        self.assertIsNone(preview.seat)
        self.assertIn("YOUR VIEW FROM THIS SEAT", self.shown_text())
        self.click_seat("A1")
        self.assertEqual(details(), {"Seat": "A1", "Row": "A", "Distance": "about 6 m", "Position": "Front",
                                     "Angle": "Left, 46°"})
        first = preview._photo
        self.click_seat("G12")
        self.assertEqual((details()["Position"], details()["Angle"]), ("Back", "Right, 23°"))
        self.assertIsNot(preview._photo, first)                     # the picture is new as well
        self.assertEqual(screen.selected, ("A1", "G12"))
        self.click_seat("G12")                                      # deselecting shows the seat that is left
        self.assertEqual(preview.seat, "A1")
        taken = min(screen.booked)
        self.click_seat(taken)
        self.assertEqual((preview.seat, screen.selected), ("A1", ("A1",)))
        self.click_seat("A1")
        self.assertIsNone(preview.seat)
        self.assertEqual(details()["Seat"], "–")
        self.click("Simple map")                                    # it works with both maps
        self.click_seat("D6")
        self.assertEqual(details()["Angle"], "Center, straight")

    def test_view_from_a_seat(self):
        self.log_in(CUSTOMER_LOGIN)
        self.app.go("seats", show_id=self.services.catalog.upcoming_shows()[-1].id)
        screen = self.app.screen
        self.assertEqual(screen.sit_button.cget("state"), "disabled")
        self.click_seat("D8")
        self.click("View from D8")
        self.run_for(.2)
        x, y, _z = screen.map._chairs["D8"].getPos()
        eye = screen.map._camera.getPos(screen.map._scene)
        self.assertLess(abs(eye.x - x) + abs(eye.y - y), .5)
        self.click("Back to the hall")
        self.run_for(.2)
        self.assertIsNone(screen.map.seat_view)
        self.assertGreater(screen.map.distance, 1)
        self.click("Simple map")
        self.assertEqual(screen.sit_button.cget("state"), "disabled")

    def test_hall_moves_softly(self):
        """With animations on, the hall glides, turns on after a throw, and the movie moves on the screen."""
        motion.enabled = True
        self.log_in(CUSTOMER_LOGIN)
        deadline = time.monotonic() + 5
        while self.app.user is None and time.monotonic() < deadline:
            self.app.update()
        self.app.go("seats", show_id=self.services.catalog.upcoming_shows()[-1].id)
        hall = self.app.screen.map
        self.run_for(.3)
        self.assertNotEqual(hall._now, hall._goal)
        self.run_for(3)
        self.assertEqual(hall._now, hall._goal)
        hall.event_generate("<ButtonPress-3>", x=300, y=200)    # the right button turns it as well
        for x in range(320, 421, 20):
            hall.event_generate("<B3-Motion>", x=x, y=200)
        hall.event_generate("<ButtonRelease-3>", x=420, y=200)
        turned = hall.turn
        self.run_for(1)
        self.assertLess(hall.turn, turned - 10)
        picture = hall._screen.getTexOffset(TextureStage.getDefault()).y
        self.click_3d(hall, "A5")
        self.assertEqual(self.app.screen.selected, ("A5",))
        self.run_for(1)
        self.assertNotEqual(hall._screen.getTexOffset(TextureStage.getDefault()).y, picture)
        self.assertEqual(hall._chairs["A5"].getScale().x, 1)

    def test_welcome_screen_leads_to_login(self):
        self.app._root_view.destroy()
        self.app._root_view = WelcomeScreen(self.app, self.app.show_login)
        self.app._root_view.pack(fill="both", expand=True)
        end = time.monotonic() + 15
        while not isinstance(self.app._root_view, AuthScreen) and time.monotonic() < end:
            self.app.update()
        self.assertIsInstance(self.app._root_view, AuthScreen)

    def test_show_times_open_the_seats(self):
        self.log_in(CUSTOMER_LOGIN)
        self.click("Show times")
        times = self.app.screen
        for day in times._days:
            times.open_day(day)
            self.app.update()
        button = next(b for b in self.widgets(ctk.CTkButton, times) if "hall" not in b.cget("text")
                      and "Rs." in b.cget("text"))
        button.invoke()
        self.app.update()
        self.assertIsInstance(self.app.screen, SCREENS["seats"])

    def test_paying_for_a_cancelled_show(self):
        self.log_in(CUSTOMER_LOGIN)
        show = self.services.catalog.upcoming_shows()[-2]
        self.app.go("payment", show_id=show.id, seats=("A1",))
        self.click("Cash")
        self.services.admin_for(self.db.find_login("admin")[0]).cancel_show(show.id)
        self.click("Confirm booking")
        self.assertIsInstance(self.app.screen, SCREENS["showtimes"])
        self.assertIn("was cancelled", self.shown_text())

    def test_missing_poster_does_not_crash(self):
        movie = replace(self.services.catalog.movies("iron")[0], poster="missing.png")
        self.assertEqual(artwork.poster(movie, 100, 150).size, (100, 150))
        self.assertEqual(artwork.featured(movie, 600, 270).size, (600, 270))

    def test_long_tables_have_pages(self):
        self.log_in(ADMIN_LOGIN)
        self.app.screen.open_tab("Shows")
        self.app.update()
        pages = -(-len(self.services.catalog.upcoming_shows()) // 10)
        self.assertIn(f"Page 1 of {pages}", self.shown_text())
        self.click("Next")
        self.assertIn(f"Page 2 of {pages}", self.shown_text())
        self.click("Previous")
        self.assertIn(f"Page 1 of {pages}", self.shown_text())

    def test_admin_hall_show_and_seats(self):
        self.log_in(ADMIN_LOGIN)
        self.app.screen.open_tab("Halls")
        self.click("Add hall")
        form = self.popup()
        for key, value in (("name", "Attic"), ("rows", "3"), ("cols", "4"), ("vip_rows", "1")):
            form.inputs[key].insert(0, value)
        self.click("Save hall", form)
        self.app.screen.open_tab("Shows")
        self.click("Add show")
        form = self.popup()
        form.inputs["hall"].set("Attic")
        for key, value in (("date", "2099-01-01"), ("time", "6:00 PM"), ("price", "300")):
            form.inputs[key].insert(0, value)
        self.click("Save show", form)
        show = self.services.catalog.upcoming_shows()[-1]
        self.assertEqual(show.hall.name, "Attic")

        self.app.screen.open_tab("Seats")
        tab = self.app.screen.tab
        tab.open_show(next(label for label, item in tab.shows.items() if item.id == show.id))
        tab.toggle("A1")
        self.app.go("seats", show_id=show.id)
        self.click_seat("A1")
        self.assertEqual(self.app.screen.selected, ())

        self.app.go("admin", tab="Shows")
        self.app.screen.tab.cancel(show)
        self.click("Cancel show", self.popup())
        self.assertTrue(self.services.catalog.show(show.id).cancelled)


if __name__ == "__main__":
    unittest.main()
