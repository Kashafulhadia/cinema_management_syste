"""Ways to pay. Every class has the same pay() method, so the booking code can use any of them.

This is a practice project: no real money moves and card numbers are never saved.
"""
import re
from abc import ABC, abstractmethod

from .errors import PaymentError
from .validation import clean_text


class PaymentMethod(ABC):
    """The parent of every way to pay."""

    @abstractmethod
    def pay(self, amount: int) -> str:
        """Pay the amount and return a short text for the ticket."""


class CashPayment(PaymentMethod):
    def pay(self, amount: int) -> str:
        return "Cash at the counter"


class CardPayment(PaymentMethod):
    def __init__(self, number: str, holder: str) -> None:
        digits = re.sub(r"[\s-]", "", number)
        if not re.fullmatch(r"[0-9]{16}", digits) or not self._passes_luhn(digits):
            raise PaymentError("This card number is not valid. Check the 16 digits.")
        self.holder = clean_text(holder, "Name on card", 2, 40)
        self.__last_four = digits[-4:]          # the full number is not kept

    @staticmethod
    def _passes_luhn(digits: str) -> bool:
        """The check-digit rule used by real card numbers."""
        total = 0
        for index, digit in enumerate(reversed(digits)):
            value = int(digit) * (2 if index % 2 else 1)
            total += value - 9 if value > 9 else value
        return total % 10 == 0

    def pay(self, amount: int) -> str:
        return f"Card ending {self.__last_four}"


class WalletPayment(PaymentMethod):
    def __init__(self, phone: str) -> None:
        digits = re.sub(r"[\s-]", "", phone)
        if not re.fullmatch(r"03[0-9]{9}", digits):
            raise PaymentError("Mobile number must have 11 digits and start with 03.")
        self.__phone = digits

    def pay(self, amount: int) -> str:
        return f"Wallet ending {self.__phone[-4:]}"
