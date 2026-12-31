# Our own error classes.
# OOP concept : INHERITANCE
# Where       : the 8 error classes are children of CinemaError
# Why         : one 'except CinemaError' can catch all of them
# UI path     : Main Menu > Customer section > Book tickets (choose seat Z9)


# [R7: EXCEPTION HANDLING] The parent of all our errors, so one except can catch them all.
# [R3: INHERITANCE] The 8 errors below are children of CinemaError.
class CinemaError(Exception):
    """Base class for every error raised by this project."""


# [R7: EXCEPTION HANDLING] Raised when the user types something wrong.
# UI: Main Menu > Customer section
class ValidationError(CinemaError):
    """Wrong or badly written input (name, phone, date ...)."""


# [R7: EXCEPTION HANDLING] Raised when an ID does not exist.
# UI: Main Menu > Customer section > See the seat map of a show
class NotFoundError(CinemaError):
    """The movie, show, customer or booking does not exist."""


# [R7: EXCEPTION HANDLING] Raised for a seat like Z9 that is not in the hall.
# UI: Main Menu > Customer section > Book tickets
class InvalidSeatError(CinemaError):
    """The seat does not exist or does not match the ticket type."""


# [R7: EXCEPTION HANDLING] Raised when the seat is already booked.
# UI: Main Menu > Customer section > Book tickets
class SeatNotAvailableError(CinemaError):
    """The seat is already booked by someone else."""


# [R7: EXCEPTION HANDLING] Raised when two shows need the same hall at the same time.
# UI: Main Menu > Admin section > Manage shows > Schedule a show
class ShowConflictError(CinemaError):
    """Two shows would run in the same hall at the same time."""


# [R7: EXCEPTION HANDLING] Raised when a booking rule is broken, like a wrong coupon.
# UI: Main Menu > Customer section > Book tickets
class BookingError(CinemaError):
    """The booking cannot be made."""


# [R7: EXCEPTION HANDLING] Raised when a booking cannot be cancelled.
# UI: Main Menu > Customer section > Cancel a booking
class CancellationError(CinemaError):
    """The booking cannot be cancelled."""


# [R7: EXCEPTION HANDLING] Raised for a wrong card or an empty wallet.
# UI: Main Menu > Customer section > Book tickets
class PaymentError(CinemaError):
    """The payment failed."""
