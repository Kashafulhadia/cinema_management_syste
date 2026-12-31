# The plan for every ticket.
# OOP concept : ABSTRACTION
# Where       : Ticket is an abstract class (ABC)
# Why         : every ticket type must write its own get_price()
# UI path     : Main Menu > Customer section > Book tickets

from abc import ABC, abstractmethod


# [R4: ABSTRACTION] Ticket is abstract, so Ticket(...) alone cannot make an object.
# UI: Main Menu > Customer section > Book tickets
class Ticket(ABC):
    def __init__(self, base_price, type_name):
        self.base_price = base_price
        self.type_name = type_name

    # [R4: ABSTRACTION] Every child ticket must write its own get_price().
    @abstractmethod
    def get_price(self):
        pass                              # every child ticket must write this
