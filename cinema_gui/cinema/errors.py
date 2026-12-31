"""Errors whose messages are safe and helpful to show to the user."""


class CinemaError(Exception):
    """Base class for every expected error."""


class ValidationError(CinemaError):
    """The user typed something that cannot be accepted."""


class NotFoundError(CinemaError):
    """The requested record does not exist."""


class BookingError(CinemaError):
    """A booking or cancellation is not allowed."""


class PaymentError(CinemaError):
    """The payment details cannot be used."""


class PermissionDenied(CinemaError):
    """The user may not do this."""
