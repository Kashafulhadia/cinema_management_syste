# Regular, VIP and Student tickets.
# OOP concept : INHERITANCE and POLYMORPHISM
# Where       : three children of Ticket, each with its own get_price()
# Why         : the booking code does not need to know the ticket type
# UI path     : Main Menu > Customer section > Book tickets

from config import STUDENT_DISCOUNT
from tickets.base_ticket import Ticket


# [R3: INHERITANCE] Child of Ticket.
# UI: Main Menu > Customer section > Book tickets
class RegularTicket(Ticket):
    def __init__(self, base_price):
        super().__init__(base_price, "Regular")

    # [R5: POLYMORPHISM] Regular: the normal price.
    def get_price(self):
        return self.base_price


# [R3: INHERITANCE] Child of Ticket, used for seats in the VIP rows.
# UI: Main Menu > Customer section > Book tickets
class VIPTicket(Ticket):
    def __init__(self, base_price):
        super().__init__(base_price, "VIP")

    # [R5: POLYMORPHISM] VIP: 50% more.
    def get_price(self):
        return self.base_price * 1.5      # VIP costs 50% more


# [R3: INHERITANCE] Child of Ticket, used when the customer has a student ID.
# UI: Main Menu > Customer section > Book tickets
class StudentTicket(Ticket):
    def __init__(self, base_price):
        super().__init__(base_price, "Student")

    # [R5: POLYMORPHISM] Student: 20% less.
    def get_price(self):
        return self.base_price * (1 - STUDENT_DISCOUNT)


TICKET_TYPES = {"regular": RegularTicket, "vip": VIPTicket, "student": StudentTicket}
