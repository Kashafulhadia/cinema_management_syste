# Normal and premium customers.
# OOP concept : ENCAPSULATION, INHERITANCE and POLYMORPHISM
# Where       : Customer.__points is private; PremiumCustomer is a child of Customer
# Why         : a premium customer changes only the discount, points and type
# UI path     : Main Menu > Customer section > My loyalty points

from config import PREMIUM_DISCOUNT
from errors import BookingError


# [R1: CLASSES AND OBJECTS] Each registered person is one Customer object.
# UI: Main Menu > Customer section
# [R2: ENCAPSULATION] __points is private and changes only through the methods below.
# UI: Main Menu > Customer section > My loyalty points
class Customer:
    def __init__(self, cust_id, name, phone, email="", student_id=""):
        self.cust_id = cust_id
        self.name = name
        self.phone = phone
        self.email = email
        self.student_id = student_id
        self.__points = 0                 # private loyalty points

    def __str__(self):
        return f"{self.name} ({self.phone})"

    def get_points(self):
        return self.__points

    def add_points(self, points):
        self.__points += max(points, 0)

    def remove_points(self, points):
        self.__points = max(self.__points - max(points, 0), 0)

    def use_points(self, points):
        if points > self.__points:
            raise BookingError(f"You only have {self.__points} points.")
        self.__points -= points

    def get_type(self):
        return "Regular"

    # [R5: POLYMORPHISM] A normal customer gives 0.0, PremiumCustomer gives 0.10.
    # UI: Main Menu > Customer section > Book tickets
    def get_discount_rate(self):
        return 0.0

    # [R5: POLYMORPHISM] A normal customer gives 1, PremiumCustomer gives 2.
    # UI: Main Menu > Customer section > My loyalty points
    def points_multiplier(self):
        return 1

    def to_dict(self):
        return {"type": self.get_type(), "id": self.cust_id, "name": self.name, "phone": self.phone,
                "email": self.email, "student_id": self.student_id, "points": self.__points}

    @classmethod
    def from_dict(cls, data):
        kind = PremiumCustomer if data.get("type") == "Premium" else Customer
        customer = kind(data["id"], data["name"], data["phone"], data.get("email", ""),
                        data.get("student_id", ""))
        customer.add_points(data.get("points", 0))
        return customer


# [R3: INHERITANCE] Takes everything from Customer and changes only three methods.
# UI: Main Menu > Admin section > See customers
# [R5: POLYMORPHISM] These three methods replace the ones in Customer.
class PremiumCustomer(Customer):
    """A premium customer gets a discount and earns double points."""

    def get_type(self):
        return "Premium"

    def get_discount_rate(self):
        return PREMIUM_DISCOUNT

    def points_multiplier(self):
        return 2
