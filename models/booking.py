# One seat sold to one customer.
# OOP concept : HAS-A (aggregation for Customer and Show)
# Where       : a Booking has a Customer, a Show and a Ticket
# Why         : the receipt gets its details from these objects
# UI path     : Main Menu > Customer section > Book tickets

from config import LINE_WIDTH
from helpers import line, money
from tickets.ticket_types import TICKET_TYPES


# [R1: CLASSES AND OBJECTS] One Booking object is one seat sold to one customer.
# UI: Main Menu > Customer section > Book tickets
# [R6: COMPOSITION] A Booking has a Customer and a Show (strictly aggregation) and
# a Ticket, which is passed in but made only for this booking.
class Booking:
    count = 0

    def __init__(self, customer, show, seat, ticket):
        Booking.count += 1
        self.booking_id = Booking.count
        self.customer = customer
        self.show = show
        self.seat = seat
        self.ticket = ticket
        self.amount = ticket.get_price()
        self.status = "Confirmed"
        self.discount = 0
        self.coupon_code = ""
        self.points_used = 0
        self.points_earned = 0
        self.payment_name = "Cash"
        self.payment_ref = ""
        self.booked_on = ""
        self.refund = 0

    def is_active(self):
        return self.status == "Confirmed"

    def final_amount(self):
        """What the customer really pays after all discounts."""
        return max(self.amount - self.discount, 0)

    def net_amount(self):
        """What the cinema keeps (after any refund)."""
        return self.final_amount() - self.refund

    def receipt(self):
        rows = [
            ("Booking ID", self.booking_id),
            ("Customer", f"{self.customer.name} ({self.customer.get_type()})"),
            ("Movie", self.show.movie.title),
            ("Hall", self.show.hall.title()),
            ("Date / Time", f"{self.show.show_date}  {self.show.time}"),
            ("Seat", f"{self.seat} ({self.ticket.type_name})"),
            ("Ticket price", money(self.amount)),
            ("Discount", money(self.discount)),
            ("Total paid", money(self.final_amount())),
            ("Payment", self.payment_name),
            ("Status", self.status),
        ]
        if self.refund:
            rows.append(("Refund", money(self.refund)))
        out = [" TICKET RECEIPT ".center(LINE_WIDTH, "=")]
        out.extend(f"{name:<13}: {value}" for name, value in rows)
        out.append(line("="))
        return "\n".join(out)

    def short_row(self):
        return [self.booking_id, self.customer.name, self.show.movie.title, self.show.show_date,
                self.show.time, self.seat, self.ticket.type_name, money(self.final_amount()), self.status]

    def to_dict(self):
        return {"id": self.booking_id, "customer_id": self.customer.cust_id, "show_id": self.show.show_id,
                "seat": self.seat, "ticket": self.ticket.type_name.lower(),
                "base_price": self.ticket.base_price, "amount": self.amount, "status": self.status,
                "discount": self.discount, "coupon": self.coupon_code, "points_used": self.points_used,
                "points_earned": self.points_earned, "payment": self.payment_name,
                "payment_ref": self.payment_ref, "booked_on": self.booked_on, "refund": self.refund}

    @classmethod
    def from_dict(cls, data, customers, shows):
        ticket = TICKET_TYPES[data["ticket"]](data["base_price"])
        booking = cls(customers[data["customer_id"]], shows[data["show_id"]], data["seat"], ticket)
        booking.booking_id = data["id"]
        booking.amount = data["amount"]
        booking.status = data["status"]
        booking.discount = data["discount"]
        booking.coupon_code = data["coupon"]
        booking.points_used = data["points_used"]
        booking.points_earned = data["points_earned"]
        booking.payment_name = data["payment"]
        booking.payment_ref = data["payment_ref"]
        booking.booked_on = data["booked_on"]
        booking.refund = data["refund"]
        return booking
