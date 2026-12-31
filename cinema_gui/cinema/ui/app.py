"""The main window: signs users in and moves between screens."""
import logging
import tkinter as tk
from collections.abc import Callable
from types import TracebackType
from typing import Any

import customtkinter as ctk
from PIL import ImageTk

from ..config import APP_NAME, ASSETS_DIR
from ..errors import CinemaError
from ..models import Movie, User
from ..services import Services
from . import artwork, theme
from .admin_screen import AdminScreen
from .auth_screen import AuthScreen
from .booking_screens import BookingsScreen, CancelScreen, ConfirmationScreen
from .components import clear_frame, text
from .dashboard_screen import DashboardScreen
from .movie_screens import MovieDetailsScreen, MoviesScreen, ShowTimesScreen
from .payment_screen import PaymentScreen
from .seat_screen import SeatScreen
from .welcome_screen import WelcomeScreen

SCREENS: dict[str, type[ctk.CTkFrame]] = {
    "dashboard": DashboardScreen, "movies": MoviesScreen, "details": MovieDetailsScreen,
    "showtimes": ShowTimesScreen, "seats": SeatScreen, "payment": PaymentScreen,
    "confirmation": ConfirmationScreen, "bookings": BookingsScreen,
    "cancel": CancelScreen, "admin": AdminScreen,
}
# (screen, label, icon file in assets/icons)
MENU = (("dashboard", "Dashboard", "home"), ("movies", "Movies", "movies"),
        ("showtimes", "Show times", "showtimes"), ("bookings", "My bookings", "bookings"),
        ("cancel", "Cancel booking", "cancel"))
ADMIN_MENU = (("admin", "Admin", "settings"),)
# screens that belong under another menu item
MENU_PARENT = {"details": "movies", "seats": "movies", "payment": "movies", "confirmation": "bookings"}


class CinemaApp(ctk.CTk):
    def __init__(self, services: Services) -> None:
        ctk.set_appearance_mode("dark")
        super().__init__(fg_color=theme.BACKGROUND)
        self.services = services
        self.user: User | None = None
        self.screen: Any = None
        self._toast: ctk.CTkFrame | None = None
        self._toast_timer: str | None = None
        self._menu_buttons: dict[str, ctk.CTkButton] = {}
        self.title(APP_NAME)
        self.minsize(1060, 580)
        self._center(1160, 640)
        window_icon = artwork.load(ASSETS_DIR / "logo.png")
        if window_icon:
            self._window_icon = ImageTk.PhotoImage(window_icon.resize((64, 64)), master=self)
            self.iconphoto(True, self._window_icon)
        self._root_view: ctk.CTkFrame = WelcomeScreen(self, on_done=lambda: self.show_login(animate=True))
        self._root_view.pack(fill="both", expand=True)

    def _center(self, width: int, height: int) -> None:
        scale = self._get_window_scaling()
        x = max(int(self.winfo_screenwidth() - width * scale) // 2, 0)
        y = max(int(self.winfo_screenheight() - height * scale) // 2 - 30, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")

    # ---------- signing in and out ----------
    def sign_in(self, user: User) -> None:
        self.user = user
        self._root_view.destroy()
        self._root_view = clear_frame(self)
        self._root_view.pack(fill="both", expand=True)
        self._root_view.grid_columnconfigure(1, weight=1)
        self._root_view.grid_rowconfigure(0, weight=1)
        self._build_sidebar(user)
        self._content = clear_frame(self._root_view)
        self._content.grid(row=0, column=1, sticky="nsew", padx=(24, 10), pady=(18, 10))
        self.screen = None
        self.go("admin" if user.is_admin else "dashboard")

    def sign_out(self) -> None:
        self.user = None
        self.screen = None
        self.show_login()

    def show_login(self, animate: bool = False) -> None:
        self._root_view.destroy()
        self._root_view = AuthScreen(self, animate=animate)
        self._root_view.pack(fill="both", expand=True)

    def _build_sidebar(self, user: User) -> None:
        bar = ctk.CTkFrame(self._root_view, width=204, corner_radius=0, fg_color=theme.SIDEBAR)
        bar.grid(row=0, column=0, sticky="ns")
        bar.pack_propagate(False)
        brand = clear_frame(bar)
        brand.pack(fill="x", padx=12, pady=(16, 18))
        ctk.CTkLabel(brand, text="", image=artwork.logo(48)).pack(side="left")
        ctk.CTkLabel(brand, text="", image=artwork.wordmark(118)).pack(side="left", padx=(4, 0))
        self._menu_buttons = {}
        for name, label, icon in MENU + (ADMIN_MENU if user.is_admin else ()):
            button = self._menu_button(bar, icon, label, lambda target=name: self.go(target))
            button.pack(fill="x", padx=10, pady=2)
            self._menu_buttons[name] = button
        self._menu_button(bar, "logout", "Sign out", self.sign_out).pack(
            side="bottom", fill="x", padx=10, pady=(0, 14))
        person = clear_frame(bar)
        person.pack(side="bottom", fill="x", padx=16, pady=(0, 6))
        ctk.CTkLabel(person, text="", image=artwork.icon("profile", 30)).pack(side="left", padx=(0, 8))
        text(person, user.full_name, theme.STRONG, wraplength=130).pack(fill="x")
        text(person, f"@{user.username}", theme.SMALL, theme.MUTED).pack(fill="x")

    @staticmethod
    def _menu_button(parent: Any, icon: str, label: str, command: Callable[[], object]) -> ctk.CTkButton:
        return ctk.CTkButton(parent, text=label, image=artwork.icon(icon), command=command, anchor="w",
                             height=42, corner_radius=10, font=theme.STRONG, fg_color="transparent",
                             hover_color=theme.RAISED, text_color=theme.TEXT)

    # ---------- moving between screens ----------
    def go(self, name: str, **details: Any) -> None:
        """Open a screen. It is always built again, so it shows the latest data."""
        if self.screen is not None:
            self.screen.destroy()
        self.screen = SCREENS[name](self._content, self, **details)
        self.screen.pack(fill="both", expand=True)
        current = MENU_PARENT.get(name, name)
        for key, button in self._menu_buttons.items():
            button.configure(fg_color=theme.ACCENT if key == current else "transparent",
                             hover_color=theme.ACCENT if key == current else theme.RAISED)

    def open_movie(self, movie: Movie) -> None:
        self.go("details", movie_id=movie.id)

    # ---------- messages ----------
    def attempt(self, action: Callable[[], object],
                on_error: Callable[[str], object] | None = None) -> bool:
        """Run an action. An expected problem is shown to the user and returns False."""
        try:
            action()
            return True
        except CinemaError as error:
            (on_error or self.show_error)(str(error))
            return False

    def show_error(self, message: str) -> None:
        self.toast(message, theme.DANGER, "#FFFFFF")

    def toast(self, message: str, fill: str = theme.PRIMARY, color: str = theme.BACKGROUND) -> None:
        """Show a short message at the bottom for a few seconds."""
        self._hide_toast()
        self._toast = ctk.CTkFrame(self, fg_color=fill, corner_radius=12)
        text(self._toast, message, theme.STRONG, color, wraplength=520).pack(padx=20, pady=10)
        self._toast.place(relx=.5, rely=.96, anchor="s")
        self._toast_timer = self.after(4500, self._hide_toast)

    def _hide_toast(self) -> None:
        if self._toast_timer:
            self.after_cancel(self._toast_timer)
        if self._toast:
            self._toast.destroy()
        self._toast = self._toast_timer = None

    def report_callback_exception(self, kind: type[BaseException], error: BaseException,
                                  trace: TracebackType | None) -> None:
        """Tkinter calls this for unexpected errors inside button clicks."""
        logging.error("Unexpected error", exc_info=(kind, error, trace))
        try:
            self.show_error("Something went wrong and the action was not finished. Try again.")
        except tk.TclError:
            logging.error("The message could not be shown because the window is closed.")
