# The plan for every payment.
# OOP concept : ABSTRACTION
# Where       : PaymentMethod is an abstract class (ABC)
# Why         : every payment must write charge() and refund()
# UI path     : Main Menu > Customer section > Book tickets

from abc import ABC, abstractmethod


# [R4: ABSTRACTION] Abstract class: every payment must have charge() and refund().
# UI: Main Menu > Customer section > Book tickets
class PaymentMethod(ABC):
    def __init__(self, name):
        self.name = name

    @abstractmethod
    def charge(self, amount):
        """Take the money and return a short reference text."""

    @abstractmethod
    def refund(self, amount):
        """Give money back and return a short reference text."""
