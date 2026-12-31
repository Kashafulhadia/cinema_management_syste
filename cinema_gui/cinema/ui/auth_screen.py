"""Login and signup, drawn on the projector scene."""
import math
import tkinter as tk
from collections.abc import Callable
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw, ImageTk

from ..config import ASSETS_DIR, MIN_PASSWORD_LENGTH
from . import artwork, theme
from .backdrop import MIDDLE, Backdrop

if TYPE_CHECKING:
    from .app import CinemaApp

LEFT, RIGHT = 119, 728                  # the form, in pixels of the picture
FIELD, FIELD_HOT = "#170B24", "#231038"
BORDER = "#8A45C9"
LIGHT_LIME = "#C2F5A4"


class AuthScreen(Backdrop):
    """The fields and buttons are pictures on the canvas. Small Tkinter widgets on top make them work."""

    def __init__(self, app: "CinemaApp", animate: bool = False) -> None:
        super().__init__(app)
        self.app = app
        self.is_signup = False
        self.problem = ""
        self._fields: tuple[tuple[str, str, str, str], ...] = ()    # (name, label, hint, icon)
        self._buttons: list[tk.Button] = []
        self._pictures: list[ImageTk.PhotoImage] = []
        self._show_password = False
        self._leaving = False
        self._is_new = True                 # the form was just opened, so it appears with an animation
        self.show_login()

    # ---------- the two forms ----------
    def show_login(self) -> None:
        self._open_form(False, (("username", "Username", "Enter username", "user"),
                                ("password", "Password", "Enter password", "lock")))

    def show_signup(self) -> None:
        self._open_form(True, (("full_name", "Full name", "Enter your name", "user"),
                               ("username", "Username", "Choose a username", "user"),
                               ("password", "Password", f"At least {MIN_PASSWORD_LENGTH} characters", "lock")))

    def _open_form(self, is_signup: bool, fields: tuple[tuple[str, str, str, str], ...]) -> None:
        self.is_signup, self._fields, self._is_new = is_signup, fields, True
        self.problem, self._show_password = "", False
        self.LOGO_TOP, self.LOGO_SIZE = (40, .68) if is_signup else (78, 1.0)
        for name in ("full_name", "username", "password"):
            old = getattr(self, name, None)
            if old:
                old.destroy()
        for name, _label, _hint, _icon in fields:
            box = tk.Entry(self, bg=FIELD, fg=theme.TEXT, insertbackground=theme.PRIMARY, relief="flat", bd=0,
                           highlightthickness=0, selectbackground=theme.ACCENT, insertwidth=2,
                           show="•" if name == "password" else "")
            box.bind("<Return>", lambda _event: self.submit())
            for event in ("<FocusIn>", "<FocusOut>"):
                box.bind(event, lambda _event, which=name: self._draw_field(which))
            box.bind("<KeyRelease>", lambda _event: self._draw_hints())
            setattr(self, name, box)
        if self._size[0]:
            self.draw_logo()
            self.draw_content()

    # ---------- positions of the rows ----------
    def _field_top(self, index: int) -> float:
        return 304 + index * 100 if self.is_signup else 460 + index * 121

    @property
    def _field_height(self) -> int:
        return 54 if self.is_signup else 62

    @property
    def _buttons_top(self) -> float:
        return 620 if self.is_signup else 681

    # ---------- drawing ----------
    def draw_content(self) -> None:
        self.stop_animations()
        self.delete("form", "cover")
        for button in self._buttons:
            button.destroy()
        self._buttons, self._pictures = [], []
        small, body = -int(22 * self.zoom), -int(21 * self.zoom)
        for index, (name, label, hint, icon) in enumerate(self._fields):
            top = self._field_top(index)
            self.create_text(*self.at(LEFT, top - 23), text=label, anchor="w", fill="#DDD3EA",
                             font=(theme.BODY, small), tags="form")
            self._draw_field(name)
            picture = artwork.load(ASSETS_DIR / "icons" / f"{icon}.png") or Image.new("RGBA", (8, 8))
            side = int(38 * self.zoom)
            self.show_image(f"icon{index}", picture.resize((side, side), artwork.SMOOTH),
                            *self.at(167, top + self._field_height / 2), anchor="center", tags=("form",))
            self.create_text(*self.at(217, top + self._field_height / 2), text=hint, anchor="w", fill="#93879F",
                             font=(theme.BODY, body), tags="form")
            box = getattr(self, name)
            box.configure(font=(theme.BODY, body))
            room = 440 if name == "password" else 490
            self.create_window(*self.at(214, top + self._field_height / 2), window=box, anchor="w",
                               width=room * self.zoom, height=36 * self.zoom, tags=("form", "widget"), state="hidden")
        self._draw_hints()
        self._draw_problem()
        self._draw_buttons()
        self.tag_raise("form")
        if self._is_new:
            self.reveal((60, 25 if self.is_signup else 412, 742, 880), .55, self._ready)
        else:                               # the window got another size: keep typing where you were
            self.itemconfigure("widget", state="normal")

    def _on_resize(self, event: tk.Event) -> None:
        if not self._leaving:               # while flying into the screen there is no form to draw
            super()._on_resize(event)

    def _ready(self) -> None:
        """The form is visible now, so the working widgets take their places."""
        self._is_new = False
        self.itemconfigure("widget", state="normal")
        getattr(self, self._fields[0][0]).focus_set()

    def _draw_field(self, name: str) -> None:
        index = [field[0] for field in self._fields].index(name) if self._size[0] else -1
        if index < 0:
            return
        box = getattr(self, name)
        has_focus = self.focus_get() is box
        fill = FIELD_HOT if has_focus else FIELD
        box.configure(bg=fill)
        top = self._field_top(index)
        picture = self._rounded(RIGHT - LEFT, self._field_height, 20, fill, fill,
                                theme.PRIMARY if has_focus else BORDER)
        self.show_image(f"field{index}", picture, *self.at(LEFT, top), tags=("form",))
        self.tag_lower(f"field{index}", f"icon{index}" if self.find_withtag(f"icon{index}") else None)
        for label in box.winfo_children():
            label.configure(bg=fill)
        for button in self._buttons:
            if button.winfo_name() == "eye" and name == "password":
                button.configure(bg=fill, activebackground=fill)

    def _draw_hints(self) -> None:
        """Grey help text, visible while a box is empty. It is a label, so it is never part of the answer."""
        for name, _label, hint, _icon in self._fields:
            box = getattr(self, name)
            label = next((w for w in box.winfo_children()), None)
            if box.get():
                if label:
                    label.place_forget()
                continue
            if label is None:
                label = tk.Label(box, text=hint, fg="#93879F", bd=0, padx=0, cursor="xterm")
                label.bind("<Button-1>", lambda _event, target=box: target.focus_set())
            label.configure(bg=box.cget("bg"), font=box.cget("font"))
            label.place(x=3, rely=.5, anchor="w")

    def _draw_problem(self) -> None:
        self.delete("problem")
        y = self._buttons_top - 19
        self.create_text(*self.at(MIDDLE, y), text=self.problem, fill=theme.ERROR, width=600 * self.zoom,
                         font=(theme.BODY, -int(18 * self.zoom)), tags=("form", "problem"))

    def _rounded(self, width: float, height: float, radius: float, left: str, right: str,
                 border: str | None = None, behind: tuple[float, float] | None = None) -> Image.Image:
        """A shape with round corners and a colour change. behind is where it lies on the background."""
        size = (int(width * self.zoom), int(height * self.zoom))
        big = (size[0] * 3, size[1] * 3)
        mask = Image.new("L", big)
        edge = int(radius * self.zoom * 3)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, big[0] - 1, big[1] - 1), edge, fill=255)
        colors = Image.composite(Image.new("RGB", size, right), Image.new("RGB", size, left),
                                 Image.linear_gradient("L").rotate(90).resize(size))
        shape = colors.convert("RGBA")
        shape.putalpha(mask.resize(size, artwork.SMOOTH))
        if border:
            line = Image.new("L", big)
            ImageDraw.Draw(line).rounded_rectangle((2, 2, big[0] - 3, big[1] - 3), edge, outline=255,
                                                   width=max(int(5 * self.zoom), 4))
            shape.paste(Image.new("RGB", size, border), mask=line.resize(size, artwork.SMOOTH))
        if behind:
            x, y = (int(v) for v in self.at(*behind))
            back = self.view.crop((x, y, x + size[0], y + size[1])).convert("RGBA")
            shape = Image.alpha_composite(back, shape)
        return shape

    def _draw_buttons(self) -> None:
        top = self._buttons_top
        first, second = ("Sign up", "I already have an account") if self.is_signup else ("Log in", "Create an account")
        self._add_button("main", first, self.submit, top, 62, (theme.PRIMARY, LIGHT_LIME), ("#E0FFB5", "#E0FFB5"),
                         "#0C0416", None)
        x, y = self.at(MIDDLE, top + 92)
        self.create_text(x, y, text="OR", fill=theme.MUTED, font=(theme.BODY, -int(20 * self.zoom)), tags="form")
        for start, end in ((190, 380), (468, 658)):
            self.create_line(*self.at(start, top + 93), *self.at(end, top + 93), fill="#3B2A50", tags="form")
        self._add_button("other", second, self.show_login if self.is_signup else self.show_signup, top + 118, 57,
                         None, ("#1D3012", "#1D3012"), theme.PRIMARY, theme.PRIMARY)
        self._add_eye()

    def _add_button(self, name: str, label: str, command: Callable[[], object], top: float, height: float,
                    colors: tuple[str, str] | None, hot: tuple[str, str], text_color: str,
                    border: str | None) -> None:
        """A real button (it works with Tab and the space bar) that wears a drawn picture."""
        place, normal = (LEFT, top), colors or ("#0A0314", "#0A0314")
        pictures = [ImageTk.PhotoImage(self._rounded(RIGHT - LEFT, height, height / 2, *look, edge, place).convert("RGB"),
                                       master=self)
                    for look, edge in ((normal, border), (hot, border), (hot, "#FFFFFF"))]
        self._pictures += pictures
        button = tk.Button(self, text=label, image=pictures[0], compound="center", command=command, bd=0, relief="flat",
                           highlightthickness=0, padx=0, pady=0, cursor="hand2", fg=text_color, activeforeground=text_color,
                           bg="#0A0314", activebackground="#0A0314",
                           font=(theme.BODY, -int((27 if colors else 22) * self.zoom), "bold"))
        for event, picture in (("<Enter>", 1), ("<Leave>", 0), ("<FocusIn>", 2), ("<FocusOut>", 0)):
            button.bind(event, lambda _event, i=picture: button.configure(image=pictures[i]))
        button.bind("<Return>", lambda _event: button.invoke())
        self._buttons.append(button)
        x, y = (int(v) for v in self.at(*place))
        self.create_image(x, y, image=pictures[0], anchor="nw", tags="form")
        self.create_text(x + pictures[0].width() / 2, y + pictures[0].height() / 2, text=label, fill=text_color,
                         font=button.cget("font"), tags="form")
        self.create_window(x, y, window=button, anchor="nw", width=pictures[0].width(), height=pictures[0].height(),
                           tags=("form", "widget"), state="hidden")

    def _add_eye(self) -> None:
        """Shows or hides the typed password."""
        side = int(34 * self.zoom)
        looks = []
        for name in ("eye_off", "eye"):
            picture = artwork.load(ASSETS_DIR / "icons" / f"{name}.png") or Image.new("RGBA", (8, 8))
            looks.append(ImageTk.PhotoImage(picture.resize((side, side), artwork.SMOOTH), master=self))
        self._pictures += looks

        def switch() -> None:
            self._show_password = not self._show_password
            self.password.configure(show="" if self._show_password else "•")
            eye.configure(image=looks[self._show_password])

        eye = tk.Button(self, name="eye", image=looks[self._show_password], command=switch, bd=0, relief="flat",
                        highlightthickness=0, bg=self.password.cget("bg"), activebackground=self.password.cget("bg"),
                        cursor="hand2", takefocus=False)
        self._buttons.append(eye)
        middle = self._field_top(len(self._fields) - 1) + self._field_height / 2
        self.create_window(*self.at(683, middle), window=eye, width=side + 4, height=side + 4,
                           tags=("form", "widget"), state="hidden")

    # ---------- sending the form ----------
    def submit(self) -> None:
        if self._leaving:
            return
        auth = self.app.services.auth
        if self.is_signup:
            self.app.attempt(lambda: self._leave(auth.sign_up(
                self.full_name.get(), self.username.get(), self.password.get())), self._show_problem)
        else:
            self.app.attempt(lambda: self._leave(auth.log_in(
                self.username.get(), self.password.get())), self._show_problem)

    def _leave(self, user: object) -> None:
        """Signed in: hide the form and fly into the cinema screen, then open the app."""
        self._leaving = True
        self.itemconfigure("widget", state="hidden")
        self.delete("cover")
        self.fly_into_screen(lambda: self.app.sign_in(user))

    def _show_problem(self, message: str) -> None:
        """Show the message and shake the form, like a person who says no."""
        self.problem = message
        self._draw_problem()
        moved = 0.0

        def shake(part: float) -> None:
            nonlocal moved
            goal = 0 if part >= 1 else math.sin(part * math.pi * 6) * (1 - part) * 14 * self.zoom
            self.move("form", goal - moved, 0)
            moved = goal

        self.animate(.45, shake)
