# Cash, card and wallet payments.
# OOP concept : INHERITANCE, POLYMORPHISM and ENCAPSULATION
# Where       : three children of PaymentMethod; __last4 and __balance are private
# Why         : the booking code calls charge() the same way for all three
# UI path     : Main Menu > Customer section > Book tickets

import re

from errors import PaymentError
from helpers import luhn_valid, money, validate_name, validate_phone
from payments.base_payment import PaymentMethod


# [R3: INHERITANCE] Child of PaymentMethod.
# UI: Main Menu > Customer section > Book tickets
# [R5: POLYMORPHISM] Its charge() and refund() only return a text.
class CashPayment(PaymentMethod):
    def __init__(self):
        super().__init__("Cash")

    def charge(self, amount):
        return "CASH-COUNTER"

    def refund(self, amount):
        return "CASH-REFUND"


# [R3: INHERITANCE] Child of PaymentMethod.
# UI: Main Menu > Customer section > Book tickets
# [R2: ENCAPSULATION] Only the last 4 digits are kept, in the private __last4.
# [R5: POLYMORPHISM] Its charge() and refund() show the last 4 digits.
class CardPayment(PaymentMethod):
    def __init__(self, card_number, holder):
        super().__init__("Card")
        digits = re.sub(r"\D", "", card_number or "")
        if not luhn_valid(digits):
            raise PaymentError("Card number is not valid.")
        self.__last4 = digits[-4:]
        self.holder = validate_name(holder, "Card holder")

    def charge(self, amount):
        return f"CARD-****{self.__last4}"

    def refund(self, amount):
        return f"CARD-REFUND-****{self.__last4}"


# [R3: INHERITANCE] Child of PaymentMethod.
# UI: Main Menu > Customer section > Book tickets
# [R2: ENCAPSULATION] __balance is private. Only charge() and refund() change it.
# [R5: POLYMORPHISM] Its charge() and refund() really change the balance.
class WalletPayment(PaymentMethod):
    """A mobile wallet with a balance that is kept private."""

    def __init__(self, phone, balance):
        super().__init__("Wallet")
        self.phone = validate_phone(phone)
        self.__balance = balance

    def get_balance(self):
        return self.__balance

    def charge(self, amount):
        if amount > self.__balance:
            raise PaymentError(f"Not enough balance in wallet ({money(self.__balance)}).")
        self.__balance -= amount
        return f"WALLET-{self.phone[-4:]}"

    def refund(self, amount):
        self.__balance += amount
        return f"WALLET-REFUND-{self.phone[-4:]}"
