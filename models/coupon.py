# One discount coupon.
# OOP concept : CLASS and OBJECT
# Where       : class Coupon
# Why         : keeps the code, discount, uses and last date together
# UI path     : Main Menu > Admin section > Manage coupons > Add a coupon

from helpers import parse_date


class Coupon:
    def __init__(self, code, percent_off, max_uses, expiry):
        self.code = code.strip().upper()
        self.percent_off = percent_off
        self.max_uses = max_uses
        self.used = 0
        self.expiry = expiry              # text like 2026-12-31

    def is_valid_on(self, day_text):
        if self.used >= self.max_uses:
            return False
        return parse_date(day_text) <= parse_date(self.expiry)

    def discount_for(self, amount):
        return round(amount * self.percent_off / 100)

    def mark_used(self):
        self.used += 1

    def release(self):
        self.used = max(self.used - 1, 0)

    def to_dict(self):
        return {"code": self.code, "percent": self.percent_off, "max_uses": self.max_uses,
                "used": self.used, "expiry": self.expiry}

    @classmethod
    def from_dict(cls, data):
        coupon = cls(data["code"], data["percent"], data["max_uses"], data["expiry"])
        coupon.used = data.get("used", 0)
        return coupon
