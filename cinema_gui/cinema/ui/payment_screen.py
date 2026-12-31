"""Paying for the chosen seats."""
from typing import TYPE_CHECKING, Any

import customtkinter as ctk

from ..errors import BookingError, PaymentError, ValidationError
from ..models import format_date, format_time, money
from ..payments import CardPayment, CashPayment, WalletPayment
from . import artwork, theme
from .components import (Banner, Paragraph, clear_frame, entry, panel, picture, primary_button,
                         secondary_button, text)

if TYPE_CHECKING:
    from .app import CinemaApp

# name -> (class, icon, labels of the boxes, in the same order as the class needs them)
METHODS = {
    "Card": (CardPayment, "card", ("Card number (16 digits)", "Name on card")),
    "Wallet": (WalletPayment, "wallet", ("Mobile number, like 0300-1234567",)),
    "Cash": (CashPayment, "money", ()),
}


class PaymentScreen(ctk.CTkFrame):
    def __init__(self, parent: Any, app: "CinemaApp", show_id: int, seats: tuple[str, ...]) -> None:
        super().__init__(parent, fg_color="transparent")
        self.app = app
        self.show = app.services.catalog.show(show_id)
        self.seats = seats
        self.boxes: list[ctk.CTkEntry] = []
        self._method_buttons: dict[str, ctk.CTkButton] = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        Banner(self, "Payment", "Choose how you want to pay.", picture="lobby").grid(
            row=0, column=0, columnspan=2, sticky="ew", padx=(0, 10), pady=(0, 14))
        self._build_methods().grid(row=1, column=0, sticky="nsew", padx=(0, 16))
        self._build_summary().grid(row=1, column=1, sticky="ns", padx=(0, 10))
        self.choose("Card")

    def _build_methods(self) -> ctk.CTkFrame:
        side = clear_frame(self)
        row = clear_frame(side)
        row.pack(fill="x")
        for column, (name, (_method, icon, _labels)) in enumerate(METHODS.items()):
            row.grid_columnconfigure(column, weight=1, uniform="method")
            button = secondary_button(row, name, lambda chosen=name: self.choose(chosen),
                                      image=artwork.icon(icon, 44), compound="top", height=92, corner_radius=14)
            button.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 5, 5 if column < 2 else 0))
            self._method_buttons[name] = button
        self._form = clear_frame(side)
        self._form.pack(fill="x", pady=(14, 0))
        self.error = text(side, "", theme.STRONG, theme.ERROR, wraplength=420)
        self.error.pack(fill="x", pady=4)
        Paragraph(side, "This is a practice payment. No money is taken and your card number is not saved.",
                  font=theme.SMALL).pack(fill="x", side="bottom")
        return side

    def _build_summary(self) -> ctk.CTkFrame:
        show = self.show
        box = panel(self, width=270)
        box.pack_propagate(False)
        top = clear_frame(box)
        top.pack(fill="x", padx=16, pady=(16, 8))
        picture(top, artwork.poster(show.movie, 160, 240), 80, 120).pack(side="left", padx=(0, 12))
        text(top, show.movie.title, theme.HEADING, wraplength=145).pack(fill="x")
        for value in (format_date(show.starts_at), format_time(show.starts_at), f"{show.hall.name} hall"):
            text(top, value, theme.SMALL, theme.MUTED, height=20).pack(fill="x")
        text(box, "Seats", theme.SMALL, theme.MUTED, height=20).pack(fill="x", padx=16)
        text(box, ", ".join(self.seats), theme.STRONG, wraplength=235).pack(fill="x", padx=16)
        secondary_button(box, "Change seats", self.back_to_seats, height=34).pack(side="bottom", fill="x",
                                                                                  padx=16, pady=(8, 16))
        primary_button(box, "Confirm booking", self.confirm).pack(side="bottom", fill="x", padx=16)
        total = sum(show.seat_price(seat) for seat in self.seats)
        text(box, money(total), theme.TITLE, theme.PRIMARY).pack(side="bottom", fill="x", padx=16, pady=(0, 6))
        text(box, "Total", theme.SMALL, theme.MUTED, height=18).pack(side="bottom", fill="x", padx=16)
        return box

    def choose(self, name: str) -> None:
        self.method = name
        self.error.configure(text="")
        for key, button in self._method_buttons.items():
            chosen = key == name
            button.configure(fg_color=theme.ACCENT if chosen else theme.RAISED,
                             border_width=2 if chosen else 0, border_color=theme.PRIMARY)
        for child in self._form.winfo_children():
            child.destroy()
        self.boxes = []
        labels = METHODS[name][2]
        if not labels:
            Paragraph(self._form, "Pay at the counter before the show starts.").pack(fill="x")
        for label in labels:
            text(self._form, label, theme.SMALL, theme.MUTED).pack(fill="x")
            box = entry(self._form)
            box.pack(fill="x", pady=(0, 6))
            box.bind("<Return>", lambda _event: self.confirm())
            self.boxes.append(box)

    def confirm(self) -> None:
        payment_class = METHODS[self.method][0]
        try:
            payment = payment_class(*[box.get() for box in self.boxes])
            booking = self.app.services.bookings.book(self.app.user, self.show.id, list(self.seats), payment)
        except (PaymentError, ValidationError) as error:
            self.error.configure(text=str(error))
        except BookingError as error:           # someone else took a seat, or the show was cancelled
            show = self.app.services.catalog.show(self.show.id)
            if show.cancelled or show.starts_at <= self.app.services.clock():
                self.app.go("showtimes")
            else:
                self.back_to_seats()
            self.app.show_error(str(error))
        else:
            self.app.go("confirmation", booking_id=booking.id, is_new=True)

    def back_to_seats(self) -> None:
        self.app.go("seats", show_id=self.show.id, selected=self.seats)
