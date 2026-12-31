"""The digital ticket, the booking list and cancelling a booking."""
import tkinter as tk
from tkinter import filedialog
from typing import TYPE_CHECKING, Any

import customtkinter as ctk

from ..models import Booking, format_date, format_time, money
from . import artwork, theme
from .components import (Banner, ConfirmPopup, Paragraph, Table, clear_frame, danger_button, entry, panel, picture, primary_button,
                         secondary_button, scroll_area, text)

if TYPE_CHECKING:
    from .app import CinemaApp


def ask_to_cancel(app: "CinemaApp", booking: Booking, after: Any) -> ConfirmPopup:
    """Show the refund, ask for confirmation, then cancel and call after(booking)."""
    refund = app.services.bookings.refund_for(booking)

    def cancel() -> None:
        cancelled = app.services.bookings.cancel(app.user, booking.id, refund)
        after(cancelled)
        app.toast(f"Booking {cancelled.code} cancelled. Refund: {money(cancelled.refund)}.")

    return ConfirmPopup(app, f"Cancel booking {booking.code}?",
                        f"{booking.show.movie.title}, seats {booking.seats_text}. "
                        f"Refund: {money(refund)} of the {money(booking.total)} paid.",
                        "Cancel booking", "Keep booking", cancel)


class ConfirmationScreen(ctk.CTkFrame):
    RATIO = 460 / 1200

    def __init__(self, parent: Any, app: "CinemaApp", booking_id: int, is_new: bool = False) -> None:
        super().__init__(parent, fg_color="transparent")
        self.app = app
        self.booking = booking = app.services.bookings.find(app.user, str(booking_id))
        header = clear_frame(self)
        header.pack(fill="x")
        text(header, "Booking confirmed" if is_new else "Your ticket", theme.TITLE).pack(side="left")
        if is_new:
            for name in ("drink", "popcorn"):
                ctk.CTkLabel(header, text="", image=artwork.icon(name, 44)).pack(side="right", padx=(0, 14))
        message = (f"Booking {booking.code} for {booking.show.movie.title} is {booking.status.lower()}. "
                   "Show this ticket at the entrance." if booking.is_active else
                   f"Booking {booking.code} was cancelled and is no longer valid.")
        Paragraph(self, message).pack(fill="x", pady=(0, 14))
        self._picture = artwork.ticket(booking)
        self._image = ctk.CTkImage(self._picture, size=(700, int(700 * self.RATIO)))
        holder = clear_frame(self)
        holder.pack(fill="both", expand=True)
        ctk.CTkLabel(holder, text="", image=self._image).place(relx=0, rely=0, anchor="nw")
        holder.bind("<Configure>", self._resize)
        actions = clear_frame(self)
        actions.pack(fill="x", pady=(10, 14))
        primary_button(actions, "Go to my bookings", lambda: app.go("bookings")).pack(side="left")
        secondary_button(actions, "Save ticket as image", self.save_picture).pack(side="left", padx=10)

    def _resize(self, event: tk.Event) -> None:
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        width = int(min(event.width / scale - 14, event.height / scale / self.RATIO, 1000))
        if width > 100:
            self._image.configure(size=(width, int(width * self.RATIO)))

    def save_picture(self) -> None:
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".png",
                                            initialfile=f"ticket-{self.booking.code}.png",
                                            filetypes=[("PNG image", "*.png")])
        if not path:
            return
        try:
            self._picture.save(path)
        except (OSError, ValueError):
            self.app.show_error("The ticket could not be saved there. Choose another folder.")
        else:
            self.app.toast("Ticket saved.")


class BookingsScreen(ctk.CTkFrame):
    def __init__(self, parent: Any, app: "CinemaApp") -> None:
        super().__init__(parent, fg_color="transparent")
        self.app = app
        Banner(self, "My bookings", "Your tickets, newest first.", picture="lobby").pack(
            fill="x", padx=(0, 16), pady=(0, 12))
        page = scroll_area(self)
        page.pack(fill="both", expand=True)
        self.table = Table(page, ("Booking ID", "Movie", "Date and time", "Seats", "Total", "Status"),
                           "You have no bookings yet. Open Movies to book your first seats.")
        self.table.pack(fill="x", padx=(0, 10))
        self.refresh()

    def refresh(self) -> None:
        self.table.show(self._row(b) for b in self.app.services.bookings.bookings_of(self.app.user))

    def _row(self, booking: Booking) -> tuple:
        show = booking.show
        cells = (booking.code, show.movie.title, f"{format_date(show.starts_at)}\n{format_time(show.starts_at)}",
                 booking.seats_text, money(booking.total), booking.status)
        buttons = [("Ticket", "plain", lambda: self.app.go("confirmation", booking_id=booking.id))]
        if self.app.services.bookings.can_cancel(booking):
            buttons.append(("Cancel booking", "danger",
                            lambda: ask_to_cancel(self.app, booking, lambda _booking: self.refresh())))
        return cells, buttons


class CancelScreen(ctk.CTkFrame):
    def __init__(self, parent: Any, app: "CinemaApp") -> None:
        super().__init__(parent, fg_color="transparent")
        self.app = app
        Banner(self, "Cancel a booking", "Find it with the booking ID on your ticket.", picture="tunnel").pack(fill="x", padx=(0, 16), pady=(0, 8))
        Paragraph(self, "You get everything back a day or more before the show, 75% up to 3 hours before and "
                        "50% up to 1 hour before.").pack(
            fill="x", pady=(0, 8))
        row = clear_frame(self)
        row.pack(fill="x")
        self.code = entry(row, "CN-00012", width=240)
        self.code.pack(side="left")
        self.code.bind("<Return>", lambda _event: self.search())
        primary_button(row, "Find booking", self.search, width=130).pack(side="left", padx=10)
        self.result = clear_frame(self)
        self.result.pack(fill="both", expand=True, pady=(12, 4))

    def search(self) -> None:
        self.app.attempt(
            lambda: self.show_booking(self.app.services.bookings.find(self.app.user, self.code.get())),
            on_error=self._show_problem)

    def _clear(self) -> None:
        for child in self.result.winfo_children():
            child.destroy()

    def _show_problem(self, message: str) -> None:
        self._clear()
        text(self.result, message, theme.STRONG, theme.ERROR).pack(fill="x")

    def show_booking(self, booking: Booking) -> None:
        self._clear()
        can_cancel = self.app.services.bookings.can_cancel(booking)
        if booking.refund or not booking.is_active:
            text(self.result, f"This booking is cancelled. Refund: {money(booking.refund)}.", theme.SUBHEADING, theme.PRIMARY).pack(fill="x", pady=(0, 10))
        page = scroll_area(self.result)
        page.pack(fill="both", expand=True)
        picture(page, artwork.poster(booking.show.movie, 400, 600), 200, 300).pack(side="left", anchor="n",
                                                                                 padx=(0, 18))
        box = panel(page)
        box.pack(side="left", anchor="n")
        text(box, booking.show.movie.title, theme.HEADING).grid(row=0, column=0, columnspan=2, sticky="w",
                                                                padx=22, pady=(18, 6))
        show = booking.show
        details = [("Booking ID", booking.code), ("Name", booking.user.full_name),
                   ("Date", format_date(show.starts_at)), ("Time", format_time(show.starts_at)),
                   ("Hall", show.hall.name), ("Seats", booking.seats_text), ("Total", money(booking.total)),
                   ("Payment", booking.payment or "Not recorded"),
                   ("Status", booking.status)]
        if can_cancel:
            details.append(("Refund now", money(self.app.services.bookings.refund_for(booking))))
        for number, (label, value) in enumerate(details, 1):
            text(box, label, color=theme.MUTED).grid(row=number, column=0, sticky="w", padx=(22, 30))
            text(box, value, theme.STRONG).grid(row=number, column=1, sticky="w", padx=(0, 60))
        if can_cancel:
            danger_button(box, "Cancel booking", lambda: ask_to_cancel(self.app, booking, self.show_booking)
                          ).grid(row=20, column=0, columnspan=2, sticky="ew", padx=22, pady=(16, 0))
        box.grid_rowconfigure(21, minsize=22)       # space below the last line
